# chat()

> God node · 18 connections · [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\services\chat.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/src/foodorder/services/chat.py#L94)

## Call Trace Diagram

```mermaid
sequenceDiagram
    participant P0 as chat()
    participant P1 as normalize()
    participant P2 as recommendations()
    participant P3 as str
    participant P4 as dish_dict()
    participant P5 as training_statistics()
    participant P6 as features()
    participant P7 as suggest()
    participant P8 as Category
    participant P9 as Base
    participant P10 as import_dataset()
    participant P11 as save_dish()
    participant P12 as seed_menu()
    participant P13 as normalize_text()
    participant P14 as faq()
    participant P15 as preferences()
    participant P16 as combo_reply()
    participant P17 as dish_answer()
    participant P18 as own_orders_reply()
    participant P19 as is_dish_question()
    participant P20 as dishes()
    participant P21 as named_dishes()
    participant P22 as conversation_reply()
    participant P23 as test_US2_3_search_name_only()
    participant P24 as settings()
    participant P25 as provider_reply()
    participant P26 as money()
    participant P27 as ordered()
    participant P28 as eligible()
    P0->>+ P1: calls
    P1-->>- P0: return
    P1->>+ P0: calls
    P0-->>- P1: return
    P1->>+ P2: calls
    P2-->>- P1: return
    P2->>+ P3: calls
    P3-->>- P2: return
    P2->>+ P0: calls
    P0-->>- P2: return
    P2->>+ P1: calls
    P1-->>- P2: return
    P2->>+ P4: calls
    P4-->>- P2: return
    P2->>+ P5: calls
    P5-->>- P2: return
    P2->>+ P6: calls
    P6-->>- P2: return
    P2->>+ P7: calls
    P7-->>- P2: return
    P1->>+ P8: calls
    P8-->>- P1: return
    P8->>+ P9: uses
    P9-->>- P8: return
    P8->>+ P1: calls
    P1-->>- P8: return
    P8->>+ P10: calls
    P10-->>- P8: return
    P8->>+ P11: calls
    P11-->>- P8: return
    P8->>+ P12: calls
    P12-->>- P8: return
    P8->>+ P13: calls
    P13-->>- P8: return
    P1->>+ P13: calls
    P13-->>- P1: return
    P1->>+ P14: calls
    P14-->>- P1: return
    P1->>+ P15: calls
    P15-->>- P1: return
    P1->>+ P16: calls
    P16-->>- P1: return
    P1->>+ P17: calls
    P17-->>- P1: return
    P1->>+ P18: calls
    P18-->>- P1: return
    P1->>+ P19: calls
    P19-->>- P1: return
    P1->>+ P20: calls
    P20-->>- P1: return
    P1->>+ P21: calls
    P21-->>- P1: return
    P1->>+ P22: calls
    P22-->>- P1: return
    P1->>+ P23: calls
    P23-->>- P1: return
    P0->>+ P4: calls
    P4-->>- P0: return
    P0->>+ P2: calls
    P2-->>- P0: return
    P0->>+ P5: calls
    P5-->>- P0: return
    P0->>+ P14: calls
    P14-->>- P0: return
    P0->>+ P15: calls
    P15-->>- P0: return
    P0->>+ P17: calls
    P17-->>- P0: return
    P0->>+ P16: calls
    P16-->>- P0: return
    P0->>+ P24: calls
    P24-->>- P0: return
    P0->>+ P18: calls
    P18-->>- P0: return
    P0->>+ P25: calls
    P25-->>- P0: return
    P0->>+ P19: calls
    P19-->>- P0: return
    P0->>+ P21: calls
    P21-->>- P0: return
    P0->>+ P22: calls
    P22-->>- P0: return
    P0->>+ P26: calls
    P26-->>- P0: return
    P0->>+ P27: calls
    P27-->>- P0: return
    P0->>+ P28: calls
    P28-->>- P0: return
```

## Connections by Relation

### calls
- [[normalize()]] `INFERRED`
- [[dish_dict()]] `INFERRED`
- [[recommendations()]] `INFERRED`
- [[training_statistics()]] `INFERRED`
- [[faq()]] `INFERRED`
- [[preferences()]] `INFERRED`
- [[dish_answer()]] `INFERRED`
- [[combo_reply()]] `INFERRED`
- [[settings()]] `EXTRACTED`
- [[own_orders_reply()]] `EXTRACTED`
- [[provider_reply()]] `EXTRACTED`
- [[is_dish_question()]] `INFERRED`
- [[named_dishes()]] `INFERRED`
- [[conversation_reply()]] `INFERRED`
- [[money()]] `INFERRED`
- [[ordered()]] `INFERRED`
- [[eligible()]] `INFERRED`

### contains
- [[chat.py]] `EXTRACTED`

---

*Part of the graphify knowledge wiki. See [[index]] to navigate.*