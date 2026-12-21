"""Train-only ranking comparison; holdout ratings are never training rewards.

This measures fixed-policy offline ranking, not causal online policy value.
Unobserved ratings are not fabricated; full-catalog relevance has known missing
labels, so a second analysis ranks only candidates with held-out labels.
"""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import _bootstrap
from foodorder.config.catalog import SOURCE_CATEGORIES
from foodorder.services.dataset_loader import check_dataset, DATA_DIR, FILES
from foodorder.services.linucb_core import DecisionContext, SharedLinUCB
from foodorder.services.recommendation_model import (
    CONTEXT_FEATURE_SIZE, CONTEXT_SCHEMA_ID, contextual_vector, history_profile,
)


def ranking_metrics(ranked, relevant, k=5):
    chosen = ranked[:k]
    hits = len(set(chosen) & relevant)
    ideal = sum(1 / math.log2(index + 2) for index in range(min(k, len(relevant))))
    dcg = sum((dish_id in relevant) / math.log2(index + 2) for index, dish_id in enumerate(chosen))
    return dict(ndcg_at_5=dcg / ideal if ideal else 0.,
                recall_at_5=hits / len(relevant) if relevant else 0.,
                precision_at_5=hits / len(chosen) if chosen else 0.)


def evaluate(seed=42):
    data, validation = check_dataset()
    if validation['errors']:
        raise ValueError(validation['errors'])
    dishes = {int(row['dish_id']): dict(base_price=int(row['price_vnd']),
               categories=[SOURCE_CATEGORIES[row['category']]],
               main_ingredient=row['main_ingredient']) for row in data['dishes']}
    train, test = defaultdict(list), defaultdict(list)
    ratings = defaultdict(list)
    for row in data['ratings_train']:
        train[row['user_id']].append(row)
        ratings[int(row['dish_id'])].append(int(row['rating']))
    for row in data['ratings_test']:
        test[row['user_id']].append(row)
    mean = float(np.mean([int(row['rating']) for row in data['ratings_train']]))
    popularity = {dish_id: (sum(ratings[dish_id]) + 5 * mean) / (len(ratings[dish_id]) + 5)
                  for dish_id in dishes}
    rng = np.random.default_rng(seed)
    buckets = {scope: {name: [] for name in ['Random', 'Popularity', 'Greedy', 'LinUCB']}
               for scope in ['full_unseen_catalog', 'judged_holdout_only']}
    orders = []
    for user in sorted(test):
        history = train[user]
        profile = history_profile([dishes[int(row['dish_id'])] for row in history])
        contexts = {dish_id: DecisionContext(str(dish_id), CONTEXT_SCHEMA_ID,
                     tuple(contextual_vector(dish, profile))) for dish_id, dish in dishes.items()}
        model = SharedLinUCB(CONTEXT_FEATURE_SIZE, CONTEXT_SCHEMA_ID, alpha=.25, purpose='learner')
        for row in history:
            model.update(contexts[int(row['dish_id'])], (int(row['rating']) - 3) / 2)
        scores = {dish_id: model.score(context) for dish_id, context in contexts.items()}
        seen = {int(row['dish_id']) for row in history}
        relevant = {int(row['dish_id']) for row in test[user] if int(row['rating']) >= 4}
        if not relevant:
            continue
        random_scores = {dish_id: float(rng.random()) for dish_id in sorted(dishes)}
        policies = {
            'Random': random_scores,
            'Popularity': popularity,
            'Greedy': {dish_id: score.exploitation + .1 * (popularity[dish_id] - 1) / 4
                       for dish_id, score in scores.items()},
            'LinUCB': {dish_id: score.score + .1 * (popularity[dish_id] - 1) / 4
                       for dish_id, score in scores.items()},
        }
        orders.append(dict(user_id=user, training_rows=len(history),
                           positive_holdout=len(relevant), model_revision=model.revision))
        for scope in buckets:
            candidates = ([dish_id for dish_id in dishes if dish_id not in seen]
                          if scope == 'full_unseen_catalog'
                          else [int(row['dish_id']) for row in test[user]])
            for name, values in policies.items():
                ranked = sorted(candidates, key=lambda dish_id: (-values[dish_id], str(dish_id)))
                buckets[scope][name].append(ranking_metrics(ranked, relevant))
    metrics = {scope: {name: {metric: round(float(np.mean([row[metric] for row in rows])), 6)
                             for metric in ['ndcg_at_5', 'recall_at_5', 'precision_at_5']}
                       for name, rows in policies.items()} for scope, policies in buckets.items()}
    temporal_violations = sum(bool(train[user]) and max(row['rated_at'] for row in train[user]) >
                              min(row['rated_at'] for row in test[user]) for user in test)
    return dict(seed=seed, alpha=.25, regularization=1., features=CONTEXT_FEATURE_SIZE,
                training_rows=len(data['ratings_train']), holdout_rows=len(data['ratings_test']),
                validation=validation, users_evaluated=len(orders),
                users_with_train_after_test=temporal_violations,
                dataset_sha256={name: hashlib.sha256((DATA_DIR / name).read_bytes()).hexdigest() for name in FILES},
                metrics=metrics, users=orders,
                protocol='Same split, features, train-only per-user replay, candidates and k=5. Greedy is alpha=0; Greedy/LinUCB share the serving popularity prior.',
                limitations=[
                    'The provided split is not chronological for all users; results are a static holdout comparison, not a time-forward validation.',
                    'Fixed-policy offline ranking only. No logged propensities: cannot estimate causal CTR, regret or online exploration value.',
                    'Full-catalog evaluation counts missing labels as nonrelevant; judged-only analysis excludes unlabelled dishes and often has fewer than five candidates.',
                    'Small supplied dataset is not evidence of performance on real production users.',
                    'CSV ratings use normalized stars; no implicit view/cart/purchase rewards exist in this dataset.',
                    'Matches default per-user history replay; does not measure the optional shared published online model.',
                    'Random has one reproducible seed, not a confidence interval. No claim of statistical superiority.',
                ])


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='qa/evidence/linucb-comparison.json')
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args()
    result = evaluate(args.seed)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: result[key] for key in ['training_rows', 'holdout_rows', 'users_evaluated',
                                                'users_with_train_after_test', 'metrics']}, indent=2))
