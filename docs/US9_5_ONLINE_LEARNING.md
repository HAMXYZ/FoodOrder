# US9.5 – Cập nhật shared LinUCB từ phản hồi được xác minh

Ngày nghiệm thu: 2026-11-27. Nhánh `feature/linucb-restart`, HEAD đầu nhiệm vụ
`59611b0`. **PARTIAL tổng thể**: vòng lặp có persistence/transaction/API/learner/
serving đã chạy trên database cô lập; chưa bật production, chưa chạy migration
hoặc learner trên `foodorder_dev`. Chưa nghiệm thu concurrency MariaDB thật.

## Kiến trúc được chọn

```text
GET recommendations (JWT)
  → đọc model serving hiện hành
  → US9.4 + US9.3 + shared LinUCB 28 chiều
  → lưu decision context gốc nếu opt-in → trả decision_id cùng món
  → khách chủ động xem/thêm giỏ → US8.1/8.2 ghi event như trước
  → POST recommendations/attributions (JWT, chỉ decision_id + event_id)
  → xác minh nguồn/owner/dish/time → lưu binding duy nhất

Worker riêng (explicit enable)
  → khóa singleton trong database
  → đọc lại mọi nguồn đã liên kết + nghiệp vụ order/review
  → hợp nhất một đóng góp hiện tại cho mỗi decision
  → replay bằng primitive update mục đích learner
  → commit bundle serving + ledger + con trỏ generation trong cùng transaction
  → request recommendation tiếp theo đọc generation mới
  → tùy chọn export checkpoint bất biến sau commit
```

Không gọi learner trong GET. GET chỉ ghi decision nếu feature được bật; decision
là **kết quả đã tính**, không phải bằng chứng món đã hiển thị, không phải positive
interaction. Không thêm impression giả hoặc tự phát view. Không cần endpoint
impression để học theo policy này: chỉ nguồn hành vi đã lưu và được liên kết rõ
ràng mới được xét, mặc định view không đóng góp quan sát.

## Reward policy bảo thủ, có phiên bản

`RewardPolicy`, mặc định `conservative-v1`, là cấu hình backend, không nhận từ HTTP.

| Nguồn | Reward mặc định | Cửa sổ attribution từ decision | Ý nghĩa |
|---|---:|---:|---|
| view | 0, **bỏ qua update A/b** | 30 phút | Quan tâm yếu, không chứng minh thích món |
| add_to_cart | 0.15 | 24 giờ | Lựa chọn sơ bộ, không phải mua |
| purchase | 0.60 | 7 ngày | Order completed + paid, nguồn dòng hàng khớp |
| rating 1/2/3/4/5 | -0.50 / -0.25 / 0 / 0.50 / 1.00 | 30 ngày cho liên kết nguồn ban đầu | Phản hồi sao đã được xác minh |

Rating 3 sao bằng 0 **vẫn là một quan sát**: cập nhật A, không tăng b. Khác với
view mặc định bị bỏ qua. Khi cấu hình view > 0, giới hạn tối đa 0.05. Cart phải
nhỏ hơn purchase; purchase <= 1; rating hữu hạn trong [-1,1], đơn điệu, đủ 5 mức.
Các cửa sổ là số nguyên dương không quá 30 ngày. Bool/NaN/Infinity bị từ chối.
Đây là đề xuất khởi đầu bảo thủ, chưa tối ưu bằng dữ liệu thực nghiệm.

Policy JSON được lưu khi provision lineage. Worker/logging/binding phải khớp đúng
cấu hình đã lưu, không chỉ cùng tên version. Đổi policy cần quy trình rebuild/
migration được duyệt; không âm thầm trộn reward của nhiều policy.

## Decision snapshot và attribution

Blueprint độc lập `linucb_learning_store.metadata`, không nằm trong Base.metadata
hoặc init_database/startup. Bốn bảng mới chỉ được tạo trong test cô lập:

