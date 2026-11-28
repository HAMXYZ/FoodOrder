# LearningError

> God node · 22 connections · [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\services\linucb_learning.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L38)

## Call Trace Diagram

```mermaid
sequenceDiagram
    participant P0 as LearningError
    participant P1 as OrderStatus
    participant P2 as Base
    participant P3 as PaymentStatus
    participant P4 as UserRole
    participant P5 as UserStatus
    participant P6 as Order
    participant P7 as Review
    participant P8 as Interaction
    participant P9 as OrderItem
    participant P10 as UUIDChar
    participant P11 as PaymentMethod
    participant P12 as CatalogFacts
    participant P13 as User
    participant P14 as Category
    participant P15 as Dish
    participant P16 as DishMetadata
    participant P17 as Session
    participant P18 as OrderDetails
    participant P19 as DatasetRating
    participant P20 as CartItem
    participant P21 as DatasetImport
    participant P22 as UserRole
    participant P23 as UserStatus
    participant P24 as OrderStatus
    participant P25 as PaymentMethod
    participant P26 as PaymentStatus
    participant P27 as User
    participant P28 as UserAddress
    participant P29 as Category
    participant P30 as Dish
    participant P31 as DishOption
    participant P32 as DishOptionItem
    participant P33 as Order
    participant P34 as OrderItem
    participant P35 as UserAddress
    participant P36 as DishOption
    participant P37 as DishOptionItem
    participant P38 as Additive schema: existing tables and records are preserved by create_all.
    participant P39 as Store UUID values as CHAR(36) for MySQL.
    participant P40 as InvalidFeedback
    participant P41 as LearningStorageError
    participant P42 as RewardPolicy
    participant P43 as LearningDisabled
    participant P44 as Acceptance scenarios use an isolated SQLite file, never the user's database.
    participant P45 as change_status()
    participant P46 as Verified-feedback attribution and transactional LinUCB model generations.
    participant P47 as Learning state or feedback violates its configured lineage.
    participant P48 as Online learning is not explicitly enabled.
    participant P49 as Feedback is missing, unverified, misattributed or already claimed.
    participant P50 as The persisted serving model or learning transaction is unavailable.
    participant P51 as Seed generation zero inside the caller's explicit migration transaction.
    participant P52 as Bind a server-created source event to its exact returned recommendation.
    participant P53 as Reconcile bound sources and atomically publish one immutable generation.
    participant P54 as UserBase
    participant P55 as DishBase
    participant P56 as OrderBase
    participant P57 as OrderItemBase
    participant P58 as UserCreate
    participant P59 as UserResponse
    participant P60 as DishCreate
    participant P61 as DishResponse
    participant P62 as OrderCreate
    participant P63 as OrderResponse
    participant P64 as OrderItemCreate
    participant P65 as OrderItemResponse
    participant P66 as SharedLinUCB
    participant P67 as LinUCBError
    participant P68 as DecisionContext
    participant P69 as run_learning_cycle()
    participant P70 as ScoredArm
    participant P71 as provision_state()
    participant P72 as log_decisions()
    participant P73 as model_from_bundle()
    participant P74 as canonical_json()
    participant P75 as .__post_init__()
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
    P2->>+ P30: uses
    P30-->>- P2: return
    P2->>+ P31: uses
    P31-->>- P2: return
    P2->>+ P32: uses
    P32-->>- P2: return
    P2->>+ P33: uses
    P33-->>- P2: return
    P2->>+ P34: uses
    P34-->>- P2: return
    P2->>+ P35: uses
    P35-->>- P2: return
    P2->>+ P36: uses
    P36-->>- P2: return
    P2->>+ P37: uses
    P37-->>- P2: return
    P2->>+ P38: uses
    P38-->>- P2: return
    P2->>+ P39: uses
    P39-->>- P2: return
    P1->>+ P0: uses
    P0-->>- P1: return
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
    P1->>+ P45: calls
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
    P0->>+ P66: uses
    P66-->>- P0: return
    P0->>+ P67: uses
    P67-->>- P0: return
    P0->>+ P6: uses
    P6-->>- P0: return
    P0->>+ P8: uses
    P8-->>- P0: return
    P0->>+ P7: uses
    P7-->>- P0: return
    P0->>+ P68: uses
    P68-->>- P0: return
    P0->>+ P69: calls
    P69-->>- P0: return
    P0->>+ P9: uses
    P9-->>- P0: return
    P0->>+ P70: uses
    P70-->>- P0: return
    P0->>+ P71: calls
    P71-->>- P0: return
    P0->>+ P72: calls
    P72-->>- P0: return
    P0->>+ P73: calls
    P73-->>- P0: return
    P0->>+ P74: calls
    P74-->>- P0: return
    P0->>+ P75: calls
    P75-->>- P0: return
```

## Connections by Relation

### calls
- [[run_learning_cycle()]] `EXTRACTED`
- [[provision_state()]] `EXTRACTED`
- [[log_decisions()]] `EXTRACTED`
- [[model_from_bundle()]] `EXTRACTED`
- [[canonical_json()]] `EXTRACTED`
- [[.__post_init__()]] `EXTRACTED`

### contains
- [[linucb_learning.py]] `EXTRACTED`

### inherits
- [[InvalidFeedback]] `EXTRACTED`
- [[LearningStorageError]] `EXTRACTED`
- [[LearningDisabled]] `EXTRACTED`
- [[RuntimeError]] `EXTRACTED`

### rationale_for
- [[Learning state or feedback violates its configured lineage.]] `EXTRACTED`

### uses
- [[OrderStatus]] `INFERRED`
- [[PaymentStatus]] `INFERRED`
- [[SharedLinUCB]] `INFERRED`
- [[LinUCBError]] `INFERRED`
- [[Order]] `INFERRED`
- [[Interaction]] `INFERRED`
- [[Review]] `INFERRED`
- [[DecisionContext]] `INFERRED`
- [[OrderItem]] `INFERRED`
- [[ScoredArm]] `INFERRED`

---

*Part of the graphify knowledge wiki. See [[index]] to navigate.*