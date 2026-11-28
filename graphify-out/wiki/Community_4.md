# Community 4

> 57 nodes · cohesion 0.09

## Key Concepts

- [Base](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/core/database.py#L14) (40 connections)
- **Base** (25 connections)
- [UUIDChar](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py#L14) (17 connections)
- [entities.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py#L1) (15 connections)
- [models_backup.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/legacy/models_backup.py#L1) (14 connections)
- [import_dataset()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/dataset_loader.py#L62) (14 connections)
- [Acceptance scenarios use an isolated SQLite file, never the user's database.](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/tests/test_backlog.py#L1) (14 connections)
- **Enum** (12 connections)
- [extended.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/extended.py#L1) (10 connections)
- [CatalogFacts](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/extended.py#L65) (9 connections)
- [Category](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py#L122) (8 connections)
- [Dish](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py#L137) (8 connections)
- [User](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py#L65) (8 connections)
- [seed_menu()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/commerce.py#L37) (7 connections)
- [DishMetadata](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/extended.py#L16) (7 connections)
- [DatasetRating](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/extended.py#L73) (6 connections)
- [OrderDetails](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/extended.py#L32) (6 connections)
- [Session](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/extended.py#L10) (6 connections)
- [database.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/core/database.py#L1) (5 connections)
- [CartItem](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/extended.py#L22) (5 connections)
- [DatasetImport](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/extended.py#L84) (5 connections)
- [lifespan()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/api/main.py#L97) (5 connections)
- [apply_catalog_photos()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/catalog_photos.py#L19) (4 connections)
- [init_db()](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/core/database.py#L24) (4 connections)
- [Additive online-learning tables, deliberately excluded from Base.metadata.](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/linucb_learning_store.py#L1) (4 connections)
- *... and 32 more nodes in this community*

## Class Diagram

```mermaid
classDiagram
    class Base {
        +database.py()
    }
    class Category {
        +entities.py()
    }
    class Dish {
        +entities.py()
    }
    class DishOption {
        +entities.py()
    }
    class DishOptionItem {
        +entities.py()
    }
    class User {
        +entities.py()
    }
    class UserAddress {
        +entities.py()
    }
    class UUIDChar {
        +entities.py()
        +.process_bind_param()
        +.process_result_value()
    }
    class CartItem {
        +extended.py()
    }
    class CatalogFacts {
        +extended.py()
    }
    class DatasetImport {
        +extended.py()
    }
    class DatasetRating {
        +extended.py()
    }
    class DishMetadata {
        +extended.py()
    }
    class OrderDetails {
        +extended.py()
    }
    class Session {
        +extended.py()
    }
    class Category {
        +models_backup.py()
    }
    class Dish {
        +models_backup.py()
    }
    class DishOption {
        +models_backup.py()
    }
    class DishOptionItem {
        +models_backup.py()
    }
    class Order {
        +models_backup.py()
    }
    class OrderItem {
        +models_backup.py()
    }
    class OrderStatus {
        +models_backup.py()
    }
    class PaymentMethod {
        +models_backup.py()
    }
    class PaymentStatus {
        +models_backup.py()
    }
    class User {
        +models_backup.py()
    }
    class UserAddress {
        +models_backup.py()
    }
    class UserRole {
        +models_backup.py()
    }
    class UserStatus {
        +models_backup.py()
    }
    Base --> UserRole
    Base --> UserStatus
    Base --> OrderStatus
    Base --> PaymentMethod
    Base --> PaymentStatus
    Base --> User
    Base --> UserAddress
    Base --> Category
    Base --> Dish
    Base --> DishOption
    Base --> DishOptionItem
    Base --> Order
    Base --> OrderItem
    Base --> UUIDChar
    Base --> User
    Base --> UserAddress
    Base --> Category
    Base --> Dish
    Base --> DishOption
    Base --> DishOptionItem
    Base --> Session
    Base --> DishMetadata
    Base --> CartItem
    Base --> OrderDetails
    Base --> CatalogFacts
    Base --> DatasetRating
    Base --> DatasetImport
    Category --> Base
    Dish --> Base
    DishOption --> Base
    DishOptionItem --> Base
    User --> Base
    UserAddress --> Base
    UUIDChar --> Base
    UUIDChar --> Session
    UUIDChar --> DishMetadata
    UUIDChar --> CartItem
    UUIDChar --> OrderDetails
    UUIDChar --> CatalogFacts
    UUIDChar --> DatasetRating
    UUIDChar --> DatasetImport
    CartItem --> Base
    CartItem --> UUIDChar
    CatalogFacts --> Base
    CatalogFacts --> UUIDChar
    DatasetImport --> Base
    DatasetImport --> UUIDChar
    DatasetRating --> Base
    DatasetRating --> UUIDChar
    DishMetadata --> Base
    DishMetadata --> UUIDChar
    OrderDetails --> Base
    OrderDetails --> UUIDChar
    Session --> Base
    Session --> UUIDChar
    Category --> Base
    Dish --> Base
    DishOption --> Base
    DishOptionItem --> Base
    Order --> Base
    OrderItem --> Base
    OrderStatus --> Base
    PaymentMethod --> Base
    PaymentStatus --> Base
    User --> Base
    UserAddress --> Base
    UserRole --> Base
    UserStatus --> Base
```

## Relationships

- [[Community 2]] (17 shared connections)
- [[Community 6]] (1 shared connections)

## Source Files

- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\legacy\models_backup.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/legacy/models_backup.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\scripts\init_database.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/scripts/init_database.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\api\main.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/api/main.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\core\database.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/core/database.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\models\entities.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/entities.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\models\extended.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/extended.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\models\linucb_learning_store.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/models/linucb_learning_store.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\services\catalog_photos.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/catalog_photos.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\services\commerce.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/commerce.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\services\dataset_loader.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/dataset_loader.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\tests\test_backlog.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/tests/test_backlog.py)
- [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\FE\src\components\food\full-app.tsx](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/FE/src/components/food/full-app.tsx)

## Audit Trail

- EXTRACTED: 175 (51%)
- INFERRED: 171 (49%)
- AMBIGUOUS: 0 (0%)

---

*Part of the graphify knowledge wiki. See [[index]] to navigate.*