# US9.3 – Cold-start bằng shared LinUCB

Nghiệm thu ngày 2026-11-15, nhánh `feature/linucb-restart`, HEAD trước nhiệm vụ
`59611b0`. **DONE trong phạm vi service nội bộ US9.3** theo yêu cầu: không bắt buộc
API/UI recommendation ở US này. Website chưa có gợi ý cold-start end-to-end.
Không thay đổi code US9.2, schema context, reward policy hoặc code US3.5 đang dở.

## Chiến lược

Tái sử dụng FeatureEncoder.profile → LinUCBRanker.rank → SharedLinUCB.rank.
Mỗi dish_id là một arm, dùng chung A/b. Không có popularity/random fallback,
không seed lịch sử, không gán reward hay suy đoán sở thích.

Phân biệt hai trục độc lập:

| Trạng thái | Điều kiện | Xử lý |
|---|---|---|
| Khách mới | History đã đọc thành công và không có quan sát | Profile rỗng, không có affinity/similarity lịch sử |
| Khách có lịch sử | Có ít nhất một snapshot hợp lệ | Tạo lại profile theo dữ liệu được truyền trong request này |
| Mô hình chưa cập nhật | model_revision=0 | Khởi tạo hợp lệ của US9.2: A=lambda*I, b=0 |
| Mô hình đã cập nhật | model_revision>0 của artifact tin cậy | Giữ nguyên state, kể cả khi khách mới |

Model revision là số lần cập nhật toán học do core/checkpoint khai báo, không phải
số sự kiện khách hàng và không chứng minh chất lượng mô hình hoặc nguồn reward.
Lịch sử khác rỗng không đồng nghĩa mô hình đã học. Không có ngưỡng tùy ý cho
"ít lịch sử": cold-start người dùng ở US này là đúng 0 quan sát.

Service mặc định tạo một LinUCBRanker purpose=serving, alpha=lambda=1, schema v1
28 chiều **một lần khi khởi tạo service**. Caller có thể inject ranker serving đã
load từ checkpoint tin cậy; không đổi alpha/lambda/schema, không reset mô hình
khi gặp khách mới. Service từ chối ranker simulation. Không có code tự load/save
checkpoint, không bắt lỗi checkpoint để âm thầm dùng mô hình mới.

Với prior: exploitation=0 và score=alpha*||x||/sqrt(lambda). Khi có state đã học,
score dùng theta và uncertainty của chính shared LinUCB. Xếp giảm dần score;
hòa điểm chính xác thì dish_id tăng dần, không làm tròn trước khi xếp.

Đây là thăm dò theo uncertainty trong không gian đặc trưng hiện có, không phải
khẳng định sở thích khách mới. Món có vector norm lớn, kể cả nhiều missing flag,
có thể nhận bonus lớn. US9.3 không tự phạt món thiếu dữ liệu hoặc thay schema để
làm đẹp thứ hạng. Khi alpha=0 do caller chủ động cấu hình, prior hòa điểm và vẫn
dùng tie-break của US9.2.

## Profile và context

Giữ nguyên FeatureSchema v1 và fingerprint; mặc định 28 chiều:

| Nhóm | Số chiều | Khách chưa có lịch sử |
|---|---:|---|
| Bias | 1 | 1 |
| Category one-hot | 7 | Category món; thiếu/ngoài vocabulary dùng unknown |
| Giá, calories, độ cay, món chay | 4 | Dữ liệu món được chuẩn hóa theo cap US9.2 |
| Missing flag | 4 | None → giá trị 0 kèm flag=1, không giả làm dữ liệu đã quan sát |
| Category affinity | 7 | Tất cả 0 |
| Numeric similarity | 4 | Tất cả 0 |
| history_present | 1 | 0 |

Profile rỗng có observation_count=0, 7 tần suất category bằng 0, 4 numeric mean=None.
Không có gender, age, món phổ biến hoặc rating mẫu. Với quan sát thật, dùng tần
suất/trung bình không trọng số hiện có; mean bỏ qua từng thuộc tính None.
Profile không được cache giữa tài khoản. Mỗi lần recommend() tạo lại từ history
caller cung cấp; không cập nhật A/b. History món đã hết bán vẫn là quan sát quá
khứ hợp lệ, trong khi ứng viên is_available=False/None luôn bị ranker bỏ qua.

