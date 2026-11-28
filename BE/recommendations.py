"""US9.1 read-only recommendation adapter. No reward policy or learner."""
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
import os
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import select, true
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy.orm import joinedload

import models
from linucb_features import DishFeatures, FeatureEncoder, FeatureSchema
from linucb_service import LinUCBRanker
from linucb_candidates import AvailableDishRecommendationService, SQLAlchemyDishSource, eligible_candidates
from linucb_cold_start import LinUCBRecommendationService
from schemas import MenuDishResponse

HISTORY_LIMIT = 500
HEADERS = {"Cache-Control": "private, no-store", "Pragma": "no-cache"}


class RecommendationDishResponse(MenuDishResponse):
    decision_id: UUID | None = None


def online_learning_enabled() -> bool:
    return os.getenv("FOODORDER_ONLINE_LEARNING") == "1"


class RecommendationResponse(BaseModel):
    items: list[RecommendationDishResponse]
    algorithm: Literal['shared_linucb'] = 'shared_linucb'
    model_state: Literal['initial', 'checkpoint']
    model_revision: int
    cold_start: bool
    history_source: Literal['view_add_to_cart_current_dish_attributes'] = 'view_add_to_cart_current_dish_attributes'


@dataclass(frozen=True)
class HistorySnapshot:
    cutoff: datetime
    event_ids: tuple[UUID, ...]
    dishes: tuple[DishFeatures, ...]


async def read_history(sessions: async_sessionmaker, user_id: UUID, cutoff: datetime) -> HistorySnapshot:
    """Last 500 persisted view/cart events at one cutoff, oldest first, stable ID tie.

    Attributes reconstructed from CURRENT Dish rows, NOT event-time snapshots.
    Purchase/rating integration and reward weights are deliberately not inferred.
    """
    query = (select(models.UserInteraction, models.Dish)
             .join(models.Dish, models.Dish.id == models.UserInteraction.dish_id)
             .where(models.UserInteraction.user_id == user_id,
                    models.UserInteraction.event_type.in_(['view', 'add_to_cart']),
                    models.UserInteraction.created_at <= cutoff)
             .order_by(models.UserInteraction.created_at.desc(), models.UserInteraction.id.desc())
             .limit(HISTORY_LIMIT))
    async with sessions(autoflush=False) as session:
        rows = (await session.execute(query)).all()
        seen, events, dishes = set(), [], []
        encoder = FeatureEncoder()
        for interaction, dish in reversed(rows):
            if interaction.event_id in seen:
                continue
            seen.add(interaction.event_id)
            features = DishFeatures.from_model(dish)
            encoder.encode(features)  # Corrupt history is an error, not fake cold-start.
            events.append(interaction.event_id)
            dishes.append(features)
    return HistorySnapshot(cutoff, tuple(events), tuple(dishes))


@lru_cache(maxsize=1)
def load_serving_ranker(checkpoint: str | None) -> LinUCBRanker:
    # Trusted operator configuration only, loaded once per worker. Never save here.
    if checkpoint is None:
        return LinUCBRanker()
    return LinUCBRanker.load(checkpoint, expected_schema=FeatureSchema(), expected_purpose='serving')


def get_serving_ranker() -> LinUCBRanker:
    path = os.getenv('FOODORDER_LINUCB_CHECKPOINT')
    try:
        # An explicitly empty/broken path fails; it does not silently reset to prior.
        return load_serving_ranker(path)
    except (OSError, ValueError, TypeError):
        raise HTTPException(503, 'Mô hình gợi ý chưa sẵn sàng. Vui lòng thử lại.', headers=HEADERS) from None


async def recommend_for_customer(sessions: async_sessionmaker, user_id: UUID,
                                 ranker: LinUCBRanker, top_k: int) -> RecommendationResponse:
    cutoff = datetime.now(timezone.utc)
    history = await read_history(sessions, user_id, cutoff)
    recommender = LinUCBRecommendationService(ranker)
    service = AvailableDishRecommendationService(SQLAlchemyDishSource(sessions), recommender)
    batch = await service.recommend(history=history.dishes, top_k=top_k)
    ordered_ids = [UUID(item.arm_id) for item in batch.recommendations]
    dishes_by_id = {}
    if ordered_ids:
        # Fresh transaction for presentation; never resurrect a deleted/unavailable
        # dish through a cached menu. A concurrent removal may shorten Top-K.
        async with sessions(autoflush=False) as session:
            dishes = (await session.execute(select(models.Dish).where(
                models.Dish.id.in_(ordered_ids), models.Dish.is_available == true(),
            ).options(joinedload(models.Dish.category)))).scalars().all()
            for dish in dishes:
                if not eligible_candidates([DishFeatures.from_model(dish)], ranker.encoder) or dish.category is None:
                    continue
                dishes_by_id[dish.id] = RecommendationDishResponse(
                    id=dish.id, category_id=dish.category_id, category_name=dish.category.name,
                    name=dish.name, description=dish.description, base_price=float(dish.base_price),
                    calories=dish.calories, spiciness_level=dish.spiciness_level,
                    is_vegetarian=dish.is_vegetarian, image_url=dish.image_url, is_available=True,
                )
    if online_learning_enabled():
        from linucb_learning import log_decisions
        issued = await log_decisions(sessions, user_id, batch, ranker.model,
            {str(id_) for id_ in dishes_by_id}, enabled=True)
        for id_, dish in dishes_by_id.items():
            dish.decision_id = issued[str(id_)]
    return RecommendationResponse(
        items=[dishes_by_id[id_] for id_ in ordered_ids if id_ in dishes_by_id],
        model_state='initial' if batch.model_revision == 0 else 'checkpoint',
        model_revision=batch.model_revision, cold_start=batch.user_cold_start,
    )
