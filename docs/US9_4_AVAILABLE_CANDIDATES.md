# US9.4 – Lọc món không còn bán khỏi gợi ý

Ngày kiểm tra: 2026-11-15. Nhánh `feature/linucb-restart`, HEAD `59611b0`.

**Hoàn thành phần service và kiểm thử cô lập. Nghiệm thu tổng thể: PARTIAL**,
chỉ còn kiểm chứng trên thực đơn MariaDB thực tế: kết nối chỉ đọc trong phiên này
trả `OperationalError`. Không tuyên bố đã kiểm thử MariaDB hoặc website end-to-end.
US9.1 API/UI chưa có trong phạm vi này và không được triển khai thêm.

## Nguồn dữ liệu và chính sách ứng viên

Module mới `BE/linucb_candidates.py` có:

- `SQLAlchemyDishSource`: đọc cột của model `Dish` từ session factory do backend
  quản lý; không nhận ID hoặc trạng thái bán từ frontend.
- `available_dishes_query()`: lọc SQL `dishes.is_available = true` (đúng giá trị 1).
  Không dùng `IS TRUE`, vì MariaDB có thể coi giá trị hỏng 2/-1 là truthy.
  Cast boolean sang integer để không mất giá trị gốc qua bộ chuyển đổi Boolean
  của ORM. SQL được kiểm tra biên dịch bằng dialect MariaDB.
- `eligible_candidates()`: xác thực bằng FeatureEncoder hiện tại, độc lập với
  tính điểm. Chỉ nhận `is_available is True`; false/None/dữ liệu sai bị loại.
  Giá phải hiện diện, hữu hạn, không âm. Metadata dinh dưỡng thiếu dùng missing
  flags có sẵn; dữ liệu sai kiểu/ngoài miền không được đưa vào ranker.
- ID database phải là UUID hợp lệ. Món đã xóa không có trong SELECT nên không thể
  được trả lại từ cache. Không hardcode danh sách món production.
- Bản sao cùng ID và cùng dữ liệu được gộp một lần; cùng ID nhưng dữ liệu mâu
  thuẫn bị loại toàn bộ ID. PK của bảng thường ngăn trùng; policy vẫn bảo vệ
  interface nguồn nội bộ và được kiểm thử độc lập.
- Mỗi read mở session/transaction mới, autoflush=False, chỉ lấy scalar snapshot,
  không dùng identity cache hoặc transaction cũ của request.
- Lỗi truy vấn/chuyển đổi kết quả SQL được báo `CandidateReadError` với thông điệp
  an toàn, không lộ URL/SQL parameters. Lỗi đọc không được đổi thành empty success
  hoặc trả kết quả cũ. Record riêng lẻ không hợp lệ là ứng viên không đủ điều kiện.

## Phối hợp với LinUCB và US9.3

`AvailableDishRecommendationService(source, recommender=None)` cung cấp:

```python
# Ví dụ điểm tích hợp tương lai trong lifecycle backend, chưa tạo endpoint.
from database import AsyncSessionLocal
from linucb_candidates import AvailableDishRecommendationService, SQLAlchemyDishSource
from linucb_cold_start import LinUCBRecommendationService

service = AvailableDishRecommendationService(
    SQLAlchemyDishSource(AsyncSessionLocal),
    LinUCBRecommendationService(trusted_serving_ranker),
)
# Trong adapter async, sau khi đã đọc lịch sử đúng chủ tài khoản:
result = await service.recommend(history=owner_history_snapshots, top_k=6)
```

`history` bắt buộc: [] chỉ có nghĩa là lịch sử đã đọc thành công và rỗng. None,
lịch sử sai hoặc generator phát lỗi không phải cold-start. API tương lai phải
xác thực JWT, scope đúng người dùng, chống trùng source event và quản lý cutoff;
không nhận history/profile tùy ý từ frontend.

Luồng xử lý:

