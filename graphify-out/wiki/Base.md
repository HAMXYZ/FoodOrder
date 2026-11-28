# Base

> God node · 40 connections · [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\core\database.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/core/database.py#L14)

## Call Trace Diagram

```mermaid
sequenceDiagram
    participant P0 as Base
    participant P1 as OrderStatus
    participant P2 as LearningError
    participant P3 as PaymentStatus
    participant P4 as SharedLinUCB
    participant P5 as LinUCBError
    participant P6 as Order
    participant P7 as Interaction
    participant P8 as Review
    participant P9 as DecisionContext
    participant P10 as run_learning_cycle()
    participant P11 as OrderItem
    participant P12 as ScoredArm
    participant P13 as provision_state()
    participant P14 as log_decisions()
    participant P15 as model_from_bundle()
    participant P16 as canonical_json()
    participant P17 as .__post_init__()
    participant P18 as InvalidFeedback
    participant P19 as LearningStorageError
    participant P20 as RewardPolicy
    participant P21 as LearningDisabled
    participant P22 as Acceptance scenarios use an isolated SQLite file, never the user's database.
    participant P23 as change_status()
    participant P24 as Verified-feedback attribution and transactional LinUCB model generations.
    participant P25 as Learning state or feedback violates its configured lineage.
    participant P26 as Online learning is not explicitly enabled.
    participant P27 as Feedback is missing, unverified, misattributed or already claimed.
    participant P28 as The persisted serving model or learning transaction is unavailable.
    participant P29 as Seed generation zero inside the caller's explicit migration transaction.
    participant P30 as Bind a server-created source event to its exact returned recommendation.
    participant P31 as Reconcile bound sources and atomically publish one immutable generation.
    participant P32 as UserBase
    participant P33 as DishBase
    participant P34 as OrderBase
    participant P35 as OrderItemBase
    participant P36 as UserCreate
    participant P37 as UserResponse
    participant P38 as DishCreate
    participant P39 as DishResponse
    participant P40 as OrderCreate
    participant P41 as OrderResponse
    participant P42 as OrderItemCreate
    participant P43 as OrderItemResponse
    participant P44 as UserRole
    participant P45 as UserStatus
    participant P46 as UUIDChar
    participant P47 as PaymentMethod
    participant P48 as CatalogFacts
    participant P49 as User
    participant P50 as Category
    participant P51 as Dish
    participant P52 as DishMetadata
    participant P53 as Session
    participant P54 as OrderDetails
    participant P55 as DatasetRating
    participant P56 as CartItem
    participant P57 as DatasetImport
    participant P58 as UserRole
    participant P59 as UserStatus
    participant P60 as OrderStatus
    participant P61 as PaymentMethod
    participant P62 as PaymentStatus
    participant P63 as User
    participant P64 as UserAddress
    participant P65 as Category
    participant P66 as Dish
    participant P67 as DishOption
    participant P68 as DishOptionItem
    participant P69 as Order
    participant P70 as OrderItem
    participant P71 as UserAddress
    participant P72 as DishOption
    participant P73 as DishOptionItem
    participant P74 as Additive schema: existing tables and records are preserved by create_all.
    participant P75 as Store UUID values as CHAR(36) for MySQL.
    P0->>+ P1: uses
    P1-->>- P0: return
    P1->>+ P0: uses
    P0-->>- P1: return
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
    P2->>+ P10: calls
    P10-->>- P2: return
    P2->>+ P11: uses
    P11-->>- P2: return
    P2->>+ P12: uses
    P12-->>- P2: return
    P2->>+ P13: calls
    P13-->>- P2: return
    P2->>+ P14: calls
    P14-->>- P2: return
    P2->>+ P15: calls
    P15-->>- P2: return
    P2->>+ P16: calls
    P16-->>- P2: return
    P2->>+ P17: calls
    P17-->>- P2: return
    P1->>+ P18: uses
    P18-->>- P1: return
    P1->>+ P19: uses
    P19-->>- P1: return
    P1->>+ P20: uses
    P20-->>- P1: return
    P1->>+ P21: uses
    P21-->>- P1: return
    P1->>+ P22: uses
    P22-->>- P1: return
    P1->>+ P23: calls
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
    P0->>+ P3: uses
    P3-->>- P0: return
    P0->>+ P44: uses
    P44-->>- P0: return
    P0->>+ P45: uses
    P45-->>- P0: return
    P0->>+ P6: uses
    P6-->>- P0: return
    P0->>+ P8: uses
    P8-->>- P0: return
    P0->>+ P7: uses
    P7-->>- P0: return
    P0->>+ P11: uses
    P11-->>- P0: return
    P0->>+ P46: uses
    P46-->>- P0: return
    P0->>+ P47: uses
    P47-->>- P0: return
    P0->>+ P48: uses
    P48-->>- P0: return
    P0->>+ P49: uses
    P49-->>- P0: return
    P0->>+ P50: uses
    P50-->>- P0: return
    P0->>+ P51: uses
    P51-->>- P0: return
    P0->>+ P52: uses
    P52-->>- P0: return
    P0->>+ P53: uses
    P53-->>- P0: return
    P0->>+ P54: uses
    P54-->>- P0: return
    P0->>+ P55: uses
    P55-->>- P0: return
    P0->>+ P56: uses
    P56-->>- P0: return
    P0->>+ P57: uses
    P57-->>- P0: return
    P0->>+ P58: uses
    P58-->>- P0: return
    P0->>+ P59: uses
    P59-->>- P0: return
    P0->>+ P60: uses
    P60-->>- P0: return
    P0->>+ P61: uses
    P61-->>- P0: return
    P0->>+ P62: uses
    P62-->>- P0: return
    P0->>+ P63: uses
    P63-->>- P0: return
    P0->>+ P64: uses
    P64-->>- P0: return
    P0->>+ P65: uses
    P65-->>- P0: return
    P0->>+ P66: uses
    P66-->>- P0: return
    P0->>+ P67: uses
    P67-->>- P0: return
    P0->>+ P68: uses
    P68-->>- P0: return
    P0->>+ P69: uses
    P69-->>- P0: return
    P0->>+ P70: uses
    P70-->>- P0: return
    P0->>+ P71: uses
    P71-->>- P0: return
    P0->>+ P72: uses
    P72-->>- P0: return
    P0->>+ P73: uses
    P73-->>- P0: return
    P0->>+ P74: uses
    P74-->>- P0: return
    P0->>+ P75: uses
    P75-->>- P0: return
```

## Connections by Relation

### contains
- [[database.py]] `EXTRACTED`

### inherits
- [[DeclarativeBase]] `EXTRACTED`

### uses
- [[OrderStatus]] `INFERRED`
- [[PaymentStatus]] `INFERRED`
- [[UserRole]] `INFERRED`
- [[UserStatus]] `INFERRED`
- [[Order]] `INFERRED`
- [[Review]] `INFERRED`
- [[Interaction]] `INFERRED`
- [[OrderItem]] `INFERRED`
- [[UUIDChar]] `INFERRED`
- [[PaymentMethod]] `INFERRED`
- [[CatalogFacts]] `INFERRED`
- [[User]] `INFERRED`
- [[Category]] `INFERRED`
- [[Dish]] `INFERRED`
- [[DishMetadata]] `INFERRED`
- [[Session]] `INFERRED`
- [[OrderDetails]] `INFERRED`
- [[DatasetRating]] `INFERRED`
- [[CartItem]] `INFERRED`
- [[DatasetImport]] `INFERRED`

---

*Part of the graphify knowledge wiki. See [[index]] to navigate.*