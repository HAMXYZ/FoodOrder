# US9.1 – Hiển thị gợi ý món ăn bằng shared LinUCB

Rà soát và hoàn tất tài liệu ngày 2026-11-27, nhánh `feature/linucb-restart`,
HEAD `59611b0`. API, BFF, giao diện và kiểm thử cô lập đã triển khai.
**Nghiệm thu tổng thể: PARTIAL** cho tới khi kiểm chứng luồng trên MariaDB thật.
Không nâng trạng thái nghiệm thu live của US9.4; không triển khai learner US9.5.

## Kiến trúc và danh tính

```text
RecommendationsSection → GET /api/recommendations?top_k=6 (Next.js BFF)
  → cookie HttpOnly → Bearer JWT gửi server-to-server
  → FastAPI get_recommendations → get_current_user hiện có
  → read_history(user.id, cutoff UTC)
  → AvailableDishRecommendationService (US9.4)
  → LinUCBRecommendationService (US9.3) / FeatureEncoder
  → LinUCBRanker / SharedLinUCB (US9.2)
  → đọc lại thông tin món còn bán → DTO công khai → FoodCard
```

API chỉ cho tài khoản CUSTOMER đang hoạt động. Không nhận user_id/history/profile,
candidate IDs hay trạng thái bán từ client. Tham số ngoài top_k hoặc top_k lặp bị
từ chối. JWT thiếu/sai/hết hạn trả 401; không đúng vai trò/tài khoản inactive trả
403. Tái sử dụng JWT và cookie hiện có, không tạo cơ chế đăng nhập mới.

BFF lấy cookie `foodorder_session` HttpOnly, chuyển thành Authorization ở server.
Client không đọc token hoặc lưu token vào localStorage. BFF xóa cookie khi backend
trả 401/403 theo cơ chế hiện có. Response thành công có no-store; không cache kết
quả riêng của tài khoản. Component được key theo user.id, abort request khi tháo
component/chuyển tài khoản, không giữ card tài khoản trước sau khi hết phiên.

## History reader và profile

`BE/recommendations.py:read_history()` đọc một câu SELECT, lọc user_id lấy từ JWT,
event_type thuộc view/add_to_cart, created_at <= cutoff UTC chụp một lần ở đầu
recommend_for_customer. Lấy tối đa 500 tương tác gần nhất theo created_at DESC,
id DESC, sau đó đảo về thứ tự thời gian/ID tăng dần. Dedup theo event_id; các sự
kiện khác nhau trên cùng món vẫn là những quan sát khác nhau.

Join Dish thật để tạo DishFeatures; không dùng menu demo, order demo hoặc sao mẫu.
Món đã hết bán vẫn có thể đóng góp lịch sử; món đã xóa không còn join được thì
không đóng góp. Lịch sử là những sự kiện đủ điều kiện hiện đọc được, không phải
cam kết toàn bộ lịch sử cả đời tài khoản. Không dùng purchase/rating chưa được
nối đầy đủ vào pipeline này và không tự định nghĩa trọng số reward.

**Thuộc tính món được dựng từ Dish hiện tại**, vì UserInteraction chưa có snapshot
đặc trưng tại thời điểm hành vi. API khai báo history_source tương ứng. Đây không
phải decision context để huấn luyện US9.5 và không chứng minh sở thích thực tế.
Encoder tạo profile không trọng số theo implementation US9.2 hiện có; không sửa
28 chiều, schema fingerprint hoặc công thức LinUCB.

Lịch sử rỗng đọc thành công dùng cold-start. Lỗi đọc/feature hỏng trả lỗi, không
đổi thành khách mới. Những bản ghi view/add_to_cart được tin cậy theo ranh giới
các writer backend US8.1/8.2; không có backfill hay chứng nhận lại provenance của
mọi dữ liệu đã có trong database.

## Ứng viên, ranking và nguồn mô hình

Tái sử dụng SQLAlchemyDishSource và service US9.4 nguyên trạng: chỉ nhận món hợp lệ
còn bán, đọc lại trạng thái trước khi trả batch, Top-K theo điểm giảm dần và hòa
điểm theo dish_id tăng dần. Không popularity/random/keyword fallback.

Sau batch, adapter đọc thông tin hiển thị bằng session mới và WHERE is_available
= true. Món vừa bị xóa/hết bán không được khôi phục từ menu cache. Giữ thứ tự rank,
không sort lại theo tên/phổ biến. Nếu món đổi trạng thái trong lần đọc thông tin
cuối này, kết quả có thể ít hơn K; không bù bằng món chưa được rank. Không thể bảo
đảm admin không đổi món sau response; detail/add-to-cart/checkout vẫn kiểm tra lại.

