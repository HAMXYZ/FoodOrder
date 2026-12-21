"""Offline research only: no API, database, migration or serving configuration.

Same observation stream for every policy. Features use only past FIT rows;
validation/test feedback is never used until the documented refit boundary.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass
import csv
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import sys
import time

# Reproducible microbenchmarks, without changing an application process.
for _name in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_name] = '1'
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'BE/src'))
from foodorder.config.catalog import CATEGORIES, INGREDIENTS, SOURCE_CATEGORIES
from foodorder.services.recommendation_model import contextual_vector, history_profile, vector
from foodorder.services.linucb_personalization import (
    PreferenceProfile, category_weights, online_vector,
)

REWARDS = (-.5, -.25, 0., .5, 1.)
TRAIN_END, VALIDATION_END = '2026-06-10', '2026-08-03'
ALPHAS = (0., .1, .25, .5, 1.)
LAMBDAS = (.1, 1., 10., 100.)
DECAYS = (.8, .9, 1.)
BLENDS = (0., .1, .25, .5, 1.)
RANDOM_SEEDS = tuple(range(50))
BOOTSTRAPS = 10000
K = 5


@dataclass(frozen=True)
class Spec:
    family: str
    feature: str = 'v2'
    alpha: float = .25
    regularization: float = 1.
    decay: float = .9
    blend: float | None = None
    pooled: bool = False

    @property
    def key(self):
        return json.dumps(asdict(self), sort_keys=True, separators=(',', ':'))

    @property
    def dimension(self):
        return {'v1': 57, 'v2': 91, 'catalog35': 35, 'reduced18': 18}[self.feature]


def fixed_specs():
    return [Spec('LinUCB_v1', 'v1', decay=1., pooled=True), Spec('LinUCB_v2'),
            Spec('Greedy', alpha=0.), Spec('Catalog35_ablation', 'catalog35'),
            Spec('V2_no_decay_ablation', decay=1.)]


def search_specs():
    result = []
    for alpha, regularization, decay in itertools.product(ALPHAS, LAMBDAS, DECAYS):
        for family, feature in [('Reduced18_tuned', 'reduced18'), ('Regularized91_tuned', 'v2')]:
            result.append(Spec(family, feature, alpha, regularization, decay))
        for blend in BLENDS:
            result.append(Spec('Hybrid18_Popularity_tuned', 'reduced18', alpha,
                               regularization, decay, blend))
    return result


def read_rows():
    with (ROOT/'BE/data/ratings_all.csv').open(encoding='utf-8-sig', newline='') as stream:
        rows = [dict(row, source_row=index) for index, row in enumerate(csv.DictReader(stream), 2)]
    assert len({(row['user_id'], row['dish_id']) for row in rows}) == len(rows)
    for row in rows:
        assert 1 <= int(row['rating']) <= 5
    return sorted(rows, key=lambda row: (row['rated_at'], int(row['user_id']), int(row['dish_id'])))


def split_rows(rows):
    return dict(train=[row for row in rows if row['rated_at'] <= TRAIN_END],
                validation=[row for row in rows if TRAIN_END < row['rated_at'] <= VALIDATION_END],
                test=[row for row in rows if row['rated_at'] > VALIDATION_END])


def read_catalog():
    with (ROOT/'BE/data/dishes.csv').open(encoding='utf-8-sig', newline='') as stream:
        return {int(row['dish_id']): dict(base_price=int(row['price_vnd']),
            categories=[SOURCE_CATEGORIES[row['category']]], main_ingredient=row['main_ingredient'],
            calories=None, spiciness_level=None, is_vegetarian=None) for row in csv.DictReader(stream)}


def fingerprint(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def dump_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf-8')


def dump_csv(path, rows):
    rows = list(rows)
    if not rows:
        return
    with Path(path).open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def preferences(observed, catalog, decay):
    positive, negative, counts = (np.zeros(17) for _ in range(3))
    recent = observed[-64:]
    for index, row in enumerate(recent):
        weight = decay ** (len(recent)-index-1)
        category = category_weights(vector(catalog[int(row['dish_id'])]))
        reward = REWARDS[int(row['rating'])-1]
        counts += weight*category
        positive += weight*max(reward, 0.)*category
        negative += weight*max(-reward, 0.)*category
    return PreferenceProfile(
        tuple(np.divide(positive, counts, out=np.zeros(17), where=counts > 0)),
        tuple(np.divide(negative, counts, out=np.zeros(17), where=counts > 0)))


def features(dish, observed, catalog, feature, decay):
    if feature == 'catalog35':
        return vector(dish)
    profile = history_profile([catalog[int(row['dish_id'])] for row in observed])
    if feature == 'v1':
        return contextual_vector(dish, profile)
    preference = preferences(observed, catalog, decay)
    if feature == 'v2':
        return online_vector(dish, profile, preference)
    if feature != 'reduced18':
        raise ValueError(feature)
    category = category_weights(vector(dish))
    ingredient = dish.get('main_ingredient')
    ingredient_bits = [float(ingredient == name) for name in INGREDIENTS]
    ingredient_bits.append(float(ingredient not in INGREDIENTS))
    return np.array([1., min(float(dish['base_price'])/250000, 1.), *ingredient_bits,
                     float(category @ profile.category_frequencies),
                     float(category @ preference.positive), float(category @ preference.negative),
                     float(bool(observed))])


class LinearFit:
    """Batch normal equations, independently parity-tested against serving core."""
    def __init__(self, x, y, weights, regularization, dimension):
        self.x = np.asarray(x, dtype=float).reshape((-1, dimension))
        self.y = np.asarray(y, dtype=float)
        self.weights = np.asarray(weights, dtype=float)
        self.a = regularization*np.eye(dimension)+(self.x.T*self.weights)@self.x
        self.b = self.x.T@(self.weights*self.y)
        self.factor = np.linalg.cholesky(self.a)
        self.theta = np.linalg.solve(self.factor.T, np.linalg.solve(self.factor, self.b))

    def score(self, x):
        x = np.asarray(x, dtype=float)
        mean = x@self.theta
        uncertainty = np.linalg.norm(np.linalg.solve(self.factor, x.T), axis=0)
        return mean, uncertainty

    def diagnostics(self):
        rank = int(np.linalg.matrix_rank(self.x)) if len(self.x) else 0
        smooth = np.linalg.solve(self.a, self.x.T*self.weights)
        effective_df = float(np.trace(self.x@smooth))
        square_error = float(np.sum((self.x@self.theta-self.y)**2))
        return dict(n=len(self.y), rank=rank, dimension=self.a.shape[0],
                    effective_df=effective_df, condition_number=float(np.linalg.cond(self.a)),
                    effective_sample_size=float(self.weights.sum()**2/(self.weights@self.weights)) if len(self.weights) else 0.,
                    train_sse=square_error,
                    zero_columns=int(np.sum(np.max(np.abs(self.x), axis=0)==0)) if len(self.x) else self.a.shape[0])


class Cohort:
    def __init__(self, rows, catalog, spec):
        start = time.perf_counter_ns()
        self.rows, self.catalog, self.spec = list(rows), catalog, spec
        self.grouped = defaultdict(list)
        for row in sorted(rows, key=lambda row: (row['rated_at'], int(row['user_id']), int(row['dish_id']))):
            self.grouped[row['user_id']].append(row)
        self.ids = sorted(catalog)
        self.popularity = self._popularity()
        self.designs, self.candidate_x = {}, {}
        for user, history in self.grouped.items():
            x, y = [], []
            for index, row in enumerate(history):
                x.append(features(catalog[int(row['dish_id'])], history[:index], catalog, spec.feature, spec.decay))
                y.append(REWARDS[int(row['rating'])-1])
            x, y = np.asarray(x), np.asarray(y)
            if not spec.pooled:
                x, y = x[-64:], y[-64:]
            weights = spec.decay**np.arange(len(y)-1, -1, -1)
            self.designs[user] = (x, y, weights)
        self.feature_build_ms = (time.perf_counter_ns()-start)/1e6
        start = time.perf_counter_ns()
        all_x = np.concatenate([value[0] for value in self.designs.values()]) if self.designs else np.empty((0, spec.dimension))
        all_y = np.concatenate([value[1] for value in self.designs.values()]) if self.designs else np.array([])
        all_w = np.concatenate([value[2] for value in self.designs.values()]) if self.designs else np.array([])
        self.aggregate = LinearFit(all_x, all_y, all_w, spec.regularization, spec.dimension)
        self.models = {} if spec.pooled else {user: LinearFit(*values, spec.regularization, spec.dimension)
                                             for user, values in self.designs.items()}
        self.fit_ms = (time.perf_counter_ns()-start)/1e6
        self.cache = {}

    def _popularity(self):
        ratings = defaultdict(list)
        for row in self.rows:
            ratings[int(row['dish_id'])].append(int(row['rating']))
        mean = float(np.mean([int(row['rating']) for row in self.rows])) if self.rows else 3.
        return {dish: ((sum(ratings[dish])+5*mean)/(len(ratings[dish])+5)-1)/4 for dish in self.ids}

    def components(self, user):
        if user not in self.cache:
            history = self.grouped.get(user, [])
            x = np.array([features(self.catalog[dish], history, self.catalog,
                self.spec.feature, self.spec.decay) for dish in self.ids])
            model = self.models.get(user, self.aggregate)
            mean, uncertainty = model.score(x)
            self.candidate_x[user] = x
            self.cache[user] = (mean, uncertainty)
        return self.cache[user]

    def scores(self, user, spec=None):
        spec = spec or self.spec
        mean, uncertainty = self.components(user)
        ucb = mean+spec.alpha*uncertainty
        prior = np.array([self.popularity[dish] for dish in self.ids])
        score = ucb+.1*prior if spec.blend is None else (1-spec.blend)*ucb+spec.blend*prior
        return dict(zip(self.ids, score))


def user_metrics(ranked, labels):
    relevant = {dish for dish, rating in labels.items() if rating >= 4}
    selected = ranked[:K]
    hits = len(set(selected)&relevant)
    ideal = sum(1/math.log2(index+2) for index in range(min(K, len(relevant))))
    dcg = sum((dish in relevant)/math.log2(index+2) for index, dish in enumerate(selected))
    observed = [REWARDS[labels[dish]-1] for dish in selected if dish in labels]
    return dict(positive_user=int(bool(relevant)), hit_rate_at5=float(hits > 0),
                ndcg_at5=dcg/ideal if ideal else 0., recall_at5=hits/len(relevant) if relevant else 0.,
                precision_at5=hits/len(selected) if selected else 0.,
                observed_reward_sum=float(sum(observed)), observed_reward_count=len(observed),
                recommended_count=len(selected))


def evaluate(cohort, evaluation_rows, spec=None, random_seed=None, popularity=False, ranked_output=None):
    labels = defaultdict(dict)
    for row in evaluation_rows:
        labels[row['user_id']][int(row['dish_id'])] = int(row['rating'])
    result = []
    for user in sorted(labels, key=int):
        seen = {int(row['dish_id']) for row in cohort.grouped.get(user, [])}
        candidates = [dish for dish in cohort.ids if dish not in seen]
        if random_seed is not None:
            # Stable per user: cold/ablation cohorts do not shift another user's random sequence.
            rng = np.random.default_rng(np.random.SeedSequence([random_seed, int(user)]))
            values = dict(zip(cohort.ids, rng.random(len(cohort.ids))))
        elif popularity:
            values = cohort.popularity
        else:
            values = cohort.scores(user, spec)
        ranked = sorted(candidates, key=lambda dish: (-values[dish], dish))
        metric = user_metrics(ranked, labels[user])
        result.append(dict(user_id=user, n_train=len(cohort.grouped.get(user, [])), **metric))
        if ranked_output is not None:
            for index, dish in enumerate(ranked):
                ranked_output.append(dict(user_id=user, dish_id=dish, rank=index+1,
                    score=float(values[dish]), observed_rating=labels[user].get(dish, '')))
    return result


def aggregate(rows):
    positive = [row for row in rows if row['positive_user']]
    output = dict(users=len(rows), positive_users=len(positive))
    for key in ('ndcg_at5', 'hit_rate_at5', 'recall_at5', 'precision_at5'):
        output[key] = float(np.mean([row[key] for row in positive])) if positive else None
    output['hit_rate_at5_all_users'] = float(np.mean([row['hit_rate_at5'] for row in rows])) if rows else None
    count = sum(row['observed_reward_count'] for row in rows)
    output['observed_reward_conditional_at5'] = sum(row['observed_reward_sum'] for row in rows)/count if count else None
    recommended = sum(row['recommended_count'] for row in rows)
    output['reward_label_coverage_at5'] = count/recommended if recommended else None
    output['observed_reward_labels'] = count
    output['online_reward'] = None
    output['cumulative_regret'] = None
    return output


def random_reference(cohort, rows):
    draws = [evaluate(cohort, rows, random_seed=seed) for seed in RANDOM_SEEDS]
    averaged = []
    for index, reference in enumerate(draws[0]):
        averaged.append({key: (reference[key] if key in ('user_id','n_train','positive_user') else
                              float(np.mean([draw[index][key] for draw in draws]))) for key in reference})
    return averaged, [dict(seed=seed, **aggregate(draw)) for seed, draw in zip(RANDOM_SEEDS, draws)]


def paired_interval(a, b, seed=811, alpha=.05):
    other = {row['user_id']: row for row in b}
    differences = np.array([row['ndcg_at5']-other[row['user_id']]['ndcg_at5'] for row in a if row['positive_user']])
    rng = np.random.default_rng(seed)
    draws = rng.choice(differences, size=(BOOTSTRAPS, len(differences)), replace=True).mean(axis=1)
    return dict(users=len(differences), delta=float(differences.mean()),
                lower=float(np.quantile(draws, alpha/2)), upper=float(np.quantile(draws, 1-alpha/2)))


def selection_key(result):
    spec = Spec(**result['spec'])
    return (-result['metrics']['ndcg_at5'], -result['metrics']['hit_rate_at5'],
            spec.dimension, -spec.regularization, -spec.decay, spec.alpha,
            spec.blend if spec.blend is not None else -.1, spec.key)
