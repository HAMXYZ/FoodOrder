# Graph Report - C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien  (2026-11-28)

## Corpus Check
- 64 files · ~903,900 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 562 nodes · 1391 edges · 32 communities detected
- Extraction: 64% EXTRACTED · 36% INFERRED · 0% AMBIGUOUS · INFERRED: 507 edges (avg confidence: 0.64)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- [[_COMMUNITY_Community 0|Community 0]]
- [[_COMMUNITY_Community 1|Community 1]]
- [[_COMMUNITY_Community 2|Community 2]]
- [[_COMMUNITY_Community 3|Community 3]]
- [[_COMMUNITY_Community 4|Community 4]]
- [[_COMMUNITY_Community 5|Community 5]]
- [[_COMMUNITY_Community 6|Community 6]]
- [[_COMMUNITY_Community 7|Community 7]]
- [[_COMMUNITY_Community 8|Community 8]]
- [[_COMMUNITY_Community 9|Community 9]]
- [[_COMMUNITY_Community 10|Community 10]]
- [[_COMMUNITY_Community 11|Community 11]]
- [[_COMMUNITY_Community 12|Community 12]]
- [[_COMMUNITY_Community 13|Community 13]]
- [[_COMMUNITY_Community 14|Community 14]]
- [[_COMMUNITY_Community 15|Community 15]]
- [[_COMMUNITY_Community 16|Community 16]]
- [[_COMMUNITY_Community 17|Community 17]]
- [[_COMMUNITY_Community 18|Community 18]]
- [[_COMMUNITY_Community 19|Community 19]]
- [[_COMMUNITY_Community 20|Community 20]]
- [[_COMMUNITY_Community 21|Community 21]]
- [[_COMMUNITY_Community 22|Community 22]]
- [[_COMMUNITY_Community 23|Community 23]]
- [[_COMMUNITY_Community 24|Community 24]]
- [[_COMMUNITY_Community 25|Community 25]]
- [[_COMMUNITY_Community 26|Community 26]]
- [[_COMMUNITY_Community 27|Community 27]]
- [[_COMMUNITY_Community 28|Community 28]]
- [[_COMMUNITY_Community 29|Community 29]]
- [[_COMMUNITY_Community 30|Community 30]]
- [[_COMMUNITY_Community 31|Community 31]]

## God Nodes (most connected - your core abstractions)
1. `ok()` - 67 edges
2. `Base` - 40 edges
3. `OrderStatus` - 31 edges
4. `add()` - 30 edges
5. `PaymentStatus` - 29 edges
6. `SharedLinUCB` - 28 edges
7. `LinUCBError` - 25 edges
8. `LearningError` - 22 edges
9. `UserRole` - 19 edges
10. `UserStatus` - 19 edges

## Surprising Connections (you probably didn't know these)
- `test_reward_policy_rejects_non_monotone_rewards_and_invalid_windows()` --calls--> `RewardPolicy`  [INFERRED]
  C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\tests\test_linucb_learning.py → C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\services\linucb_learning.py
- `main()` --calls--> `init_db()`  [INFERRED]
  C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\scripts\create_admin.py → C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\core\database.py
- `main()` --calls--> `add()`  [INFERRED]
  C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\scripts\create_admin.py → C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\FE\src\components\food\full-app.tsx
- `main()` --calls--> `User`  [INFERRED]
  C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\scripts\create_admin.py → C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\models\entities.py
- `Explicit local setup; public registration can never assign admin permissions.` --uses--> `User`  [INFERRED]
  C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\scripts\create_admin.py → C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\src\foodorder\models\entities.py

## Communities

### Community 0 - "Community 0"
_Manages authentication and session state alongside product catalog browsing, cart updates, checkout, and admin views._
Cohesion: 0.03
Nodes (73): activeToken, [adminCategories, setAdminCategories], [adminOverview, setAdminOverview], [adminSection, setAdminSection], adminStorageKey, [adminUsers, setAdminUsers], auth(), [authMode, setAuthMode] (+65 more)

### Community 1 - "Community 1"
_Manages dish catalogs, customer accounts, checkout and order completion, reviews, administrative access, and chat-based menu assistance._
Cohesion: 0.06
Nodes (58): category_options(), Stable category IDs; CSV labels preserved in catalog_facts.source_category., cart_dict(), dish_dict(), feature_snapshot(), features(), order_dict(), order_item_decisions() (+50 more)

### Community 2 - "Community 2"

Cohesion: 0.08
Nodes (72): account(), add(), admin(), checkout(), completed(), customer(), dish(), events() (+64 more)

### Community 3 - "Community 3"

Cohesion: 0.1
Nodes (54): Order, OrderItem, Interaction, Review, run(), DecisionContext, _finite(), from_state() (+46 more)

### Community 4 - "Community 4"

Cohesion: 0.09
Nodes (48): Base, apply_catalog_photos(), photo_for(), Local food photographs shared by catalogue, detail, cart and chat DTOs., Upgrade only our old placeholder images; preserve administrator photos., seed_menu(), Base, get_db() (+40 more)

### Community 5 - "Community 5"

Cohesion: 0.11
Nodes (29): API_URL, emptyCart, money(), statuses, amount(), combo_reply(), detail_text(), eligible() (+21 more)

### Community 6 - "Community 6"

Cohesion: 0.12
Nodes (26): validate_email(), AdminUserUpdate, Availability, CartAdd, ChatMessage, ChatRequest, Checkout, DishInput (+18 more)