| Bảng | Nội dung |
|---|---|
| linucb_decisions | UUID decision, user/dish FK, context JSON gốc, schema_id, model_revision, digest model, thời gian server, policy version |
| linucb_feedback_bindings | source_key SHA256 làm PK, decision FK, loại event/rating, namespace, source ID, thời gian liên kết |
| linucb_learning_generations | Generation PK, bundle US9.2, ledger, digest ledger, thời gian publish |
| linucb_learning_config | Singleton id=1, generation FK hiện hành, policy JSON |

Model digest xác định chính xác state dù hai generation có cùng model_revision.
Ledger lưu source/revision/trạng thái eligible hoặc ineligible, reward và cờ applied
cho từng decision. Binding chưa có trong ledger hiện hành là pending; không cần
đổi/xóa event US8.*. Model revision đếm các update khi dựng snapshot hiện tại,
có thể giảm khi nguồn bị vô hiệu hóa; **generation** mới là phiên bản publish tăng
đơn điệu. Không dùng riêng model_revision làm khóa chống trùng.

Context được lấy từ ScoredArm đã thực sự rank, không tái encode sau feedback.
History/giá/nutrition thay đổi về sau không thay snapshot đã lưu. Snapshot không
được gửi ra frontend, không nhận reward/context/user_id từ client. Chỉ log các
món còn trong response sau bước đọc thông tin hiển thị cuối của US9.1.

`POST /api/recommendations/attributions`:

```json
{"decision_id":"UUID quyết định đã cấp", "event_id":"UUID sự kiện đã lưu"}
```

Owner lấy từ JWT hiện có, cần CUSTOMER active. Backend đối chiếu decision owner,
source event owner, dish và thời gian. Source không tồn tại, khác chủ, khác món,
trước decision, tương lai, hết cửa sổ hoặc đã gắn decision khác bị từ chối. Extra
fields (reward/context/user_id) trả 422. Thiếu/sai JWT trả 401. Không có endpoint
public ghi purchase/rating hoặc cập nhật mô hình. Public attribution chỉ nhận
view/cart; purchase cần caller nội bộ `allow_purchase=True` và nguồn hợp lệ.

Frontend giữ decision_id như metadata của Food, kể cả qua tải lại chi tiết món.
Sau khi US8.1/US8.2 trả thành công mới gửi attribution. Retry attribution dùng cùng
cặp ID, không gọi lại thao tác giỏ hoặc tạo event mới. Lỗi attribution không làm
hỏng giỏ và không giả là đã học. Đây là best-effort delivery với hai lần thử, chưa
có durable client outbox: nếu hết retry, event có thể chưa được liên kết và sẽ
không được học. Không đoán decision từ món gần nhất để lấp khoảng trống đó.

US8.2 hiện vẫn là xác nhận hành động giỏ local do frontend báo; backend xác minh
identity/dish/event nhưng không chứng minh một server cart đã thay đổi. Vì vậy
cart là tín hiệu yếu và production learning vẫn tắt mặc định. UUID và JWT không
biến self-report thành bằng chứng mua hàng.

## Xác minh và hợp nhất nguồn

Mỗi cycle đọc lại nguồn, không chỉ tin nội dung binding:

- View/cart: bảng UserInteraction thật, đúng owner/dish/type/time, không tạo thêm.
- Purchase: join Order/OrderItem, kiểm tra owner/dish/order/item/quantity > 0 khớp
  event, trạng thái COMPLETED và PAID. COD vừa đặt không được học.
- Rating: dùng `current_rating_signals()` của US8.4 cùng RatingSourceAdapter tin
  cậy. Service này xác minh review published, phiên bản hiện hành, owner và nguồn
  completed+paid. Không có adapter production US5.1 thì không học rating.
- Nếu đã có binding rating nhưng không có adapter/namespace tương ứng hoặc DB đọc
  lỗi, cycle thất bại và rollback; không coi đó là namespace rỗng hợp lệ.

