"""Verified feedback -> transactional replay -> immutable serving generations.

No HTTP reward/vector input, automatic migration, event generation or background
training. Callers must explicitly enable the feature and provision its schema.
"""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import hashlib
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import insert, select, update
from sqlalchemy.exc import SQLAlchemyError

import models
from linucb import (DecisionContext, LinUCBError, SharedLinUCB, canonical_json,
                    finite_number, load_checkpoint, save_checkpoint)
from linucb_features import FeatureSchema
from linucb_service import LinUCBRanker
from linucb_learning_store import config, generations, decisions, bindings
from rating_feedback import current_rating_signals, RatingSourceAdapter, RatingFeedbackError


class LearningError(RuntimeError): pass
class LearningDisabled(LearningError): pass
class InvalidFeedback(LearningError): pass
class LearningStorageError(LearningError): pass


def utcnow(): return datetime.now(timezone.utc)
def digest(value): return hashlib.sha256(canonical_json(value)).hexdigest()


@dataclass(frozen=True)
class RewardPolicy:
    version: str = 'conservative-v1'
    view: float = 0.0
    add_to_cart: float = 0.15
    purchase: float = 0.6
    rating_rewards: tuple[float, ...] = (-0.5, -0.25, 0.0, 0.5, 1.0)
    view_window: int = 1800
    cart_window: int = 86400
    purchase_window: int = 604800
    rating_window: int = 2592000

    def __post_init__(self):
        if not isinstance(self.version, str) or not self.version.strip() or len(self.version) > 64:
            raise LearningError('Invalid policy version')
        if not 0 <= finite_number(self.view, 'view') <= .05:
            raise LearningError('View is at most a weak interest signal')
        if not 0 <= finite_number(self.add_to_cart, 'cart') < finite_number(self.purchase, 'purchase') <= 1:
            raise LearningError('Cart reward must be weaker than verified purchase')
        if len(self.rating_rewards) != 5:
            raise LearningError('Five rating levels required')
        if any(not -1 <= finite_number(v, 'rating reward') <= 1 for v in self.rating_rewards):
            raise LearningError('Rating rewards out of range')
        if tuple(sorted(self.rating_rewards)) != tuple(self.rating_rewards):
            raise LearningError('Rating rewards must be monotone')
        for value in (self.view_window, self.cart_window, self.purchase_window, self.rating_window):
            if type(value) is not int or not 1 <= value <= 2592000:
                raise LearningError('Invalid attribution window')

    def payload(self):
        result = asdict(self); result['rating_rewards'] = list(self.rating_rewards)
        return result


def bundle_for(model):
    state = model.to_state()
    state['purpose'] = 'serving'  # Publish an immutable read-only copy, not the learner.
    return {'bundle_version': 1, 'features': FeatureSchema().to_dict(), 'model': state}


def serving_from_bundle(bundle):
    schema = FeatureSchema()
    if (set(bundle) != {'bundle_version','features','model'} or bundle['bundle_version'] != 1
            or FeatureSchema.from_dict(bundle['features']) != schema):
        raise LearningError('Serving bundle schema mismatch')
    model = SharedLinUCB.from_state(bundle['model'], expected_dimension=28,
        expected_schema_id=schema.fingerprint, expected_purpose='serving')
    ranker = LinUCBRanker(alpha=model.alpha, regularization=model.regularization)
    ranker._model = model
    return ranker


async def _lock(db, policy):
    # A database write lock, not a Python lock: serializes processes on SQLite;
    # InnoDB locks the singleton row, including under REPEATABLE READ.
    result = await db.execute(update(config).where(config.c.id == 1).values(generation=config.c.generation))
    if result.rowcount != 1:
        raise LearningError('Learning schema/state not provisioned')
    row = (await db.execute(select(config).where(config.c.id == 1).with_for_update())).mappings().one()
    if row['policy'] != policy.payload():
        raise LearningError('Policy differs from the provisioned lineage; explicit rebuild required')
    return row


