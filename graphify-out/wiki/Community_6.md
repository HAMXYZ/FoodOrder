# Community 6

> 29 nodes · cohesion 0.12

## Key Concepts

- [contracts.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L1) (22 connections)
- [Input](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L8) (18 connections)
- **ValueError** (11 connections)
- [main()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/scripts/create_admin.py#L11) (7 connections)
- [Explicit local setup; public registration can never assign admin permissions.](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/scripts/create_admin.py#L1) (5 connections)
- [ChatMessage](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L120) (4 connections)
- [Options](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L81) (4 connections)
- [Register](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L16) (4 connections)
- [Recipient](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L95) (3 connections)
- [validate_email()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py#L22) (2 connections)
- [create_admin.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/scripts/create_admin.py#L1) (2 connections)
- [AdminUserUpdate](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L77) (2 connections)
- [Availability](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L74) (2 connections)
- [CartAdd](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L86) (2 connections)
- [ChatRequest](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L124) (2 connections)
- [Checkout](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L102) (2 connections)
- [DishInput](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L50) (2 connections)
- [Login](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L29) (2 connections)
- [matching()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L24) (2 connections)
- [Password](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L38) (2 connections)
- [phone()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L11) (2 connections)
- [Profile](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L33) (2 connections)
- [Quantity](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L92) (2 connections)
- [Rating](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L111) (2 connections)
- [StatusChange](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L107) (2 connections)
- *... and 4 more nodes in this community*

## Class Diagram

```mermaid
classDiagram
    class AdminUserUpdate {
        +contracts.py()
    }
    class Availability {
        +contracts.py()
    }
    class CartAdd {
        +contracts.py()
    }
    class ChatMessage {
        +contracts.py()
    }
    class ChatRequest {
        +contracts.py()
    }
    class Checkout {
        +contracts.py()
    }
    class DishInput {
        +contracts.py()
    }
    class Input {
        +contracts.py()
    }
    class Login {
        +contracts.py()
    }
    class Options {
        +contracts.py()
    }
    class Password {
        +contracts.py()
    }
    class Profile {
        +contracts.py()
    }
    class Quantity {
        +contracts.py()
    }
    class Rating {
        +contracts.py()
    }
    class Recipient {
        +contracts.py()
    }
    class Register {
        +contracts.py()
    }
    class StatusChange {
        +contracts.py()
    }
    class View {
        +contracts.py()
    }
    Input <|-- AdminUserUpdate
    Input <|-- Availability
    Options <|-- CartAdd
    Input <|-- ChatMessage
    Input <|-- ChatRequest
    Recipient <|-- Checkout
    Input <|-- DishInput
    Register <|-- Input
    Login <|-- Input
    Profile <|-- Input
    Password <|-- Input
    DishInput <|-- Input
    Availability <|-- Input
    AdminUserUpdate <|-- Input
    Options <|-- Input
    Quantity <|-- Input
    Recipient <|-- Input
    StatusChange <|-- Input
    Rating <|-- Input
    View <|-- Input
    ChatMessage <|-- Input
    ChatRequest <|-- Input
    Input <|-- Login
    Input <|-- Options
    CartAdd <|-- Options
    Input <|-- Password
    Input <|-- Profile
    Input <|-- Quantity
    Input <|-- Rating
    Input <|-- Recipient
    Checkout <|-- Recipient
    Input <|-- Register
    Input <|-- StatusChange
    Input <|-- View
```

## Relationships

- [[Community 2]] (1 shared connections)

## Source Files

- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\scripts\create_admin.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/scripts/create_admin.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\schemas\api.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/schemas/api.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\validators\contracts.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\tests\test_backlog.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/tests/test_backlog.py)

## Audit Trail

- EXTRACTED: 86 (73%)
- INFERRED: 32 (27%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [[index]] to navigate.*