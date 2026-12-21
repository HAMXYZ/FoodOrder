import hashlib
import json
import unicodedata
import uuid
from decimal import Decimal
from pathlib import Path
from fastapi import HTTPException
from sqlalchemy import select, func, true
from foodorder.models.entities import Category, Dish, Order, OrderItem, OrderStatus, User
from foodorder.models.extended import CartItem, DishMetadata, Interaction, OrderDetails, Review, CatalogFacts
from foodorder.config.catalog import CATEGORIES, GROUPS, category_options
from foodorder.services.dataset_loader import training_statistics
from foodorder.services.recommendation_model import (
    CONTEXT_FEATURE_SIZE,
    CONTEXT_SCHEMA_ID,
    contextual_vector,
    history_profile,
    vector,
)
from foodorder.services.linucb_core import DecisionContext, SharedLinUCB
from foodorder.services.linucb_learning import (
    LearningError,
    learning_enabled,
    load_serving_state,
    log_decisions,
)
from foodorder.services.demo_ratings import sample_rating
from foodorder.services.linucb_personalization import ONLINE_SCHEMA_ID, online_vector
from foodorder.utils.time import utcnow

BACKEND_ROOT = Path(__file__).resolve().parents[3]
MENU = json.loads((BACKEND_ROOT / "menu_seed.json").read_text(encoding="utf-8"))
LINUCB_DECISION_IDS = "_linucb_decision_ids"

def normalize(value):
    return "".join(c for c in unicodedata.normalize("NFD", value.lower().replace("đ", "d")) if unicodedata.category(c) != "Mn")

async def seed_menu(db):
    # Seed only an empty catalogue; never overwrite team data at startup.
    if await db.scalar(select(func.count()).select_from(Dish)):
        return
    for category in MENU["categories"]:
        row = await db.scalar(select(Category).where(Category.name == category["name"]))
        if not row:
            row = Category(name=category["name"], image_url=category["image"])
            db.add(row)
            await db.flush()
        for food in MENU["foods"]:
            if food["categories"][0] != category["id"]:
                continue
            dish = Dish(id=uuid.uuid5(uuid.NAMESPACE_URL, "foodorder:"+food["id"]), category_id=row.id,
                name=food["name"], description=food["description"], base_price=food["price"],
                image_url=food["image"], calories=food["calories"], spiciness_level=food["spiciness"],
                is_vegetarian=food.get("vegetarian", False), is_available=True)
            db.add(dish)
            await db.flush()
            db.add(DishMetadata(dish_id=dish.id, categories=food["categories"], topping_group=food["toppingGroup"]))
    await db.commit()

async def required_dish(db, dish_id, lock=False):
    stmt = select(Dish).where(Dish.id == dish_id)
    if lock:
        stmt = stmt.with_for_update()
    dish = await db.scalar(stmt)
    if not dish:
        raise HTTPException(404, "Không tìm thấy món ăn")
    return dish

async def dish_dict(db, dish):
    meta = await db.get(DishMetadata, dish.id)
    facts = await db.get(CatalogFacts, dish.id)
    flags = facts.facts if facts else {}
    source_id = facts.source_id if facts else None
    demo_rating, demo_review_count = sample_rating(dish.id, source_id)
    stats,_ = training_statistics()
    reference = stats.get(source_id)
    average, count = (await db.execute(select(func.avg(Review.stars), func.count(Review.id)).where(Review.dish_id == dish.id))).one()
    return dict(id=str(dish.id), name=dish.name, description=dish.description,
        base_price=float(dish.base_price), image_url=dish.image_url or "/images/com-tam.png",
        is_available=dish.is_available, calories=dish.calories if flags.get("calories_known",True) else None,
        spiciness_level=dish.spiciness_level if flags.get("spiciness_known",True) else None,
        is_vegetarian=dish.is_vegetarian if flags.get("vegetarian_known",True) else None, categories=meta.categories if meta else ["com"],
        topping_group=meta.topping_group if meta else "rice", average_rating=round(float(average),2) if average else None,
        review_count=count, demo_rating=demo_rating, demo_review_count=demo_review_count,
        demo_rating_source="sample" if demo_rating is not None else None,
        main_ingredient=facts.main_ingredient if facts else None,
        source_category=facts.source_category if facts else None, source_dish_id=source_id,
        source="dishes.csv" if source_id else "store", customizable=flags.get("customizable",True),
        image_is_illustration=(dish.image_url or "").lower().endswith(".svg"),
        reference_rating=round(reference["average"],2) if reference else None,
        reference_count=reference["count"] if reference else 0, reference_source="ratings_train.csv" if reference else None)