async def provision_state(db, policy=RewardPolicy()):
    """Operator-only inside migration transaction, never called by GET/worker."""
    existing = (await db.execute(select(config).where(config.c.id == 1))).mappings().one_or_none()
    if existing:
        if existing['policy'] != policy.payload(): raise LearningError('Existing policy differs')
        return
    bundle = bundle_for(LinUCBRanker().model)
    await db.execute(insert(generations).values(generation=0, bundle=bundle, ledger=[], digest=digest([]), created_at=utcnow()))
    await db.execute(insert(config).values(id=1, generation=0, policy=policy.payload()))


async def load_published(sessions):
    try:
        async with sessions() as db:
            row = (await db.execute(select(generations.c.bundle).join(config,
                config.c.generation == generations.c.generation).where(config.c.id == 1))).scalar_one()
        return serving_from_bundle(row)
    except (SQLAlchemyError, ValueError, TypeError, KeyError) as error:
        raise LearningStorageError('Published model unavailable; no prior fallback') from None


async def log_decisions(sessions, user_id, batch, model, returned_ids, *, enabled=False, policy=RewardPolicy()):
    """Computed choices, NOT verified impressions. Only trusted backend ScoredArms."""
    if not enabled: raise LearningDisabled('Decision logging disabled')
    state = model.to_state()
    if (state['purpose'] != 'serving' or state['dimension'] != 28
            or state['schema_id'] != FeatureSchema().fingerprint):
        raise LearningError('Expected serving model')
    now = utcnow(); result = {}
    try:
        async with sessions.begin() as db:
            await _lock(db, policy)
            for score in batch.recommendations:
                if score.arm_id not in returned_ids: continue
                if score.model_revision != state['revision']: raise LearningError('Decision revision mismatch')
                # Validate original snapshot; never reconstruct it from current history.
                model.score(score.context)
                identifier = uuid4()
                await db.execute(insert(decisions).values(id=identifier, user_id=user_id,
                    dish_id=UUID(score.arm_id), context=list(score.context.values), schema_id=score.context.schema_id,
                    model_revision=score.model_revision, model_digest=digest(state), created_at=now,
                    policy_version=policy.version))
                result[score.arm_id] = identifier
        return result
    except SQLAlchemyError:
        raise LearningStorageError('Unable to persist decisions') from None


def source_key(kind, namespace, source_id): return digest([kind, namespace, source_id])


async def _event(db, source_id):
    return (await db.execute(select(models.UserInteraction).where(
        models.UserInteraction.event_id == UUID(source_id)).with_for_update())).scalar_one_or_none()


async def _valid_purchase(db, event):
    if event.order_id is None or event.order_item_id is None: return False
    row = (await db.execute(select(models.Order.customer_id, models.Order.order_status,
        models.Order.payment_status, models.OrderItem.dish_id, models.OrderItem.quantity)
        .join(models.OrderItem, models.OrderItem.order_id == models.Order.id)
        .where(models.Order.id == event.order_id, models.OrderItem.id == event.order_item_id)
        .with_for_update())).one_or_none()
    return bool(row and row.customer_id == event.user_id and row.dish_id == event.dish_id
        and row.order_status == models.OrderStatus.COMPLETED and row.payment_status == models.PaymentStatus.PAID
        and type(row.quantity) is int and row.quantity > 0 and event.quantity == row.quantity)


def _matches(decision, user_id, dish_id, timestamp, window):
    return (decision['user_id'] == user_id and decision['dish_id'] == dish_id
            and decision['created_at'] <= timestamp <= utcnow()
            and (timestamp-decision['created_at']).total_seconds() <= window)


