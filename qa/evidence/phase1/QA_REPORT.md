# FoodOrder — Báo cáo kiểm tra và vá lỗi

Ngày kiểm tra: **20/12/2026**, môi trường WSL/Linux. Repository: https://github.com/HAMXYZ/FoodOrder. Website được cung cấp: https://foodorder-frontend-q7hn.onrender.com/.

## 1. Tổng quan tình trạng dự án

**Chưa đủ điều kiện nghiệm thu production.** Các luồng mua hàng và gợi ý mặc định đã được kiểm thử cục bộ qua frontend → FastAPI → SQLite. Chế độ học online tùy chọn còn một lỗi cá nhân hóa High đã tái hiện; website Render bị chặn HTTP 429 trong lần truy cập kiểm tra.

- Nhánh sửa lỗi: `fix/full-project-qa-20261220`.
- Commit nền: `a8e3f35` — `Update navigation and recommendation refresh`.
- Working tree ban đầu sạch. Không commit, push, deploy hoặc ghi vào database production.
- Runtime đã dùng: Python **3.14.4**, Node **24.22.2**, npm **11.19.1**. Không xác nhận lại Windows/Python 3.12 từ README cũ.
- Trước sửa: **106 test có sẵn qua**. Tuy nhiên, 7 ca hồi quy mới ban đầu phát hiện lỗi; một ca giỏ hàng bổ sung cũng thất bại trước khi vá.
- Sau sửa: **124 test qua, 1 xfailed**. XFAIL là lỗi còn mở, không phải PASS; chạy riêng với `--runxfail` cho kết quả FAIL có assertion cụ thể.
- Trình duyệt Chromium: **6/6 ca qua**, gồm ba kịch bản trên desktop và điện thoại mô phỏng Pixel 7.
- TypeScript check và production build Next.js **thành công**. Backend import/khởi động/compile thành công; dự án không định nghĩa tác vụ build wheel riêng.
- `npm audit`: từ 1 Critical + 1 Moderate xuống **0 advisory được báo**. `pip-audit` trên requirements đã sửa: **0 advisory được báo**. Đây không phải bảo đảm không còn lỗ hổng.

### Phạm vi mã nguồn và kết nối

Đã kiểm tra cây source, entry point, API, validator, model, dịch vụ, script vận hành, test, cấu hình, assets và CSV. [source-inventory.json](qa/evidence/source-inventory.json) ghi danh mục/hash mã và **37 route**; không bao gồm nội dung biến môi trường bí mật.

| Thành phần | Thực tế trong checkout |
|---|---|
| Frontend | Next.js App Router, React, TypeScript; `/` và `/admin`; `FE/src/components/food/full-app.tsx` là ứng dụng chính |
| Giao tiếp | `FE/src/lib/api.ts` gọi trực tiếp FastAPI bằng Bearer token; checkout này **không có BFF** |
| Backend | `foodorder.api.main:app`, chạy với `--app-dir BE/src` hoặc `--app-dir src` từ BE |
| Database | SQLAlchemy async + SQLite/aiosqlite mặc định; 17 bảng ứng dụng, 4 bảng online được tách metadata và migration thủ công |
| Dữ liệu | 9 món seed + 25 món CSV; CSV gồm 40 ID nguồn, 366 train, 108 test, 474 tổng; không biến ID nguồn thành tài khoản web |
| Phiên đăng nhập | Token ngẫu nhiên, database lưu digest, hạn 24 giờ; đăng xuất thu hồi phiên; đổi mật khẩu thu hồi tất cả phiên |
| LinUCB mặc định | Replay tương tác riêng của tài khoản để dựng mô hình ở mỗi yêu cầu |
| LinUCB online | Bật bằng `FOODORDER_ONLINE_LEARNING=1`, đọc generation đã publish, cần migration và worker riêng |

Mọi server ghi dữ liệu trong đợt kiểm tra đều dùng SQLite tạm. E2E ghi tài khoản, đơn và review kiểm thử thật vào database tạm, qua API; không chèn dữ liệu giả vào production. Bộ CSV gốc không bị chỉnh sửa.

## 2–6. Lỗi phát hiện, mức độ, nguyên nhân, tái hiện và cách sửa

Dòng code dưới đây tính theo bản sau vá; commit nền lưu nguyên trạng bản trước để đối chiếu.

