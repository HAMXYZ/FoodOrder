"""Verified-feedback attribution and transactional LinUCB model generations."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
import os
from typing import Iterable
from uuid import UUID, uuid4

from sqlalchemy import insert, select, update, func
from sqlalchemy.exc import SQLAlchemyError

from foodorder.models.entities import Order, OrderItem, OrderStatus, PaymentStatus
from foodorder.models.extended import Interaction, Review
from foodorder.models.linucb_learning_store import (
    bindings,
    config,
    decisions,
    generations,
)
from foodorder.services.linucb_core import (
    DecisionContext,
    LinUCBError,
    ScoredArm,
    SharedLinUCB,
)
from foodorder.services.recommendation_model import (
    CONTEXT_FEATURE_SIZE,
    CONTEXT_SCHEMA_ID,
)
from foodorder.utils.time import utcnow


class LearningError(RuntimeError):
    """Learning state or feedback violates its configured lineage."""


class LearningDisabled(LearningError):
    """Online learning is not explicitly enabled."""


class InvalidFeedback(LearningError):
    """Feedback is missing, unverified, misattributed or already claimed."""


class LearningStorageError(LearningError):
    """The persisted serving model or learning transaction is unavailable."""


@dataclass(frozen=True)
class RewardPolicy:
    version: str = "conservative-v1"
    view: float = 0.0
    add_to_cart: float = 0.15
    purchase: float = 0.6
    rating_rewards: tuple[float, ...] = (-0.5, -0.25, 0.0, 0.5, 1.0)
    view_window: int = 1800
    cart_window: int = 86400
    purchase_window: int = 604800
    rating_window: int = 2592000

    def __post_init__(self) -> None:
        if not isinstance(self.version, str) or not self.version.strip() or len(self.version) > 64:
            raise LearningError("Invalid policy version")
        for name, value in (
            ("view", self.view),
            ("add_to_cart", self.add_to_cart),
            ("purchase", self.purchase),
        ):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise LearningError(f"Invalid {name} reward")
        if not 0 <= self.view <= 0.05:
            raise LearningError("View reward must be between 0 and 0.05")
        if not 0 <= self.add_to_cart < self.purchase <= 1:
            raise LearningError("Cart reward must be weaker than purchase reward")
        if len(self.rating_rewards) != 5:
            raise LearningError("Five rating rewards are required")
        if any(
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or not -1 <= value <= 1
            for value in self.rating_rewards
        ):
            raise LearningError("Rating rewards must be finite values in [-1, 1]")
        if tuple(sorted(self.rating_rewards)) != tuple(self.rating_rewards):
            raise LearningError("Rating rewards must be monotone")
        for window in (
            self.view_window,
            self.cart_window,
            self.purchase_window,
            self.rating_window,
        ):
            if type(window) is not int or not 1 <= window <= 2592000:
                raise LearningError("Attribution windows must be between 1 second and 30 days")

    def payload(self) -> dict:
        result = asdict(self)
        result["rating_rewards"] = list(self.rating_rewards)
        return result


def learning_enabled() -> bool:
    return os.getenv("FOODORDER_ONLINE_LEARNING") == "1"


def _require_enabled(enabled: bool | None) -> None:
    if not (learning_enabled() if enabled is None else enabled):
        raise LearningDisabled("Set FOODORDER_ONLINE_LEARNING=1 to enable online learning")


def canonical_json(value: object) -> bytes:
    try:
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("utf-8")
    except (TypeError, ValueError, OverflowError) as error:
        raise LearningError("Learning state must contain finite JSON data") from error


def digest(value: object) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def _now() -> datetime:
    return utcnow()


def _as_utc_naive(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)


def _matches(
    decision: dict,
    interaction: Interaction,
    window_seconds: int,
) -> bool:
    created = _as_utc_naive(decision["created_at"])
    occurred = _as_utc_naive(interaction.created_at)
    return (
        decision["user_id"] == interaction.user_id
        and decision["dish_id"] == interaction.dish_id
        and created <= occurred <= _now()
        and (occurred - created).total_seconds() <= window_seconds
    )


def bundle_for(model: SharedLinUCB) -> dict:
    state = model.to_state()
    state["purpose"] = "serving"
    return {
        "bundle_version": 1,
        "schema_id": CONTEXT_SCHEMA_ID,
        "model": state,
    }


def model_from_bundle(bundle: dict) -> SharedLinUCB:
    if (
        not isinstance(bundle, dict)
        or set(bundle) != {"bundle_version", "schema_id", "model"}
        or type(bundle["bundle_version"]) is not int
        or bundle["bundle_version"] != 1
        or bundle["schema_id"] != CONTEXT_SCHEMA_ID
    ):
        raise LearningError("Serving bundle schema mismatch")
    try:
        return SharedLinUCB.from_state(
            bundle["model"],
            expected_dimension=CONTEXT_FEATURE_SIZE,
            expected_schema_id=CONTEXT_SCHEMA_ID,
            expected_purpose="serving",
        )
    except LinUCBError as error:
        raise LearningError("Published LinUCB model is invalid") from error


async def provision_state(db, policy: RewardPolicy = RewardPolicy()) -> None:
    """Seed generation zero inside the caller's explicit migration transaction."""
    row = (
        await db.execute(select(config).where(config.c.id == 1))
    ).mappings().one_or_none()
    if row:
        if row["policy"] != policy.payload():
            raise LearningError("Existing reward policy differs; rebuild explicitly")
        return
    model = SharedLinUCB(
        CONTEXT_FEATURE_SIZE,
        CONTEXT_SCHEMA_ID,
        alpha=0.25,
        regularization=1.0,
        purpose="learner",
    )
    await db.execute(
        insert(generations).values(
            generation=0,
            bundle=bundle_for(model),
            ledger=[],
            digest=digest([]),
            created_at=_now(),
        )
    )
    await db.execute(
        insert(config).values(
            id=1,
            generation=0,
            policy=policy.payload(),
            lock_version=0,
        )
    )