async def _event_reward(db, decision, event, policy):
    if event is None: return None
    kind = event.event_type
    if kind not in ('view', 'add_to_cart', 'purchase'): return None
    window = {'view': policy.view_window, 'add_to_cart': policy.cart_window, 'purchase': policy.purchase_window}[kind]
    if not _matches(decision, event.user_id, event.dish_id, event.created_at, window): return None
    if kind == 'purchase' and not await _valid_purchase(db, event): return None
    return {'view': (0, policy.view), 'add_to_cart': (1, policy.add_to_cart), 'purchase': (2, policy.purchase)}[kind]


async def bind_feedback(sessions, actor_id, decision_id, source_id, *, kind='event',
                        namespace='', rating_source=None, enabled=False, policy=RewardPolicy(), allow_purchase=False):
    """Bind source IDs, never reward/context. HTTP permits only view/cart sources.

    Purchase/rating linkage is internal: checkout/review adapters must carry the
    original decision ID. Never infer attribution from user/dish/time proximity.
    """
    if not enabled: raise LearningDisabled('Attribution disabled')
    if kind not in ('event','rating'): raise InvalidFeedback('Unknown feedback kind')
    if kind == 'event':
        source_id = str(UUID(str(source_id)))
        if namespace: raise InvalidFeedback('Unexpected event namespace')
    elif not isinstance(rating_source, RatingSourceAdapter) or namespace != rating_source.namespace:
        raise InvalidFeedback('Trusted rating adapter required')
    key = source_key(kind, namespace, source_id)
    try:
        async with sessions.begin() as db:
            await _lock(db, policy)
            decision = (await db.execute(select(decisions).where(decisions.c.id == decision_id))).mappings().one_or_none()
            if decision is None or decision['user_id'] != actor_id:
                raise InvalidFeedback('Decision not owned by authenticated customer')
            if kind == 'event':
                event = await _event(db, source_id)
                if event is not None and event.event_type == 'purchase' and not allow_purchase:
                    raise InvalidFeedback('Purchase attribution is internal only')
                if await _event_reward(db, decision, event, policy) is None:
                    raise InvalidFeedback('No eligible source event for this decision')
            else:
                signals = await current_rating_signals(db, source=rating_source)
                signal = next((s for s in signals if s.source_id == source_id), None)
                if signal is None or not _matches(decision, signal.user_id, signal.dish_id,
                                                   signal.source_updated_at, policy.rating_window):
                    raise InvalidFeedback('No eligible verified review')
            existing = (await db.execute(select(bindings).where(bindings.c.source_key == key))).mappings().one_or_none()
            if existing:
                if existing['decision_id'] != decision_id: raise InvalidFeedback('Source already attributed elsewhere')
                return False
            await db.execute(insert(bindings).values(source_key=key, decision_id=decision_id,
                kind=kind, namespace=namespace, source_id=source_id, bound_at=utcnow()))
            return True
    except (SQLAlchemyError, RatingFeedbackError):
        raise LearningStorageError('Unable to verify or bind feedback') from None


