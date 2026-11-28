# Community 9

> 20 nodes · cohesion 0.45

## Key Concepts

- [OrderStatus](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py#L44) (31 connections)
- [PaymentStatus](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py#L59) (29 connections)
- [UserRole](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py#L32) (19 connections)
- [UserStatus](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py#L38) (19 connections)
- [PaymentMethod](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py#L53) (16 connections)
- [api.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py#L1) (13 connections)
- [DishBase](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py#L40) (9 connections)
- [OrderBase](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py#L64) (9 connections)
- [OrderItemBase](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py#L91) (9 connections)
- [UserBase](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py#L12) (9 connections)
- [DishCreate](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py#L54) (7 connections)
- [DishResponse](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py#L58) (7 connections)
- [OrderCreate](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py#L80) (7 connections)
- [OrderItemCreate](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py#L99) (7 connections)
- [OrderItemResponse](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py#L103) (7 connections)
- [OrderResponse](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py#L84) (7 connections)
- [UserCreate](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py#L30) (7 connections)
- [UserResponse](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py#L34) (7 connections)
- **BaseModel** (6 connections)
- [admin_update_user()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/api/main.py#L329) (4 connections)

## Class Diagram

```mermaid
classDiagram
    class DishBase {
        +api.py()
    }
    class DishCreate {
        +api.py()
    }
    class DishResponse {
        +api.py()
    }
    class OrderBase {
        +api.py()
    }
    class OrderCreate {
        +api.py()
    }
    class OrderItemBase {
        +api.py()
    }
    class OrderItemCreate {
        +api.py()
    }
    class OrderItemResponse {
        +api.py()
    }
    class OrderResponse {
        +api.py()
    }
    class UserBase {
        +api.py()
    }
    class UserCreate {
        +api.py()
    }
    class UserResponse {
        +api.py()
    }
    class OrderStatus {
        +entities.py()
    }
    class PaymentMethod {
        +entities.py()
    }
    class PaymentStatus {
        +entities.py()
    }
    class UserRole {
        +entities.py()
    }
    class UserStatus {
        +entities.py()
    }
    DishCreate <|-- DishBase
    DishResponse <|-- DishBase
    DishBase --> OrderStatus
    DishBase --> PaymentMethod
    DishBase --> PaymentStatus
    DishBase --> UserRole
    DishBase --> UserStatus
    DishBase <|-- DishCreate
    DishCreate --> OrderStatus
    DishCreate --> PaymentMethod
    DishCreate --> PaymentStatus
    DishCreate --> UserRole
    DishCreate --> UserStatus
    DishBase <|-- DishResponse
    DishResponse --> OrderStatus
    DishResponse --> PaymentMethod
    DishResponse --> PaymentStatus
    DishResponse --> UserRole
    DishResponse --> UserStatus
    OrderCreate <|-- OrderBase
    OrderResponse <|-- OrderBase
    OrderBase --> OrderStatus
    OrderBase --> PaymentMethod
    OrderBase --> PaymentStatus
    OrderBase --> UserRole
    OrderBase --> UserStatus
    OrderBase <|-- OrderCreate
    OrderCreate --> OrderStatus
    OrderCreate --> PaymentMethod
    OrderCreate --> PaymentStatus
    OrderCreate --> UserRole
    OrderCreate --> UserStatus
    OrderItemCreate <|-- OrderItemBase
    OrderItemResponse <|-- OrderItemBase
    OrderItemBase --> OrderStatus
    OrderItemBase --> PaymentMethod
    OrderItemBase --> PaymentStatus
    OrderItemBase --> UserRole
    OrderItemBase --> UserStatus
    OrderItemBase <|-- OrderItemCreate
    OrderItemCreate --> OrderStatus
    OrderItemCreate --> PaymentMethod
    OrderItemCreate --> PaymentStatus
    OrderItemCreate --> UserRole
    OrderItemCreate --> UserStatus
    OrderItemBase <|-- OrderItemResponse
    OrderItemResponse --> OrderStatus
    OrderItemResponse --> PaymentMethod
    OrderItemResponse --> PaymentStatus
    OrderItemResponse --> UserRole
    OrderItemResponse --> UserStatus
    OrderBase <|-- OrderResponse
    OrderResponse --> OrderStatus
    OrderResponse --> PaymentMethod
    OrderResponse --> PaymentStatus
    OrderResponse --> UserRole
    OrderResponse --> UserStatus
    UserCreate <|-- UserBase
    UserResponse <|-- UserBase
    UserBase --> OrderStatus
    UserBase --> PaymentMethod
    UserBase --> PaymentStatus
    UserBase --> UserRole
    UserBase --> UserStatus
    UserBase <|-- UserCreate
    UserCreate --> OrderStatus
    UserCreate --> PaymentMethod
    UserCreate --> PaymentStatus
    UserCreate --> UserRole
    UserCreate --> UserStatus
    UserBase <|-- UserResponse
    UserResponse --> OrderStatus
    UserResponse --> PaymentMethod
    UserResponse --> PaymentStatus
    UserResponse --> UserRole
    UserResponse --> UserStatus
    OrderStatus --> UserBase
    OrderStatus --> UserCreate
    OrderStatus --> UserResponse
    OrderStatus --> DishBase
    OrderStatus --> DishCreate
    OrderStatus --> DishResponse
    OrderStatus --> OrderBase
    OrderStatus --> OrderCreate
    OrderStatus --> OrderResponse
    OrderStatus --> OrderItemBase
    OrderStatus --> OrderItemCreate
    OrderStatus --> OrderItemResponse
    PaymentMethod --> UserBase
    PaymentMethod --> UserCreate
    PaymentMethod --> UserResponse
    PaymentMethod --> DishBase
    PaymentMethod --> DishCreate
    PaymentMethod --> DishResponse
    PaymentMethod --> OrderBase
    PaymentMethod --> OrderCreate
    PaymentMethod --> OrderResponse
    PaymentMethod --> OrderItemBase
    PaymentMethod --> OrderItemCreate
    PaymentMethod --> OrderItemResponse
    PaymentStatus --> UserBase
    PaymentStatus --> UserCreate
    PaymentStatus --> UserResponse
    PaymentStatus --> DishBase
    PaymentStatus --> DishCreate
    PaymentStatus --> DishResponse
    PaymentStatus --> OrderBase
    PaymentStatus --> OrderCreate
    PaymentStatus --> OrderResponse
    PaymentStatus --> OrderItemBase
    PaymentStatus --> OrderItemCreate
    PaymentStatus --> OrderItemResponse
    UserRole --> UserBase
    UserRole --> UserCreate
    UserRole --> UserResponse
    UserRole --> DishBase
    UserRole --> DishCreate
    UserRole --> DishResponse
    UserRole --> OrderBase
    UserRole --> OrderCreate
    UserRole --> OrderResponse
    UserRole --> OrderItemBase
    UserRole --> OrderItemCreate
    UserRole --> OrderItemResponse
    UserStatus --> UserBase
    UserStatus --> UserCreate
    UserStatus --> UserResponse
    UserStatus --> DishBase
    UserStatus --> DishCreate
    UserStatus --> DishResponse
    UserStatus --> OrderBase
    UserStatus --> OrderCreate
    UserStatus --> OrderResponse
    UserStatus --> OrderItemBase
    UserStatus --> OrderItemCreate
    UserStatus --> OrderItemResponse
```

## Relationships

- [[Community 2]] (3 shared connections)
- [[Community 6]] (2 shared connections)

## Source Files

- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\api\main.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/api/main.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\models\entities.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\schemas\api.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py)

## Audit Trail

- EXTRACTED: 68 (30%)
- INFERRED: 161 (70%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [[index]] to navigate.*