Thiếu thuộc tính biểu diễn bằng None trong DishFeatures. Dữ liệu malformed,
NaN/Infinity, category sai kiểu, ID trùng, top_k sai được báo lỗi; không thay bằng
món mẫu. Không có ứng viên hoặc top_k=0 trả tuple rỗng, không bù đủ số lượng.
Schema cấu hình riêng của ranker đã inject được bảo toàn; service không tự đổi
vocabulary hoặc ép một checkpoint schema khác thành schema mặc định.

## Interface cho US9.1

File mới `BE/linucb_cold_start.py`:

- `LinUCBRecommendationService(ranker=None)`.
- `recommend(candidates, *, history, top_k=None)`; history bắt buộc khai báo.
- `recommend_new_user(candidates, *, top_k=None)`; chỉ dùng khi caller đã xác minh
  lịch sử rỗng, tương đương history=().
- `RecommendationBatch` bất biến chứa HistoryProfile, model_revision và tuple
  ScoredArm; có schema_id, user_cold_start, model_cold_start để mô tả nguồn kết quả.
- ScoredArm giữ context snapshot, các thành phần điểm và revision từ core US9.2.

```python
from linucb_cold_start import LinUCBRecommendationService
from linucb_features import DishFeatures
from linucb_service import LinUCBRanker

# Khởi tạo một lần ở lifecycle do backend quản lý.
service = LinUCBRecommendationService(LinUCBRanker())
# Hoặc inject ranker load hợp lệ với expected_schema và expected_purpose='serving'.

# Tại adapter/API tương lai, sau khi đã xác thực và đọc dữ liệu thành công:
candidates = [DishFeatures.from_model(dish) for dish in already_loaded_dishes]
result = service.recommend(candidates, history=owner_history_snapshots, top_k=6)
# owner_history_snapshots=[] là known-empty; None/reader exception không phải cold-start.
```

Caller tương lai phải lấy chủ tài khoản từ JWT, scope lịch sử đúng owner/cutoff,
chống trùng theo định danh event nguồn và chọn snapshot đáng tin. Không nhận
history/profile/user_id tùy ý từ request công khai. Service này không tự xác thực
nguồn lịch sử và không quảng cáo các DishFeatures caller truyền là dữ liệu đã được
xác minh. Không dùng tất cả món ứng viên làm lịch sử của khách.

`history=None` bị từ chối; reader/generator phát lỗi thì lỗi được truyền ra, không
trả danh sách cold-start giả. Khách hàng chưa có dữ liệu và lỗi tải dữ liệu là hai
trường hợp khác nhau. Nếu reader sau này dựng lại thuộc tính lịch sử từ thực đơn
hiện tại, phải ghi rõ nguồn dựng lại; user_interactions hiện không có đủ snapshot
thuộc tính tại thời điểm từng hành vi.

US9.1 còn cần API thật, reader lịch sử, lifecycle/checkpoint injection và UI/DTO
hiển thị trung thực nguồn gợi ý. Batch là interface nội bộ; không tự gửi profile
và vector lịch sử ra frontend. US9.5 còn cần reward policy, learner và quản lý
writer/decision log; US9.3 không kết nối view/cart/purchase/rating vào training.

## Ví dụ đã chạy, fixture chỉ trong RAM

Model prior 28 chiều, alpha=lambda=1, không có lịch sử:

| Arm | Category | Giá | Calories | Cay | Chay | Score | Hạng |
|---|---:|---:|---:|---:|---|---:|---:|
| dish-b | 5 | 100000 | 800 | 3 | Có | 2.21133444 | 1 |
| dish-a | 1 | 50000 | 500 | 0 | Không | 1.52069063 | 2 |
| dish-c | 2 | 50000 | 500 | 0 | Không | 1.52069063 | 3 |

Exploitation cả ba bằng 0; score=bonus. a/c hòa điểm, a đứng trước c theo ID.
Không có fixture nào được đưa vào database hoặc dùng làm fallback sản phẩm.

Khi chỉ thêm một **quan sát fixture dish-a** vào history của lần gọi tiếp theo:

| Đặc trưng context dish-a | Trước | Sau |
|---|---:|---:|
| history_present | 0 | 1 |
| affinity:1 | 0 | 1 |
| similarity:price/calories/spiciness/vegetarian | 0 mỗi chiều | 1 mỗi chiều |
| Model revision | 0 | 0 |

Thứ tự mới a=2.88314065, c=2.70416346, b=2.63486243. Thứ hạng thay đổi do context
và bonus thăm dò thay đổi, **không phải mô hình đã học reward**. A vẫn I, b vẫn 0.
Đây là bằng chứng tính toán, không phải đánh giá độ chính xác sở thích người dùng.

## Kiểm thử thực tế