| ID | Mức độ | Nguyên nhân và cách tái hiện | File/dòng liên quan | Xử lý |
|---|---|---|---|---|
| C01 | Critical — dependency | `npm ci`, `npm audit`: Next.js 16.3.8 thuộc khoảng ảnh hưởng nhiều advisory. Không thử khai thác website. Một số tính năng có điều kiện khai thác không được ứng dụng này sử dụng, ví dụ image optimization đang unoptimized. | `FE/package.json:21`, `FE/package-lock.json` | Nâng trong cùng major lên 16.5.3, cập nhật lock và semver bắc cầu; check/build/E2E/audit lại. |
| H01 | High | POST thêm giỏ hai lần với cùng `request_key`: Interaction được chống trùng nhưng số lượng CartItem vẫn tăng hai lần; retry sau checkout còn tạo lại giỏ. | `BE/src/foodorder/api/main.py:359` | Kiểm tra sự kiện đã xử lý trước khi tăng số lượng, dưới khóa theo khách. Retry hợp lệ trả giỏ hiện tại; khác món/số lượng/lựa chọn không còn tồn tại trả 409. Retry sau checkout/xóa dòng không tạo lại món. Không thêm schema. |
| H02 | High | Đơn COD hoàn thành luôn UNPAID; learner yêu cầu completed + paid nên không nhận purchase/rating từ luồng mua thực tế. API đơn cũng không công khai payment_status để kiểm tra. | `BE/src/foodorder/api/main.py:497`; `BE/src/foodorder/validators/contracts.py:109`; `BE/src/foodorder/services/commerce.py:182`; `FE/src/components/food/full-app.tsx:610` | Thêm xác nhận `payment_received` chỉ cho admin khi hoàn thành COD. Nút ghi rõ “Hoàn thành · Đã thu tiền COD”. Cập nhật payment và status trong cùng giao dịch, đưa trạng thái thanh toán vào API. Không có xác nhận thì vẫn UNPAID; không sửa đơn lịch sử. Test xác nhận purchase/rating được bind, A/b đổi và khôi phục đúng từ DB. |
| H03 | High | Khi khôi phục trang, một lỗi recommendations 503 làm `Promise.all` thất bại rồi frontend xóa phiên đăng nhập hợp lệ và không nạp giỏ/đơn. | `FE/src/components/food/full-app.tsx:322`, `:433`; `FE/src/lib/api.ts:148` | ApiError mang HTTP status; tải giỏ/đơn/gợi ý độc lập bằng allSettled; chỉ xóa phiên khi 401. E2E chặn riêng recommendations để tái hiện outage và kiểm tra giỏ vẫn có dữ liệu. |
| H04 | High | Thêm size L, admin tắt customizable hoặc đổi nhóm topping: GET cart gọi lại priced_options rồi trả 422 cho toàn bộ giỏ; UI không đọc/xóa được dòng lỗi. | `BE/src/foodorder/services/commerce.py:108`; `FE/src/lib/api.ts:51`; `FE/src/components/food/full-app.tsx:1842` | Giữ nguyên lựa chọn, trả invalid_reason; giá và tổng `null` khi không thể định giá, can_checkout=false. UI yêu cầu xóa/chọn lại; không hiển thị tổng giả bằng 0. Có integration và E2E hai kích thước màn hình. |
| H05 | High | Trang admin trên Pixel 7: hàng tab không wrap đẩy scrollWidth lên 743px trong clientWidth 412px. Modal tính theo layout viewport bị kéo rộng; click nút xử lý đơn bị nội dung khác chắn. | `FE/src/app/foodorder.css:568` | Thêm `flex-wrap: wrap`. Đo sau sửa: innerWidth/clientWidth/scrollWidth đều 412; admin hoàn thành đơn qua trình duyệt mobile thành công, không force click. |
| M01 | Medium | Nút lịch sử đơn duy nhất nằm trong nav bị ẩn dưới 1000px; không có lối thay thế. Nhãn Giỏ hàng cũng bị ẩn trên điện thoại, mất tên truy cập của nút. | `FE/src/app/foodorder.css:931`; `FE/src/components/food/full-app.tsx:802`, `:2155` | Thêm “Đơn hàng của tôi” trong modal tài khoản và aria-label cho Giỏ hàng. E2E mobile mở lịch sử qua tài khoản rồi đánh giá đơn. |
| M02 | Medium | `_current_reward` chỉ kiểm tra thời gian rating không ở tương lai/trước decision, bỏ qua giới hạn rating_window; sửa review sau 31 ngày vẫn được học. | `BE/src/foodorder/services/linucb_learning.py:433` | Kiểm tra thời gian review so với decision và cửa sổ chính sách; ngoài cửa sổ trả expired. Unit test trước FAIL, sau qua. Review vẫn được lưu; chỉ loại khỏi cập nhật mô hình. |
| M03 | Medium | revision chỉ hash Interaction; admin ngừng bán món hoặc worker publish generation mới nhưng revision không phản ánh thay đổi danh sách/mô hình. | `BE/src/foodorder/services/commerce.py:314` | Hash thêm generation và ranking hiện tại cùng ID/tên/giá. Refresh không tự tạo tương tác và vẫn deterministic nếu đầu vào không đổi. Test việc ngừng bán thay revision và loại món. |
| M04 | Medium | Validator chung strip mọi string; frontend cũng trim mật khẩu. Đăng ký mật khẩu có khoảng trắng hai đầu nhưng bản đã bỏ khoảng trắng vẫn đăng nhập được. | `BE/src/foodorder/validators/contracts.py:8`, `:18`, `:31`, `:40`; `FE/src/components/food/full-app.tsx:65` | Ghi đè StringConstraints cho trường password, giữ giới hạn độ dài; frontend giữ nguyên password. Test API và browser kiểm tra đúng chuỗi. Không đổi hash tài khoản cũ; tài khoản tạo trước đây vẫn dùng đúng giá trị đã lưu lúc tạo. |
| M05 | Medium | Điểm 4.5–4.9 và hàng trăm lượt mẫu bật mặc định, kể cả món mới chưa có review thật. Bộ lọc “đánh giá cao” trong chat chỉ dùng điểm mẫu. | `BE/src/foodorder/services/demo_ratings.py:27`; `BE/src/foodorder/services/assistant_logic.py:117`; `FE/src/components/food/full-app.tsx:1482` | DEMO_RATINGS mặc định 0; giữ opt-in có nhãn, không xóa chức năng. Sắp xếp đánh giá cao dùng review thật/điểm CSV có nguồn. Test mẫu chỉ bật cờ trong test chuyên biệt. |
| M06 | Medium | Provider trả JSON dạng list/null hoặc phần tử output sai kiểu: `.get` ném AttributeError, thành lỗi 500 thay vì lỗi dịch vụ có kiểm soát. | `BE/src/foodorder/services/chat.py:32` | Kiểm tra envelope và kết quả là dict, bắt lỗi cấu trúc ở biên provider, trả 503. Bốn payload lỗi được chạy bằng HTTP MockTransport; chưa gọi LLM thật. |
| M07 | Medium — dependency | pip-audit báo advisory ở dnspython, opentelemetry-api và các dependency được kéo vào qua python-jose; source đang dùng opaque session và không import jose. | `BE/requirements.txt:1`; `BE/requirements-lock.txt:1` | Bỏ dependency jose không dùng và các gói chỉ được nó kéo vào; vá dnspython 2.9.2, pin opentelemetry-api 1.46.2. Cài sạch trong venv riêng, pip check và chạy toàn bộ backend tests. Không thay cơ chế mật khẩu/phiên. |

