"""Versioned online features and deterministic, per-account weighted LinUCB.

V1 context coordinates keep their meaning. Missing V2 preferences in legacy
snapshots are zero padded, never reconstructed from future feedback. Each user
has independent A/b; the aggregate model is used only without own feedback.
"""
from dataclasses import dataclass
import math
from uuid import UUID

import numpy as np

from foodorder.config.catalog import CATEGORIES
from foodorder.services.linucb_core import DecisionContext, SharedLinUCB, LinUCBError
from foodorder.services.recommendation_model import (
    CONTEXT_FEATURE_SIZE, CONTEXT_SCHEMA_ID, HISTORY_CATEGORY_SIZE, contextual_vector,
)

ONLINE_SCHEMA_ID = 'foodorder.personalized-catalog-v2'
ONLINE_FEATURE_SIZE = CONTEXT_FEATURE_SIZE + 2 * HISTORY_CATEGORY_SIZE
FORGETTING_FACTOR = .9
MAX_OBSERVATIONS = 64
LEARNING_SETTINGS = dict(forgetting_factor=FORGETTING_FACTOR,
                         max_observations=MAX_OBSERVATIONS,
                         legacy_context='v1-prefix-zero-preferences',
                         profile='weighted-positive-negative-category-v2')


@dataclass(frozen=True)
class PreferenceProfile:
    positive: tuple[float, ...] = (0.,) * HISTORY_CATEGORY_SIZE
    negative: tuple[float, ...] = (0.,) * HISTORY_CATEGORY_SIZE

    def __post_init__(self):
        for values in (self.positive, self.negative):
            if len(values) != HISTORY_CATEGORY_SIZE or any(
                isinstance(value, bool) or not isinstance(value, (int, float))
                or not math.isfinite(value) or not 0 <= value <= 1 for value in values
            ):
                raise LinUCBError('Invalid preference profile')

    def payload(self):
        return dict(positive=list(self.positive), negative=list(self.negative))

    @classmethod
    def restore(cls, value):
        if not isinstance(value, dict) or set(value) != {'positive', 'negative'}:
            raise LinUCBError('Invalid preference profile fields')
        return cls(tuple(value['positive']), tuple(value['negative']))


def category_weights(values):
    """Use snapshot category coordinates; split weight across multi-label dishes."""
    categories = np.asarray(values[8:8 + len(CATEGORIES)], dtype=float)
    total = float(categories.sum())
    if total > 0:
        return np.concatenate((categories / total, [0.]))
    return np.array([0.] * len(CATEGORIES) + [1.])


def online_vector(dish, history, preferences=PreferenceProfile()):
    base = contextual_vector(dish, history)
    category = category_weights(base)
    return np.concatenate((base, category * preferences.positive,
                            category * preferences.negative))


def online_context(context):
    """Lossless legacy-prefix adaptation; never reinterpret old preference bits."""
    if context.schema_id == CONTEXT_SCHEMA_ID and len(context.values) == CONTEXT_FEATURE_SIZE:
        return DecisionContext(context.arm_id, ONLINE_SCHEMA_ID,
                               context.values + (0.,) * (2 * HISTORY_CATEGORY_SIZE))
    if context.schema_id == ONLINE_SCHEMA_ID and len(context.values) == ONLINE_FEATURE_SIZE:
        return context
    raise LinUCBError('Unsupported online context schema')


def new_model():
    return SharedLinUCB(ONLINE_FEATURE_SIZE, ONLINE_SCHEMA_ID, alpha=.25, purpose='learner')


def serving_state(model):
    state = model.to_state()
    state['purpose'] = 'serving'
    return state


def fit_personalized(records):
    """Replay observed decisions only, weighted by recency of verified feedback.

    A = I + sum(w*x*x.T), b = sum(w*r*x), w = gamma**newer_observations.
    The window/weights depend on order, not wall-clock ticks, so a repeated
    worker cycle with unchanged feedback publishes no new generation.
    """
    grouped = {}
    for record in records:
        user_id = str(UUID(str(record['user_id'])))
        grouped.setdefault(user_id, []).append(record)
    aggregate = new_model()
    users, weights = {}, {}
    for user_id, observations in sorted(grouped.items()):
        recent = sorted(observations, key=lambda row: (
            row['feedback_at'], row['decision_at'], row['decision_id']))[-MAX_OBSERVATIONS:]
        model = new_model()
        positive = np.zeros(HISTORY_CATEGORY_SIZE)
        negative = np.zeros(HISTORY_CATEGORY_SIZE)
        counts = np.zeros(HISTORY_CATEGORY_SIZE)
        for index, record in enumerate(recent):
            weight = FORGETTING_FACTOR ** (len(recent) - 1 - index)
            context = online_context(record['context'])
            reward = record['reward']
            if isinstance(reward, bool) or not isinstance(reward, (int, float)) or not math.isfinite(reward) or not -1 <= reward <= 1:
                raise LinUCBError('Invalid personalized reward')
            model.update(context, reward, weight=weight)
            aggregate.update(context, reward, weight=weight)
            category = category_weights(context.values)
            counts += weight * category
            positive += weight * max(reward, 0.) * category
            negative += weight * max(-reward, 0.) * category
            weights[record['decision_id']] = weight
        profile = PreferenceProfile(
            tuple(np.divide(positive, counts, out=np.zeros_like(counts), where=counts > 0)),
            tuple(np.divide(negative, counts, out=np.zeros_like(counts), where=counts > 0)),
        )
        users[user_id] = dict(model=serving_state(model), preferences=profile.payload(),
                              observations=len(recent))
    return dict(bundle_version=2, schema_id=ONLINE_SCHEMA_ID,
                model=serving_state(aggregate), users=users,
                learning=dict(LEARNING_SETTINGS)), weights