`get_serving_ranker()` đọc cấu hình server `FOODORDER_LINUCB_CHECKPOINT`:

- Không cấu hình: tạo prior 28 chiều của US9.2, A=I, b=0, alpha=lambda=1.
- Có cấu hình: load artifact local tin cậy, expected schema mặc định và purpose
  serving. Checkpoint hỏng/không có/sai purpose/schema trả 503; không tự quay về prior.
- Cache ranker theo đường dẫn trong một worker. Thay nội dung cùng đường dẫn cần
  restart worker để nạp phiên bản mới; không có hot reload hoặc writer.
- revision=0 trả model_state=initial; revision>0 trả checkpoint. Revision là số
  update toán học được artifact khai báo, không chứng minh đã học dữ liệu thật.
- Không save/update checkpoint hoặc A/b/revision khi phục vụ. Checksum chỉ phát
  hiện hỏng file; operator phải bảo đảm artifact đến từ nguồn tin cậy.

UI nói rõ “LinUCB đang khởi tạo, chưa học từ phản hồi thực tế” hoặc “LinUCB sử dụng
mô hình đã lưu; chất lượng gợi ý chưa được đánh giá”. Không quảng cáo độ chính xác
cá nhân hóa chưa được đo. Chỉ tải gợi ý không phát view/add_to_cart/purchase/rating.

## API request/response

Browser gọi `GET /api/recommendations?top_k=6`, cookie tự gửi same-origin.
Backend cùng path yêu cầu Bearer JWT. Top-K mặc định 6, giới hạn 1–20; UI lấy 6.

Ví dụ response trên fixture, rút gọn còn một món khi yêu cầu top_k=1:

```json
{
  "items": [{
    "id": "00000000-0000-0000-0000-000000000002",
    "category_id": 1,
    "category_name": "Cơm",
    "name": "Món 2",
    "description": "Fixture",
    "base_price": 100000,
    "calories": 500,
    "spiciness_level": 0,
    "is_vegetarian": false,
    "image_url": null,
    "is_available": true
  }],
  "algorithm": "shared_linucb",
  "model_state": "initial",
  "model_revision": 0,
  "cold_start": true,
  "history_source": "view_add_to_cart_current_dish_attributes"
}
```

Không trả user_id, event IDs, profile, context vector, A/b hoặc đường dẫn checkpoint.
200 với items=[] là không có món đủ điều kiện; lỗi database/model trả 503 với
thông báo an toàn; tham số sai trả 422. Không biến lỗi thành kết quả rỗng hợp lệ.

Fixture backend: category=1, calories=500, cay=0, chay=false; A=I/b=0 và history
rỗng. Món a giá 50000 có score sqrt(2.3125)=1.52069063; món b giá 100000 có score
sqrt(2.5)=1.58113883. Kết quả [b,a]. Món c giá 200000 hết bán bị loại dù norm/điểm
lớn hơn. Khi tài khoản 0 có view(a), tài khoản 1 có add_to_cart(b), test kiểm chứng
thứ tự đầu lần lượt a và b; A/b/revision vẫn không đổi. Đây là ảnh hưởng của
context lên prior UCB, không phải bằng chứng model đã học reward.

## Giao diện

Khu vực “Gợi ý món ăn dành cho bạn” trên trang chủ, có loading, prompt đăng nhập,
lỗi tải, làm mới, rỗng và thông báo cold-start/model state. Card sử dụng image,
name, price từ DTO thật, giữ thứ tự backend. Click mở FoodDetailModal và nút thêm
giỏ gọi lại logic US3.1 hiện có. Hành động chủ động đó mới tạo event US8.1/8.2 như
trước; render/làm mới gợi ý không tạo event.

Lưới responsive hai cột trên mobile, ba cột từ sm. Lỗi gợi ý không thay menu hoặc
giỏ. Không dùng AiChatWidget làm thuật toán thay thế; widget cũ ngoài phạm vi không
bị viết lại. Không thêm danh sách hardcode vào code production.

## File thuộc nhiệm vụ

