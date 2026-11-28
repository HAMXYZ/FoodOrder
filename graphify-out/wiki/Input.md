# Input

> God node · 18 connections · [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\validators\contracts.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/validators/contracts.py#L8)

## Call Trace Diagram

```mermaid
sequenceDiagram
    participant P0 as Input
    participant P1 as main()
    participant P2 as str
    participant P3 as import_dataset()
    participant P4 as dish_dict()
    participant P5 as cart_dict()
    participant P6 as add_cart()
    participant P7 as checkout()
    participant P8 as issue_login()
    participant P9 as user_dict()
    participant P10 as order_dict()
    participant P11 as recommendations()
    participant P12 as change_status()
    participant P13 as rate()
    participant P14 as test_US5_1_reviews_only_owned_completed_purchase()
    participant P15 as register()
    participant P16 as test_US2_2_exact_detail_and_unavailable()
    participant P17 as sample_rating()
    participant P18 as reviews()
    participant P19 as test_empty_catalogue_is_valid_response()
    participant P20 as .process_bind_param()
    participant P21 as .process_result_value()
    participant P22 as main()
    participant P23 as sync_vectors()
    participant P24 as add()
    participant P25 as User
    participant P26 as Register
    participant P27 as init_db()
    P0->>+ P1: calls
    P1-->>- P0: return
    P1->>+ P2: calls
    P2-->>- P1: return
    P2->>+ P3: calls
    P3-->>- P2: return
    P2->>+ P4: calls
    P4-->>- P2: return
    P2->>+ P5: calls
    P5-->>- P2: return
    P2->>+ P6: calls
    P6-->>- P2: return
    P2->>+ P7: calls
    P7-->>- P2: return
    P2->>+ P8: calls
    P8-->>- P2: return
    P2->>+ P9: calls
    P9-->>- P2: return
    P2->>+ P10: calls
    P10-->>- P2: return
    P2->>+ P11: calls
    P11-->>- P2: return
    P2->>+ P1: calls
    P1-->>- P2: return
    P2->>+ P12: calls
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
    P2->>+ P18: calls
    P18-->>- P2: return
    P2->>+ P19: calls
    P19-->>- P2: return
    P2->>+ P20: calls
    P20-->>- P2: return
    P2->>+ P21: calls
    P21-->>- P2: return
    P2->>+ P22: calls
    P22-->>- P2: return
    P2->>+ P23: calls
    P23-->>- P2: return
    P1->>+ P0: calls
    P0-->>- P1: return
    P1->>+ P24: calls
    P24-->>- P1: return
    P1->>+ P25: calls
    P25-->>- P1: return
    P1->>+ P26: calls
    P26-->>- P1: return
    P1->>+ P27: calls
    P27-->>- P1: return
```

## Connections by Relation

### calls
- [[main()]] `INFERRED`

### contains
- [[contracts.py]] `EXTRACTED`

### inherits
- [[BaseModel]] `EXTRACTED`
- [[Register]] `EXTRACTED`
- [[Options]] `EXTRACTED`
- [[ChatMessage]] `EXTRACTED`
- [[Recipient]] `EXTRACTED`
- [[Login]] `EXTRACTED`
- [[Profile]] `EXTRACTED`
- [[Password]] `EXTRACTED`
- [[DishInput]] `EXTRACTED`
- [[Availability]] `EXTRACTED`
- [[AdminUserUpdate]] `EXTRACTED`
- [[Quantity]] `EXTRACTED`
- [[StatusChange]] `EXTRACTED`
- [[Rating]] `EXTRACTED`
- [[View]] `EXTRACTED`
- [[ChatRequest]] `EXTRACTED`

---

*Part of the graphify knowledge wiki. See [[index]] to navigate.*