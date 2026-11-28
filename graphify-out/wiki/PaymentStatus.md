# PaymentStatus

> God node · 29 connections · [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\models\entities.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py#L59)

## Call Trace Diagram

```mermaid
sequenceDiagram
    participant P0 as PaymentStatus
    participant P1 as Base
    participant P2 as OrderStatus
    participant P3 as LearningError
    participant P4 as InvalidFeedback
    participant P5 as LearningStorageError
    participant P6 as RewardPolicy
    participant P7 as LearningDisabled
    participant P8 as Acceptance scenarios use an isolated SQLite file, never the user's database.
    participant P9 as change_status()
    participant P10 as Verified-feedback attribution and transactional LinUCB model generations.
    participant P11 as Learning state or feedback violates its configured lineage.
    participant P12 as Online learning is not explicitly enabled.
    participant P13 as Feedback is missing, unverified, misattributed or already claimed.
    participant P14 as The persisted serving model or learning transaction is unavailable.
    participant P15 as Seed generation zero inside the caller's explicit migration transaction.
    participant P16 as Bind a server-created source event to its exact returned recommendation.
    participant P17 as Reconcile bound sources and atomically publish one immutable generation.
    participant P18 as UserBase
    participant P19 as DishBase
    participant P20 as OrderBase
    participant P21 as OrderItemBase
    participant P22 as UserCreate
    participant P23 as UserResponse
    participant P24 as DishCreate
    participant P25 as DishResponse
    participant P26 as OrderCreate
    participant P27 as OrderResponse
    participant P28 as OrderItemCreate
    participant P29 as OrderItemResponse
    participant P30 as UserRole
    participant P31 as UserStatus
    participant P32 as Order
    participant P33 as Review
    participant P34 as Interaction
    participant P35 as OrderItem
    participant P36 as UUIDChar
    participant P37 as PaymentMethod
    participant P38 as CatalogFacts
    participant P39 as User
    participant P40 as Category
    participant P41 as Dish
    participant P42 as DishMetadata
    participant P43 as Session
    participant P44 as OrderDetails
    participant P45 as DatasetRating
    participant P46 as CartItem
    participant P47 as DatasetImport
    participant P48 as UserRole
    participant P49 as UserStatus
    participant P50 as OrderStatus
    participant P51 as PaymentMethod
    participant P52 as PaymentStatus
    participant P53 as User
    participant P54 as UserAddress
    participant P55 as Category
    participant P56 as Dish
    participant P57 as DishOption
    participant P58 as DishOptionItem
    participant P59 as Order
    participant P60 as OrderItem
    participant P61 as UserAddress
    participant P62 as DishOption
    participant P63 as DishOptionItem
    participant P64 as Additive schema: existing tables and records are preserved by create_all.
    participant P65 as Store UUID values as CHAR(36) for MySQL.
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
    P2->>+ P9: calls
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
    P2->>+ P17: uses
    P17-->>- P2: return
    P2->>+ P18: uses
    P18-->>- P2: return
    P2->>+ P19: uses
    P19-->>- P2: return
    P2->>+ P20: uses
    P20-->>- P2: return
    P2->>+ P21: uses
    P21-->>- P2: return
    P2->>+ P22: uses
    P22-->>- P2: return
    P2->>+ P23: uses
    P23-->>- P2: return
    P2->>+ P24: uses
    P24-->>- P2: return
    P2->>+ P25: uses
    P25-->>- P2: return
    P2->>+ P26: uses
    P26-->>- P2: return
    P2->>+ P27: uses
    P27-->>- P2: return
    P2->>+ P28: uses
    P28-->>- P2: return
    P2->>+ P29: uses
    P29-->>- P2: return
    P1->>+ P0: uses
    P0-->>- P1: return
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
    P1->>+ P54: uses
    P54-->>- P1: return
    P1->>+ P55: uses
    P55-->>- P1: return
    P1->>+ P56: uses
    P56-->>- P1: return
    P1->>+ P57: uses
    P57-->>- P1: return
    P1->>+ P58: uses
    P58-->>- P1: return
    P1->>+ P59: uses
    P59-->>- P1: return
    P1->>+ P60: uses
    P60-->>- P1: return
    P1->>+ P61: uses
    P61-->>- P1: return
    P1->>+ P62: uses
    P62-->>- P1: return
    P1->>+ P63: uses
    P63-->>- P1: return
    P1->>+ P64: uses
    P64-->>- P1: return
    P1->>+ P65: uses
    P65-->>- P1: return
    P0->>+ P3: uses
    P3-->>- P0: return
    P0->>+ P4: uses
    P4-->>- P0: return
    P0->>+ P5: uses
    P5-->>- P0: return
    P0->>+ P6: uses
    P6-->>- P0: return
    P0->>+ P7: uses
    P7-->>- P0: return
    P0->>+ P10: uses
    P10-->>- P0: return
    P0->>+ P11: uses
    P11-->>- P0: return
    P0->>+ P12: uses
    P12-->>- P0: return
    P0->>+ P13: uses
    P13-->>- P0: return
    P0->>+ P14: uses
    P14-->>- P0: return
    P0->>+ P15: uses
    P15-->>- P0: return
    P0->>+ P16: uses
    P16-->>- P0: return
    P0->>+ P17: uses
    P17-->>- P0: return
    P0->>+ P18: uses
    P18-->>- P0: return
    P0->>+ P19: uses
    P19-->>- P0: return
    P0->>+ P20: uses
    P20-->>- P0: return
    P0->>+ P21: uses
    P21-->>- P0: return
    P0->>+ P22: uses
    P22-->>- P0: return
    P0->>+ P23: uses
    P23-->>- P0: return
    P0->>+ P24: uses
    P24-->>- P0: return
    P0->>+ P25: uses
    P25-->>- P0: return
    P0->>+ P26: uses
    P26-->>- P0: return
    P0->>+ P27: uses
    P27-->>- P0: return
    P0->>+ P28: uses
    P28-->>- P0: return
    P0->>+ P29: uses
    P29-->>- P0: return
```

## Connections by Relation

### contains
- [[entities.py]] `EXTRACTED`

### inherits
- [[str]] `EXTRACTED`
- [[Enum]] `EXTRACTED`

### uses
- [[Base]] `INFERRED`
- [[LearningError]] `INFERRED`
- [[InvalidFeedback]] `INFERRED`
- [[LearningStorageError]] `INFERRED`
- [[RewardPolicy]] `INFERRED`
- [[LearningDisabled]] `INFERRED`
- [[Verified-feedback attribution and transactional LinUCB model generations.]] `INFERRED`
- [[Learning state or feedback violates its configured lineage.]] `INFERRED`
- [[Online learning is not explicitly enabled.]] `INFERRED`
- [[Feedback is missing, unverified, misattributed or already claimed.]] `INFERRED`
- [[The persisted serving model or learning transaction is unavailable.]] `INFERRED`
- [[Seed generation zero inside the caller's explicit migration transaction.]] `INFERRED`
- [[Bind a server-created source event to its exact returned recommendation.]] `INFERRED`
- [[Reconcile bound sources and atomically publish one immutable generation.]] `INFERRED`
- [[UserBase]] `INFERRED`
- [[DishBase]] `INFERRED`
- [[OrderBase]] `INFERRED`
- [[OrderItemBase]] `INFERRED`
- [[UserCreate]] `INFERRED`
- [[UserResponse]] `INFERRED`

---

*Part of the graphify knowledge wiki. See [[index]] to navigate.*