| File | Thay đổi |
|---|---|
| BE/main.py | Thêm route/dependency recommendation; giữ nguyên phần US3.5 có trước |
| BE/recommendations.py | DTO, history reader, serving checkpoint loader, orchestration |
| BE/tests/test_recommendations.py | 16 kiểm thử API/LinUCB/database cô lập |
| FE/app/api/recommendations/route.ts | BFF HttpOnly, validate tham số, xử lý lỗi |
| FE/lib/recommendations-api.ts | Client/validate DTO, giữ thứ tự, lỗi an toàn |
| FE/components/food/recommendations-section.tsx | Giao diện gợi ý và trạng thái phiên |
| FE/components/food/food-app.tsx | Import và gắn section, không sửa giỏ |
| FE/tests/unit/recommendations-api.spec.ts | 5 unit tests mới |
| FE/tests/isolated/recommendations.spec.ts | 6 browser E2E mới |
| FE/tests/isolated/serve-recommendations.mjs | Next thật trong bản sao tạm + API mock chỉ đọc |
| FE/playwright-recommendations.config.ts | Runner cô lập, không tái sử dụng server thật |
| docs/US9_1_RECOMMENDATIONS.md | Tài liệu này |

Không chỉnh linucb.py/features/service/cold_start/candidates hoặc các tests US9.2–9.4.
Không migration, seed, sửa .env, commit/push/merge hoặc viết learner/reward policy.

## Kết quả kiểm thử chạy lại ngày 2026-11-27

| Nhóm | Kết quả thực tế |
|---|---|
| Backend toàn bộ | 326/326 PASS, 16.331s; gồm 16 ca API mới |
| Hồi quy US9.2 / US9.3 / US9.4 | 49 / 23 / 27 ca PASS trong full suite |
| US8.* và purchase migration fixture | 128 ca PASS trong full suite |
| Checkout và schema fixture | 24 ca PASS trong full suite |
| Frontend unit | 74/74 PASS, 2.3s; gồm 5 ca mới |
| TypeScript | tsc --noEmit --incremental false: exit 0 |
| Production build | Next build --webpack: exit 0, có route /api/recommendations |
| Browser US9.1 cô lập | 6/6 PASS, 22.1s |
| Browser hồi quy nhận hàng/giỏ/checkout | 13/13 PASS, 38.6s |

Backend tests dùng SQLite memory/file tạm, tắt load_dotenv và chặn socket.connect.
Không khởi động lifespan ứng dụng hoặc kết nối foodorder_dev trong tests. Browser
chạy Next và BFF thật trong bản sao tạm, API upstream mock chỉ đọc, mọi mutation
được chặn/mô phỏng; không có database thật. E2E chứng minh UI/BFF/hành động giỏ,
**không phải browser → FastAPI → MariaDB end-to-end**. FastAPI và LinUCB thật được
kiểm chứng riêng qua database SQLite cô lập.

Browser thiếu libnspr4/libnss3/libasound trong WSL: tải gói và giải nén vào
`/tmp/foodorder-us91-browser/libs`, chỉ dùng LD_LIBRARY_PATH cho process kiểm thử,
không cài vào hệ thống. Build chạy bản sao tạm, không sao chép .env, API trỏ cổng
không có server và font Google được mock bằng font local để không phụ thuộc mạng.
Cấu hình Next có ignoreBuildErrors từ trước nên đã chạy TypeScript riêng và đạt.

### Đối chiếu Acceptance Criteria

| Nhóm tiêu chí người dùng | Bằng chứng |
|---|---|
| JWT hợp lệ/thiếu/sai/hết hạn, role và chống giả user_id (1–4) | test_authenticated_real_ranking_minimal_response_and_no_cache; test_missing_invalid_expired_jwt_rejected; test_admin_inactive_and_unknown_user_denied; test_client_cannot_supply_user_history_or_candidate_flags; test_history_is_owner_scoped_and_changes_context_not_model |
| Thứ tự/cutoff và cold-start (5–6) | test_history_cutoff_time_id_order_types_and_current_attributes; test_history_recent_limit_still_returns_chronological_order; cold_start=true khi lịch sử rỗng |
| LinUCB thật, context 28, rank đúng (7–9) | test_authenticated_real_ranking_minimal_response_and_no_cache; test_history_is_owner_scoped_and_changes_context_not_model; 49 test core + 23 cold-start hồi quy |
| Hết bán/xóa/trùng/Top-K/rỗng (10–14) | test_unavailable_and_deleted_not_returned_no_duplicates; test_top_k_limits_and_empty_candidates; test_ties_stable_and_status_change_between_calls; test_last_presentation_read_cannot_resurrect_newly_unavailable; 27 test US9.4 |
| Lỗi nguồn/model, không ghi state/event (15–18) | test_history_and_catalog_failure_return_safe_503; test_auth_database_failure_safe_503; test_invalid_checkpoint_is_503_without_prior_fallback; test_checkpoint_serving_unchanged_and_transparent_metadata; test_serving_no_dml_events_or_model_update |
| UI đúng thứ tự, detail/cart, desktop/mobile/lỗi (19–22) | 5 unit API client + 6 E2E recommendation, bao gồm BFF HttpOnly, hai cookie/tài khoản, hết phiên, retry và không phát event khi refresh |
| Hồi quy (23) | Full backend, 74 unit FE, 13 E2E nhận hàng/giỏ/checkout |