Một event/review source key chỉ thuộc một decision. Trong cùng decision, ưu tiên
rating hiện hành > purchase > cart > view; nếu có nhiều nguồn cùng cấp, source_key
quyết định thứ tự ổn định. Không cộng view → cart → purchase thành ba xxᵀ.
Rating mới của cùng source thay phiên bản trước, kể cả edit sau cửa sổ attribution
ban đầu. Rating bị ẩn/không còn hợp lệ hoặc purchase không còn eligible sẽ bị loại
khỏi đóng góp hiện tại; nguồn hợp lệ thấp hơn có thể được dùng thay thế.

## Công thức và phân tách learner/serving

Thêm purpose `learner` vào primitive US9.2; giữ nguyên công thức, vector 28 chiều,
Cholesky, finite/schema validation và định dạng checkpoint. Purpose serving vẫn
cấm update. `update_simulation()` được giới hạn chỉ simulation; consumer không
gọi phương thức đó.

Worker rebuild từ prior của lineage (A=I, b=0, alpha=lambda=1). Với mỗi decision có
đóng góp hiện hành hợp lệ, theo thứ tự ID xác định:

```text
A <- A + x x^T
b <- b + reward * x
```

Một decision chỉ gọi update một lần trong lần rebuild. Đây là reconciliation sau
phản hồi mới, có persistence và publish thật, không chỉ chạy demo toán học. Rebuild
được chọn để sửa/xóa hiệu lực rating an toàn, không cần phép trừ A dễ làm sai SPD.
Chi phí hiện tại tăng theo toàn bộ bindings; phù hợp tập dữ liệu đồ án, chưa phải
thiết kế streaming tối ưu cho lượng sự kiện lớn. Không tự nối một checkpoint cũ
không có ledger vào lineage mới để tránh học lặp không truy vết được.

## Atomicity, concurrency và khôi phục

Mọi writer decision/binding/learner khóa cùng singleton bằng UPDATE no-op rồi
SELECT FOR UPDATE. Đây là khóa database, không phải khóa Python. SQLite dùng write
lock database; MariaDB dùng InnoDB row lock. Worker còn CAS generation trước khi
publish. Source purchase/review được đọc theo cơ chế khóa nghiệp vụ của service.

Bundle model + ledger + con trỏ generation commit cùng transaction:

- Lỗi trước commit, kể cả sau INSERT generation: rollback cả model và tiến độ.
- Mất response sau commit: retry từ DB, digest ledger giống nhau → không update lại.
- Hai process cùng cycle: process sau đọc state đã commit, trả cùng generation.
- Thay đổi reward hoặc revision: generation mới, giữ lịch sử generation cũ.
- Reconciliation kiểm tra cả bundle đã lưu so với bundle replay khi ledger không
  đổi; không chấp nhận checkpoint bị sai lệch âm thầm.

Database là nguồn khôi phục chính. `export_generation()` xuất bundle serving chuẩn
US9.2 bằng save_checkpoint, tên gồm generation và digest, create-if-absent, không
đè file. Không có user_id/decision_id/event IDs trong file model. Nếu xuất file lỗi
sau commit, model DB vẫn dùng được; retry chỉ xuất lại artifact, không học lần nữa.
Không có dual-write “đánh dấu event xong nhưng checkpoint chưa cập nhật”.

Checkpoint riêng lẻ không chứa ledger nên **không đủ để resume consumer**. Cần
backup/restore DB state + ledger hoặc quy trình rebuild lineage rõ ràng. Không
xóa lịch sử nguồn/decision trước khi có retention policy. Không tự sửa artifact
cũ, không import checkpoint do client gửi.

## Tích hợp và điều kiện kích hoạt

Mặc định `FOODORDER_ONLINE_LEARNING` không bằng `1`: hành vi US9.1 cũ giữ nguyên,
không đọc/ghi bảng học, không log decision, không chạy learner. Không sửa .env.

Khi operator chủ động opt-in sau provision đúng schema:

- GET đọc bundle hiện hành từ DB thay cache checkpoint đường dẫn; request tiếp
  theo thấy generation mới. Tái sử dụng US9.3/US9.4 không đổi thuật toán lọc/rank.
