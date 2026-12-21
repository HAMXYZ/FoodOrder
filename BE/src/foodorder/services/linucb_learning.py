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
from foodorder.services.linucb_personalization import (
    ONLINE_FEATURE_SIZE, ONLINE_SCHEMA_ID, LEARNING_SETTINGS,
    PreferenceProfile, fit_personalized,
)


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


def model_from_bundle(bundle: dict, user_id=None) -> SharedLinUCB:
    if not isinstance(bundle, dict) or type(bundle.get("bundle_version")) is not int:
        raise LearningError("Serving bundle schema mismatch")
    version = bundle["bundle_version"]
    if version == 1:
        dimension, schema = CONTEXT_FEATURE_SIZE, CONTEXT_SCHEMA_ID
        fields = {"bundle_version", "schema_id", "model"}
        state = bundle.get("model")
    elif version == 2:
        dimension, schema = ONLINE_FEATURE_SIZE, ONLINE_SCHEMA_ID
        fields = {"bundle_version", "schema_id", "model", "users", "learning"}
        if not isinstance(bundle.get("users"), dict) or bundle.get("learning") != LEARNING_SETTINGS:
            raise LearningError("Invalid personalized learning settings")
        entry = bundle["users"].get(str(user_id)) if user_id is not None else None
        if entry is not None:
            if not isinstance(entry, dict) or set(entry) != {"model", "preferences", "observations"}:
                raise LearningError("Invalid personalized model entry")
            try:
                PreferenceProfile.restore(entry["preferences"])
            except (LinUCBError, TypeError, KeyError) as error:
                raise LearningError("Invalid published preference profile") from error
            if type(entry["observations"]) is not int or not 1 <= entry["observations"] <= LEARNING_SETTINGS['max_observations']:
                raise LearningError("Invalid personalized observation count")
        state = entry["model"] if entry is not None else bundle.get("model")
    else:
        raise LearningError("Serving bundle schema mismatch")
    if set(bundle) != fields or bundle.get("schema_id") != schema:
        raise LearningError("Serving bundle schema mismatch")
    try:
        return SharedLinUCB.from_state(state, expected_dimension=dimension,
                                      expected_schema_id=schema, expected_purpose="serving")
    except (LinUCBError, TypeError, KeyError) as error:
        raise LearningError("Published LinUCB model is invalid") from error


