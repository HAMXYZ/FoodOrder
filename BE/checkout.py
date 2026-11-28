"""COD checkout; no purchase event or client-controlled prices."""
import hashlib
import json
from types import SimpleNamespace
from decimal import Decimal
from uuid import UUID, uuid4
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal
from sqlalchemy import Column, ForeignKey, JSON, MetaData, String, Table, UniqueConstraint, insert, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
import models
from schemas import DeliveryRecipient
from orders import get_customer_order

metadata = MetaData()
checkout_records = Table('checkout_records', metadata,
    Column('customer_id', models.UUIDChar(), ForeignKey(models.User.__table__.c.id), primary_key=True),
    Column('request_key', models.UUIDChar(), primary_key=True),
    Column('payload_hash', String(64), nullable=False),
    Column('order_id', models.UUIDChar(), ForeignKey(models.Order.__table__.c.id), nullable=False),
    Column('recipient', JSON, nullable=False), UniqueConstraint('order_id'),
    mysql_engine='InnoDB', mysql_charset='utf8mb4')

class CheckoutLine(BaseModel):
    model_config = ConfigDict(extra='forbid')
    dish_id: UUID
    quantity: int = Field(strict=True, ge=1, le=99)
    size: Literal['S'] = 'S'
    topping_ids: list[str] = Field(default_factory=list, max_length=0)
    note: str = Field(default='', strict=True, max_length=200)

class CheckoutRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    request_key: UUID
    recipient: DeliveryRecipient
    items: list[CheckoutLine] = Field(min_length=1, max_length=100)
    payment_method: Literal['COD'] = 'COD'

def fingerprint(payload):
    return hashlib.sha256(json.dumps(payload.model_dump(mode='json', exclude={'request_key'}), sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()

async def create_order(db, user, payload):
    if user.role != models.UserRole.CUSTOMER:
        raise HTTPException(403, 'Chỉ khách hàng được đặt món.')
    user = SimpleNamespace(id=user.id, role=user.role)
    uid, key, digest = user.id, payload.request_key, fingerprint(payload)
    query = select(checkout_records).where(checkout_records.c.customer_id == uid, checkout_records.c.request_key == key).with_for_update()
    async def replay():
        row = (await db.execute(query)).mappings().one_or_none()
        if row:
            if row['payload_hash'] != digest: raise HTTPException(409, 'Mã xác nhận đã dùng cho nội dung khác.')
            return row['order_id']
    try:
        # Serializes checkouts of the same customer on MariaDB. UNIQUE remains authoritative.
        await db.execute(select(models.User.id).where(models.User.id == uid).with_for_update())
        existing = await replay()
        if existing:
            # End the auth transaction's repeatable-read snapshot before reading
            # an order committed by a competing request. No writes in replay.
            await db.rollback()
            return await get_customer_order(db, user, existing)
        ids = sorted({line.dish_id for line in payload.items}, key=str)
        dishes = {d.id: d for d in (await db.execute(select(models.Dish).where(models.Dish.id.in_(ids)).order_by(models.Dish.id).with_for_update())).scalars()}
        required = (await db.execute(select(models.DishOption.id).where(models.DishOption.dish_id.in_(ids), models.DishOption.is_required.is_(True)).with_for_update())).first()
        if required: raise HTTPException(422, 'Món có tùy chọn bắt buộc chưa được hỗ trợ checkout.')
        lines, seen = [], set()
        for line in payload.items:
            identity = (line.dish_id, line.note.strip())
            if identity in seen: raise HTTPException(422, 'Các dòng cùng món và tùy chọn phải gộp trước khi đặt.')
            seen.add(identity)
            dish = dishes.get(line.dish_id)
            if not dish or not dish.is_available: raise HTTPException(400, 'Món không tồn tại hoặc đã hết bán.')
            price = Decimal(dish.base_price)
            if not price.is_finite() or price < 0: raise HTTPException(400, 'Giá món chưa hợp lệ.')
            lines.append(models.OrderItem(dish_id=dish.id, quantity=line.quantity, unit_price=price,
                subtotal=price * line.quantity, options_selected={'dish_name': dish.name, 'size': 'S', 'toppings': [], 'note': line.note.strip()}))
        subtotal = sum((line.subtotal for line in lines), Decimal('0'))
        shipping = Decimal('0.00') if subtotal >= 150000 else Decimal('15000.00')
        if subtotal + shipping > Decimal('99999999.99'): raise HTTPException(422, 'Giá trị đơn vượt giới hạn.')
        oid = uuid4()
        order = models.Order(id=oid, order_code='FO-' + oid.hex, customer_id=uid,
            delivery_address=payload.recipient.delivery_address, note=payload.recipient.delivery_note,
            total_amount=subtotal, shipping_fee=shipping, discount_amount=Decimal('0.00'), final_amount=subtotal+shipping,
            order_status=models.OrderStatus.PENDING, payment_method=models.PaymentMethod.COD,
            payment_status=models.PaymentStatus.UNPAID, items=lines)
        db.add(order)
        await db.flush()
        await db.execute(insert(checkout_records).values(customer_id=uid, request_key=key, payload_hash=digest,
            order_id=oid, recipient=payload.recipient.model_dump()))
        await db.commit()
        return await get_customer_order(db, user, oid)
    except HTTPException:
        await db.rollback()
        raise
    except IntegrityError:
        await db.rollback()
        try:
            existing = await replay()
            if existing:
                await db.rollback()
                return await get_customer_order(db, user, existing)
        except SQLAlchemyError:
            await db.rollback()
        raise HTTPException(503, 'Chưa xác nhận được đơn. Thử lại cùng mã yêu cầu.') from None
    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(503, 'Chưa xác nhận được đơn. Thử lại cùng mã yêu cầu.') from None