1. Kiểm tra top_k và history, đóng băng iterable lịch sử cho lần gọi.
2. Đọc/lọc ứng viên từ nguồn backend, gọi service US9.3 hiện có.
3. Đọc/lọc lại bằng session mới ngay trước khi trả kết quả.
4. Nếu snapshot thay đổi, xếp hạng lại toàn bộ tập hợp mới bằng cùng history,
   model và Top-K. Món hết bán/xóa bị loại, món hợp lệ khác được xét để bù Top-K.
5. Trả `RecommendationBatch` bất biến của US9.3, có context và revision.

Không thay đổi shared A/b, score = theta^T x + alpha * sqrt(x^T A^-1 x), schema
28 chiều, checkpoint hoặc reward. Vẫn xếp điểm giảm dần, hòa điểm theo dish_id
tăng dần. Không dùng popularity/random/heuristic thay LinUCB. Top-K bằng
min(k, số món hợp lệ); k=0 hoặc không có món hợp lệ trả tuple rỗng.

Không cache catalog giữa request, không phát view/add_to_cart/purchase/rating,
không lưu hoặc cập nhật mô hình. Hai lần đọc thành công là giới hạn nhất quán:
kết quả phản ánh snapshot cuối cùng. Admin vẫn có thể đổi món sau lần đọc cuối;
không hứa loại bỏ hoàn toàn race sau response. Checkout vẫn phải kiểm tra lại.
Hai lần SELECT và khả năng tính điểm lại là chi phí chủ động để tránh trả stale
candidate mà không khóa bảng hoặc giữ transaction dài.

## Ví dụ đã kiểm thử

Fixture RAM, prior A=I/b=0, alpha=1, context 28 chiều, history rỗng:

| Món | Giá | Calories | Cay | Chay | Điểm nếu còn bán | Trạng thái thực tế | Kết quả Top-1 |
|---|---:|---:|---:|---|---:|---|---|
| high | 100000 | 800 | 3 | Có | 2.21133444 | Hết bán | Bị loại |
| a | 50000 | 500 | 0 | Không | 1.52069063 | Còn bán | Được chọn |

Không đưa các fixture này vào `foodorder_dev`.

## Đối chiếu yêu cầu và kiểm thử

File mới `BE/tests/test_linucb_candidates.py`: **27/27 PASS** riêng (0.573s).

| Tiêu chí | Bằng chứng |
|---|---|
| Tất cả món hợp lệ đang bán vào tập ứng viên | CandidatePolicy.test_all_available_are_candidates_independent_of_score; DatabaseCandidates.test_real_model_rows_are_source_and_missing_id_not_returned |
| Hết bán, kể cả điểm cao, bị loại | test_highest_score_unavailable_is_excluded |
| Món hợp lệ vẫn dùng đúng LinUCB/Top-K | test_available_ranking_matches_core_scores_contexts_and_top_k |
| Trạng thái sai/không xác định | test_false_unknown_and_non_dish_are_not_candidates; test_invalid_raw_boolean_is_not_truthy_available; test_unknown_raw_state_and_bad_id_are_excluded_by_reader |
| Món không tồn tại/bị xóa | test_delete_between_requests_cannot_be_returned_from_cache; test_final_read_removes_deleted_or_unavailable_and_refills_top_k |
| Tập rỗng/tất cả hết bán | test_empty_and_all_unavailable_are_valid_empty_results; test_all_removed_during_serving_returns_empty |
| ID trùng/tie-break xác định | test_identical_duplicates_are_deduplicated; test_conflicting_duplicates_exclude_entire_id_in_any_order; test_duplicates_and_ties_are_deterministic |
| Đổi trạng thái giữa các lần gọi hoặc trong một lần gọi | test_changes_between_requests_include_reenabled_dishes; test_fresh_transaction_before_response_detects_concurrent_change |
| Không tin client | test_no_client_candidate_argument; source đọc trực tiếp Dish |
| Cold-start, context/model/checkpoint bất biến | test_serving_preserves_checkpoint_state_context_and_cold_start |
| Không ghi interaction/reward | test_serving_only_selects_no_interaction_reward_or_model_writes ghi nhận mọi SQL khi serving: chỉ 4 SELECT cho 2 request |
| Lỗi nguồn riêng biệt với danh sách rỗng | test_read_failures_never_become_empty_or_stale_success; test_database_exception_is_safe_error_not_empty_success |