async def load_published(db) -> tuple[SharedLinUCB, int]:
    try:
        row = (
            await db.execute(
                select(generations.c.bundle, generations.c.generation)
                .join(config, config.c.generation == generations.c.generation)
                .where(config.c.id == 1)
            )
        ).mappings().one()
        return model_from_bundle(row["bundle"]), row["generation"]
    except LearningError:
        raise
    except (SQLAlchemyError, ValueError, TypeError, KeyError) as error:
        raise LearningStorageError(
            "Published LinUCB model unavailable; no fallback is permitted"
        ) from error


async def log_decisions(
    db,
    user_id,
    model: SharedLinUCB,
    scored: Iterable[ScoredArm],
    *,
    policy: RewardPolicy = RewardPolicy(),
    enabled: bool | None = None,
) -> dict[str, str]:
    _require_enabled(enabled)
    state = model.to_state()
    if (
        state["purpose"] != "serving"
        or state["dimension"] != CONTEXT_FEATURE_SIZE
        or state["schema_id"] != CONTEXT_SCHEMA_ID
    ):
        raise LearningError("Expected the published serving model")
    model_digest = digest(state)
    result: dict[str, str] = {}
    created_at = _now().replace(microsecond=0)
    for arm in scored:
        if arm.model_revision != state["revision"]:
            raise LearningError("Decision model revision mismatch")
        model.score(arm.context)
        decision_id = uuid4()
        await db.execute(
            insert(decisions).values(
                id=decision_id,
                user_id=user_id,
                dish_id=UUID(arm.arm_id),
                context=list(arm.context.values),
                schema_id=arm.context.schema_id,
                model_revision=arm.model_revision,
                model_digest=model_digest,
                created_at=created_at,
                policy_version=policy.version,
            )
        )
        result[arm.arm_id] = str(decision_id)
    return result


async def validate_decision(
    db,
    user_id,
    dish_id,
    decision_id,
    *,
    enabled: bool | None = None,
) -> None:
    _require_enabled(enabled)
    row = (
        await db.execute(
            select(decisions.c.user_id, decisions.c.dish_id)
            .where(decisions.c.id == decision_id)
        )
    ).one_or_none()
    if row is None or row.user_id != user_id or row.dish_id != dish_id:
        raise InvalidFeedback("Decision and account/dish do not match")


async def _verified_purchase(db, interaction: Interaction) -> bool:
    parts = interaction.source_key.split(":")
    if len(parts) != 3 or parts[0] != "purchase":
        return False
    try:
        order_id, dish_id = UUID(parts[1]), UUID(parts[2])
    except ValueError:
        return False
    if dish_id != interaction.dish_id:
        return False
    row = (
        await db.execute(
            select(
                Order.customer_id,
                Order.order_status,
                Order.payment_status,
                func.sum(OrderItem.quantity),
            )
            .join(OrderItem, OrderItem.order_id == Order.id)
            .where(Order.id == order_id, OrderItem.dish_id == dish_id)
            .group_by(
                Order.customer_id,
                Order.order_status,
                Order.payment_status,
            )
        )
    ).one_or_none()
    return bool(
        row
        and row.customer_id == interaction.user_id
        and row.order_status == OrderStatus.COMPLETED
        and row.payment_status == PaymentStatus.PAID
        and type(row[3]) is int
        and row[3] > 0
        and row[3] == interaction.quantity
    )


