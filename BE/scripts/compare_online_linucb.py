"""Compare legacy shared online V1 and per-user V2 on identical observed data.

Every training context uses only earlier train rows from that user. Holdout
labels are used only for evaluation; this remains a static, non-causal ranking
comparison because the supplied split is not chronological across train/test.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import uuid

import numpy as np
import _bootstrap
from compare_linucb import ranking_metrics
from foodorder.config.catalog import SOURCE_CATEGORIES
from foodorder.services.dataset_loader import check_dataset, DATA_DIR, FILES
from foodorder.services.linucb_core import SharedLinUCB, DecisionContext
from foodorder.services.linucb_learning import RewardPolicy, model_from_bundle
from foodorder.services.linucb_personalization import (
    ONLINE_SCHEMA_ID, ONLINE_FEATURE_SIZE, FORGETTING_FACTOR, MAX_OBSERVATIONS,
    PreferenceProfile, online_vector, fit_personalized,
)
from foodorder.services.recommendation_model import (
    CONTEXT_SCHEMA_ID, CONTEXT_FEATURE_SIZE, contextual_vector, history_profile,
)


def evaluate(seed=42):
    data, validation = check_dataset()
    if validation['errors']:
        raise ValueError(validation['errors'])
    dishes = {int(row['dish_id']): dict(base_price=int(row['price_vnd']),
               categories=[SOURCE_CATEGORIES[row['category']]], main_ingredient=row['main_ingredient'])
               for row in data['dishes']}
    train, test, ratings = defaultdict(list), defaultdict(list), defaultdict(list)
    for row in data['ratings_train']:
        train[row['user_id']].append(row)
        ratings[int(row['dish_id'])].append(int(row['rating']))
    for row in data['ratings_test']:
        test[row['user_id']].append(row)
    mean = float(np.mean([int(row['rating']) for row in data['ratings_train']]))
    popularity = {dish_id: (sum(ratings[dish_id])+5*mean)/(len(ratings[dish_id])+5) for dish_id in dishes}
    legacy = SharedLinUCB(CONTEXT_FEATURE_SIZE, CONTEXT_SCHEMA_ID, purpose='learner')
    bundles, profiles = {}, {}
    policy = RewardPolicy()
    for source_user in sorted(train):
        user = str(uuid.uuid5(uuid.NAMESPACE_URL, 'foodorder:offline-source:' + source_user))
        records, observed = [], []
        preferences = PreferenceProfile()
        for index, row in enumerate(sorted(train[source_user], key=lambda row: (row['rated_at'], int(row['dish_id'])))):
            dish_id = int(row['dish_id'])
            profile = history_profile(observed)
            reward = policy.rating_rewards[int(row['rating'])-1]
            old_context = DecisionContext(str(dish_id), CONTEXT_SCHEMA_ID, tuple(contextual_vector(dishes[dish_id], profile)))
            legacy.update(old_context, reward)
            context = DecisionContext(str(dish_id), ONLINE_SCHEMA_ID,
                                       tuple(online_vector(dishes[dish_id], profile, preferences)))
            records.append(dict(user_id=user, decision_id=f'{index:06}', context=context, reward=reward,
                                feedback_at=row['rated_at']+f':{index:06}', decision_at=row['rated_at']+f':{index:06}'))
            bundle, _ = fit_personalized(records)
            preferences = PreferenceProfile.restore(bundle['users'][user]['preferences'])
            observed.append(dishes[dish_id])
        bundles[source_user] = (bundle, user, preferences)
        profiles[source_user] = history_profile(observed)
    scopes = ['full_unseen_catalog', 'judged_holdout_only']
    buckets = {version: {scope: {name: [] for name in ['Random', 'Popularity', 'Greedy', 'LinUCB']}
                         for scope in scopes} for version in ['shared_v1', 'personalized_v2']}
    rng, evaluated = np.random.default_rng(seed), 0
    for user in sorted(test):
        relevant = {int(row['dish_id']) for row in test[user] if int(row['rating']) >= 4}
        if not relevant:
            continue
        evaluated += 1
        seen = {int(row['dish_id']) for row in train[user]}
        random_values = {dish_id: float(rng.random()) for dish_id in sorted(dishes)}
        bundle, mapped_user, preferences = bundles[user]
        model = model_from_bundle(bundle, mapped_user)
        for version in buckets:
            scored = {}
            for dish_id, dish in dishes.items():
                if version == 'shared_v1':
                    context = DecisionContext(str(dish_id), CONTEXT_SCHEMA_ID, tuple(contextual_vector(dish, profiles[user])))
                    scored[dish_id] = legacy.score(context)
                else:
                    context = DecisionContext(str(dish_id), ONLINE_SCHEMA_ID, tuple(online_vector(dish, profiles[user], preferences)))
                    scored[dish_id] = model.score(context)
            policies = dict(Random=random_values, Popularity=popularity,
                Greedy={key: value.exploitation + .1*(popularity[key]-1)/4 for key, value in scored.items()},
                LinUCB={key: value.score + .1*(popularity[key]-1)/4 for key, value in scored.items()})
            for scope in scopes:
                candidates = ([dish_id for dish_id in dishes if dish_id not in seen]
                              if scope == 'full_unseen_catalog' else [int(row['dish_id']) for row in test[user]])
                for name, values in policies.items():
                    ranked = sorted(candidates, key=lambda dish_id: (-values[dish_id], str(dish_id)))
                    buckets[version][scope][name].append(ranking_metrics(ranked, relevant))
    metrics = {version: {scope: {name: {key: round(float(np.mean([row[key] for row in rows])), 6)
                                      for key in rows[0]} for name, rows in policies.items()}
                        for scope, policies in scoped.items()} for version, scoped in buckets.items()}
    for scope in scopes:
        for control in ['Random', 'Popularity']:
            assert metrics['shared_v1'][scope][control] == metrics['personalized_v2'][scope][control]
    return dict(seed=seed, alpha=.25, regularization=1., reward_policy=policy.payload(),
                features=dict(shared_v1=CONTEXT_FEATURE_SIZE, personalized_v2=ONLINE_FEATURE_SIZE),
                forgetting_factor=FORGETTING_FACTOR, max_observations=MAX_OBSERVATIONS,
                train_rows=len(data['ratings_train']), holdout_rows=len(data['ratings_test']),
                users_evaluated=evaluated, validation=validation,
                users_with_train_after_test=sum(max(row['rated_at'] for row in train[user]) >
                    min(row['rated_at'] for row in test[user]) for user in test),
                dataset_sha256={name: hashlib.sha256((DATA_DIR/name).read_bytes()).hexdigest() for name in FILES},
                metrics=metrics,
                protocol='Same original split, rewards, causal train-context construction, candidates, popularity prior and seed. V1 pools A/b; V2 uses per-user A/b and recent-feedback weights. Greedy differs from LinUCB only by alpha=0.',
                limitations=[
                    'Original train/test split is not time-forward; evaluation is static offline ranking, not an unbiased online policy-value estimate.',
                    'Full catalog treats unobserved holdout labels as nonrelevant. Judged-only candidates are too few for meaningful Recall@5.',
                    'One seed, 29 positive-holdout users, no confidence interval; no statistical-superiority or production CTR claim.',
                    'No implicit-feedback labels or logging propensities. Ratings are converted by the actual online RewardPolicy.',
                    'V2 simulates a worker publication after each observed train rating; production learning cadence may differ.',
                    'Prior phase default per-user replay benchmark used another reward/context protocol; compare V1 and V2 within this file.',
                ])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='qa/evidence/online-v2/policy-comparison.json')
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    report = evaluate(args.seed)
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({key: report[key] for key in ['train_rows', 'holdout_rows', 'users_evaluated', 'metrics']}, indent=2))
