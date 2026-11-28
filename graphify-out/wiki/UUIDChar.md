# UUIDChar

> God node · 16 connections · [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\models\entities.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py#L14)

## Call Trace Diagram

```mermaid
sequenceDiagram
    participant P0 as UUIDChar
    participant P1 as Base
    participant P2 as UserRole
    participant P3 as Acceptance scenarios use an isolated SQLite file, never the user's database.
    participant P4 as UserBase
    participant P5 as DishBase
    participant P6 as OrderBase
    participant P7 as OrderItemBase
    participant P8 as UserCreate
    participant P9 as UserResponse
    participant P10 as DishCreate
    participant P11 as DishResponse
    participant P12 as OrderCreate
    participant P13 as OrderResponse
    participant P14 as OrderItemCreate
    participant P15 as OrderItemResponse
    participant P16 as Explicit local setup; public registration can never assign admin permissions.
    participant P17 as admin_update_user()
    participant P18 as UserStatus
    participant P19 as OrderStatus
    participant P20 as PaymentMethod
    participant P21 as PaymentStatus
    participant P22 as CatalogFacts
    participant P23 as Category
    participant P24 as User
    participant P25 as Dish
    participant P26 as DishMetadata
    participant P27 as Order
    participant P28 as Session
    participant P29 as OrderDetails
    participant P30 as Review
    participant P31 as Interaction
    participant P32 as DatasetRating
    participant P33 as OrderItem
    participant P34 as CartItem
    participant P35 as DatasetImport
    participant P36 as UserRole
    participant P37 as UserStatus
    participant P38 as OrderStatus
    participant P39 as PaymentMethod
    participant P40 as PaymentStatus
    participant P41 as User
    participant P42 as UserAddress
    participant P43 as Category
    participant P44 as Dish
    participant P45 as DishOption
    participant P46 as DishOptionItem
    participant P47 as Order
    participant P48 as OrderItem
    participant P49 as UserAddress
    participant P50 as DishOption
    participant P51 as DishOptionItem
    participant P52 as Additive schema: existing tables and records are preserved by create_all.
    participant P53 as Store UUID values as CHAR(36) for MySQL.
    P0->>+ P1: uses
    P1-->>- P0: return
    P1->>+ P2: uses
    P2-->>- P1: return
    P2->>+ P1: uses
    P1-->>- P2: return
    P2->>+ P3: uses
    P3-->>- P2: return
    P2->>+ P4: uses
    P4-->>- P2: return
    P2->>+ P5: uses
    P5-->>- P2: return
    P2->>+ P6: uses
    P6-->>- P2: return
    P2->>+ P7: uses
    P7-->>- P2: return
    P2->>+ P8: uses
    P8-->>- P2: return
    P2->>+ P9: uses
    P9-->>- P2: return
    P2->>+ P10: uses
    P10-->>- P2: return
    P2->>+ P11: uses
    P11-->>- P2: return
    P2->>+ P12: uses
    P12-->>- P2: return
    P2->>+ P13: uses
    P13-->>- P2: return
    P2->>+ P14: uses
    P14-->>- P2: return
    P2->>+ P15: uses
    P15-->>- P2: return
    P2->>+ P16: uses
    P16-->>- P2: return
    P2->>+ P17: calls
    P17-->>- P2: return
    P1->>+ P18: uses
    P18-->>- P1: return
    P1->>+ P19: uses
    P19-->>- P1: return
    P1->>+ P0: uses
    P0-->>- P1: return
    P1->>+ P20: uses
    P20-->>- P1: return
    P1->>+ P21: uses
    P21-->>- P1: return
    P1->>+ P22: uses
    P22-->>- P1: return
    P1->>+ P23: uses
    P23-->>- P1: return
    P1->>+ P24: uses
    P24-->>- P1: return
    P1->>+ P25: uses
    P25-->>- P1: return
    P1->>+ P26: uses
    P26-->>- P1: return
    P1->>+ P27: uses
    P27-->>- P1: return
    P1->>+ P28: uses
    P28-->>- P1: return
    P1->>+ P29: uses
    P29-->>- P1: return
    P1->>+ P30: uses
    P30-->>- P1: return
    P1->>+ P31: uses
    P31-->>- P1: return
    P1->>+ P32: uses
    P32-->>- P1: return
    P1->>+ P33: uses
    P33-->>- P1: return
    P1->>+ P34: uses
    P34-->>- P1: return
    P1->>+ P35: uses
    P35-->>- P1: return
    P1->>+ P36: uses
    P36-->>- P1: return
    P1->>+ P37: uses
    P37-->>- P1: return
    P1->>+ P38: uses
    P38-->>- P1: return
    P1->>+ P39: uses
    P39-->>- P1: return
    P1->>+ P40: uses
    P40-->>- P1: return
    P1->>+ P41: uses
    P41-->>- P1: return
    P1->>+ P42: uses
    P42-->>- P1: return
    P1->>+ P43: uses
    P43-->>- P1: return
    P1->>+ P44: uses
    P44-->>- P1: return
    P1->>+ P45: uses
    P45-->>- P1: return
    P1->>+ P46: uses
    P46-->>- P1: return
    P1->>+ P47: uses
    P47-->>- P1: return
    P1->>+ P48: uses
    P48-->>- P1: return
    P1->>+ P49: uses
    P49-->>- P1: return
    P1->>+ P50: uses
    P50-->>- P1: return
    P1->>+ P51: uses
    P51-->>- P1: return
    P1->>+ P52: uses
    P52-->>- P1: return
    P1->>+ P53: uses
    P53-->>- P1: return
    P0->>+ P22: uses
    P22-->>- P0: return
    P0->>+ P26: uses
    P26-->>- P0: return
    P0->>+ P28: uses
    P28-->>- P0: return
    P0->>+ P29: uses
    P29-->>- P0: return
    P0->>+ P30: uses
    P30-->>- P0: return
    P0->>+ P31: uses
    P31-->>- P0: return
    P0->>+ P32: uses
    P32-->>- P0: return
    P0->>+ P34: uses
    P34-->>- P0: return
    P0->>+ P35: uses
    P35-->>- P0: return
    P0->>+ P52: uses
    P52-->>- P0: return
```

## Connections by Relation

### contains
- [[entities.py]] `EXTRACTED`

### inherits
- [[TypeDecorator]] `EXTRACTED`

### method
- [[.process_bind_param()]] `EXTRACTED`
- [[.process_result_value()]] `EXTRACTED`

### rationale_for
- [[Store UUID values as CHAR(36) for MySQL.]] `EXTRACTED`

### uses
- [[Base]] `INFERRED`
- [[CatalogFacts]] `INFERRED`
- [[DishMetadata]] `INFERRED`
- [[Session]] `INFERRED`
- [[OrderDetails]] `INFERRED`
- [[Review]] `INFERRED`
- [[Interaction]] `INFERRED`
- [[DatasetRating]] `INFERRED`
- [[CartItem]] `INFERRED`
- [[DatasetImport]] `INFERRED`
- [[Additive schema: existing tables and records are preserved by create_all.]] `INFERRED`

---

*Part of the graphify knowledge wiki. See [[index]] to navigate.*