- GET log decision, trả decision_id tùy chọn; không chạy cycle hay ghi positive event.
- Worker phải được gọi riêng, không có background task trong web startup.
- `learn_linucb.py --enable` chỉ chấp nhận database tên `foodorder_test_us95_*`;
  migration cũng từ chối foodorder_dev. Không có lệnh rollout production trong US này.
- Migration tạo mới additive, kiểm tra prerequisites/PK/nullability/FK/type/check
  của SQLite hiện có; không sửa cấu trúc sai. Bảng MariaDB đã tồn tại bị dừng để
  operator xác minh kỹ schema. Đã kiểm tra DDL MariaDB, chưa chạy DDL trên MariaDB.

Chỉ cần flag không đồng nghĩa có hệ thống production an toàn: còn cần rollout
schema được duyệt, worker scheduler/retry/monitoring, hạn mức abuse, durable delivery,
backup và chứng minh concurrency/isolation MariaDB. Feature opt-in hiện chưa được bật.

## Ví dụ fixture đã chạy

Dish category=1, giá=50000, calories=500, cay=0, chay=false, history rỗng.
Context 28 chiều chỉ có x[0]=1, x[1]=1, x[8]=0.25, x[9]=0.5; phần còn lại bằng 0.
Trước học A=I28, b=0, score=1.5206906325745548.

Với cart reward=0.15, khối A ở indices [0,1,8,9] sau update:

```text
[[2,    1,    0.25,   0.5  ],
 [1,    2,    0.25,   0.5  ],
 [0.25, 0.25, 1.0625, 0.125],
 [0.5,  0.5,  0.125,  1.25 ]]
```

24 chiều khác giữ phần đơn vị và cross-term bằng 0. b ở các indices trên là
[0.15, 0.15, 0.0375, 0.075]; phần khác 0. Revision=1,
score sau=0.9402486726597936. Score giảm vì uncertainty giảm nhiều hơn mức reward
nhỏ làm tăng exploitation; không hứa score/thứ hạng luôn tăng sau phản hồi.

Test nâng cart → purchase giữ cùng A và revision=1, thay b thành 0.6*x. Test rating
5 → 1 giữ cùng A, thay b từ 1*x sang -0.5*x; không cộng thêm xxᵀ cho revision thứ hai.
Mọi order/review/reward minh họa chỉ ở RAM/SQLite/file tạm, không vào database thật.

## File mới và thay đổi

| File | Vai trò |
|---|---|
| BE/linucb_learning_store.py | Blueprint 4 bảng học độc lập |
| BE/linucb_learning.py | Policy, decision log, attribution, verification, replay, publish/export |
| BE/migrate_linucb_learning.py | Migration additive chỉ cho target test |
| BE/learn_linucb.py | Runner một cycle opt-in, chặn database phát triển |
| BE/tests/test_linucb_learning.py | 32 test policy/persistence/API/concurrency/rollback |
| BE/linucb.py | Thêm purpose learner vào guard; không sửa công thức |
| BE/linucb_service.py | Giới hạn update_simulation chỉ cho simulation |
| BE/recommendations.py | decision_id optional và logging khi bật |
| BE/main.py | Đọc published model khi bật, endpoint attribution JWT |
| FE/lib/menu-data.ts | Metadata decision của Food |
| FE/lib/recommendations-api.ts | Đọc/validate decision_id |
| FE/lib/interactions-api.ts | Gửi attribution sau khi source event thành công |
| FE/components/food/app-state.tsx | Giữ metadata qua detail/cart, không đổi nghiệp vụ giỏ |
| FE/app/api/recommendations/attributions/route.ts | Proxy HttpOnly/origin checks hiện có |
| FE/tests/unit/learning-attribution.spec.ts | 5 unit tests liên kết/retry/cancel |
| FE/tests/isolated/recommendations.spec.ts | Thêm E2E metadata và retry không thêm giỏ lần hai |
| docs/US9_5_ONLINE_LEARNING.md | Thiết kế, nghiệm thu, giới hạn |

