"""US9.4: trusted, fresh catalog reads before read-only LinUCB serving.

The future API supplies authenticated history, never candidate IDs or sale
flags. Inject a backend-owned session factory; each read owns a new transaction.
"""

from typing import Iterable, Protocol
from uuid import UUID

from sqlalchemy import Integer, String, cast, select, true
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from models import Dish
from linucb import LinUCBError
from linucb_cold_start import LinUCBRecommendationService, RecommendationBatch
from linucb_features import DishFeatures, FeatureEncoder


class CandidateReadError(RuntimeError):
    """Catalog unavailable; callers must not treat this as an empty success."""


class CandidateSource(Protocol):
    async def read(self) -> tuple[DishFeatures, ...]: ...


def available_dishes_query():
    # Use = TRUE (1), not IS TRUE: MariaDB's IS TRUE also accepts corrupt 2/-1.
    # Cast boolean fields to preserve invalid raw values instead of bool(2).
    return select(
        cast(Dish.id, String(36)).label("dish_id"), Dish.category_id,
        Dish.base_price, Dish.calories, Dish.spiciness_level,
        cast(Dish.is_vegetarian, Integer).label("vegetarian"),
        cast(Dish.is_available, Integer).label("available"),
    ).where(Dish.is_available == true())


class SQLAlchemyDishSource:
    """Read scalar snapshots, with no ORM identity cache, autoflush or writes."""

    def __init__(self, sessions: async_sessionmaker[AsyncSession]):
        self._sessions = sessions

    async def read(self) -> tuple[DishFeatures, ...]:
        try:
            async with self._sessions(autoflush=False) as session:
                rows = (await session.execute(available_dishes_query())).mappings().all()
        except (SQLAlchemyError, ValueError, TypeError, OverflowError):
            # Do not expose engine URL, SQL parameters or stale recommendations.
            raise CandidateReadError("Unable to read the recommendation catalog") from None
        candidates = []
        for row in rows:
            if type(row["available"]) is not int or row["available"] != 1:
                continue
            try:
                identifier = str(UUID(row["dish_id"]))
                vegetarian = row["vegetarian"]
                if vegetarian is not None:
                    if type(vegetarian) is not int or vegetarian not in (0, 1):
                        continue
                    vegetarian = bool(vegetarian)
                candidates.append(DishFeatures(
                    identifier, row["category_id"], row["base_price"], row["calories"],
                    row["spiciness_level"], vegetarian, True,
                ))
            except (ValueError, TypeError, AttributeError):
                # Bad individual data is ineligible; a failed read above is an error.
                continue
        return tuple(candidates)


def eligible_candidates(candidates: Iterable[DishFeatures],
                        encoder: FeatureEncoder) -> tuple[DishFeatures, ...]:
    """Filter independently of scoring; reject ambiguous duplicate identities."""
    unique: dict[str, DishFeatures] = {}
    conflicting = set()
    for candidate in candidates:
        if not isinstance(candidate, DishFeatures):
            continue
        identifier = candidate.dish_id
        if identifier in unique and unique[identifier] != candidate:
            conflicting.add(identifier)
        else:
            unique[identifier] = candidate
    eligible = []
    for identifier, candidate in sorted(unique.items()):
        if identifier in conflicting or candidate.is_available is not True:
            continue
        # A sale candidate needs a price. Optional nutritional metadata can use
        # the existing encoder's missing flags; no new feature or imputation.
        if candidate.base_price is None:
            continue
        try:
            encoder.encode(candidate)
        except LinUCBError:
            continue
        eligible.append(candidate)
    return tuple(eligible)


class AvailableDishRecommendationService:
    """US9.1-ready interface; no public endpoint, history reader or learning.

    Result reflects the final successful catalog snapshot. A change after that
    read is inherently possible; checkout must still validate availability.
    """

    def __init__(self, source: CandidateSource,
                 recommender: LinUCBRecommendationService | None = None):
        self._source = source
        self._recommender = recommender if recommender is not None else LinUCBRecommendationService()
        self._encoder = FeatureEncoder(self._recommender.schema)

    async def recommend(self, *, history: Iterable[DishFeatures],
                        top_k: int | None = None) -> RecommendationBatch:
        if history is None:
            raise LinUCBError("Provide explicitly loaded history, even when empty")
        if top_k is not None and (type(top_k) is not int or top_k < 0):
            raise LinUCBError("top_k must be a nonnegative integer or None")
        history = tuple(history)
        self._encoder.profile(history)  # Reject invalid history before catalog IO.
        initial = eligible_candidates(await self._source.read(), self._encoder)
        batch = self._recommender.recommend(initial, history=history, top_k=top_k)
        final = eligible_candidates(await self._source.read(), self._encoder)
        if final != initial:
            # Rerank the full fresh eligible set, so Top-K can be refilled without
            # falling back to stale items or a different ranking algorithm.
            batch = self._recommender.recommend(final, history=history, top_k=top_k)
        return batch