async def priced_options(db, dish, options):
    facts = await db.get(CatalogFacts, dish.id)
    if facts and not facts.facts.get("customizable",True) and (options.get("size","S")!="S" or options.get("toppings")):
        raise HTTPException(422,"Món này hiện chỉ có phần tiêu chuẩn, chưa cấu hình size và topping")
    meta = await db.get(DishMetadata, dish.id)
    group = meta.topping_group if meta else "rice"
    toppings = {t["id"]: t for t in MENU["toppings"][group]}
    chosen = sorted(set(options.get("toppings", [])))
    if any(t not in toppings for t in chosen):
        raise HTTPException(422, "Topping không phù hợp với món")
    size = options.get("size", "S")
    if size not in ("S", "M", "L"):
        raise HTTPException(422, "Kích cỡ không hợp lệ")
    price = Decimal(dish.base_price) + {"S":0, "M":10000, "L":20000}[size] + sum(toppings[t]["price"] for t in chosen)
    return price, dict(size=size, toppings=chosen, topping_names=[toppings[t]["name"] for t in chosen], note=options.get("note", ""))

async def cart_dict(db, user_id, lock=False):
    stmt = select(CartItem).where(CartItem.user_id == user_id).order_by(CartItem.id)
    if lock:
        stmt = stmt.with_for_update()
    rows = list((await db.scalars(stmt)).all())
    items, total = [], Decimal(0)
    options_valid = True
    for item in rows:
        dish = await required_dish(db, item.dish_id, lock)
        invalid_reason = None
        try:
            price, options = await priced_options(db, dish, item.options)
        except HTTPException as error:
            if error.status_code != 422:
                raise
            # Preserve choices after admin edits; require removal/reselection.
            options_valid = False
            invalid_reason = str(error.detail)
            price = None
            options = {key: item.options.get(key, default) for key, default in (
                ('size', 'S'), ('toppings', []), ('topping_names', []), ('note', ''))}
        subtotal = price * item.quantity if price is not None else None
        if subtotal is not None:
            total += subtotal
        items.append(dict(id=str(item.id), dish=await dish_dict(db, dish), quantity=item.quantity,
            options=options, unit_price=float(price) if price is not None else None,
            subtotal=float(subtotal) if subtotal is not None else None, invalid_reason=invalid_reason))
    amount = float(total) if options_valid else None
    return dict(items=items, total_amount=amount, shipping_fee=0, discount_amount=0,
        final_amount=amount, can_checkout=bool(items) and options_valid and all(i["dish"]["is_available"] for i in items))

async def record_event(db, user_id, dish_id, kind, source_key, reward, quantity=1):
    old = await db.scalar(select(Interaction).where(Interaction.user_id == user_id, Interaction.source_key == source_key))
    if old:
        if old.dish_id != dish_id or old.kind != kind:
            raise HTTPException(409, "Mã yêu cầu đã được dùng cho tương tác khác")
        old.reward, old.quantity = reward, quantity
        return old
    else:
        event = Interaction(
            id=uuid.uuid4(),
            user_id=user_id,
            dish_id=dish_id,
            kind=kind,
            source_key=source_key,
            reward=reward,
            quantity=quantity,
            created_at=utcnow(),
        )
        db.add(event)
        return event


def remember_decision(options, decision_id):
    if decision_id is None:
        return options
    existing = options.get(LINUCB_DECISION_IDS, [])
    identifiers = {str(value) for value in existing if value}
    identifiers.add(str(decision_id))
    return {**options, LINUCB_DECISION_IDS: sorted(identifiers)}


def order_item_decisions(item):
    values = item.options_selected.get(LINUCB_DECISION_IDS, [])
    if not isinstance(values, list):
        return set()
    result = set()
    for value in values:
        try:
            result.add(str(uuid.UUID(str(value))))
        except (ValueError, TypeError, AttributeError):
            continue
    return result

async def order_dict(db, order):
    details = await db.get(OrderDetails, order.id)
    customer = await db.get(User, order.customer_id)
    items = (await db.scalars(select(OrderItem).where(OrderItem.order_id == order.id))).all()
    return dict(id=str(order.id), order_code=order.order_code, customer_name=customer.full_name,
        recipient_name=details.recipient_name if details else customer.full_name,
        phone_number=details.phone_number if details else (customer.phone_number or ""),
        delivery_address=order.delivery_address, note=order.note, status=order.order_status.value,
        rejection_reason=details.rejection_reason if details else None,
        total_amount=float(order.total_amount), shipping_fee=float(order.shipping_fee),
        discount_amount=float(order.discount_amount), final_amount=float(order.final_amount),
        payment_method=order.payment_method.value, payment_status=order.payment_status.value,
        created_at=order.created_at.isoformat(),
        items=[dict(id=str(i.id), dish_id=str(i.dish_id), name=i.options_selected.get("dish_name", "Món ăn"),
            quantity=i.quantity, unit_price=float(i.unit_price), subtotal=float(i.subtotal),
            options={key:value for key,value in i.options_selected.items() if not key.startswith("_linucb_")}) for i in items])

