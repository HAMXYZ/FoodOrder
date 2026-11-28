# SharedLinUCB

> God node · 28 connections · [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\services\linucb_core.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_core.py#L66)

## Call Trace Diagram

```mermaid
sequenceDiagram
    participant P0 as SharedLinUCB
    participant P1 as LearningError
    participant P2 as OrderStatus
    participant P3 as Base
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
    participant P30 as PaymentStatus
    participant P31 as LinUCBError
    participant P32 as Order
    participant P33 as Interaction
    participant P34 as Review
    participant P35 as DecisionContext
    participant P36 as run_learning_cycle()
    participant P37 as OrderItem
    participant P38 as ScoredArm
    participant P39 as provision_state()
    participant P40 as log_decisions()
    participant P41 as model_from_bundle()
    participant P42 as canonical_json()
    participant P43 as .__post_init__()
    participant P44 as recommendations()
    participant P45 as test_shared_linucb_scores_and_updates_without_matrix_inverse()
    participant P46 as test_linucb_rejects_mismatched_and_non_finite_contexts()
    participant P47 as test_invalid_update_does_not_change_model_revision()
    participant P48 as test_serving_model_rejects_learning_updates()
    P0->>+ P1: uses
    P1-->>- P0: return
    P1->>+ P2: uses
    P2-->>- P1: return
    P2->>+ P3: uses
    P3-->>- P2: return
    P2->>+ P1: uses
    P1-->>- P2: return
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
    P1->>+ P30: uses
    P30-->>- P1: return
    P1->>+ P0: uses
    P0-->>- P1: return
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
    P1->>+ P36: calls
    P36-->>- P1: return
    P1->>+ P37: uses
    P37-->>- P1: return
    P1->>+ P38: uses
    P38-->>- P1: return
    P1->>+ P39: calls
    P39-->>- P1: return
    P1->>+ P40: calls
    P40-->>- P1: return
    P1->>+ P41: calls
    P41-->>- P1: return
    P1->>+ P42: calls
    P42-->>- P1: return
    P1->>+ P43: calls
    P43-->>- P1: return
    P0->>+ P36: calls
    P36-->>- P0: return
    P0->>+ P4: uses
    P4-->>- P0: return
    P0->>+ P5: uses
    P5-->>- P0: return
    P0->>+ P6: uses
    P6-->>- P0: return
    P0->>+ P44: calls
    P44-->>- P0: return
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
    P0->>+ P39: calls
    P39-->>- P0: return
    P0->>+ P45: calls
    P45-->>- P0: return
    P0->>+ P46: calls
    P46-->>- P0: return
    P0->>+ P47: calls
    P47-->>- P0: return
    P0->>+ P48: calls
    P48-->>- P0: return
```

## Connections by Relation

### calls
- [[run_learning_cycle()]] `INFERRED`
- [[recommendations()]] `INFERRED`
- [[provision_state()]] `INFERRED`
- [[test_shared_linucb_scores_and_updates_without_matrix_inverse()]] `INFERRED`
- [[test_linucb_rejects_mismatched_and_non_finite_contexts()]] `INFERRED`
- [[test_invalid_update_does_not_change_model_revision()]] `INFERRED`
- [[test_serving_model_rejects_learning_updates()]] `INFERRED`

### contains
- [[linucb_core.py]] `EXTRACTED`

### method
- [[.update()]] `EXTRACTED`
- [[.score()]] `EXTRACTED`
- [[.__init__()]] `EXTRACTED`
- [[._vector()]] `EXTRACTED`
- [[.rank()]] `EXTRACTED`
- [[.to_state()]] `EXTRACTED`

### rationale_for
- [[Shared A/b LinUCB model using Cholesky solves rather than inversion.]] `EXTRACTED`

### uses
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

---

*Part of the graphify knowledge wiki. See [[index]] to navigate.*