async def _verified_rating(db, interaction: Interaction) -> Review | None:
    parts = interaction.source_key.split(":")
    if len(parts) != 2 or parts[0] != "rating":
        return None
    try:
        review_id = UUID(parts[1])
    except ValueError:
        return None
    review = await db.get(Review, review_id)
    if (
        review is None
        or review.user_id != interaction.user_id
        or review.dish_id != interaction.dish_id
    ):
        return None
    order = await db.get(Order, review.order_id)
    if (
        order is None
        or order.customer_id != interaction.user_id
        or order.order_status != OrderStatus.COMPLETED
        or order.payment_status != PaymentStatus.PAID
    ):
        return None
    purchased = await db.scalar(
        select(OrderItem.id).where(
            OrderItem.order_id == order.id,
            OrderItem.dish_id == interaction.dish_id,
        )
    )
    return review if purchased else None


async def bind_interaction(
    db,
    user_id,
    decision_id,
    interaction: Interaction,
    *,
    policy: RewardPolicy = RewardPolicy(),
    internal: bool = False,
    enabled: bool | None = None,
) -> bool:
    """Bind a server-created source event to its exact returned recommendation."""
    _require_enabled(enabled)
    if interaction.kind not in ("view", "cart", "purchase", "rating"):
        raise InvalidFeedback("Unsupported feedback source")
    if interaction.kind in ("purchase", "rating") and not internal:
        raise InvalidFeedback("Purchase and rating attribution is internal only")
    decision = (
        await db.execute(
            select(decisions)
            .where(decisions.c.id == decision_id)
            .with_for_update()
        )
    ).mappings().one_or_none()
    if (
        decision is None
        or decision["user_id"] != user_id
        or decision["user_id"] != interaction.user_id
        or decision["dish_id"] != interaction.dish_id
    ):
        raise InvalidFeedback("Decision and feedback ownership do not match")
    window = {
        "view": policy.view_window,
        "cart": policy.cart_window,
        "purchase": policy.purchase_window,
        "rating": policy.rating_window,
    }[interaction.kind]
    if not _matches(decision, interaction, window):
        raise InvalidFeedback("Feedback falls outside its attribution window")
    if interaction.kind == "purchase" and not await _verified_purchase(db, interaction):
        raise InvalidFeedback("Purchase must belong to a completed, paid order")
    if interaction.kind == "rating" and not await _verified_rating(db, interaction):
        raise InvalidFeedback("Rating must belong to a completed, paid purchase")

    source_key = digest(["interaction", str(interaction.id)])
    existing = (
        await db.execute(
            select(bindings).where(bindings.c.source_key == source_key)
        )
    ).mappings().one_or_none()
    if existing:
        if existing["decision_id"] != decision_id:
            raise InvalidFeedback("Feedback has already been attributed")
        return False
    await db.execute(
        insert(bindings).values(
            source_key=source_key,
            decision_id=decision_id,
            kind=interaction.kind,
            source_id=str(interaction.id),
            bound_at=_now(),
        )
    )
    return True


async def _current_reward(db, binding, decision, policy: RewardPolicy):
    try:
        interaction_id = UUID(binding["source_id"])
    except (TypeError, ValueError):
        return None, None, "invalid"
    interaction = await db.get(Interaction, interaction_id)
    if (
        interaction is None
        or interaction.kind != binding["kind"]
        or interaction.user_id != decision["user_id"]
        or interaction.dish_id != decision["dish_id"]
    ):
        return None, None, "missing_or_mismatched"
    if binding["kind"] == "rating":
        review = await _verified_rating(db, interaction)
        if review is None:
            return None, None, "unpaid_or_unverified"
        updated_at = _as_utc_naive(review.updated_at)
        decision_at = _as_utc_naive(decision["created_at"])
        if updated_at < decision_at or updated_at > _now():
            return None, None, "invalid_rating_time"
        if not 1 <= review.stars <= 5:
            return None, None, "invalid_rating"
        return (
            (3, policy.rating_rewards[review.stars - 1]),
            updated_at.isoformat(),
            "eligible",
        )
    window = {
        "view": policy.view_window,
        "cart": policy.cart_window,
        "purchase": policy.purchase_window,
    }[binding["kind"]]
    if not _matches(decision, interaction, window):
        return None, None, "expired"
    if binding["kind"] == "view":
        return (0, policy.view), None, "eligible"
    if binding["kind"] == "cart":
        return (1, policy.add_to_cart), None, "eligible"
    if binding["kind"] == "purchase":
        if await _verified_purchase(db, interaction):
            return (2, policy.purchase), None, "eligible"
        return None, None, "unpaid_or_unverified"
    return None, None, "unsupported"


