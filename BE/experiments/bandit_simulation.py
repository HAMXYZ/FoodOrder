"""Synthetic, online, chosen-action-only bandit experiment; never opens a DB.

Reuses frozen QA features, reward mapping and weighted ridge implementation.
Counterfactual tables belong to the evaluator, never to a policy.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import time

from linucb_quality import (
    ROOT, Spec, LinearFit, REWARDS, read_catalog, fingerprint, dump_json, dump_csv,
    CATEGORIES, INGREDIENTS, category_weights, vector, np,
)

SCENARIOS = ('shared_stationary', 'feature_stationary', 'latent_stationary',
             'feature_drift', 'latent_drift')
HORIZONS = (50, 100, 200, 500, 1000)
SEEDS = tuple(range(30))
POLICIES = ('LinUCB_v1', 'LinUCB_v2', 'Reduced18', 'Hybrid18',
            'Random', 'Popularity', 'Greedy')
TOTAL = 1000
ARRIVAL = 250  # zero-based: first new-user opportunity is interaction 251
CHANGE = 500   # zero-based: first changed preference is interaction 501


def specifications():
    """Reuse previously sealed configurations; absolutely no new search."""
    selection = json.loads((ROOT/'qa/evidence/linucb-quality/selection.json').read_text())
    reduced = selection['chosen']['Reduced18_tuned']['spec']
    hybrid = selection['chosen']['Hybrid18_Popularity_tuned']['spec']
    return {
        'LinUCB_v1': Spec('LinUCB_v1', 'v1', decay=1., pooled=True),
        'LinUCB_v2': Spec('LinUCB_v2'),
        'Reduced18': Spec(**reduced), 'Hybrid18': Spec(**hybrid),
        'Greedy': Spec('Greedy', alpha=0.),
    }


def expected_reward(probability):
    """Exact E[RewardPolicy(1 + Binomial(4,p))], not a fitted oracle."""
    p = np.asarray(probability)
    return sum(REWARDS[k]*math.comb(4, k)*p**k*(1-p)**(4-k) for k in range(5))


def _standardize(values):
    values = np.asarray(values, dtype=float)
    return (values-values.mean(axis=-1, keepdims=True))/np.maximum(
        values.std(axis=-1, keepdims=True), 1e-12)


class Environment:
    """Identical user/action/outcome opportunities for all seven policies.

    Four groups form two opposite preference pairs. Four more users join at
    251. In drift scenarios only the four initial users swap to opposite groups
    at 501. Newcomers remain stationary controls. Catalog metadata is real;
    every user, preference, interaction and rating here is synthetic.
    """
    def __init__(self, seed, scenario, catalog=None):
        if scenario not in SCENARIOS:
            raise ValueError(scenario)
        self.seed, self.scenario = seed, scenario
        self.catalog = read_catalog() if catalog is None else catalog
        self.ids = sorted(self.catalog)
        streams = np.random.SeedSequence(seed).spawn(5)
        schedule_rng, quality_rng, feature_rng, latent_rng, noise_rng = (
            np.random.default_rng(stream) for stream in streams)
        schedule = []
        for size, rounds in [(4, ARRIVAL), (8, TOTAL-ARRIVAL)]:
            block = []
            while len(block) < rounds:
                block.extend(schedule_rng.permutation(size).tolist())
            schedule.extend(block[:rounds])
        self.users = np.array(schedule, dtype=int)
        self.groups = self.users % 4
        changed = (np.arange(TOTAL) >= CHANGE) & (self.users < 4)
        self.changed = changed if scenario.endswith('_drift') else np.zeros(TOTAL, bool)
        self.groups = np.where(self.changed, self.groups ^ 1, self.groups)
        base = np.array([vector(self.catalog[dish]) for dish in self.ids])
        # No environment is defined as x @ theta of a candidate algorithm.
        raw = feature_rng.normal(size=(2, len(CATEGORIES)+len(INGREDIENTS)))
        feature = raw @ base[:, 8:].T
        price = base[:, 1]
        feature += feature_rng.normal(size=(2, 1))*(price-price.mean())[None, :]
        feature = _standardize(feature)
        feature = np.array([feature[0], -feature[0], feature[1], -feature[1]])
        latent = _standardize(latent_rng.normal(size=(2, len(self.ids))))
        latent = np.array([latent[0], -latent[0], latent[1], -latent[1]])
        quality = _standardize(quality_rng.normal(size=len(self.ids)))
        if scenario == 'shared_stationary':
            logits = 1.4*quality[None, :] + .1*feature[self.groups]
        elif scenario.startswith('feature_'):
            logits = .6*quality[None, :] + 1.2*feature[self.groups]
        else:
            logits = .6*quality[None, :] + 1.2*latent[self.groups]
        self.probability = .08+.84/(1+np.exp(-logits))
        self.expected = expected_reward(self.probability)
        uniforms = noise_rng.random((TOTAL, len(self.ids), 4))
        self.ratings = 1+(uniforms < self.probability[:, :, None]).sum(axis=2)
        self.rewards = np.asarray(REWARDS)[self.ratings-1]
        self.oracle = self.expected.max(axis=1)
        self.span = self.oracle-self.expected.min(axis=1)
        digest = hashlib.sha256()
        for array in (self.users, self.groups, self.expected, self.ratings):
            digest.update(array.tobytes())
        self.table_sha256 = digest.hexdigest()


class FeatureCache:
    """Vectorized existing QA features, tested against the original helpers."""
    def __init__(self, catalog):
        self.ids = sorted(catalog)
        self.catalog = catalog
        self.base = np.array([vector(catalog[dish]) for dish in self.ids])
        self.categories = np.array([category_weights(x) for x in self.base])
        first = [next(iter(catalog[dish].get('categories', [])), None) for dish in self.ids]
        self.primary = np.eye(17)[[CATEGORIES.index(c) if c in CATEGORIES else 16 for c in first]]
        self.numbers = self.base[:, 1:5].copy()
        self.known = np.column_stack((np.ones(len(self.ids), bool), self.base[:, 5:8] > 0))
        self.ingredients = np.array([[float(catalog[dish].get('main_ingredient') == key)
                                     for key in INGREDIENTS] +
                                    [float(catalog[dish].get('main_ingredient') not in INGREDIENTS)]
                                    for dish in self.ids])

    def matrix(self, actions, ratings, feature, decay):
        if actions:
            indexes = np.asarray(actions, dtype=int)
            frequencies = self.primary[indexes].mean(axis=0)
            count = self.known[indexes].sum(axis=0)
            mean = np.divide((self.numbers[indexes]*self.known[indexes]).sum(axis=0),
                             count, out=np.zeros(4), where=count > 0)
            similarities = np.where(self.known & (count > 0), 1-np.abs(self.numbers-mean), 0.)
        else:
            frequencies, similarities = np.zeros(17), np.zeros((len(self.ids), 4))
        has = np.full((len(self.ids), 1), float(bool(actions)))
        affinity = self.primary*frequencies
        context = np.column_stack((self.base, affinity, similarities, has))
        if feature == 'v1':
            return context
        recent = np.asarray(actions[-64:], dtype=int)
        rewards = np.asarray(REWARDS)[np.asarray(ratings[-64:], dtype=int)-1]
        weights = decay**np.arange(len(recent)-1, -1, -1)
        counts = weights@self.categories[recent]
        positive = np.divide((weights*np.maximum(rewards, 0))@self.categories[recent],
                             counts, out=np.zeros(17), where=counts > 0)
        negative = np.divide((weights*np.maximum(-rewards, 0))@self.categories[recent],
                             counts, out=np.zeros(17), where=counts > 0)
        if feature == 'v2':
            return np.column_stack((context, self.categories*positive, self.categories*negative))
        if feature == 'reduced18':
            return np.column_stack((self.base[:, :2], self.ingredients,
                self.categories@frequencies, self.categories@positive,
                self.categories@negative, has))
        raise ValueError(feature)


class OnlinePolicy:
    """Fresh policy: only observe(chosen action, rating) reveals a reward.

    V1 is pooled, cumulative ridge. V2/private prototypes exactly refit stored
    causal decision vectors using each user's most recent 64 feedback events.
    Cold users borrow the aggregate of those private weighted designs.
    All candidates remain available: repeats are allowed, as in food ordering.
    """
    def __init__(self, name, spec, cache, seed):
        self.name, self.spec, self.cache = name, spec, cache
        code = int.from_bytes(hashlib.sha256(name.encode()).digest()[:4], 'little')
        self.rng = np.random.default_rng(np.random.SeedSequence([seed, code, 9331]))
        self.actions, self.ratings = defaultdict(list), defaultdict(list)
        self.contexts, self.responses = defaultdict(list), defaultdict(list)
        self.count = np.zeros(len(cache.ids))
        self.star_sum = np.zeros(len(cache.ids))
        self.all_count, self.all_stars = 0, 0.
        if spec is not None and spec.pooled:
            self.a = spec.regularization*np.eye(spec.dimension)
            self.b = np.zeros(spec.dimension)

    def popularity(self):
        global_mean = self.all_stars/self.all_count if self.all_count else 3.
        return ((self.star_sum+5*global_mean)/(self.count+5)-1)/4

    def design(self, user):
        users = [user] if self.contexts[user] else sorted(self.contexts)
        x, y, w = [], [], []
        for owner in users:
            own_x, own_y = self.contexts[owner][-64:], self.responses[owner][-64:]
            x.extend(own_x); y.extend(own_y)
            w.extend(self.spec.decay**np.arange(len(own_y)-1, -1, -1))
        return x, y, w

    def components(self, user):
        spec = self.spec
        x = self.cache.matrix(self.actions[user], self.ratings[user], spec.feature, spec.decay)
        if spec.pooled:
            factor = np.linalg.cholesky(self.a)
            theta = np.linalg.solve(factor.T, np.linalg.solve(factor, self.b))
            mean = x@theta
            uncertainty = np.linalg.norm(np.linalg.solve(factor, x.T), axis=0)
        else:
            model = LinearFit(*self.design(user), spec.regularization, spec.dimension)
            mean, uncertainty = model.score(x)
        return x, mean, uncertainty

    def choose(self, user):
        if self.name == 'Random':
            return int(self.rng.integers(len(self.cache.ids))), None
        if self.name == 'Popularity':
            scores, x = self.popularity(), None
        else:
            x, mean, uncertainty = self.components(user)
            ucb, prior = mean+self.spec.alpha*uncertainty, self.popularity()
            scores = ucb+.1*prior if self.spec.blend is None else (
                (1-self.spec.blend)*ucb+self.spec.blend*prior)
        tied = np.flatnonzero(np.isclose(scores, scores.max(), rtol=0, atol=1e-12))
        action = int(self.rng.choice(tied))
        return action, None if x is None else x[action].copy()

    def observe(self, user, action, rating, context):
        reward = REWARDS[int(rating)-1]
        if self.spec is not None:
            if context is None or len(context) != self.spec.dimension:
                raise ValueError('Missing chosen decision context')
            self.contexts[user].append(context)
            self.responses[user].append(reward)
            if self.spec.pooled:
                self.a += np.outer(context, context)
                self.b += reward*context
        self.actions[user].append(action); self.ratings[user].append(int(rating))
        self.count[action] += 1; self.star_sum[action] += int(rating)
        self.all_count += 1; self.all_stars += int(rating)


def recovery(values, horizon=50):
    """Censored user-local recovery: 3 rolling-10 windows at gap <= .2.

    Every changed user has >=50 post-change opportunities in the full protocol.
    Horizon truncation is for unit fixtures, not a variable benchmark horizon.
    """
    values = np.asarray(values[:horizon])
    limit = len(values)
    windows = np.convolve(values, np.ones(10)/10, mode='valid') if limit >= 10 else []
    for index in range(2, len(windows)):
        if np.all(np.asarray(windows[index-2:index+1]) <= .2):
            return dict(recovered=1, restricted_interactions=index+10, observed=limit)
    return dict(recovered=0, restricted_interactions=limit, observed=limit)


def simulate_one(environment, name, spec=None, cache=None, steps=TOTAL):
    cache = FeatureCache(environment.catalog) if cache is None else cache
    policy = OnlinePolicy(name, spec, cache, environment.seed)
    reward_sum = regret_sum = expected_sum = 0.
    choose_times, update_times = [], []
    curves, phases, adaptation = [], [], []
    new_users, changed_users = defaultdict(list), defaultdict(list)
    local_changed, local_new = defaultdict(list), defaultdict(list)
    action_digest = hashlib.sha256()
    for t in range(steps):
        user = int(environment.users[t])
        start = time.perf_counter_ns()
        action, context = policy.choose(user)
        choose_times.append(time.perf_counter_ns()-start)
        # Evaluator lookup happens outside policy; only the chosen label is sent.
        rating = int(environment.ratings[t, action])
        realized = float(environment.rewards[t, action])
        expected = float(environment.expected[t, action])
        regret = float(environment.oracle[t]-expected)
        normalized = regret/float(environment.span[t]) if environment.span[t] > 0 else 0.
        start = time.perf_counter_ns()
        policy.observe(user, action, rating, context)
        update_times.append(time.perf_counter_ns()-start)
        action_digest.update(np.array([user, action, rating], dtype=np.int64).tobytes())
        reward_sum += realized; expected_sum += expected; regret_sum += regret
        if user >= 4:
            new_users[user].append((realized, expected, regret, normalized))
            local_new[user].append(normalized)
        if environment.changed[t]:
            changed_users[user].append((realized, expected, regret, normalized))
            local_changed[user].append(normalized)
        if (t+1) % 10 == 0 or t+1 == steps:
            curves.append(dict(scenario=environment.scenario, seed=environment.seed,
                policy=name, interaction=t+1, cumulative_reward=reward_sum,
                average_reward=reward_sum/(t+1), cumulative_expected_reward=expected_sum,
                cumulative_pseudo_regret=regret_sum, average_pseudo_regret=regret_sum/(t+1),
                cumulative_processing_ms=(sum(choose_times)+sum(update_times))/1e6))
    for kind, grouped in [('new_user', new_users), ('changed_user', changed_users)]:
        for user, values in grouped.items():
            for window, selected in [('first10', values[:10]), ('first20', values[:20]),
                                     ('local41_50', values[40:50]), ('local51_70', values[50:70])]:
                if not selected:
                    continue
                avg = np.mean(selected, axis=0)
                phases.append(dict(scenario=environment.scenario, seed=environment.seed,
                    policy=name, cohort=kind, user=user, window=window, count=len(selected),
                    average_reward=float(avg[0]), average_expected_reward=float(avg[1]),
                    average_pseudo_regret=float(avg[2]), normalized_gap=float(avg[3])))
            if kind == 'changed_user':
                adaptation.append(dict(scenario=environment.scenario, seed=environment.seed,
                    policy=name, user=user, **recovery([row[3] for row in values])))
    local_curves = []
    for cohort, grouped, horizon in [('new_user', local_new, 70), ('changed_user', local_changed, 50)]:
        for k in range(1, horizon+1):
            window = [np.mean(values[max(0, k-10):k]) for values in grouped.values() if len(values) >= k]
            if window:
                local_curves.append(dict(scenario=environment.scenario, seed=environment.seed,
                    policy=name, cohort=cohort, local_interaction=k, users=len(window),
                    rolling10_normalized_gap=float(np.mean(window))))
    timing = dict(scenario=environment.scenario, seed=environment.seed, policy=name,
        interaction_count=steps, choose_mean_us=float(np.mean(choose_times)/1000),
        update_mean_us=float(np.mean(update_times)/1000),
        processing_mean_us=float(np.mean(np.array(choose_times)+update_times)/1000),
        processing_p50_us=float(np.median(np.array(choose_times)+update_times)/1000),
        processing_p95_us=float(np.percentile(np.array(choose_times)+update_times, 95)/1000),
        observed_rewards=policy.all_count, environment_sha256=environment.table_sha256,
        action_feedback_sha256=action_digest.hexdigest())
    return dict(curves=curves, phases=phases, adaptation=adaptation,
                local_curves=local_curves, timing=timing)


def mean_ci(values):
    """Pointwise Student-t 95% interval over the 30 independent seed means."""
    values = np.asarray(values, dtype=float)
    if len(values) != 30:
        raise ValueError('This frozen protocol requires exactly 30 seed-level observations')
    average = float(values.mean())
    half = 2.045229642132703*float(values.std(ddof=1))/math.sqrt(30)
    return dict(mean=average, ci95_low=average-half, ci95_high=average+half, seeds=30)