Không sửa schemas/models nghiệp vụ, US8 writers, checkout/COD/review hoặc các
module US9.3/US9.4. Các chỉnh sửa ở file đang có giữ nguyên phần chưa commit cũ.

## Kết quả kiểm thử

| Nhóm | Kết quả thực tế |
|---|---|
| Backend đầy đủ, bản cuối | 358/358 PASS, 22.280s; 326 ca cũ + 32 ca mới |
| US9.2 / US9.3 / US9.4 | 49 / 23 / 27 PASS trong full suite |
| US9.1 API | 16 PASS hồi quy; thêm ca opt-in trong suite learning |
| US8.* và purchase migration fixture | 128 PASS trong full suite |
| Checkout/schema fixture | 24 PASS trong full suite |
| Frontend unit | 79/79 PASS, 3.4s |
| TypeScript | --noEmit --incremental false: PASS |
| Browser gợi ý + attribution | 7/7 PASS, 27.8s |
| Browser giỏ/recipient/checkout | 13/13 PASS, 42.4s |

Backend dùng SQLite cô lập, tắt load_dotenv, chặn network. Có hai engine/session
pool độc lập và **hai OS process** cùng consume một database SQLite tạm. Đây không
phải chứng minh MariaDB locking/deadlock/REPEATABLE READ; chưa có kết quả live cho
những hành vi đó. Backend integration chạy JWT → GET cấp decision → API US8.2 tạo
event → attribution → cycle → GET đọc revision mới; không chỉ mock phép update.

Browser E2E chạy UI/Next BFF thật với API mock ở server tạm, không đọc/ghi MariaDB.
Source/attribution mocks chỉ phục vụ E2E, không dùng làm nguồn production.
Test ban đầu phát hiện DDL MariaDB thiếu option InnoDB và AUTO_INCREMENT không phù
hợp generation=0; đã sửa. Hồi quy US8.4 vẫn giữ guard không có public rating/review
API, không nới test cũ để bỏ qua ranh giới đó.

## Đối chiếu Acceptance Criteria

| Tiêu chí | Bằng chứng |
|---|---|
| 1–5: nguồn/policy/formula/context gốc | cart_updates_formula_and_changes_score; old_snapshot_not_recomputed_after_price_and_history_change; decision_snapshot_exact_no_impression_or_learning; PolicyTests |
| 6–8: chống trùng/retry/workers | source_and_consumer_retries_do_not_double_learn; same_event_cannot_be_attributed_to_two_decisions; two_workers_use_database_lock_not_process_lock; two_os_processes_serialize_and_replay_one_generation |
| 9–10: checkpoint/recovery | export_retry_and_new_worker_resume_no_pii_no_overwrite; failure_between_generation_insert_and_publish_rolls_back |
| 11–14: thiếu nguồn/GET/view/cart attribution | disabled_operations_do_not_read_or_write; wrong_user_dish_missing_and_predecision_event_rejected; view_only_zero_observations_and_replay_noop; api_logs_original_decisions_but_never_learns_on_get; feedback_http_jwt_extra_reward_context_and_foreign_source_rejected |
| 15–16: paid/completed | unpaid_or_uncompleted_never_get_purchase_reward; view_cart_purchase_are_one_observation_with_replacement; purchase_becomes_invalid_rebuild_removes_old_contribution |
| 17–18: rating hợp lệ/revision | rating_missing_adapter_or_unverified_source_is_not_learning; verified_rating_edit_replaces_contribution_and_checkpoint; unpublished_rating_reconciles_instead_of_accumulating; neutral_rating_is_an_observation_not_an_ignored_view |
| 19–20: numeric/score | context_nan_dimension_schema_fail_closed; policy_rejects_nonfinite_unbounded_and_invalid_versions; cart_updates_formula_and_changes_score |
| 21–24: cold-start/filter/API/UI/hồi quy | opt-in API test + full backend + frontend unit + 20 browser tests cô lập |
| Lỗi DB không coi là rỗng | database_source_error_aborts_instead_of_empty_replay; rating_source_missing_during_replay_aborts_not_empty_success |