Toàn bộ backend: **310/310 PASS (10.540s)**:

| Nhóm | Số test PASS |
|---|---:|
| US9.4 mới | 27 |
| US9.2 | 49 |
| US9.3 | 23 |
| US8.1/8.2/8.3/8.4 và purchase migration fixture | 128 |
| Checkout và kiểm tra schema MariaDB bằng fixture | 24 |
| Auth, development, order reads, recipient | 59 |

Tất cả backend tests chạy với DATABASE_URL chỉ trong process là SQLite :memory:,
tắt load_dotenv, chặn socket.connect. Các test tích hợp dùng DB SQLite tạm và
model Dish thật. Không chạy startup/migration/seed trên database phát triển.
Không chỉnh frontend; không chạy lại frontend tests, TypeScript/build/browser E2E.

Lệnh tái chạy an toàn:

```bash
cd /home/giang/FoodOrder/BE
./.venv/bin/python -B - <<'PY'
import os, secrets, sys, unittest
os.environ['DATABASE_URL'] = 'sqlite+aiosqlite:///:memory:'
os.environ['FOODORDER_SECRET_KEY'] = secrets.token_hex(32)
import dotenv
dotenv.load_dotenv = lambda *a, **k: False
def guard(event, args):
    if event == 'socket.connect':
        raise RuntimeError('Network disabled for isolated tests')
sys.addaudithook(guard)
import database
assert database.engine.url.database == ':memory:'
result = unittest.TextTestRunner().run(unittest.defaultTestLoader.discover('tests'))
sys.exit(not result.wasSuccessful())
PY
```

## Kiểm chứng thực tế và phần còn lại

Đã thử audit chỉ đọc, kiểm tra cấu hình đích phải là foodorder_dev, driver
mysql+asyncmy, tài khoản foodorder_app trước khi mở kết nối. Engine riêng bật
session transaction READ ONLY và có guard chặn SQL ngoài SELECT/SHOW. Kết nối
trả OperationalError; chưa xác nhận được SELECT DATABASE() hoặc thực đơn thực tế.
Không có dữ liệu thật được tạo/sửa/xóa và không tiết lộ chi tiết kết nối.

Để nghiệm thu live: khi MariaDB truy cập được, xác nhận SELECT DATABASE() trước,
đọc số món còn bán, gọi service với history đã xác minh hoặc history rỗng khai báo
rõ cho kiểm tra cold-start, đối chiếu IDs kết quả với một lần SELECT hiện trạng.
Không đổi trạng thái món thật để kiểm thử; các tình huống thay đổi dùng fixture.

US9.1 còn cần endpoint/proxy/UI, reader lịch sử theo JWT, lifecycle của ranker và
DTO chỉ trả thông tin cần hiển thị. Adapter phải dùng service này và chuyển
CandidateReadError thành lỗi tạm thời thích hợp; không giả lập thành danh sách
rỗng thành công, không gửi context lịch sử nhạy cảm ra client, không cache trả
món hết bán. US9.5 chưa được triển khai. Không tự chuyển sang các US đó.

## Phạm vi file và bảo toàn

Chỉ thêm ba file: `BE/linucb_candidates.py`, `BE/tests/test_linucb_candidates.py`,
`docs/US9_4_AVAILABLE_CANDIDATES.md`. Không sửa lõi US9.2, code US9.3, US3.5 hoặc
.env. Đối chiếu SHA-256 các file có trước nhiệm vụ và git diff --binary với bản
chụp đầu phiên: không thay đổi. Không commit/push/merge hoặc chạy migration thật.