| Nhóm | Kết quả |
|---|---|
| US9.3 riêng | 23/23 PASS (0.046s) |
| Backend đầy đủ | 283/283 PASS (10.469s), gồm 260 ca cũ và 23 ca mới |
| Frontend unit hồi quy | 69/69 PASS (1.4s), giỏ/recipient/order client |
| TypeScript/build/browser E2E | Không chạy lại: không đổi frontend/API, phạm vi mới là service nội bộ |
| MariaDB/live recommendation | Không chạy và không tuyên bố đạt |

US9.3 test chỉ dùng RAM và file checkpoint fixture trong TemporaryDirectory;
không import DB/models/event writer. Test chặn update/save/file open khi serving,
so sánh toàn bộ state A/b/revision, bytes và mtime checkpoint trước/sau. Có kiểm
tra 20 request đồng thời với hai loại history và không trộn profile.

Full backend chạy SQLite :memory:/fixture tạm, tắt load_dotenv, chặn socket.connect
và không khởi động lifespan FastAPI. Các test US8.1–US8.4, US9.2, auth, US4.1,
recipient và checkout hiện tại đều đạt. Không ghi foodorder_dev.

Chạy riêng US9.3 an toàn, không cần DATABASE_URL hoặc file .env:

```bash
cd /home/giang/FoodOrder/BE
./.venv/bin/python -B -m unittest discover -s tests -p test_linucb_cold_start.py -v
```

Full suite đã chạy với wrapper process riêng như sau, không sửa cấu hình dự án:

```python
import os, secrets, sys, unittest
os.environ['DATABASE_URL'] = 'sqlite+aiosqlite:///:memory:'
os.environ['FOODORDER_SECRET_KEY'] = secrets.token_hex(32)
import dotenv
dotenv.load_dotenv = lambda *args, **kwargs: False

def guard(event, args):
    if event == 'socket.connect':
        raise RuntimeError('Network disabled for isolated tests')
sys.addaudithook(guard)
import database
assert database.engine.url.database == ':memory:'
result = unittest.TextTestRunner().run(unittest.defaultTestLoader.discover('tests'))
raise SystemExit(not result.wasSuccessful())
```

## Đối chiếu 16 tiêu chí kiểm thử của yêu cầu

Các tên rút gọn dưới đây là method trong `BE/tests/test_linucb_cold_start.py`.

| AC | Yêu cầu | Bằng chứng đạt |
|---|---|---|
| 1 | Khách mới tạo context | new_user_has_explicit_empty_profile_and_default_28_schema |
| 2 | 28 chiều mặc định | Cùng test, same_candidates_get_distinct_dish_contexts |
| 3 | Đặc trưng thiếu an toàn | missing_features_use_existing_flags_and_unknown_category |
| 4 | Prior tính LinUCB thật | prior_scores_match_closed_form_and_sort_descending |
| 5 | Không NaN/Infinity | Test công thức + duplicate_and_malformed_candidates_are_errors |
| 6 | Thuộc tính khác nhau | same_candidates_get_distinct_dish_contexts |
| 7 | Tie-break xác định | ties_use_id_and_are_independent_of_input_order |
| 8 | Kết quả nhất quán | Test tie + concurrent_serving_is_repeatable_and_does_not_learn |
| 9 | Cold/warm context khác nhau | real_observations_rebuild_profile_and_context_without_learning |
| 10 | Lịch sử mới cập nhật profile | more_history_changes_means_using_only_observed_values |
| 11 | Danh sách rỗng | empty_candidates_top_zero_and_limits |
| 12 | Món thiếu thuộc tính | Test missing/unknown, malformed dữ liệu từ chối |
| 13 | Không đổi A/b/checkpoint | serving_never_updates_state_or_writes_checkpoint |
| 14 | Không tạo event giả | Dependency boundary test; không DB/writer; full US8.* regression |
| 15 | Không làm hỏng US9.2 | Toàn bộ 49 test US9.2 nằm trong full backend PASS |
| 16 | US8.*, giỏ/checkout giữ nguyên | Full backend 283 + frontend unit 69 PASS; hash file cũ không đổi |

## Bảo toàn workspace

Chỉ thêm ba file: service, test US9.3 và tài liệu này. Đối chiếu SHA-256 tất cả
file có trước nhiệm vụ: không file cũ nào thay đổi, gồm code US3.5 chưa commit,
FE, .gitignore và file untracked bất thường. Không stage/commit/push, không đổi
.env, không chạy migration/seed, không đọc/ghi checkpoint production.