def feature_snapshot(dish, meta, facts=None):
    categories = meta.categories if meta else ["com"]
    flags=facts.facts if facts else {}
    return dict(base_price=dish.base_price,categories=categories,
        calories=dish.calories if flags.get("calories_known",True) else None,
        spiciness_level=dish.spiciness_level if flags.get("spiciness_known",True) else None,
        is_vegetarian=dish.is_vegetarian if flags.get("vegetarian_known",True) else None,
        main_ingredient=facts.main_ingredient if facts else None)

def features(dish, meta, facts=None):
    return vector(feature_snapshot(dish, meta, facts))

async def recommendations(db, user_id, limit, *, record_decisions=False):
    dishes = list((await db.scalars(select(Dish))).all())
    metas = {m.dish_id:m for m in (await db.scalars(select(DishMetadata))).all()}
    facts = {m.dish_id:m for m in (await db.scalars(select(CatalogFacts))).all()}
    stats,global_mean = training_statistics()
    by_id = {d.id:d for d in dishes}
    events = list((await db.scalars(select(Interaction).where(Interaction.user_id == user_id).order_by(Interaction.created_at, Interaction.id))).all())
    history = [
        feature_snapshot(by_id[event.dish_id], metas.get(event.dish_id), facts.get(event.dish_id))
        for event in events
        if event.dish_id in by_id
    ]
    profile = history_profile(history)
    learning_is_enabled = learning_enabled()
    generation = None
    preferences = None
    if learning_is_enabled:
        model, generation, preferences = await load_serving_state(db, user_id)
    else:
        model = SharedLinUCB(
            CONTEXT_FEATURE_SIZE, CONTEXT_SCHEMA_ID, alpha=.25, purpose="learner"
        )
        for event in events:
            dish = by_id.get(event.dish_id)
            if dish:
                snapshot = feature_snapshot(dish, metas.get(dish.id), facts.get(dish.id))
                x = contextual_vector(snapshot, profile)
                model.update(
                    DecisionContext(str(dish.id), CONTEXT_SCHEMA_ID, tuple(x)),
                    event.reward,
                )

    serving_schema = model.to_state()['schema_id']

    async def rank_available():
        available = list((await db.scalars(
            select(Dish)
            .where(Dish.is_available == true())
            .order_by(Dish.name, Dish.id)
            .execution_options(populate_existing=True)
        )).all())
        available_ids = [dish.id for dish in available]
        if not available_ids:
            return []
        current_metas = {
            item.dish_id: item
            for item in (await db.scalars(
                select(DishMetadata).where(DishMetadata.dish_id.in_(available_ids))
            )).all()
        }
        current_facts = {
            item.dish_id: item
            for item in (await db.scalars(
                select(CatalogFacts).where(CatalogFacts.dish_id.in_(available_ids))
            )).all()
        }
        scored = []
        for dish in available:
            if dish.is_available is not True or dish.base_price is None:
                continue
            snapshot = feature_snapshot(
                dish, current_metas.get(dish.id), current_facts.get(dish.id)
            )
            if learning_is_enabled and serving_schema == ONLINE_SCHEMA_ID:
                x = online_vector(snapshot, profile, preferences)
                schema_id = ONLINE_SCHEMA_ID
            else:
                x = contextual_vector(snapshot, profile)
                schema_id = CONTEXT_SCHEMA_ID
            decision = DecisionContext(
                str(dish.id), schema_id, tuple(x)
            )
            result = model.score(decision)
            reference = current_facts.get(dish.id)
            reference = stats.get(reference.source_id) if reference else None
            prior = ((reference["weighted"] if reference else global_mean) - 1) / 4
            scored.append((result.score + .1 * prior, dish, result))
        scored.sort(
            key=lambda item: (-item[0], normalize(item[1].name), str(item[1].id))
        )
        return scored

    # Re-read the saleable catalog before responding so stale candidates are not returned.
    scored = await rank_available()
    selected = scored[:limit]
    decision_ids = {}
    if learning_is_enabled and record_decisions:
        try:
            decision_ids = await log_decisions(
                db,
                user_id,
                model,
                [item[2] for item in selected],
            )
            await db.commit()
        except LearningError:
            await db.rollback()
            raise

    items = []
    for score, dish, _arm in selected:
        item = dict(**(await dish_dict(db, dish)), score=round(score, 8))
        if dish_id := decision_ids.get(str(dish.id)):
            item["decision_id"] = dish_id
        items.append(item)
    result = dict(
        mode="personalized" if events else "cold_start",
        algorithm="LinUCB",
        interaction_count=len(events),
        cold_start_source="LinUCB kết hợp điểm tham khảo từ ratings_train.csv",
        training_ratings=sum(s["count"] for s in stats.values()),
        revision=hashlib.sha256(
            json.dumps(dict(
                events=[(str(e.id), e.reward, e.quantity) for e in events],
                generation=generation,
                ranking=[(str(dish.id), score, dish.name, str(dish.base_price))
                         for score, dish, _arm in scored],
            ), sort_keys=True).encode()
        ).hexdigest()[:16],
        items=items,
    )
    if generation is not None:
        result["model_generation"] = generation
        result["feature_schema"] = serving_schema
    return result
