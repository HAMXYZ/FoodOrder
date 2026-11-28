# Community 3

> 75 nodes · cohesion 0.10

## Key Concepts

- [SharedLinUCB](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_core.py#L66) (28 connections)
- [LinUCBError](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_core.py#L16) (25 connections)
- [linucb_learning.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L1) (24 connections)
- [LearningError](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L38) (22 connections)
- [Order](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py#L210) (19 connections)
- [Interaction](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/extended.py#L53) (19 connections)
- [Review](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/extended.py#L42) (19 connections)
- [DecisionContext](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_core.py#L33) (19 connections)
- [OrderItem](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py#L253) (18 connections)
- [run_learning_cycle()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L479) (18 connections)
- [linucb_core.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_core.py#L1) (15 connections)
- [ScoredArm](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_core.py#L53) (15 connections)
- [InvalidFeedback](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L46) (15 connections)
- [LearningStorageError](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L50) (15 connections)
- [RewardPolicy](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L55) (15 connections)
- [bind_interaction()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L368) (14 connections)
- [LearningDisabled](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L42) (14 connections)
- [.update()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_core.py#L179) (13 connections)
- [Verified-feedback attribution and transactional LinUCB model generations.](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L1) (11 connections)
- [Seed generation zero inside the caller's explicit migration transaction.](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L185) (11 connections)
- [Bind a server-created source event to its exact returned recommendation.](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L378) (11 connections)
- [Learning state or feedback violates its configured lineage.](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L39) (11 connections)
- [Online learning is not explicitly enabled.](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L43) (11 connections)
- [Feedback is missing, unverified, misattributed or already claimed.](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L47) (11 connections)
- [Reconcile bound sources and atomically publish one immutable generation.](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py#L485) (11 connections)
- *... and 50 more nodes in this community*

## Class Diagram

```mermaid
classDiagram
    class Order {
        +entities.py()
    }
    class OrderItem {
        +entities.py()
    }
    class Interaction {
        +extended.py()
    }
    class Review {
        +extended.py()
    }
    class DecisionContext {
        +linucb_core.py()
        +.__post_init__()
    }
    class LinUCBError {
        +linucb_core.py()
    }
    class ScoredArm {
        +linucb_core.py()
    }
    class SharedLinUCB {
        +linucb_core.py()
        +.__init__()
        +._vector()
        +.score()
        +.rank()
        +.update()
        +.to_state()
    }
    class InvalidFeedback {
        +linucb_learning.py()
    }
    class LearningDisabled {
        +linucb_learning.py()
    }
    class LearningError {
        +linucb_learning.py()
    }
    class LearningStorageError {
        +linucb_learning.py()
    }
    class RewardPolicy {
        +linucb_learning.py()
        +.__post_init__()
        +.payload()
    }
    Order --> LearningError
    Order --> LearningDisabled
    Order --> InvalidFeedback
    Order --> LearningStorageError
    Order --> RewardPolicy
    OrderItem --> LearningError
    OrderItem --> LearningDisabled
    OrderItem --> InvalidFeedback
    OrderItem --> LearningStorageError
    OrderItem --> RewardPolicy
    Interaction --> LearningError
    Interaction --> LearningDisabled
    Interaction --> InvalidFeedback
    Interaction --> LearningStorageError
    Interaction --> RewardPolicy
    Review --> LearningError
    Review --> LearningDisabled
    Review --> InvalidFeedback
    Review --> LearningStorageError
    Review --> RewardPolicy
    DecisionContext --> LearningError
    DecisionContext --> LearningDisabled
    DecisionContext --> InvalidFeedback
    DecisionContext --> LearningStorageError
    DecisionContext --> RewardPolicy
    LinUCBError --> LearningError
    LinUCBError --> LearningDisabled
    LinUCBError --> InvalidFeedback
    LinUCBError --> LearningStorageError
    LinUCBError --> RewardPolicy
    ScoredArm --> LearningError
    ScoredArm --> LearningDisabled
    ScoredArm --> InvalidFeedback
    ScoredArm --> LearningStorageError
    ScoredArm --> RewardPolicy
    SharedLinUCB --> LearningError
    SharedLinUCB --> LearningDisabled
    SharedLinUCB --> InvalidFeedback
    SharedLinUCB --> LearningStorageError
    SharedLinUCB --> RewardPolicy
    LearningError <|-- InvalidFeedback
    InvalidFeedback --> Order
    InvalidFeedback --> OrderItem
    InvalidFeedback --> Interaction
    InvalidFeedback --> Review
    InvalidFeedback --> DecisionContext
    InvalidFeedback --> LinUCBError
    InvalidFeedback --> ScoredArm
    InvalidFeedback --> SharedLinUCB
    LearningError <|-- LearningDisabled
    LearningDisabled --> Order
    LearningDisabled --> OrderItem
    LearningDisabled --> Interaction
    LearningDisabled --> Review
    LearningDisabled --> DecisionContext
    LearningDisabled --> LinUCBError
    LearningDisabled --> ScoredArm
    LearningDisabled --> SharedLinUCB
    LearningDisabled <|-- LearningError
    InvalidFeedback <|-- LearningError
    LearningStorageError <|-- LearningError
    LearningError --> Order
    LearningError --> OrderItem
    LearningError --> Interaction
    LearningError --> Review
    LearningError --> DecisionContext
    LearningError --> LinUCBError
    LearningError --> ScoredArm
    LearningError --> SharedLinUCB
    LearningError <|-- LearningStorageError
    LearningStorageError --> Order
    LearningStorageError --> OrderItem
    LearningStorageError --> Interaction
    LearningStorageError --> Review
    LearningStorageError --> DecisionContext
    LearningStorageError --> LinUCBError
    LearningStorageError --> ScoredArm
    LearningStorageError --> SharedLinUCB
    RewardPolicy --> Order
    RewardPolicy --> OrderItem
    RewardPolicy --> Interaction
    RewardPolicy --> Review
    RewardPolicy --> DecisionContext
    RewardPolicy --> LinUCBError
    RewardPolicy --> ScoredArm
    RewardPolicy --> SharedLinUCB
```

## Relationships

- [[Community 2]] (5 shared connections)

## Source Files

- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\scripts\learn_linucb.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/scripts/learn_linucb.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\scripts\migrate_linucb_learning.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/scripts/migrate_linucb_learning.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\models\entities.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\models\extended.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/extended.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\services\linucb_core.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_core.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\services\linucb_learning.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/linucb_learning.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\tests\test_linucb_core.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/tests/test_linucb_core.py)

## Audit Trail

- EXTRACTED: 279 (46%)
- INFERRED: 329 (54%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [[index]] to navigate.*