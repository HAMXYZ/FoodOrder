import math

import pytest

from foodorder.services.linucb_core import (
    DecisionContext,
    LinUCBError,
    SharedLinUCB,
)
from foodorder.services.recommendation_model import (
    CONTEXT_FEATURE_SIZE,
    FEATURE_SIZE,
    HISTORY_CATEGORY_SIZE,
    contextual_vector,
    history_profile,
    vector,
)


def context(arm_id, values):
    return DecisionContext(arm_id, "test-v1", tuple(values))


def test_shared_linucb_scores_and_updates_without_matrix_inverse():
    model = SharedLinUCB(2, "test-v1", alpha=0.5, purpose="learner")
    arm_a = context("a", (1.0, 0.0))
    arm_b = context("b", (0.0, 1.0))

    before = model.rank((arm_b, arm_a))
    assert [arm.arm_id for arm in before] == ["a", "b"]
    assert before[0].score == pytest.approx(0.5)

    model.update(arm_b, 1.0)
    result = model.score(arm_b)
    assert result.exploitation == pytest.approx(0.5)
    assert result.uncertainty == pytest.approx(1 / math.sqrt(2))
    assert result.score == pytest.approx(0.5 + 0.5 / math.sqrt(2))
    assert result.model_revision == 1


def test_linucb_rejects_mismatched_and_non_finite_contexts():
    model = SharedLinUCB(2, "test-v1")
    with pytest.raises(LinUCBError, match="schema"):
        model.score(DecisionContext("dish", "other-v1", (1.0, 0.0)))
    with pytest.raises(LinUCBError, match="finite"):
        DecisionContext("dish", "test-v1", (1.0, float("nan")))


def test_invalid_update_does_not_change_model_revision():
    model = SharedLinUCB(2, "test-v1", purpose="learner")
    arm = context("dish", (1.0, 0.0))

    with pytest.raises(LinUCBError, match="finite"):
        model.update(arm, float("inf"))

    assert model.revision == 0


def test_serving_model_rejects_learning_updates():
    model = SharedLinUCB(2, "test-v1")

    with pytest.raises(LinUCBError, match="Serving updates"):
        model.update(context("dish", (1.0, 0.0)), 1.0)

    assert model.revision == 0


def test_history_profile_adds_category_affinity_and_numeric_similarity():
    dish = {
        "base_price": 50000,
        "categories": ["com"],
        "calories": 500,
        "spiciness_level": 1,
        "is_vegetarian": False,
        "main_ingredient": "Heo",
    }
    empty_profile = history_profile([])
    profile = history_profile([dish])
    cold_context = contextual_vector(dish, empty_profile)
    personalized_context = contextual_vector(dish, profile)

    assert len(personalized_context) == CONTEXT_FEATURE_SIZE
    assert CONTEXT_FEATURE_SIZE == FEATURE_SIZE + HISTORY_CATEGORY_SIZE + 5
    assert tuple(personalized_context[:FEATURE_SIZE]) == pytest.approx(vector(dish))
    assert personalized_context[FEATURE_SIZE] == 1
    assert personalized_context[-1] == 1
    assert cold_context[FEATURE_SIZE] == 0
    assert cold_context[-1] == 0


def test_history_profile_rejects_invalid_catalog_values():
    with pytest.raises(ValueError, match="calories"):
        history_profile([{
            "base_price": 50000,
            "categories": ["com"],
            "calories": -1,
            "spiciness_level": 1,
            "is_vegetarian": False,
        }])