### Community 7 - "Community 7"

Cohesion: 0.11
Nodes (10): chat(), ChatRequest, ConversationMemory, ConversationRAG, description_score(), dish_name_score(), DocumentLike, get_keywords() (+2 more)

### Community 8 - "Community 8"

Cohesion: 0.13
Nodes (21): check_dataset(), checksum(), read_csv(), training_statistics(), evaluate(), Reproducible, train-only content-ridge evaluation on the supplied holdout., contextual_vector(), fit() (+13 more)

### Community 9 - "Community 9"

Cohesion: 0.45
Nodes (19): DishBase, DishCreate, DishResponse, OrderBase, OrderCreate, OrderItemBase, OrderItemCreate, OrderItemResponse (+11 more)

### Community 10 - "Community 10"

Cohesion: 0.15
Nodes (12): [busy, setBusy], [error, setError], [input, setInput], inputRef, [messages, setMessages], [open, setOpen], pending, prompts (+4 more)

### Community 11 - "Community 11"

Cohesion: 0.25
Nodes (1): Request validation contracts.

### Community 12 - "Community 12"

Cohesion: 0.4
Nodes (4): CATEGORIES, DISH_TOPPINGS, SIZES, TOPPINGS

### Community 13 - "Community 13"
_Handles metadata and viewport settings to control how a web page is rendered and displayed on different devices._
Cohesion: 0.5
Nodes (2): metadata, viewport

### Community 14 - "Community 14"

Cohesion: 0.67
Nodes (1): buttonVariants

### Community 15 - "Community 15"
_Defines the visual styles or themes for buttons across the user interface._
Cohesion: 0.67
Nodes (2): extract_dish_name(), Lấy tên món ở đầu phần 'Thông tin món'.      Ví dụ:      Phở Tái Nạm Thịt bò

### Community 16 - "Community 16"

Cohesion: 1.0
Nodes (1): nextConfig

### Community 17 - "Community 17"
_Defines build‑time and runtime settings for a Next.js application, such as environment variables, routing, and transpilation options._
Cohesion: 1.0
Nodes (1): config

### Community 18 - "Community 18"
_Handles application settings, deployment parameters, and environment-specific configurations._
Cohesion: 1.0
Nodes (0): 

### Community 19 - "Community 19"
_Unable to determine domain due to missing code entities._
Cohesion: 1.0
Nodes (0): 

### Community 20 - "Community 20"
_Unable to determine domain due to missing code entities._
Cohesion: 1.0
Nodes (0): 

### Community 21 - "Community 21"
_Unable to determine domain due to missing code entities._
Cohesion: 1.0
Nodes (0): 

### Community 22 - "Community 22"
_Unable to determine domain due to missing code entities._
Cohesion: 1.0
Nodes (0): 

### Community 23 - "Community 23"
_Unable to determine domain due to missing code entities._
Cohesion: 1.0
Nodes (0): 

### Community 24 - "Community 24"
_Unable to determine domain due to missing code entities._
Cohesion: 1.0
Nodes (0): 

### Community 25 - "Community 25"
_Unable to determine domain due to missing code entities._
Cohesion: 1.0
Nodes (0): 

### Community 26 - "Community 26"
_Unable to determine domain due to missing code entities._
Cohesion: 1.0
Nodes (0): 

### Community 27 - "Community 27"
_Unable to determine domain due to missing code entities._
Cohesion: 1.0
Nodes (0): 

### Community 28 - "Community 28"
_Unable to determine domain due to missing code entities._
Cohesion: 1.0
Nodes (0): 

### Community 29 - "Community 29"
_Unable to determine domain due to missing code entities._
Cohesion: 1.0
Nodes (0): 

### Community 30 - "Community 30"
_Unable to determine domain due to missing code entities._
Cohesion: 1.0
Nodes (0): 

### Community 31 - "Community 31"
_Unable to determine domain due to missing code entities._
Cohesion: 1.0
Nodes (0): 

## Knowledge Gaps
- **94 isolated node(s):** `Reproducible, train-only content-ridge evaluation on the supplied holdout.`, `Explicit local setup of separate demo admin/customer accounts, never at startup.`, `Stable category IDs; CSV labels preserved in catalog_facts.source_category.`, `Grounded Vietnamese menu intents. This module does not simulate a language model`, `Local conversation and dish Q&A grounded in the live catalogue.  No generated in` (+89 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **Thin community `Community 16`** (2 nodes): `next.config.mjs`, `nextConfig`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 17`** (2 nodes): `postcss.config.mjs`, `config`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 18`** (2 nodes): `page.tsx`, `Page()`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 19`** (2 nodes): `page.tsx`, `AdminPage()`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 20`** (2 nodes): `use-overlay.ts`, `useOverlay()`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 21`** (2 nodes): `utils.ts`, `cn()`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 22`** (2 nodes): `rag.py`, `ask_rag()`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 23`** (1 nodes): `fix_models.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 24`** (1 nodes): `_bootstrap.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 25`** (1 nodes): `__init__.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 26`** (1 nodes): `__init__.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 27`** (1 nodes): `conftest.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 28`** (1 nodes): `next-env.d.ts`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 29`** (1 nodes): `app.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 30`** (1 nodes): `count_menu.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.
- **Thin community `Community 31`** (1 nodes): `test_conversation.py`
  Too small to be a meaningful cluster - may be noise or needs more connections extracted.