async def run_learning_cycle(sessions, *, enabled=False, policy=RewardPolicy(), rating_source=None, before_publish=None):
    """One DB-serialized reconciliation; commit model AND complete processing ledger.

    Rebuild from prior + one current contribution per decision. Thus upgrading a
    cart to purchase or editing/removing a rating replaces, never appends, its
    contribution. Missing sources are ineligible; reader exceptions abort ALL.
    """
    if not enabled: raise LearningDisabled('Learner disabled')
    try:
        async with sessions.begin() as db:
            cfg = await _lock(db, policy)
            rows = (await db.execute(select(bindings).order_by(bindings.c.source_key))).mappings().all()
            source_signals = {}
            if any(row['kind'] == 'rating' for row in rows):
                if not isinstance(rating_source, RatingSourceAdapter):
                    raise LearningError('Rating source unavailable; refusing incomplete replay')
                source_signals = {s.source_id:s for s in await current_rating_signals(db, source=rating_source)}
            grouped = {}; ledger = []
            for row in rows:
                decision = (await db.execute(select(decisions).where(decisions.c.id == row['decision_id']))).mappings().one()
                if decision['policy_version'] != policy.version: raise LearningError('Decision policy mismatch')
                key = str(decision['id'])
                group = grouped.setdefault(key, {'decision':decision, 'eligible':[], 'sources':[]})
                reward = None; revision = None
                if row['kind'] == 'event':
                    event = await _event(db, row['source_id'])
                    reward = await _event_reward(db, decision, event, policy)
                else:
                    if row['namespace'] != rating_source.namespace: raise LearningError('Missing rating namespace adapter')
                    signal = source_signals.get(row['source_id'])
                    if signal and signal.user_id == decision['user_id'] and signal.dish_id == decision['dish_id']:
                        # Later revisions remain linked to the original source key.
                        if signal.source_updated_at >= decision['created_at'] and signal.source_updated_at <= utcnow():
                            reward = (3, policy.rating_rewards[signal.rating-1]); revision = signal.source_revision
                group['sources'].append([row['source_key'], revision, 'eligible' if reward is not None else 'ineligible'])
                if reward is not None:
                    # Deterministic choice if multiple reviews exist: source key tie.
                    group['eligible'].append((reward[0], row['source_key'], reward[1]))
            learner = SharedLinUCB(28, FeatureSchema().fingerprint, purpose='learner')
            for key, group in sorted(grouped.items()):
                winner = max(group['eligible'], default=None)
                reward = winner[2] if winner else None
                decision = group['decision']
                context = DecisionContext(str(decision['dish_id']), decision['schema_id'], tuple(decision['context']))
                learner.score(context)  # Validate even ignored context; no silent backfill.
                applied = winner is not None and (winner[0] != 0 or reward != 0)
                if applied: learner.update(context, reward)
                ledger.append({'decision_id': key, 'sources':group['sources'], 'reward':reward,
                               'applied':applied, 'context_digest':digest(list(context.values))})
            fingerprint = digest(ledger)
            previous = (await db.execute(select(generations).where(
                generations.c.generation == cfg['generation']))).mappings().one()
            if previous['digest'] == fingerprint:
                # Verify stored state before treating retry as success.
                serving_from_bundle(previous['bundle'])
                if previous['bundle'] != bundle_for(learner):
                    raise LearningError('Published state differs from replay ledger')
                return cfg['generation']
            bundle = bundle_for(learner); serving_from_bundle(bundle)
            generation = cfg['generation'] + 1
            await db.execute(insert(generations).values(generation=generation,bundle=bundle,
                ledger=ledger,digest=fingerprint,created_at=utcnow()))
            if before_publish: await before_publish(db)  # Fault injection / transaction-aware internal hook.
            result = await db.execute(update(config).where(config.c.id == 1,
                config.c.generation == cfg['generation']).values(generation=generation))
            if result.rowcount != 1: raise LearningError('Concurrent generation conflict; retry whole transaction')
        return generation
    except (SQLAlchemyError, RatingFeedbackError):
        raise LearningStorageError('Learning transaction failed; retry from committed state') from None


async def export_generation(sessions, directory: Path):
    """Optional immutable artifact after DB commit; retry repairs export-only failure.

    The DB model+ledger are authoritative and atomic. A checkpoint alone is NOT a
    resume ledger; restore the database backup too, or explicitly rebuild a lineage.
    No customer/source IDs are written to the file.
    """
    async with sessions() as db:
        row = (await db.execute(select(generations).join(config,
            config.c.generation == generations.c.generation).where(config.c.id == 1))).mappings().one()
    serving_from_bundle(row['bundle'])
    filename = f"linucb-g{row['generation']}-{digest(row['bundle'])}.json"
    path = Path(directory)/filename
    try: save_checkpoint(path,row['bundle'])
    except FileExistsError:
        if load_checkpoint(path) != row['bundle']: raise LearningError('Existing artifact differs; never overwrite')
    return path
