import asyncio
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from foodorder.core.database import Base
from foodorder.models.entities import (
    Category,
    Dish,
    Order,
    OrderItem,
    OrderStatus,
    PaymentMethod,
    PaymentStatus,
    User,
    UserRole,
    UserStatus,
)
from foodorder.models.extended import Interaction, Review
from foodorder.models.linucb_learning_store import metadata as learning_metadata, generations
from foodorder.services.linucb_core import DecisionContext, SharedLinUCB
from foodorder.services.linucb_learning import (
    InvalidFeedback,
    LearningError,
    RewardPolicy,
    bind_interaction,
    log_decisions,
    provision_state,
    run_learning_cycle,
)
from foodorder.services.recommendation_model import CONTEXT_FEATURE_SIZE, CONTEXT_SCHEMA_ID
from foodorder.utils.time import utcnow


def test_reward_policy_rejects_non_monotone_rewards_and_invalid_windows():
    with pytest.raises(LearningError, match="monotone"):
        RewardPolicy(rating_rewards=(0.0, 0.5, 0.25, 0.75, 1.0))
    with pytest.raises(LearningError, match="Attribution windows"):
        RewardPolicy(view_window=0)


def test_online_learning_binds_once_and_replays_verified_feedback_idempotently():
    async def scenario():
        engine = create_async_engine("sqlite+aiosqlite://")
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
                await connection.run_sync(learning_metadata.create_all)
            sessions = async_sessionmaker(engine, expire_on_commit=False)
            user_id, dish_id, order_id, review_id = (uuid.uuid4() for _ in range(4))

            async with sessions.begin() as db:
                category = Category(name="Learning test")
                db.add(category)
                await db.flush()
                db.add_all(
                    [
                        User(
                            id=user_id,
                            full_name="Learning Test",
                            email=f"{user_id}@example.test",
                            password_hash="not-used",
                            role=UserRole.CUSTOMER,
                            status=UserStatus.ACTIVE,
                        ),
                        Dish(
                            id=dish_id,
                            category_id=category.id,
                            name="Learning dish",
                            description="test",
                            base_price=1000,
                            calories=1,
                            spiciness_level=0,
                            is_vegetarian=False,
                        ),
                    ]
                )
                await provision_state(db)

            model = SharedLinUCB(
                CONTEXT_FEATURE_SIZE,
                CONTEXT_SCHEMA_ID,
                purpose="serving",
            )
            context = DecisionContext(
                str(dish_id), CONTEXT_SCHEMA_ID, (0.0,) * CONTEXT_FEATURE_SIZE
            )
            async with sessions.begin() as db:
                decision_ids = await log_decisions(
                    db,
                    user_id,
                    model,
                    [model.score(context)],
                    enabled=True,
                )
            decision_id = uuid.UUID(decision_ids[str(dish_id)])

            async with sessions.begin() as db:
                view = Interaction(
                    id=uuid.uuid4(),
                    user_id=user_id,
                    dish_id=dish_id,
                    kind="view",
                    source_key="view:test-once",
                    reward=0.1,
                    quantity=1,
                    created_at=utcnow(),
                )
                db.add(view)
                await db.flush()
                assert await bind_interaction(db, user_id, decision_id, view, enabled=True)
                assert not await bind_interaction(db, user_id, decision_id, view, enabled=True)

            assert await run_learning_cycle(sessions, enabled=True) == 1
            assert await run_learning_cycle(sessions, enabled=True) == 1

            async with sessions.begin() as db:
                order = Order(
                    id=order_id,
                    order_code="learning-test-order",
                    customer_id=user_id,
                    delivery_address="test",
                    total_amount=1000,
                    shipping_fee=0,
                    discount_amount=0,
                    final_amount=1000,
                    order_status=OrderStatus.COMPLETED,
                    payment_method=PaymentMethod.COD,
                    payment_status=PaymentStatus.UNPAID,
                )
                db.add(order)
                db.add(
                    OrderItem(
                        id=uuid.uuid4(),
                        order_id=order_id,
                        dish_id=dish_id,
                        quantity=1,
                        unit_price=1000,
                        subtotal=1000,
                        options_selected={},
                    )
                )
                unpaid_purchase = Interaction(
                    id=uuid.uuid4(),
                    user_id=user_id,
                    dish_id=dish_id,
                    kind="purchase",
                    source_key=f"purchase:{order_id}:{dish_id}",
                    reward=0.8,
                    quantity=1,
                    created_at=utcnow(),
                )
                db.add(unpaid_purchase)
                await db.flush()
                with pytest.raises(InvalidFeedback, match="completed, paid"):
                    await bind_interaction(
                        db,
                        user_id,
                        decision_id,
                        unpaid_purchase,
                        internal=True,
                        enabled=True,
                    )

            async with sessions.begin() as db:
                order = await db.get(Order, order_id)
                order.payment_status = PaymentStatus.PAID
                review = Review(
                    id=review_id,
                    user_id=user_id,
                    order_id=order_id,
                    dish_id=dish_id,
                    stars=5,
                    comment="",
                    updated_at=utcnow(),
                )
                db.add(review)
                purchase = await db.get(Interaction, unpaid_purchase.id)
                assert purchase is not None
                assert await bind_interaction(
                    db,
                    user_id,
                    decision_id,
                    purchase,
                    internal=True,
                    enabled=True,
                )
                rating = Interaction(
                    id=uuid.uuid4(),
                    user_id=user_id,
                    dish_id=dish_id,
                    kind="rating",
                    source_key=f"rating:{review_id}",
                    reward=1.0,
                    quantity=1,
                    created_at=utcnow(),
                )
                db.add(rating)
                await db.flush()
                assert await bind_interaction(
                    db,
                    user_id,
                    decision_id,
                    rating,
                    internal=True,
                    enabled=True,
                )

            assert await run_learning_cycle(sessions, enabled=True) == 2
            async with sessions.begin() as db:
                current_review = await db.get(Review, review_id)
                current_review.stars = 1
                current_review.updated_at = utcnow()
            assert await run_learning_cycle(sessions, enabled=True) == 3
            assert await run_learning_cycle(sessions, enabled=True) == 3

            async with sessions() as db:
                published = (
                    await db.execute(
                        select(generations.c.ledger).where(
                            generations.c.generation == 3
                        )
                    )
                ).scalar_one()
                assert published[0]["reward"] == -0.5
                assert published[0]["applied"] is True
        finally:
            await engine.dispose()

    asyncio.run(scenario())
