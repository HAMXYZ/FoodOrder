from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import re
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, UUID4, field_validator

from models import OrderStatus, PaymentMethod, PaymentStatus, UserRole, UserStatus


class UserBase(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=100)
    email: str = Field(..., max_length=100)
    phone_number: str | None = Field(default=None, max_length=20)
    role: UserRole = UserRole.CUSTOMER
    avatar_url: str | None = Field(default=None, max_length=255)
    status: UserStatus = UserStatus.ACTIVE

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        if "@" not in value or "." not in value.split("@")[-1]:
            raise ValueError("email must be a valid email address")
        return value.strip().lower()

    model_config = ConfigDict(from_attributes=True)


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=255)


class UserResponse(UserBase):
    id: UUID4
    created_at: datetime
    updated_at: datetime


class DishBase(BaseModel):
    category_id: int
    name: str = Field(..., min_length=1, max_length=150)
    description: str
    base_price: Decimal = Field(..., ge=0)
    calories: int = Field(..., ge=0)
    spiciness_level: int = Field(..., ge=0, le=3)
    is_vegetarian: bool = False
    image_url: str | None = Field(default=None, max_length=255)
    is_available: bool = True

    model_config = ConfigDict(from_attributes=True)


class DishCreate(DishBase):
    pass


class DishResponse(DishBase):
    id: UUID4
    created_at: datetime
    updated_at: datetime


class MenuDishResponse(BaseModel):
    id: UUID
    category_id: int
    category_name: str
    name: str
    description: str
    base_price: float
    calories: int
    spiciness_level: int
    is_vegetarian: bool
    image_url: str | None
    is_available: bool


class CategoryResponse(BaseModel):
    id: int
    name: str
    description: str | None
    image_url: str | None

    model_config = ConfigDict(from_attributes=True)


class InteractionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: UUID4
    dish_id: UUID


class ViewInteractionRequest(InteractionRequest):
    event_type: Literal["view"] = "view"


class AddToCartInteractionRequest(InteractionRequest):
    event_type: Literal["add_to_cart"] = "add_to_cart"


class InteractionResponse(BaseModel):
    event_id: UUID4
    dish_id: UUID
    event_type: Literal["view", "add_to_cart"]
    created_at: datetime
    duplicate: bool


class ViewInteractionResponse(InteractionResponse):
    event_type: Literal["view"]


class AddToCartInteractionResponse(InteractionResponse):
    event_type: Literal["add_to_cart"]


class DeliveryRecipient(BaseModel):
    """US3.4 delivery input only; never a public OrderCreate or a DB write.

    Checkout must later obtain the customer from JWT and price/status from the server.
    This DTO is an order delivery snapshot, not a UserAddress persistence mapping.
    """

    model_config = ConfigDict(extra="forbid", strict=True)

    recipient_name: str = Field(min_length=1, max_length=100)
    recipient_phone: str = Field(min_length=10, max_length=32,
                                description="Số Việt Nam, nhận 0/+84 và dấu phân cách; chuẩn hóa về 10 hoặc 11 chữ số đầu 0.")
    delivery_address: str = Field(min_length=5, max_length=1000)
    delivery_note: str = Field(default="", max_length=500)

    @field_validator("recipient_name", "recipient_phone", "delivery_address", "delivery_note", mode="before")
    @classmethod
    def trim_delivery_text(cls, value: str, info):
        if not isinstance(value, str):
            raise ValueError("Thông tin phải là văn bản.")
        # Match the TypeScript trim set; do not silently coerce numbers into phones.
        spaces = "\t\n\v\f\r \x85\xa0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
        value = value.replace("\r\n", "\n").replace("\r", "\n").strip(spaces)
        controls = r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]" if info.field_name in ("delivery_address", "delivery_note") else r"[\x00-\x1f\x7f]"
        if re.search(controls, value):
            raise ValueError("Thông tin chứa ký tự điều khiển không hợp lệ.")
        if info.field_name == "recipient_phone":
            if len(value) > 32:
                raise ValueError("Số điện thoại tối đa 32 ký tự trước khi chuẩn hóa.")
            value = re.sub(r"[ .()\-]", "", value)
            if value.startswith("+84"):
                value = "0" + value[3:]
            if not re.fullmatch(r"(?:0[35789][0-9]{8}|02[0-9]{9})", value):
                raise ValueError("Số điện thoại Việt Nam không hợp lệ.")
        return value


class OrderBase(BaseModel):
    customer_id: UUID4
    shipper_id: UUID4 | None = None
    delivery_address: str
    total_amount: Decimal = Field(..., ge=0)
    shipping_fee: Decimal = Field(..., ge=0)
    discount_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    final_amount: Decimal = Field(..., ge=0)
    order_status: OrderStatus = OrderStatus.PENDING
    payment_method: PaymentMethod
    payment_status: PaymentStatus = PaymentStatus.UNPAID
    note: str | None = None

    model_config = ConfigDict(from_attributes=True)


class OrderCreate(OrderBase):
    order_code: str = Field(..., min_length=1, max_length=50)


class OrderResponse(OrderBase):
    id: UUID4
    order_code: str
    created_at: datetime
    updated_at: datetime


class OrderItemBase(BaseModel):
    dish_id: UUID4
    quantity: int = Field(..., ge=1)
    unit_price: Decimal = Field(..., ge=0)
    options_selected: dict[str, Any] = Field(default_factory=dict)
    subtotal: Decimal = Field(..., ge=0)


class OrderItemCreate(OrderItemBase):
    pass


class OrderItemResponse(OrderItemBase):
    id: UUID4


class CustomerOrderItemResponse(BaseModel):
    id: UUID
    dish_id: UUID
    dish_name: str
    quantity: int = Field(..., ge=1)
    unit_price: Decimal = Field(..., ge=0)
    subtotal: Decimal = Field(..., ge=0)
    options_selected: dict[str, Any]


class CustomerOrderResponse(BaseModel):
    id: UUID
    order_code: str
    order_status: OrderStatus
    delivery_address: str
    created_at: datetime
    updated_at: datetime
    total_amount: Decimal
    shipping_fee: Decimal
    discount_amount: Decimal
    final_amount: Decimal
    payment_method: PaymentMethod
    payment_status: PaymentStatus
    cancellation_reason: str | None = None
    items: list[CustomerOrderItemResponse]


__all__ = [
    "UserBase",
    "UserCreate",
    "UserResponse",
    "DishBase",
    "DishCreate",
    "DishResponse",
    "MenuDishResponse",
    "CategoryResponse",
    "InteractionRequest",
    "InteractionResponse",
    "AddToCartInteractionRequest",
    "AddToCartInteractionResponse",
    "ViewInteractionRequest",
    "ViewInteractionResponse",
    "CustomerOrderResponse",
    "CustomerOrderItemResponse",
    "OrderBase",
    "OrderCreate",
    "OrderResponse",
    "OrderItemBase",
    "OrderItemCreate",
    "OrderItemResponse",
]
