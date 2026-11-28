# add()

> God node · 30 connections · [C:\Users\SCN\Downloads\FoodOrder_HoanThien_Admin_TroLy_20261029\FoodOrder_HoanThien\BE\tests\test_backlog.py](file:///C:/Users/SCN/Downloads/FoodOrder_HoanThien_Admin_TroLy_20261029/FoodOrder_HoanThien/BE/tests/test_backlog.py#L62)

## Call Trace Diagram

```mermaid
sequenceDiagram
    participant P0 as add()
    participant P1 as dish()
    participant P2 as ok()
    participant P3 as account()
    participant P4 as new_dish()
    participant P5 as completed()
    participant P6 as test_US5_1_reviews_only_owned_completed_purchase()
    participant P7 as test_US5_2_review_average_and_isolation()
    participant P8 as test_US8_3_purchase_completed_only_no_duplicates()
    participant P9 as test_US2_2_exact_detail_and_unavailable()
    participant P10 as test_US3_5_atomic_checkout_and_idempotency()
    participant P11 as test_US4_1_status_and_ownership()
    participant P12 as test_US4_2_history_isolation()
    participant P13 as test_US6_3_availability_rechecked_at_checkout()
    participant P14 as test_US7_3_reject_with_reason()
    participant P15 as test_US8_1_view_record_and_dedup()
    participant P16 as test_US8_2_cart_event_valid_only()
    participant P17 as test_US8_4_rating_feedback_updates_not_duplicates()
    participant P18 as test_US9_5_online_decisions_bind_verified_view_and_cart_feedback()
    participant P19 as test_checkout_price_changes_require_confirmation()
    participant P20 as test_chat_orders_only_belong_to_current_user()
    participant P21 as test_admin_can_shop_and_review_only_own_completed_orders()
    participant P22 as test_US3_1_persistent_cart_and_server_prices()
    participant P23 as test_US3_2_positive_integer_quantity_and_owner()
    participant P24 as test_US3_4_recipient_validation()
    participant P25 as test_US7_1_admin_orders_and_details()
    participant P26 as test_US7_2_confirm_pending_only()
    participant P27 as test_US7_4_complete_only_preparing()
    participant P28 as test_US9_2_scores_sorted_and_user_isolation()
    participant P29 as test_parallel_checkout_cannot_spend_same_cart_twice()
    participant P30 as test_decimal_price_confirmation()
    participant P31 as test_chat_uses_only_current_users_preferences()
    participant P32 as test_csv_standard_portion_and_checkout()
    participant P33 as test_all_valid_stars_update_single_purchase_review()
    participant P34 as test_US2_1_catalogue_has_sold_out()
    participant P35 as test_US2_3_search_name_only()
    participant P36 as test_US3_3_remove_cart_item()
    participant P37 as test_US6_2_atomic_edit()
    participant P38 as test_US9_1_personalized_recommendation_cards()
    participant P39 as test_US9_3_cold_start_and_transition()
    participant P40 as test_US9_4_no_unavailable_recommendations()
    participant P41 as test_data_survives_application_restart()
    participant P42 as test_chat_discards_unknown_model_ids_and_rechecks_availability()
    participant P43 as test_csv_all_25_items_exact_prices_unknown_facts()
    participant P44 as test_new_dish_without_source_ratings_uses_cold_start_fallback()
    participant P45 as test_admin_portal_login_and_customer_edit_permissions()
    participant P46 as admin()
    participant P47 as test_US1_2_login()
    participant P48 as test_US1_3_logout_revokes_old_session()
    participant P49 as test_US6_1_admin_create_and_zero_price()
    participant P50 as test_US9_5_fresh_interactions_update_ranking()
    participant P51 as test_profile_password_revokes_all_sessions()
    participant P52 as test_chat_local_mode_is_explicit_no_api_key()
    participant P53 as test_chat_follow_up_keeps_budget_and_handles_no_results()
    participant P54 as test_chat_never_places_orders_or_makes_allergy_claims()
    participant P55 as test_csv_filters_and_sort()
    participant P56 as test_csv_import_idempotent_preserves_edits()
    participant P57 as test_chat_catalog_questions()
    participant P58 as test_chat_combo_budget_range_and_ingredient()
    participant P59 as test_chat_follow_up_dish_reference_and_price_comparison()
    participant P60 as test_all_csv_dishes_have_local_food_photos()
    participant P61 as test_admin_login_rejects_customer_without_issuing_session()
    participant P62 as test_food_photographs_are_unique_across_available_menu()
    participant P63 as test_sample_ratings_are_aggregates_and_do_not_create_fake_reviews()
    participant P64 as test_expanded_conversation_and_dish_questions()
    participant P65 as test_conversation_followup_and_ambiguous_dish()
    participant P66 as test_chat_knowledge_follows_admin_edits_and_covers_entire_menu()
    participant P67 as test_admin_overview_accounts_categories_and_customer_access()
    participant P68 as import_dataset()
    participant P69 as save_dish()
    participant P70 as seed_menu()
    P0->>+ P1: calls
    P1-->>- P0: return
    P1->>+ P2: calls
    P2-->>- P1: return
    P2->>+ P1: calls
    P1-->>- P2: return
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
    P2->>+ P24: calls
    P24-->>- P2: return
    P2->>+ P25: calls
    P25-->>- P2: return
    P2->>+ P26: calls
    P26-->>- P2: return
    P2->>+ P27: calls
    P27-->>- P2: return
    P2->>+ P28: calls
    P28-->>- P2: return
    P2->>+ P29: calls
    P29-->>- P2: return
    P2->>+ P30: calls
    P30-->>- P2: return
    P2->>+ P31: calls
    P31-->>- P2: return
    P2->>+ P32: calls
    P32-->>- P2: return
    P2->>+ P33: calls
    P33-->>- P2: return
    P2->>+ P34: calls
    P34-->>- P2: return
    P2->>+ P35: calls
    P35-->>- P2: return
    P2->>+ P36: calls
    P36-->>- P2: return
    P2->>+ P37: calls
    P37-->>- P2: return
    P2->>+ P38: calls
    P38-->>- P2: return
    P2->>+ P39: calls
    P39-->>- P2: return
    P2->>+ P40: calls
    P40-->>- P2: return
    P2->>+ P41: calls
    P41-->>- P2: return
    P2->>+ P42: calls
    P42-->>- P2: return
    P2->>+ P43: calls
    P43-->>- P2: return
    P2->>+ P44: calls
    P44-->>- P2: return
    P2->>+ P45: calls
    P45-->>- P2: return
    P2->>+ P46: calls
    P46-->>- P2: return
    P2->>+ P47: calls
    P47-->>- P2: return
    P2->>+ P48: calls
    P48-->>- P2: return
    P2->>+ P49: calls
    P49-->>- P2: return
    P2->>+ P50: calls
    P50-->>- P2: return
    P2->>+ P51: calls
    P51-->>- P2: return
    P2->>+ P52: calls
    P52-->>- P2: return
    P2->>+ P53: calls
    P53-->>- P2: return
    P2->>+ P54: calls
    P54-->>- P2: return
    P2->>+ P55: calls
    P55-->>- P2: return
    P2->>+ P56: calls
    P56-->>- P2: return
    P2->>+ P57: calls
    P57-->>- P2: return
    P2->>+ P58: calls
    P58-->>- P2: return
    P2->>+ P59: calls
    P59-->>- P2: return
    P2->>+ P60: calls
    P60-->>- P2: return
    P2->>+ P61: calls
    P61-->>- P2: return
    P2->>+ P62: calls
    P62-->>- P2: return
    P2->>+ P63: calls
    P63-->>- P2: return
    P2->>+ P64: calls
    P64-->>- P2: return
    P2->>+ P65: calls
    P65-->>- P2: return
    P2->>+ P66: calls
    P66-->>- P2: return
    P2->>+ P67: calls
    P67-->>- P2: return
    P1->>+ P0: calls
    P0-->>- P1: return
    P1->>+ P68: calls
    P68-->>- P1: return
    P1->>+ P69: calls
    P69-->>- P1: return
    P1->>+ P5: calls
    P5-->>- P1: return
    P1->>+ P6: calls
    P6-->>- P1: return
    P1->>+ P70: calls
    P70-->>- P1: return
    P1->>+ P7: calls
    P7-->>- P1: return
    P1->>+ P8: calls
    P8-->>- P1: return
    P1->>+ P10: calls
    P10-->>- P1: return
    P1->>+ P15: calls
    P15-->>- P1: return
    P1->>+ P21: calls
    P21-->>- P1: return
    P1->>+ P22: calls
    P22-->>- P1: return
    P1->>+ P38: calls
    P38-->>- P1: return
    P1->>+ P45: calls
    P45-->>- P1: return
    P0->>+ P5: calls
    P5-->>- P0: return
    P0->>+ P6: calls
    P6-->>- P0: return
    P0->>+ P8: calls
    P8-->>- P0: return
    P0->>+ P9: calls
    P9-->>- P0: return
    P0->>+ P10: calls
    P10-->>- P0: return
    P0->>+ P11: calls
    P11-->>- P0: return
    P0->>+ P12: calls
    P12-->>- P0: return
    P0->>+ P13: calls
    P13-->>- P0: return
    P0->>+ P14: calls
    P14-->>- P0: return
    P0->>+ P16: calls
    P16-->>- P0: return
    P0->>+ P18: calls
    P18-->>- P0: return
    P0->>+ P19: calls
    P19-->>- P0: return
    P0->>+ P20: calls
    P20-->>- P0: return
    P0->>+ P21: calls
    P21-->>- P0: return
    P0->>+ P22: calls
    P22-->>- P0: return
    P0->>+ P23: calls
    P23-->>- P0: return
    P0->>+ P24: calls
    P24-->>- P0: return
    P0->>+ P25: calls
    P25-->>- P0: return
    P0->>+ P26: calls
    P26-->>- P0: return
    P0->>+ P27: calls
    P27-->>- P0: return
    P0->>+ P28: calls
    P28-->>- P0: return
    P0->>+ P29: calls
    P29-->>- P0: return
    P0->>+ P30: calls
    P30-->>- P0: return
    P0->>+ P31: calls
    P31-->>- P0: return
    P0->>+ P32: calls
    P32-->>- P0: return
    P0->>+ P36: calls
    P36-->>- P0: return
    P0->>+ P39: calls
    P39-->>- P0: return
    P0->>+ P41: calls
    P41-->>- P0: return
```

## Connections by Relation

### calls
- [[dish()]] `EXTRACTED`
- [[completed()]] `EXTRACTED`
- [[test_US5_1_reviews_only_owned_completed_purchase()]] `EXTRACTED`
- [[test_US8_3_purchase_completed_only_no_duplicates()]] `EXTRACTED`
- [[test_US2_2_exact_detail_and_unavailable()]] `EXTRACTED`
- [[test_US3_5_atomic_checkout_and_idempotency()]] `EXTRACTED`
- [[test_US4_1_status_and_ownership()]] `EXTRACTED`
- [[test_US4_2_history_isolation()]] `EXTRACTED`
- [[test_US6_3_availability_rechecked_at_checkout()]] `EXTRACTED`
- [[test_US7_3_reject_with_reason()]] `EXTRACTED`
- [[test_US8_2_cart_event_valid_only()]] `EXTRACTED`
- [[test_US9_5_online_decisions_bind_verified_view_and_cart_feedback()]] `EXTRACTED`
- [[test_checkout_price_changes_require_confirmation()]] `EXTRACTED`
- [[test_chat_orders_only_belong_to_current_user()]] `EXTRACTED`
- [[test_admin_can_shop_and_review_only_own_completed_orders()]] `EXTRACTED`
- [[test_US3_1_persistent_cart_and_server_prices()]] `EXTRACTED`
- [[test_US3_2_positive_integer_quantity_and_owner()]] `EXTRACTED`
- [[test_US3_4_recipient_validation()]] `EXTRACTED`
- [[test_US7_1_admin_orders_and_details()]] `EXTRACTED`
- [[test_US7_2_confirm_pending_only()]] `EXTRACTED`

### contains
- [[test_backlog.py]] `EXTRACTED`

---

*Part of the graphify knowledge wiki. See [[index]] to navigate.*