async def run_learning_cycle(
    sessions,
    *,
    policy: RewardPolicy = RewardPolicy(),
    enabled: bool | None = None,
) -> int:
    """Reconcile bound sources and atomically publish one immutable generation."""
    _require_enabled(enabled)
    try:
        async with sessions.begin() as db:
            await db.execute(
                update(config)
                .where(config.c.id == 1)
                .values(lock_version=config.c.lock_version + 1)
            )
            cfg = (
                await db.execute(
                    select(config).where(config.c.id == 1).with_for_update()
                )
            ).mappings().one_or_none()
            if cfg is None:
                raise LearningError("Learning schema/state is not provisioned")
            if cfg["policy"] != policy.payload():
                raise LearningError("Worker policy differs from provisioned lineage")

            source_rows = (
                await db.execute(
                    select(bindings).order_by(bindings.c.source_key)
                )
            ).mappings().all()
            grouped: dict[str, dict] = {}
            for source in source_rows:
                decision = (
                    await db.execute(
                        select(decisions)
                        .where(decisions.c.id == source["decision_id"])
                    )
                ).mappings().one()
                key = str(decision["id"])
                group = grouped.setdefault(
                    key,
                    {"decision": decision, "eligible": [], "sources": []},
                )
                reward, revision, status = await _current_reward(
                    db, source, decision, policy
                )
                group["sources"].append(
                    [source["source_key"], revision, status]
                )
                if reward is not None:
                    group["eligible"].append(
                        (reward[0], source["source_key"], reward[1])
                    )

            learner = SharedLinUCB(
                CONTEXT_FEATURE_SIZE,
                CONTEXT_SCHEMA_ID,
                alpha=0.25,
                regularization=1.0,
                purpose="learner",
            )
            ledger = []
            for key, group in sorted(grouped.items()):
                winner = max(group["eligible"], default=None)
                reward = winner[2] if winner else None
                decision = group["decision"]
                context = DecisionContext(
                    str(decision["dish_id"]),
                    decision["schema_id"],
                    tuple(decision["context"]),
                )
                learner.score(context)
                is_rating = winner is not None and any(
                    source["kind"] == "rating"
                    and digest(["interaction", source["source_id"]]) == winner[1]
                    for source in source_rows
                    if str(source["decision_id"]) == key
                )
                applied = winner is not None and (
                    reward != 0 or is_rating
                )
                if applied:
                    learner.update(context, reward)
                ledger.append(
                    {
                        "decision_id": key,
                        "sources": group["sources"],
                        "reward": reward,
                        "applied": applied,
                        "context_digest": digest(list(context.values)),
                    }
                )

            ledger_digest = digest(ledger)
            previous = (
                await db.execute(
                    select(generations)
                    .where(generations.c.generation == cfg["generation"])
                )
            ).mappings().one_or_none()
            if previous is None:
                raise LearningError("Current generation is missing")
            bundle = bundle_for(learner)
            if previous["digest"] == ledger_digest:
                model_from_bundle(previous["bundle"])
                if previous["bundle"] != bundle:
                    raise LearningError("Published model differs from its ledger")
                return cfg["generation"]

            next_generation = cfg["generation"] + 1
            await db.execute(
                insert(generations).values(
                    generation=next_generation,
                    bundle=bundle,
                    ledger=ledger,
                    digest=ledger_digest,
                    created_at=_now(),
                )
            )
            changed = await db.execute(
                update(config)
                .where(
                    config.c.id == 1,
                    config.c.generation == cfg["generation"],
                )
                .values(generation=next_generation)
            )
            if changed.rowcount != 1:
                raise LearningError("Concurrent generation conflict; retry cycle")
            return next_generation
    except LearningError:
        raise
    except (SQLAlchemyError, LinUCBError) as error:
        raise LearningStorageError(
            "Learning transaction failed and was rolled back"
        ) from error