Nguồn advisory đối chiếu: [Next.js GHSA-2464-fhr4-w9xw](https://github.com/advisories/GHSA-2464-fhr4-w9xw), [semver GHSA-rfgr-cjwv-66j6](https://github.com/advisories/GHSA-rfgr-cjwv-66j6). Danh sách đầy đủ nằm trong JSON audit trước/sau ở `qa/evidence/`; kết quả package scanner không chứng minh mọi đường khai thác đều reachable trong ứng dụng.

## 7. File đã chỉnh sửa và thêm

| Nhóm | File |
|---|---|
| API, validation | `BE/src/foodorder/api/main.py`, `BE/src/foodorder/validators/contracts.py` |
| Nghiệp vụ, AI | `BE/src/foodorder/services/commerce.py`, `linucb_learning.py`, `assistant_logic.py`, `chat.py`, `demo_ratings.py` trong cùng thư mục |
| Cấu hình dependency | `BE/.env.example`, `BE/requirements.txt`, `BE/requirements-lock.txt`, `FE/package.json`, `FE/package-lock.json` |
| Frontend | `FE/src/components/food/full-app.tsx`, `FE/src/lib/api.ts`, `FE/src/app/foodorder.css` |
| Backend test | `BE/tests/test_backlog.py`, thêm `BE/tests/test_qa_units.py` |
| So sánh thuật toán | Thêm `BE/scripts/compare_linucb.py`; giữ script content ridge cũ |
| E2E | Thêm `FE/playwright.config.ts`, `FE/tests/e2e/foodorder.spec.ts`, `qa/serve_test_backend.py` |
| Tài liệu, minh chứng | `README.md`, `QA_REPORT.md`, `qa/evidence/*` |

Không chỉnh cấu trúc bảng production, không chạy migration trên production, không chỉnh bộ CSV, không xóa chức năng hoặc lịch sử người dùng. Payload cart ở trạng thái cấu hình lỗi được mở rộng rõ ràng với nullable amounts và invalid_reason; client trong dự án đã cập nhật đồng bộ.

## 8. Kiểm thử trước và sau

### Minh chứng có thể mở lại

| Kiểm tra | Trước | Sau | Minh chứng |
|---|---|---|---|
| Bộ backend sẵn có và hồi quy mới | 106 test cũ qua; 6 ca QA đầu FAIL | 124 qua, 1 xfailed trong 125 ca | [before](qa/evidence/backend-before.txt), [6 lỗi mới](qa/evidence/regressions-before.txt), [after](qa/evidence/backend-after.txt), [inventory](qa/evidence/test-inventory.txt) |
| Toán LinUCB + biên reward | 2 test tham chiếu qua, test rating window FAIL | Toàn bộ unit qua | [units-before](qa/evidence/units-before.txt), [backend-after](qa/evidence/backend-after.txt) |
| Giỏ có options lỗi thời | GET cart 422, ca tái hiện FAIL | Đọc/xóa được, checkout bị chặn | [before](qa/evidence/cart-options-before.txt), backend và E2E sau |
| Cá nhân hóa online dùng chung | Chưa có test trong bộ ban đầu | Lỗi vẫn tái hiện, chạy --runxfail cho FAIL thật | [known failure](qa/evidence/shared-personalization-known-failure.txt) |
| TypeScript | Thành công | Thành công | [before](qa/evidence/frontend-check-before.txt), [after](qa/evidence/frontend-check-after.txt) |
| Next production build | 16.3.8 thành công | 16.5.3 thành công | [before](qa/evidence/frontend-build-before.txt), [after](qa/evidence/frontend-build-after.txt) |
| Backend compilation/dependency | Cài requirements gốc và chạy tests được | compileall + pip check thành công trên venv cài sạch | [compile](qa/evidence/backend-compile.txt), [pip check](qa/evidence/pip-check.txt) |
| Browser desktop/mobile | Không có bộ E2E trong repository; mobile admin lỗi khi bổ sung test | 6/6 qua | [mobile trước sửa CSS](qa/evidence/e2e-mobile-diagnostic.txt), [E2E cuối](qa/evidence/e2e-after.txt), [JSON](qa/evidence/e2e-results.json) |
| Npm audit | 1 Critical, 1 Moderate | 0 | [before](qa/evidence/npm-audit.json), [after](qa/evidence/npm-audit-after.json) |
| Pip audit manifest | Có advisory, có ID trùng do nguồn feed | 0 | [before](qa/evidence/pip-audit.json), [after](qa/evidence/pip-audit-after.json) |
| Website công khai | GET trả 429, hibernate-rate-limited | Không thay cấu hình/deploy nên chưa nghiệm thu lại | [HTTP evidence](qa/evidence/production-readonly.txt) |

Backend gồm **16 unit test và 109 integration/acceptance scenario**, trong đó một scenario online còn lỗi được đánh dấu xfail(strict=True). TestClient dùng ASGI với SQLite thật nhưng không đi qua mạng; E2E dùng trình duyệt, Next production server và Uvicorn qua HTTP thật.

Ba kịch bản browser chạy trên cả desktop và Pixel 7:

1. Đăng ký/đăng nhập có mật khẩu chứa khoảng trắng; kiểm tra customer bị chặn admin; refresh gợi ý; tìm kiếm/lọc; chặn số lượng 0; đặt đơn; admin chế biến/thu COD/hoàn thành; lịch sử; review; đăng xuất và xác nhận token cũ bị thu hồi.
2. Cố ý intercept riêng recommendations thành 503 để thử mất dịch vụ; giỏ/đơn/phiên vẫn tải từ backend thật. Hai ca này là fault injection có khai báo, không phải bằng chứng dịch vụ gợi ý production hoạt động.
3. Người mua chọn size L; admin tắt cấu hình tùy chọn qua API; reload giỏ, thấy lý do lỗi, checkout bị vô hiệu hóa và xóa món được qua UI.

Ảnh: [desktop](qa/evidence/desktop.png), [mobile](qa/evidence/mobile.png), [admin desktop](qa/evidence/desktop-admin.png), [admin mobile](qa/evidence/mobile-admin.png), [admin mobile trước sửa](qa/evidence/mobile-admin-before.png).

Các kiểm tra API khác bao phủ: đăng ký trùng/invalid, trường role chèn thêm, quyền sở hữu giỏ/đơn/review, hết phiên, khóa người dùng, đổi mật khẩu, giá server, size/topping sai, giỏ trống, availability đổi sau thêm giỏ, giá đổi sau preview, checkout đồng thời, trạng thái đơn sai thứ tự, lý do hủy, edit review không tạo trùng, restart giữ giỏ/mô hình, admin CRUD/giá 0, catalog import giữ sửa đổi, chatbot lọc và không thực hiện đặt hàng.

Giới hạn nghiệm thu: chưa chạy Safari/Firefox, thiết bị điện thoại vật lý, kiểm tra accessibility đầy đủ, kiểm thử tải, MariaDB thật, dịch vụ thanh toán hoặc LLM thật. Có hai deprecation warning từ thư viện backend; không che bằng tắt warning. Lúc đầu Chromium thiếu thư viện Linux; đã chạy được sau khi giải nén thư viện runtime trong `/tmp`, không sửa cấu hình hệ thống bằng sudo.

## 9. Kiểm tra LinUCB

### File liên quan

| File | Vai trò |
|---|---|
| `BE/src/foodorder/services/linucb_core.py` | DecisionContext, A/b/theta, điểm UCB, cập nhật, serialize/restore, kiểm tra số hữu hạn và positive definiteness |
| `BE/src/foodorder/services/recommendation_model.py` | 35 đặc trưng món + 22 đặc trưng lịch sử; history_profile, contextual_vector, vector, hàm fit ridge cho script cũ |
| `BE/src/foodorder/services/commerce.py:211` | Replay theo người, candidate đang bán, prior, ranking, revision, decision log |
| `BE/src/foodorder/services/linucb_learning.py` | RewardPolicy, attribution, kiểm chứng purchase/review, generation, ledger, publication |
| `BE/src/foodorder/models/linucb_learning_store.py` | 4 bảng lưu online ngoài Base.metadata |
| `BE/src/foodorder/models/extended.py` | Interaction, Review, CatalogFacts, DatasetRating, DatasetImport |
| `BE/src/foodorder/api/main.py` | API gợi ý và phát sinh/bind view/cart/purchase/rating |
| `BE/src/foodorder/services/dataset_loader.py`, `config/catalog.py` | Dữ liệu train, kiểm tra split, danh mục/nguyên liệu, mức tham khảo |
| `BE/src/foodorder/services/chat.py` | Dùng ranking cho trợ lý; không phải bộ LinUCB khác |
| `BE/scripts/migrate_linucb_learning.py`, `learn_linucb.py` | Migration opt-in và một chu kỳ worker có enable rõ ràng |
| `BE/scripts/evaluate_dataset.py` | Đánh giá content ridge, **không** phải benchmark LinUCB online |
| `BE/scripts/compare_linucb.py` | Benchmark mới, cùng split/đặc trưng/candidate/seed giữa các policy |
| `BE/tests/test_linucb_core.py`, `test_linucb_learning.py`, `test_qa_units.py`, `test_backlog.py` | Kiểm thử toán, lưu trữ, attribution và cá nhân hóa |
| `FE/src/components/food/full-app.tsx`, `FE/src/lib/api.ts` | Tải gợi ý, refresh, chuyển decision_id vào hành vi |

### Đối chiếu công thức

Đây là **shared-parameter linear contextual UCB**, không phải disjoint LinUCB có một A riêng cho từng món:

```text
A₀ = λ I, b₀ = 0; λ = 1, alpha = 0.25
θ = solve(A, b)
p(x) = θᵀ x + alpha × sqrt(xᵀ solve(A, x))
A ← A + x xᵀ
b ← b + reward × x
```

Mặc định ứng dụng dựng một model shared-parameter **riêng theo lịch sử từng người**. Khi bật online, model được publish lại là **một model chung giữa người dùng**; hai nghĩa “shared” này cần được phân biệt.

- `linucb_core.py:66` khởi tạo A/b đúng. `:145` dùng Cholesky A=LLᵀ; norm của solve(L,x) bằng căn phương sai cần tính. `:179` cập nhật đúng outer product và reward×x. Theta được tính lại sau mỗi update/restore.
- Unit test tham chiếu độc lập dùng `numpy.linalg.solve`, 20 cập nhật, so A/b và điểm; serialize/restore rồi update tiếp cho cùng state. Không kiểm tra bằng cách chép lại nguyên implementation.
- Duy trì float64; từ chối NaN/Inf, schema/dimension sai, state không đối xứng/không positive definite. Serving model chặn update trực tiếp.
- 35 đặc trưng: bias, giá/250000, calo/1000, cay/3, chay, các cờ thông tin đã biết, 16 danh mục và 11 nguyên liệu. 22 phần thêm: 17 affinity danh mục gồm unknown, 4 độ tương đồng số, 1 cờ có lịch sử. Các scalar chuẩn hóa được cap; vector đầy đủ **không unit-normalize theo L2**, nên độ lớn feature/category ảnh hưởng exploration.
- Alpha cố định 0.25; chưa có tuning/ablation hoặc khoảng tin cậy từ người dùng thực. Greedy trong thí nghiệm đặt alpha=0. Candidate score phục vụ cộng thêm **0.1 × prior** từ train, nên điểm trả API không phải UCB thuần túy.

### Reward, cập nhật và lưu trữ

| Chế độ | Reward và cơ chế |
|---|---|
| Mặc định | View .1; cart .4; purchase .8 khi order hoàn thành; rating `(stars−3)/2` trong [-1,1]. Replay tất cả Interaction của tài khoản, mỗi event một update; quantity được lưu nhưng không nhân số lần update. Review edit thay reward cùng event. |
| Online tùy chọn | View 0; cart .15; purchase .6; rating [-.5,-.25,0,.5,1]. Một decision chọn nguồn ưu tiên rating > purchase > cart > view, tránh cộng tất cả nguồn của cùng decision. Purchase/review phải thuộc completed + paid, đúng người/món/decision và attribution window. |
| Lưu mặc định | Không lưu A/b trực tiếp; lưu Interaction rồi dựng lại khi gọi API. Restart giữ điểm nếu catalog và history không đổi; test hai người sở thích trái ngược và restart đã qua. |
| Lưu online | Decision lưu x/schema/revision tại thời điểm phục vụ; binding liên kết nguồn; worker replay ledger và publish A/b trong generation bất biến cùng transaction. Chu kỳ không đổi giữ generation, sửa review được reconcile. Test roundtrip và đọc lại qua session mới đã qua. |

Default profile được dựng từ **catalog hiện tại** cho cả lịch sử, và dùng một profile tổng hợp hiện tại để replay tất cả event. Vì vậy đây không phải phục hồi đúng snapshot đặc trưng từng thời điểm; admin sửa món có thể đổi cách mô hình diễn giải lịch sử. Không chỉnh schema hoặc viết lại lịch sử trong đợt vá này.

Các kết quả hành vi:

- Người mới: cold_start có bonus khám phá và prior train; không cần tạo lịch sử giả.
- Món mới chưa review/source: vector hợp lệ, dùng prior trung bình train; test cold start có sẵn và test chuẩn hóa qua.
- Hai người có cùng chuỗi mua nhưng review trái ngược: **chế độ mặc định phân biệt được**, ca QA chuyên biệt đã qua.
- Refresh gửi yêu cầu thật, đọc catalog/hành vi mới và không tạo Interaction. Không có thay đổi đầu vào thì trả cùng ranking là hành vi đúng, không ép đảo món ngẫu nhiên.
- Không lặp dish_id trong một response; bài test kiểm tra unique. Tên món trong 34 món gốc không trùng chính xác sau chuẩn hóa khoảng trắng/chữ thường; vẫn có thể có món gần giống về nội dung giữa seed và CSV, chưa có product identity để gộp tự động.
- Có bằng chứng mô hình học: A/b đổi với phản hồi thật trên DB kiểm thử, rating âm/dương làm khác ranking, trạng thái khôi phục đồng nhất. Không chỉ trả random/popularity.
- **Ngoại lệ còn mở:** online dùng chung cho hai người có cùng profile nhưng review đối nghịch trả cùng hai điểm `(0.67786855, 0.49809928)` trong ca chạy riêng. Đây là lỗi thiếu ngữ cảnh phân biệt sở thích; kiểm thử ghi FAIL, không suy diễn thành PASS.

### Thực nghiệm Random / Popularity / Greedy / LinUCB

Đã chạy cùng script mới trên source commit nền trong thư mục tạm và source đã vá; metric không đổi. Điều này phù hợp vì đợt vá sửa giao dịch/attribution/UI, giữ công thức UCB và đặc trưng mặc định. Thí nghiệm này không đo tác động của việc xác nhận COD trong học online.

Thiết lập: seed 42, λ=1, alpha=.25, 57 chiều; 366 train, 108 holdout gốc, không trùng cặp user–dish; lấy **29 người có ít nhất một holdout ≥4 sao** để tính ranking. Mọi policy dùng cùng candidate món chưa thấy và k=5. Random là thứ tự seed cố định; Popularity dùng trung bình sao train có smoothing; Greedy và LinUCB cùng feature/reward/prior, chỉ khác exploration.

| Policy | NDCG@5 trước → sau | Recall@5 trước → sau | Precision@5 trước → sau |
|---|---:|---:|---:|
| Random | .239615 → .239615 | .390805 → .390805 | .103448 → .103448 |
| Popularity | .222034 → .222034 | .304598 → .304598 | .103448 → .103448 |
| Greedy | .204045 → .204045 | .339080 → .339080 | .103448 → .103448 |
| LinUCB | .247222 → .247222 | .390805 → .390805 | .117241 → .117241 |

**Không kết luận LinUCB vượt trội về thống kê.** Dữ liệu ít, Random chỉ có một seed, không confidence interval, không logging propensity nên không thể suy ra CTR, regret hay giá trị exploration online. Đặc biệt **40/40 người có train muộn hơn ít nhất một dòng test**: tập chia gốc không phải time-forward. Thí nghiệm giữ nguyên dữ liệu và công khai giới hạn này.

Phân tích độ nhạy chỉ xếp các món có nhãn holdout: NDCG@5 Random .825525, Popularity .793402, Greedy .837954, LinUCB .835799. Greedy nhỉnh hơn LinUCB trong cách chấm này. Recall=1 ở đây vì tập ứng viên quá nhỏ, không dùng con số đó để quảng bá chất lượng. Chấm full catalog coi món không có nhãn là không relevant, có bias riêng.

Minh chứng gồm hash từng CSV, seed, tham số và protocol: [trước](qa/evidence/linucb-comparison-before.json), [sau](qa/evidence/linucb-comparison.json), [stdout](qa/evidence/linucb-comparison.txt). Script content ridge cũ cũng được chạy riêng: [kết quả](qa/evidence/content-ridge.json), không đánh tráo metric ridge thành chất lượng LinUCB.

## 10. Lỗi và giới hạn chưa xử lý

| ID | Mức độ/trạng thái | Vấn đề, nguyên nhân và lý do chưa sửa |
|---|---|---|
| O01 | **High, tái hiện bằng test** | Online model dùng chung + history_profile không xét dấu reward. Hai người có cùng phân bố lịch sử tạo x giống nhau, cùng global θ nên điểm giống nhau dù sở thích ngược. `recommendation_model.py:46`, `commerce.py:228`, `linucb_learning.py:545`. Cần đổi schema đặc trưng hoặc lưu model theo người, có kế hoạch chuyển generation; xin xác nhận thay đổi lớn trước. Giữ flag mặc định tắt. |
| O02 | High, hardening còn thiếu | Không có rate limit ở register/login/chat; password hashing synchronous trong async route, mutation SQLite giữ khóa ghi, có thể giảm khả năng chịu tải. `api/main.py:122`, `:136`, `core/database.py:27`. Chưa stress test; không tuyên bố đã khai thác DoS. Cần thiết kế giới hạn tại proxy/shared store theo môi trường triển khai, không thêm limiter RAM dễ sai cho nhiều instance. |
| O03 | Medium, thiết kế hiện tại | Bearer token ở localStorage, mã JS cùng origin có thể đọc nếu xuất hiện XSS. `full-app.tsx:53`, `:556`. Không phát hiện XSS thực thi trong các đường đã kiểm tra; React escape các text thông thường. Chuyển HttpOnly cookie/BFF và CSRF là đổi luồng auth cần thiết kế/kiểm thử riêng. |
| O04 | Medium, dữ liệu đánh giá | Split không theo thời gian; sửa split đồng nghĩa đổi protocol/dữ liệu đánh giá. Đã đo và báo rõ thay vì sửa CSV gốc hoặc báo metric đẹp hơn. Cần time split có version và nhiều seed/CI. |
| O05 | Medium, giới hạn thuật toán | Replay mặc định dùng catalog/profile hiện tại cho sự kiện cũ; thiếu snapshot lịch sử và cơ chế decay/cap một lượt xem lặp lại. Refresh/đánh giá mới vẫn học nhưng chưa phản ánh đầy đủ preference drift. Cần schema/sự kiện có version; không bịa snapshot quá khứ. |
| O06 | Medium, hiệu năng | Catalog dùng nhiều truy vấn mỗi món; recommendation replay toàn bộ history và giải hệ sau từng event; polling mỗi 10 giây có thể log decision dù người dùng không thật sự xem thẻ. `commerce.py:71`, `:211`, `full-app.tsx:448`. Chưa load test để định lượng. Batch query/cache/version/visibility logging cần thêm benchmark trước thay kiến trúc. |
| O07 | Medium, chưa xác minh | MariaDB/MySQL chưa có cấu hình/driver/môi trường thử trong checkout; SQLite không chứng minh tương đương. Numeric(10,2) của tổng đơn có thể không chứa giỏ giá trị rất lớn dù validator từng món hợp lệ; chưa có test trên MySQL strict mode. Không sửa schema production; cần thống nhất giới hạn đơn và migration có backup. |
| O08 | Blocked, production | GET website trả HTTP 429 `x-render-routing: hibernate-rate-limited`. Không có bằng chứng current production CORS/backend/database/persistence/auth hoạt động. Cần chủ dịch vụ khôi phục quota/dịch vụ rồi nghiệm thu staging/production có kiểm soát. |
| L01 | Low | `BE/legacy/*` và `BE/src/foodorder/schemas/api.py` không nằm trong import graph runtime hiện tại; component UI button/use-overlay cũng không được app chính dùng. Giữ lại tránh xóa chức năng/tài liệu lịch sử ngoài phạm vi; đánh dấu dọn ở PR riêng. |
| L02 | Low | README cũ dẫn nhiều file `docs/*` không có trong checkout, một số `.cmd` bị lỗi dấu/encoding; script demo còn mô tả hai phiên riêng trái với shared session v4. Đã thêm tài liệu QA và cập nhật các đoạn thay đổi trực tiếp; chưa kiểm thử/chỉnh lại toàn bộ script Windows. |

Không có thông tin đăng nhập production hoặc model key trong checkout được dùng để kiểm thử. Không thử tạo tài khoản/đơn/review trên website công khai. Không chạy Alembic/migration, seed, init_db hay worker với cấu hình production.

## 11. Cải tiến và thay đổi lớn cần xác nhận

Ưu tiên tiếp theo:

1. **O01 — cá nhân hóa online:** tạo feature schema v2 có phần sở thích dương/âm theo danh mục từ feedback đã kiểm chứng, bên cạnh history frequency hiện tại. Ghi vector tại thời điểm quyết định; namespace/version generation riêng; không nạp vector 57 chiều cũ vào schema mới. Giữ model/ledger v1 và cung cấp rollback. Trước migration cần snapshot/backup, chạy shadow và đối chiếu hai người sở thích đối nghịch, restart, attribution, review edit và no-duplication. Phương án khác là model publish theo người; chưa chọn/triển khai phương án này vì thay đổi kiến trúc lưu trữ.
2. Khôi phục dịch vụ Render, xác minh biến môi trường build, HTTPS/CORS, disk persistence/backup. Chạy cùng acceptance trên staging trước khi xin deploy; không lấy local PASS thay thế production.
3. Rate limit đăng nhập/chat ở proxy hoặc shared store; đặt ngân sách sử dụng provider, theo dõi request/latency/error, xử lý hash ở worker thread phù hợp; thiết kế session HttpOnly nếu chuyển sang BFF/same origin.
4. Đánh giá lại trên time split có version, nhiều seed và dữ liệu đủ lớn. Thu thập impression/feedback/propensity nếu muốn đánh giá policy online; không suy ra hiệu quả kinh doanh từ 108 rating holdout.
5. Tối ưu N+1/replay/polling dựa trên profile tải; bổ sung CI cho backend, production frontend build, E2E, dependency audit. Không cấu hình tự động deploy trong phạm vi này.
6. Thống nhất giới hạn tổng đơn với Numeric database, test driver MariaDB và kế hoạch migration trước khi hỗ trợ database đó chính thức; rà soát tài liệu/encoding Windows và mã dư thừa ở thay đổi riêng.

**Phần cần chủ dự án xác nhận trước khi tiếp tục là mục 1: đổi đặc trưng và version/migration model online.** Đợt này đã có mã tái hiện, số điểm bằng nhau và phương án acceptance để duyệt; chưa áp dụng thay đổi lớn hay tác động dữ liệu cũ.

## 12. Mức độ sẵn sàng triển khai

- **Local, chế độ gợi ý mặc định:** các chức năng chính qua unit/integration và browser desktop/mobile trong phạm vi nêu trên; có thể dùng cho review/nghiệm thu cục bộ.
- **Online feature flag:** chưa đạt yêu cầu cá nhân hóa cho trường hợp sở thích đối nghịch; không bật production dựa trên báo cáo này.
- **Production:** chưa duyệt triển khai. Còn lỗi O01, thiếu hardening quan trọng, chưa kiểm chứng môi trường lưu trữ/backend thật và website hiện trả 429.

Toàn bộ thay đổi đang ở nhánh local để xem diff. Không push hoặc deploy. Khi duyệt bước tiếp theo cần tách việc chấp thuận thiết kế/migration khỏi chấp thuận triển khai production.