### Lệnh tái chạy cô lập

Backend: dùng wrapper an toàn ở `docs/US9_4_AVAILABLE_CANDIDATES.md`; vẫn phải
đặt DATABASE_URL SQLite trong process, tắt load_dotenv và chặn socket.connect.
Không chạy test suite với cấu hình database phát triển mặc định.

```bash
cd /home/giang/FoodOrder/FE
# Dùng Node 24/pnpm đã cài trong môi trường.
pnpm test:unit
pnpm exec tsc --noEmit --incremental false
# Nếu các thư viện hệ thống chưa có, cần thư mục libs tạm tương ứng còn tồn tại:
LD_LIBRARY_PATH=/tmp/foodorder-us91-browser/libs/usr/lib/x86_64-linux-gnu \
  pnpm exec playwright test --config=playwright-recommendations.config.ts
LD_LIBRARY_PATH=/tmp/foodorder-us91-browser/libs/usr/lib/x86_64-linux-gnu \
  pnpm exec playwright test --config=playwright-checkout.config.ts
```

Không dùng bộ playwright mặc định cho nghiệm thu này vì có các bài kiểm thử ghi
tương tác lên môi trường phát triển.

## Giới hạn nghiệm thu còn lại

Ngày 2026-11-27, audit kết nối độc lập ở chế độ READ ONLY đã xác nhận
SELECT DATABASE() = foodorder_dev và đếm được 9 món đang bán. Audit có guard chặn
SQL ngoài SELECT/SHOW, không tạo/sửa dữ liệu.

Lần audit API trên dữ liệu thật sau đó gặp OperationalError trước khi thu được
response recommendation thành công. Vì vậy không báo API live PASS, không đánh
dấu browser/MariaDB end-to-end đã đạt và giữ nghiệm thu tổng thể PARTIAL. Các
thay đổi trạng thái món/fixture/tài khoản giả chỉ được dùng trong môi trường test.

Cần hoàn tất lần nghiệm thu API/BFF/browser với MariaDB thật hoạt động ổn định,
kiểm tra tài khoản hiện có, thứ tự món còn bán và phản hồi lỗi mà không tạo dữ
liệu giả. US9.4 giữ nguyên trạng thái nghiệm thu riêng đã ghi trước nhiệm vụ này.

US9.5 còn cần reward policy được thống nhất, provenance và validation purchase/
rating, decision context gốc, chống học lặp và quản lý checkpoint writer. Những
phần này không được thay thế bằng context dựng lại từ giá/thuộc tính hiện tại.
Chưa có bằng chứng mô hình đã học từ dữ liệu khách hàng hoặc cải thiện chất lượng
gợi ý; việc hiển thị kết quả LinUCB không chứng minh hiệu quả học máy.

Chẩn đoán cuối phiên: lần thử lại với backend được import nhưng không chạy lifespan
thất bại ngay tại **connect read-only**, `OperationalError`, mã **2003**. Chưa tới
truy vấn khách hàng/history hoặc gọi endpoint; không có cơ sở quy lỗi cho ranking
hoặc schema. Một lần đọc thành công trước đó không đủ chứng minh kết nối ổn định.

Bảo toàn lúc tiếp tục ngày 2026-11-27: đối chiếu SHA-256 toàn bộ file đã có với
snapshot đầu phiên, không file nào thay đổi. Phiên tiếp tục chỉ thêm tài liệu này.
Index vẫn rỗng, HEAD vẫn 59611b0; toàn bộ code US9.1 đã làm trước đó và các thay
đổi chưa commit của US3.5/US9.3/US9.4 được giữ nguyên. Whitespace check các file mới
US9.1 đạt. Không tự commit, push, merge hoặc chuyển User Story.