## Phần còn thiếu trước production

1. Provision/migration và concurrency audit trên MariaDB test cô lập, sau đó mới
   lập kế hoạch rollout thực tế; không dùng foodorder_dev làm test learner.
2. US8.3 cần luồng completed+paid thật và bảo toàn decision_id từ chọn món qua
   OrderItem để adapter nội bộ liên kết đúng nguồn. Không sửa checkout trong US này.
3. US8.4/US5.1 cần RatingSourceAdapter production và revision nguồn thật; consumer
   hiện có interface cùng fixture chứng minh, chưa có đánh giá thật để học.
4. Chuẩn hóa policy bằng đánh giá thực nghiệm, chống abuse cho tín hiệu self-report,
   durable attribution, worker scheduling/retry/monitoring và backup/restore drills.
5. Kiểm chứng toàn luồng browser → FastAPI → MariaDB → learner → serving, chất lượng
   recommendation và tác động dữ liệu thật. Không báo đã học online production.

**Kết luận: PARTIAL.** Các phần có thể làm an toàn đã có code và kiểm thử; production
vẫn chưa kích hoạt. Không chạy migration/seed/cycle trên foodorder_dev, không tạo
purchase/rating thật, không ghi đè checkpoint có sẵn, không commit/push/merge.

### Build và tái chạy an toàn

Production build `next build --webpack` đã PASS trên bản sao tạm, có route mới
`/api/recommendations/attributions`. Không sao chép .env; API trỏ cổng không có
server và font Google được mock local. TypeScript đã chạy riêng vì cấu hình build
của dự án có ignoreBuildErrors từ trước.

```bash
cd /home/giang/FoodOrder/BE
./.venv/bin/python -B - <<'PY'
import os, secrets, sys, unittest
os.environ['DATABASE_URL'] = 'sqlite+aiosqlite:///:memory:'
os.environ['FOODORDER_SECRET_KEY'] = secrets.token_hex(32)
os.environ.pop('FOODORDER_ONLINE_LEARNING', None)
import dotenv
dotenv.load_dotenv = lambda *a, **k: False
def guard(event, args):
    if event == 'socket.connect':
        raise RuntimeError('Network disabled for isolated tests')
sys.addaudithook(guard)
result = unittest.TextTestRunner().run(unittest.defaultTestLoader.discover('tests'))
sys.exit(not result.wasSuccessful())
PY
```

Frontend dùng Node 24/pnpm hiện có:

```bash
cd /home/giang/FoodOrder/FE
pnpm test:unit
pnpm exec tsc --noEmit --incremental false
LD_LIBRARY_PATH=/tmp/foodorder-us91-browser/libs/usr/lib/x86_64-linux-gnu \
  pnpm exec playwright test --config=playwright-recommendations.config.ts
LD_LIBRARY_PATH=/tmp/foodorder-us91-browser/libs/usr/lib/x86_64-linux-gnu \
  pnpm exec playwright test --config=playwright-checkout.config.ts
```

Thư viện browser trong /tmp phải còn tồn tại nếu hệ thống chưa có đủ dependency.
Không chạy bộ E2E mặc định hoặc worker với cấu hình database phát triển để thay
cho các lệnh test cô lập này.

Đã đối chiếu SHA-256 với snapshot đầu nhiệm vụ: chỉ 9 file có trước được chỉnh ở
các điểm tích hợp liệt kê; mọi file cũ còn lại giữ nguyên byte, gồm code checkout,
US9.3/US9.4, các migration/test đã có, .gitignore và những thay đổi không liên quan.
Staging vẫn rỗng, HEAD không đổi. Không thao tác trên database thật trong nhiệm vụ
US9.5 này; chỉ fixture/database/file checkpoint tạm được ghi trong kiểm thử.