async def provision_state(db, policy: RewardPolicy = RewardPolicy(), *, version: int = 2) -> None:
    """Seed generation zero inside the caller's explicit migration transaction."""
    row = (
        await db.execute(select(config).where(config.c.id == 1))
    ).mappings().one_or_none()
    if row:
        if row["policy"] != policy.payload():
            raise LearningError("Existing reward policy differs; rebuild explicitly")
        return
    if version not in (1, 2):
        raise LearningError("Unsupported provisioning version")
    if version == 2:
        bundle, _ = fit_personalized([])
    else:
        model = SharedLinUCB(CONTEXT_FEATURE_SIZE, CONTEXT_SCHEMA_ID,
                             alpha=.25, purpose="learner")
        bundle = bundle_for(model)
    await db.execute(
        insert(generations).values(
            generation=0,
            bundle=bundle,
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


async def load_serving_state(db, user_id=None):
    try:
        row = (
            await db.execute(
                select(generations.c.bundle, generations.c.generation)
                .join(config, config.c.generation == generations.c.generation)
                .where(config.c.id == 1)
            )
        ).mappings().one()
        bundle = row["bundle"]
        model = model_from_bundle(bundle, user_id)
        entry = bundle.get("users", {}).get(str(user_id), {})
        profile = PreferenceProfile.restore(entry["preferences"]) if entry else PreferenceProfile()
        return model, row["generation"], profile
    except LearningError:
        raise
    except (SQLAlchemyError, ValueError, TypeError, KeyError) as error:
        raise LearningStorageError(
            "Published LinUCB model unavailable; no fallback is permitted"
        ) from error


async def load_published(db, user_id=None) -> tuple[SharedLinUCB, int]:
    model, generation, _profile = await load_serving_state(db, user_id)
    return model, generation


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
        or (state["dimension"], state["schema_id"]) not in (
            (CONTEXT_FEATURE_SIZE, CONTEXT_SCHEMA_ID),
            (ONLINE_FEATURE_SIZE, ONLINE_SCHEMA_ID),
        )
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
        if (updated_at - decision_at).total_seconds() > policy.rating_window:
            return None, None, "expired"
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


async def _reconcile(db, policy: RewardPolicy, version: int):
    sources = (await db.execute(select(bindings).order_by(bindings.c.source_key))).mappings().all()
    grouped = {}
    for source in sources:
        decision = (await db.execute(select(decisions).where(
            decisions.c.id == source["decision_id"]))).mappings().one()
        group = grouped.setdefault(str(decision["id"]),
                                   dict(decision=decision, eligible=[], sources=[]))
        reward, revision, status = await _current_reward(db, source, decision, policy)
        if decision['policy_version'] != policy.version:
            reward, status = None, 'policy_mismatch'
        group["sources"].append([source["source_key"], revision, status])
        if reward is not None:
            event = await db.get(Interaction, UUID(source['source_id']))
            feedback_at = revision or _as_utc_naive(event.created_at).isoformat()
            # Prefer latest feedback of the strongest kind, not a hash tie-break.
            group['eligible'].append((reward[0], feedback_at, source['source_key'],
                                      reward[1], source['kind']))

    learner = SharedLinUCB(CONTEXT_FEATURE_SIZE, CONTEXT_SCHEMA_ID,
                           alpha=.25, purpose='learner') if version == 1 else None
    ledger, records = [], []
    for key, group in sorted(grouped.items()):
        winner = max(group['eligible'], default=None)
        decision = group['decision']
        context = DecisionContext(str(decision['dish_id']), decision['schema_id'],
                                  tuple(decision['context']))
        reward = winner[3] if winner else None
        applied = winner is not None and (reward != 0 or winner[4] == 'rating')
        entry = dict(decision_id=key, sources=group['sources'], reward=reward,
                     applied=applied, context_digest=digest(list(context.values)))
        if version == 1:
            if context.schema_id == CONTEXT_SCHEMA_ID:
                learner.score(context)
                if applied:
                    learner.update(context, reward)
            elif context.schema_id == ONLINE_SCHEMA_ID:
                # Logical rollback keeps V2 data but must not fit it as V1.
                entry['applied'] = False
                entry['excluded'] = 'requires_v2_schema'
            else:
                raise LearningError('Unknown decision schema')
        elif applied:
            records.append(dict(decision_id=key, user_id=decision['user_id'], context=context,
                                reward=reward, feedback_at=winner[1],
                                decision_at=_as_utc_naive(decision['created_at']).isoformat()))
        ledger.append(entry)
    if version == 2:
        bundle, weights = fit_personalized(records)
        for entry in ledger:
            entry['weight'] = weights.get(entry['decision_id'], 0.)
            if entry['applied'] and entry['weight'] == 0:
                entry['applied'] = False
                entry['excluded'] = 'outside_recent_window'
    else:
        bundle = bundle_for(learner)
    return bundle, ledger


async def _locked_config(db):
    await db.execute(update(config).where(config.c.id == 1).values(
        lock_version=config.c.lock_version + 1))
    cfg = (await db.execute(select(config).where(config.c.id == 1)
                            .with_for_update())).mappings().one_or_none()
    if cfg is None:
        raise LearningError('Learning schema/state is not provisioned')
    return cfg


async def _published_row(db, generation):
    row = (await db.execute(select(generations).where(
        generations.c.generation == generation))).mappings().one_or_none()
    if row is None:
        raise LearningError('Current generation is missing')
    model_from_bundle(row['bundle'])
    return row


async def _publish(db, cfg, bundle, ledger):
    # MAX rather than current+1: rollback must not overwrite future generations.
    next_generation = (await db.scalar(select(func.max(generations.c.generation)))) + 1
    await db.execute(insert(generations).values(generation=next_generation,
        bundle=bundle, ledger=ledger, digest=digest(ledger), created_at=_now()))
    changed = await db.execute(update(config).where(
        config.c.id == 1, config.c.generation == cfg['generation']
    ).values(generation=next_generation))
    if changed.rowcount != 1:
        raise LearningError('Concurrent generation conflict; retry cycle')
    return next_generation


async def upgrade_personalization(db, policy: RewardPolicy = RewardPolicy()):
    """Caller owns backup and transaction. Preserve every V1 row and generation."""
    cfg = await _locked_config(db)
    previous = await _published_row(db, cfg['generation'])
    if cfg['policy'] != policy.payload():
        raise LearningError('Migration policy differs from provisioned lineage')
    if previous['bundle']['bundle_version'] == 2:
        return cfg['generation']
    bundle, ledger = await _reconcile(db, policy, 2)
    return await _publish(db, cfg, bundle, ledger)


async def restore_generation(db, generation: int):
    """Logical rollback only; never restore/drop customer data or delete V2 rows."""
    if type(generation) is not int or generation < 0:
        raise LearningError('Invalid rollback generation')
    cfg = await _locked_config(db)
    await _published_row(db, generation)
    await db.execute(update(config).where(config.c.id == 1,
        config.c.generation == cfg['generation']).values(generation=generation))
    return generation


async def run_learning_cycle(sessions, *, policy: RewardPolicy = RewardPolicy(),
                             enabled: bool | None = None) -> int:
    """Reconcile verified sources and atomically publish immutable V1/V2 state."""
    _require_enabled(enabled)
    try:
        async with sessions.begin() as db:
            cfg = await _locked_config(db)
            if cfg['policy'] != policy.payload():
                raise LearningError('Worker policy differs from provisioned lineage')
            previous = await _published_row(db, cfg['generation'])
            version = previous['bundle']['bundle_version']
            bundle, ledger = await _reconcile(db, policy, version)
            if previous['digest'] == digest(ledger):
                if previous['bundle'] != bundle:
                    raise LearningError('Published model differs from its ledger')
                return cfg['generation']
            return await _publish(db, cfg, bundle, ledger)
    except LearningError:
        raise
    except (SQLAlchemyError, LinUCBError) as error:
        raise LearningStorageError('Learning transaction failed and was rolled back') from error
