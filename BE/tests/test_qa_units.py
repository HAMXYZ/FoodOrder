"""Independent numerical references and feedback boundary regressions."""
import asyncio
from datetime import timedelta
from types import SimpleNamespace
import uuid

import numpy as np
import pytest

from foodorder.services.linucb_core import DecisionContext, SharedLinUCB
from foodorder.services import linucb_learning as learning
from foodorder.services.recommendation_model import contextual_vector, history_profile
from foodorder.utils.time import utcnow


def test_linucb_matches_direct_linear_solve_and_roundtrip():
    rng = np.random.default_rng(42)
    model = SharedLinUCB(4, 'qa', alpha=.25, purpose='learner')
    a, b = np.eye(4), np.zeros(4)
    for x, reward in zip(rng.uniform(0, 1, (20, 4)), rng.uniform(-1, 1, 20)):
        model.update(DecisionContext('dish', 'qa', tuple(x)), float(reward))
        a += np.outer(x, x)
        b += reward * x
    x = rng.uniform(0, 1, 4)
    context = DecisionContext('new-dish', 'qa', tuple(x))
    expected = float(x @ np.linalg.solve(a, b) + .25 * np.sqrt(x @ np.linalg.solve(a, x)))
    assert model.a == pytest.approx(a)
    assert model.b == pytest.approx(b)
    assert model.score(context).score == pytest.approx(expected)
    restored = SharedLinUCB.from_state(model.to_state(), expected_dimension=4,
                                      expected_schema_id='qa', expected_purpose='learner')
    assert restored.score(context) == model.score(context)
    model.update(context, -1.)
    restored.update(context, -1.)
    assert restored.to_state() == model.to_state()


def test_context_normalization_missing_values_and_new_food():
    dish = dict(base_price=999999, calories=None, spiciness_level=None,
                is_vegetarian=None, categories=['com'], main_ingredient='unknown')
    x = contextual_vector(dish, history_profile([]))
    assert np.isfinite(x).all() and ((x >= 0) & (x <= 1)).all()
    assert x[1] == 1 and x[2:8].sum() == 0 and x[-1] == 0


def test_rating_edit_outside_window_is_not_learned(monkeypatch):
    now = utcnow()
    interaction = SimpleNamespace(kind='rating', user_id=uuid.uuid4(), dish_id=uuid.uuid4())
    review = SimpleNamespace(updated_at=now, stars=5)
    async def verified(*_):
        return review
    class DB:
        async def get(self, *_):
            return interaction
    monkeypatch.setattr(learning, '_verified_rating', verified)
    binding = dict(source_id=str(uuid.uuid4()), kind='rating')
    decision = dict(user_id=interaction.user_id, dish_id=interaction.dish_id,
                    created_at=now - timedelta(days=31))
    reward, _, status = asyncio.run(learning._current_reward(DB(), binding, decision, learning.RewardPolicy()))
    assert reward is None and status == 'expired'


@pytest.mark.parametrize('payload', [[], None,
    {'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': '[]'}]}]},
    {'output': [42]},
])
def test_invalid_ai_provider_payload_returns_controlled_error(monkeypatch, payload):
    import httpx
    from fastapi import HTTPException
    from foodorder.services import chat
    monkeypatch.setenv('AI_PROVIDER', 'openai')
    monkeypatch.setenv('AI_MODEL', 'test-model')
    monkeypatch.setenv('OPENAI_API_KEY', 'test-only-key')
    original = httpx.AsyncClient
    monkeypatch.setattr(chat.httpx, 'AsyncClient', lambda **kwargs: original(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload)), **kwargs))
    with pytest.raises(HTTPException) as caught:
        asyncio.run(chat.provider_reply('gợi ý món', [], [], False))
    assert caught.value.status_code == 503
    assert 'test-only-key' not in str(caught.value.detail)


def test_assistant_rating_sort_uses_real_reviews():
    from foodorder.services.assistant_logic import ordered
    low = dict(average_rating=1., review_count=2, reference_rating=4.9, reference_count=10,
               demo_rating=4.9, demo_review_count=1000)
    high = dict(average_rating=5., review_count=1, reference_rating=None, reference_count=0,
                demo_rating=4.5, demo_review_count=500)
    assert ordered([low, high], {'sort': 'rating'}) == [high, low]
