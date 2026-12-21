# FoodOrder — QA và LinUCB online v2

**Nghiệm thu cuối 21/12/2026:** xem mục 15. Đã chạy lại 151 backend/thuật toán, 6 E2E chức năng và 2 E2E online; typecheck/build/compile thành công. Giữ nguyên V2 và kết quả nghiên cứu. Đạt kiểm thử local; chưa xác nhận production.

**Mô phỏng dài hạn:** xem mục 14. Đã chạy 5 kịch bản × 30 seed × 1.000 lượt với 7 policy; kết quả tổng hợp được ghi riêng, không thay kết luận dữ liệu thật ở mục 13. Giữ nguyên V2.

**Cập nhật vòng đánh giá chất lượng:** xem mục 13. Đã chạy validation riêng và temporal test; chưa có bằng chứng thay V2. Popularity đạt NDCG@5 .3082, V2 .2355, candidate chọn trên validation .2414. Đây là protocol mới, không so trực tiếp với metric lịch sử ở mục 8. Mã phục vụ và các bản vá trước được giữ nguyên.

Cập nhật ngày **21/12/2026**. Nhánh: `fix/full-project-qa-20261220`. Commit nền vẫn `a8e3f35`; thay đổi chưa commit/push/deploy. Các mục 1–14 ghi lại những vòng vá lỗi/thực nghiệm được duyệt trước. Vòng nghiệm thu cuối giữ nguyên thuật toán và dữ liệu, chỉ cập nhật tài liệu và công cụ kiểm tra.

Báo cáo vòng đầu, danh sách 13 nhóm lỗi đã vá và minh chứng lịch sử được giữ tại [QA vòng 1](qa/evidence/phase1/QA_REPORT.md). Các đường dẫn `qa/evidence/...` trong bản lưu đó tính từ repository root. Không thay bộ CSV hoặc dữ liệu production.

## 1. Tổng quan sau bản vá v2 — lần chạy 20/12/2026

**Đã sửa lỗi cá nhân hóa online và kiểm thử thành công ở local. Chưa duyệt production.**

- **135/135 backend test qua**, không còn xfail. Bao gồm đủ 124 test đã qua trước đó, ca lỗi cũ được chuyển thành hồi quy thường và 10 test mới.
- **6/6 E2E hiện có qua**, thêm **2/2 E2E online v2** trên desktop/Pixel 7 qua.
- TypeScript check, frontend production build và Python compile thành công.
- Diễn tập CLI status → upgrade v1→v2 → thêm đơn mới → rollback → upgrade lại → status thành công; giữ nguyên đơn trước và sau migration.
- LinUCB v2 phân biệt sở thích đối nghịch, thích nghi với phản hồi mới/đổi review, và khôi phục model sau restart. Công thức có trọng số đã đối chiếu bằng hệ phương trình độc lập.
- **Benchmark offline chưa chứng minh chất lượng tốt hơn:** NDCG@5 v2 .214066, v1 .219355, Random .239615 trên cùng protocol online được mô phỏng từ CSV. Không chỉnh số liệu hoặc tune theo holdout để làm đẹp kết quả.
- Render: phân tích phản hồi 429 đã lưu và tài liệu chính thức; **0 request mới tới website production** trong đợt này. Chưa có kết nối Render được xác nhận để đọc log/quota.

Môi trường: Python 3.14.4, Node 24.22.2, npm 11.19.1, SQLite cục bộ; Next.js 16.5.3. Kiến trúc mua hàng và giao diện chính được giữ. Vẫn 17 bảng ứng dụng + 4 bảng online; không thêm bảng hoặc thay cấu trúc bảng trong migration v2.

## 2. Nguyên nhân chính xác của lỗi cá nhân hóa

V1 gồm hai yếu tố kết hợp:

1. `history_profile` chỉ đếm danh mục và trung bình thuộc tính của các món từng tương tác. Nó không phân biệt rating thích/không thích. Hai người mua cùng hai món nhưng chấm 5/1 và 1/5 tạo cùng profile, do đó cùng x cho mỗi candidate.
2. Online v1 nạp **một A, b, θ chung cho mọi tài khoản**. Phản hồi hai người được cộng vào cùng mô hình. Khi x giống nhau thì `θᵀx + alpha*sqrt(xᵀA⁻¹x)` giống nhau, dù reward riêng đối nghịch.

Đây không phải lỗi công thức Cholesky hay nút refresh. Thay riêng alpha hoặc đảo danh sách ngẫu nhiên không giải quyết thiếu khả năng phân biệt người dùng.

Minh chứng trước sửa: [ca chạy FAIL thật](qa/evidence/shared-personalization-known-failure.txt), hai người cùng nhận cặp điểm `(0.67786855, 0.49809928)`. Sau sửa, [ca hồi quy](BE/tests/test_backlog.py) so sánh trực tiếp score và kiểm tra **người thích cơm: cơm > đồ uống; người thích đồ uống: đồ uống > cơm**, không chỉ kiểm tra decision_id khác nhau.

## 3. Cơ chế đã sửa

### Vector 91 chiều và mô hình theo người

`BE/src/foodorder/services/linucb_personalization.py` định nghĩa schema `foodorder.personalized-catalog-v2`:

- Giữ nguyên 57 tọa độ v1: 35 thuộc tính món và 22 ngữ cảnh lịch sử.
- Thêm **17 affinity thích và 17 affinity không thích** theo danh mục, gồm unknown. Món nhiều nhãn chia đều trọng số giữa các danh mục, tránh nhân đôi ảnh hưởng.
- Profile được tính từ feedback **đã xác minh và được worker publish** của chính người đó. View reward 0 không làm loãng/đẩy lùi quan sát có ích. Một decision chỉ lấy nguồn mạnh nhất; cùng cấp chọn feedback mới nhất theo thời gian, không chọn theo hash.
- Mỗi user có A_u/b_u riêng trong bundle. Có feedback hợp lệ thì serving chọn đúng model theo user ID backend đã xác thực; chưa có feedback thì dùng aggregate làm cold start với affinity sở thích bằng 0.
- Profile thích/không thích được lưu cùng model trong generation, không chỉ nằm trong bộ nhớ process. Người khác phản hồi không thay A_u/b_u của user đang xét.

Các scalar mới nằm trong [0,1], kiểm tra kích thước/số hữu hạn. Không chuẩn hóa L2 toàn vector; không xem giá trị 0 của preference chưa biết là đánh giá âm.

### Thay đổi sở thích

Mỗi user replay tối đa **64 quan sát đủ điều kiện gần nhất**, với `w = 0.9 ** số_quan_sát_mới_hơn`. Bán rã xấp xỉ 6.58 quan sát mới, **không phải 6.58 ngày**. Window và trọng số chỉ ảnh hưởng model, không xóa lịch sử database.

Các rating trung tính vẫn cập nhật A với reward 0. Chỉnh review thay reward cũ của decision, không cộng bản sao. Phản hồi mới giảm ảnh hưởng quan sát cũ; không phụ thuộc đồng hồ nên worker lặp lại cùng dữ liệu không tạo generation liên tục.

### Luồng phục vụ/cập nhật

1. Gợi ý đọc generation hiện hành và model/profile đúng user; x và schema được lưu trong decision.
2. View/cart/purchase/rating được kiểm tra quyền sở hữu và attribution như trước. Purchase/rating vẫn cần completed + paid.
3. Worker reconcile nguồn còn hợp lệ, fit từng user và aggregate, publish toàn bộ bundle/ledger trong transaction.
4. Refresh đọc generation mới; không tự phát sinh Interaction, không ép random thứ hạng.

Worker vẫn là lệnh vận hành có `--enable`, không được tự lên lịch production. Harness E2E chạy worker .5 giây chỉ cho database tạm. GET recommendations online ghi decision nên được cấp khóa SQLite trước các lần đọc; đã thêm test chạy đồng thời worker với hai GET để tránh chuyển khóa đọc→ghi gây lỗi busy.

## 4. Kiểm tra công thức LinUCB

Core vẫn giải Cholesky, không tạo nghịch đảo tường minh. Bổ sung `weight` vào update, mặc định 1 để giữ hành vi cũ:

```text
A_u = λ I + Σ w_i x_i x_iᵀ, λ = 1
b_u = Σ w_i r_i x_i
θ_u = solve(A_u, b_u)
p_u(x) = θ_uᵀ x + 0.25 × sqrt(xᵀ solve(A_u, x))
```

Giá trị trả API tiếp tục cộng prior `0.1 × (weighted_train_rating−1)/4` như trước; đây là ranking UCB có prior, không phải UCB thuần.

`test_weighted_linucb_matches_independent_normal_equations` tự dựng A/b bằng NumPy từ 12 cập nhật có trọng số, đối chiếu A, b, exploitation và toàn bộ điểm. Test từ chối weight 0/âm/bool/NaN/Inf và kiểm tra update lỗi không tăng revision. Regularization I không bị decay. Các test v1 về Cholesky, state, số hữu hạn và serving không được update vẫn qua.

`test_legacy_prefix_preserved_and_v2_preferences_are_bounded` kiểm tra zero padding đúng 57 tọa độ và preference hữu hạn. Test recency kiểm tra thứ hạng đảo đúng sau các phản hồi mới, giới hạn 64, tính quyết định và không ảnh hưởng model người khác.

## 5. Migration, backup và rollback

Runbook: [LINUCB_ONLINE_V2_MIGRATION.md](docs/LINUCB_ONLINE_V2_MIGRATION.md).

CLI mới: `BE/scripts/migrate_linucb_personalization.py`. Mặc định `status`, chỉ nhận file SQLite hiện có + xác nhận đúng absolute path; không dùng `DATABASE_URL` làm đích. `upgrade`/`rollback` bắt buộc backup-dir.

- Giữ `BEGIN IMMEDIATE`; backup SQLite nhất quán từ kết nối riêng chỉ đọc. Xác minh quick_check, generation, SHA-256; backup/manifest mode 0600.
- Manifest ban đầu ghi bền vững trước mutation. Lỗi backup hoặc manifest đầu: DB không đổi. Nếu chỉ ghi manifest cuối lỗi sau commit: trả đúng trạng thái đã commit và cảnh báo, không nói nhầm DB đã rollback.
- Upgrade replay binding cũ hợp lệ theo người. Context v1 giữ nguyên 57 giá trị, thêm 34 số 0 **unknown** trong bộ nhớ; không bịa profile quá khứ từ dữ liệu tương lai.
- Không ép model pooled v1 thành model cá nhân bằng cách sao chép A/b. Model/ledger/decision/binding v1 gốc được giữ nguyên để rollback và đối chiếu.
- Chỉ INSERT generation mới và UPDATE config pointer. Rollback pointer giữ đơn/review/feedback phát sinh sau migration; không chép đè file DB từ backup.
- Reader hỗ trợ cả v1/v2. Khi rollback v1, worker không fit nhầm vector v2 thành v1. Upgrade lại dùng `MAX(generation)+1`, không đè generation cũ.
- Không có attribution thì dữ liệu Interaction cũ vẫn được giữ, nhưng không tự coi là feedback online đã xác minh.
- Cài mới qua `migrate_linucb_learning.py` mặc định bundle v2; config v1 đang tồn tại **không bị tự nâng**. Migration MySQL/MariaDB/production chưa chạy và CLI v2 cục bộ không nhận network URL.

Đã diễn tập bằng CLI thật trên fixture [manifest chạy](qa/evidence/online-v2/migration-cli.json), [stdout](qa/evidence/online-v2/migration-cli.txt). Fixture/backup thực tế nằm dưới đường dẫn `BE/.local/qa-online-v2-*` ghi trong manifest và bị Git bỏ qua. Sau upgrade thêm một order mới, rollback rồi upgrade lại vẫn giữ **2 order và 1 user**; mọi backup quick_check đều ok. Đây là dữ liệu QA được tạo rõ ràng để kiểm thử, không phải dữ liệu hoặc số liệu production.

## 6. Kiểm thử yêu cầu tối thiểu

| Trường hợp | Minh chứng/kết quả |
|---|---|
| Hai người sở thích trái ngược | `test_QA_shared_online_distinguishes_opposite_preferences`: PASS, kiểm tra hướng thứ hạng của cả hai user |
| Sở thích đổi theo thời gian | Unit replay thêm feedback mới đảo sở thích; integration đổi review 5/1→1/5 rồi publish làm đảo score: PASS |
| Người mới | Integration v2 cold_start, 0 interaction, schema đúng và có candidate; không cần feedback giả: PASS |
| Món mới chưa đánh giá | Tạo món mới review_count=0, được xếp hạng với vector hợp lệ và nhận feedback: PASS |
| Sau feedback | Purchase/rating qua API đúng đơn paid → binding → worker → model/generation/score đổi; không thêm bản sao review: PASS |
| Restart | Đọc cùng model bằng engine/session mới và restart API cho score/generation giống nhau: PASS |
| Refresh | Integration + E2E thật bấm nút, đọc schema/generation đã publish, không lặp ID, không sinh Interaction do refresh: PASS |
| Migration và rollback | Bao phủ dữ liệu legacy, mixed schema, backup/manifest lỗi, post-migration order, idempotency và upgrade lại: PASS |
| Worker đồng thời request | Hai GET ghi decision cùng worker với SQLite: PASS |

Các test mới/chỉnh nằm trong `BE/tests/test_linucb_personalization.py`, `BE/tests/test_backlog.py`, `FE/tests/online/personalization.spec.ts`. Ca lỗi cũ đã bỏ marker xfail và tăng độ chặt bằng hai assertion hướng thứ hạng.

## 7. Kết quả trước và sau

| Hạng mục | Trước vòng này | Sau vòng này | Minh chứng |
|---|---|---|---|
| Backend | 124 PASS + 1 xfail | **135 PASS, 0 xfail** | [trước](qa/evidence/phase1/backend-after.txt), [sau](qa/evidence/online-v2/backend-after.txt), [danh mục](qa/evidence/online-v2/test-inventory.txt) |
| E2E cũ | 6 PASS | **6 PASS**, đã chạy lại | [stdout](qa/evidence/online-v2/e2e-existing.txt), [JSON](qa/evidence/online-v2/e2e-existing-results.json) |
| E2E online v2 | Chưa có | **2 PASS** desktop/mobile | [stdout](qa/evidence/online-v2/e2e-online.txt), [JSON](qa/evidence/online-v2/e2e-online-results.json) |
| TypeScript/build | Thành công vòng 1 | Thành công, đã chạy lại | [check](qa/evidence/online-v2/frontend-check.txt), [build](qa/evidence/online-v2/frontend-build.txt) |
| Backend compile | Thành công vòng 1 | Thành công | [compile](qa/evidence/online-v2/backend-compile.txt) |
| Lỗi online đối nghịch | FAIL thật, score giống nhau | PASS score/thứ hạng khác đúng sở thích | [lỗi trước](qa/evidence/shared-personalization-known-failure.txt), [hồi quy sau](qa/evidence/online-v2/opposite-preferences.txt) |
| CLI migration | Chưa có | Upgrade/rollback/re-upgrade thành công | [CLI](qa/evidence/online-v2/migration-cli.json) |
| Dependency | Audit vòng 1 đã hết advisory được báo | Không đổi dependency; tái sử dụng audit vòng 1 | [npm](qa/evidence/npm-audit-after.json), [pip](qa/evidence/pip-audit-after.json) |

Không xóa hay bỏ chạy test cũ. Hai warning backend từ OpenTelemetry/Starlette còn được hiển thị. Suite E2E cũ có 2 fault-injection case cố ý trả recommendations 503; các endpoint còn lại dùng backend/SQLite thật. Hai E2E mới chạy online v2, purchase/rating/worker thật trên DB tạm, không mock ranking.

## 8. Thực nghiệm công bằng Random / Popularity / Greedy / LinUCB

Script mới: `BE/scripts/compare_online_linucb.py`. [JSON đầy đủ](qa/evidence/online-v2/policy-comparison.json), [stdout](qa/evidence/online-v2/policy-comparison.txt).

Thiết lập dùng **cùng** 366 train/108 test gốc, tập món chưa thấy, k=5, seed 42, popularity prior và **online RewardPolicy**: rating 1–5 → [-.5,-.25,0,.5,1]. Mỗi context train chỉ sử dụng các dòng train trước đó của người đó; holdout không làm feature/reward học. V1 dùng pooled A/b; v2 dùng per-user A/b + profile và recency đúng code phục vụ. Greedy khác LinUCB duy nhất ở alpha=0. Random và Popularity được assertion kết quả trùng giữa hai pipeline.

Chỉ 29 người có holdout từ 4 sao được đưa vào metric ranking:

| Policy | V1 NDCG@5 | V2 NDCG@5 | V1 Recall@5 | V2 Recall@5 | V2 Precision@5 |
|---|---:|---:|---:|---:|---:|
| Random | .239615 | .239615 | .390805 | .390805 | .103448 |
| Popularity | .222034 | .222034 | .304598 | .304598 | .103448 |
| Greedy | .219355 | .216606 | .321839 | .362069 | .103448 |
| LinUCB | .219355 | **.214066** | .321839 | .327586 | .096552 |

**Không kết luận v2 tốt hơn v1 hoặc baseline.** Full-catalog NDCG giảm, Recall tăng nhẹ so v1 nhưng vẫn thấp hơn Random. V2 có nhiều chiều và ít quan sát riêng mỗi người, giảm khả năng chia sẻ dữ liệu so model pooled; alpha/decay chưa được tune bằng một validation split độc lập. Đây là các yếu tố thiết kế có thể ảnh hưởng kết quả, chưa có ablation để quy nguyên nhân định lượng.

Trên judged-holdout-only, NDCG LinUCB .806129→.827587, Greedy .803360→.832510; Random .825525, Popularity .793402. Tập này quá ít candidate nên Recall@5=1, không dùng con số đó quảng bá chất lượng.

Giới hạn:

- 40/40 người có dòng train muộn hơn ít nhất một dòng test. Giữ nguyên CSV và báo rõ đây là đánh giá offline tĩnh, không time-forward.
- Full catalog coi label chưa quan sát là không relevant, có bias. Chỉ một seed Random, không confidence interval, không chứng minh ý nghĩa thống kê.
- Không có propensity/log impression; không suy ra CTR, regret hoặc giá trị exploration online.
- Mô phỏng worker publish sau từng train rating; nhịp worker thực tế có thể khác.
- **Không so trực tiếp .247222 vòng 1 với .214066 vòng này như cùng phép đo.** Vòng 1 đo chế độ mặc định replay riêng, reward/context khác. Bảng trên so v1/v2 dưới cùng protocol online mới. Các artifact cũ được giữ nguyên, không ghi đè metric để tạo cảm giác cải thiện.

## 9. Phân tích HTTP 429 Render

Minh chứng gốc: [production-readonly.txt](qa/evidence/production-readonly.txt), thời điểm **2026-12-20 14:50:55 UTC**, HTTP 429, body `Too Many Requests`, header `x-render-routing: hibernate-rate-limited`, `cf-cache-status: DYNAMIC`. Trong đợt này không gửi thêm request đến website, không retry loop, không đổi IP hoặc tìm cách vượt giới hạn. [Phân tích máy đọc được](qa/evidence/online-v2/render-429-analysis.json).

Header routing/hibernate và phản hồi text trước HTML là dấu hiệu lỗi ở lớp Render routing/đánh thức dịch vụ. Source ứng dụng không có handler trả 429 cho trang chủ; nhánh 429 duy nhất trong code nghiệp vụ là upstream LLM được ánh xạ thành 503. Frontend polling 10 giây có thể tăng lượng request khi có người mở trang, nhưng chưa có số liệu để quy nó là nguyên nhân của phản hồi đã quan sát.

Render xác nhận 429 có thể do nền tảng giới hạn inbound traffic, với ngưỡng thấp hơn cho free service; cũng có các nguyên nhân 429 khác. [Render troubleshooting](https://render.com/docs/troubleshooting-deploys). Free service có cơ chế ngủ khi idle và thức khi nhận request; điều đó không tự chứng minh đã hết instance-hours. [Render free services](https://render.com/docs/free).

**Chưa xác minh nguyên nhân tài khoản cụ thể**: quota thực, compute plan, số lần wake/restart, crash loop và deployed commit cần log/events/usage của chủ dịch vụ. Kết nối Render chưa được xác nhận, không đọc được dữ liệu riêng. Không kết luận chắc chắn “hết 750 giờ” hay “bug LinUCB gây 429”. Bước đọc cần thiết sau khi kết nối: đối chiếu request ID/thời điểm gốc với events, startup errors, inbound rate và workspace usage. Không thực hiện suspend/resume, đổi plan, đổi env hoặc deploy.

## 10. File thay đổi trong vòng v2 và liên kết code

| File | Thay đổi |
|---|---|
| [linucb_personalization.py:61](BE/src/foodorder/services/linucb_personalization.py#L61) | Mới: schema 91 chiều, affinity dương/âm, model theo user, recency/window và aggregate cold start |
| [linucb_core.py:179](BE/src/foodorder/services/linucb_core.py#L179) | `SharedLinUCB.update`: thêm weight, giữ λ và solver |
| [linucb_learning.py:168](BE/src/foodorder/services/linucb_learning.py#L168) | Reader v1/v2, chọn user, reconcile/publish, latest feedback, upgrade/rollback pointer |
| [commerce.py:212](BE/src/foodorder/services/commerce.py#L212) | Tạo vector đúng serving schema, nạp profile/model theo tài khoản, trả feature_schema |
| [database.py:27](BE/src/foodorder/core/database.py#L27) | Khóa SQLite trước GET online có ghi decision |
| [linucb_migration.py:64](BE/src/foodorder/services/linucb_migration.py#L64) | Mới: SQLite explicit path, backup/manifest, transaction, status/upgrade/rollback |
| [migrate_linucb_personalization.py:13](BE/scripts/migrate_linucb_personalization.py#L13) | Mới: CLI cục bộ, mặc định chỉ status |
| [migrate_linucb_learning.py](BE/scripts/migrate_linucb_learning.py) | Cài mới mặc định v2, thêm lựa chọn version 1 rõ ràng |
| [compare_online_linucb.py:30](BE/scripts/compare_online_linucb.py#L30) | Mới: benchmark hai pipeline dưới cùng protocol |
| [test_linucb_personalization.py](BE/tests/test_linucb_personalization.py), [test_backlog.py](BE/tests/test_backlog.py) | Test toán/recency/migration và hồi quy API |
| [playwright.online.config.ts](FE/playwright.online.config.ts), [personalization.spec.ts](FE/tests/online/personalization.spec.ts), `FE/package.json` | Suite online riêng, thêm script test:e2e:online |
| [serve_test_backend.py](qa/serve_test_backend.py) | Nhánh harness online với DB tạm/worker thử |
| [exercise_online_migration.py](qa/exercise_online_migration.py) | Diễn tập CLI local fixture và giữ dữ liệu sau rollback |
| [README.md](README.md), [runbook](docs/LINUCB_ONLINE_V2_MIGRATION.md), báo cáo và `qa/evidence/online-v2/*` | Cấu hình, vận hành, kết quả thật và giới hạn |

Danh sách source/function và số dòng hiện tại được ghi trong [source inventory](qa/evidence/online-v2/source-inventory.json). Không chỉnh thuật toán mặc định 57 chiều, JSON/CSV gốc hoặc giao diện bán hàng trong vòng v2. Những thay đổi vá lỗi vòng 1 vẫn nằm trên cùng nhánh, được giữ nguyên.

## 11. Vấn đề còn tồn tại và cải tiến tiếp theo

- **Chất lượng gợi ý:** đã thực hiện time split, validation, nhiều seed, CI và ablation ở mục 13. Chưa đủ bằng chứng thay v2; cần dữ liệu mới độc lập và log đánh giá online trước khi cân nhắc thay model.
- **Render:** thiếu kết nối đọc log/quota nên chưa chốt trigger chính xác hoặc nghiệm thu website hiện tại. Không dùng local PASS thay production.
- **Khả năng mở rộng:** bundle giữ model dense theo user cho mỗi generation, chi phí O(users × 91²); reader đọc JSON generation và worker replay nguồn. Chưa benchmark tải/retention. Cần đo trước khi đưa lên lượng user lớn.
- **Dữ liệu cũ:** prefix v1 giữ snapshot gốc; preference quá khứ chưa có phải unknown. Raw history mặc định vẫn dựng từ catalog hiện tại; không thể bịa snapshot lịch sử. Chỉ feedback có attribution mới tham gia online.
- **Vận hành:** cần scheduling worker có giám sát; không tự động chạy worker production. Phản hồi chỉ thay model publish sau một worker cycle. CLI migration mới chỉ được thử trên SQLite local.
- **Bảo mật/hạ tầng vòng 1 còn mở:** rate limiting register/login/chat, synchronous password hashing/SQLite write contention, token localStorage, persistent disk/backup production, giới hạn Numeric tổng đơn và MariaDB chưa nghiệm thu. Không phát hiện/khắc phục thêm các mục này ngoài phạm vi v2.
- Lỗi O01 cá nhân hóa vòng 1 **đã đóng cho bundle v2**. Database vẫn active v1 sẽ giữ hành vi v1 đến khi được migration rõ ràng; không âm thầm đổi production. Các đề xuất dọn source/tài liệu Windows vẫn ở vòng sau.

## 12. Mức độ sẵn sàng

**Đạt kiểm thử chức năng cục bộ cho online v2 và chuẩn bị migration/rollback có minh chứng. Chưa sẵn sàng xác nhận production hoặc tuyên bố cải thiện chất lượng recommendation.**

Đủ bằng chứng để review mã và nghiệm thu local: 135 backend test, 6 E2E cũ, 2 E2E online, build/check và diễn tập rollback giữ đơn mới. Cần xử lý chất lượng, tải/bảo mật/hạ tầng và đọc log Render trước một quyết định triển khai riêng. Không push, deploy hoặc migration database production.

## 13. Đánh giá chất lượng V2: validation riêng và temporal test

### 13.1. Phạm vi và kết luận

**Giữ V2 hiện tại; không đề xuất thay thế bằng candidate thử nghiệm.** Không sửa `BE/src`, `FE/src`, các script vận hành hoặc test cũ. [Audit phạm vi](qa/evidence/linucb-quality/scope-and-provenance-audit.json) xác nhận **58 file hiện có được bảo vệ không đổi**; các CSV nguồn cũng giữ nguyên hash.

Chỉ thêm [mã thực nghiệm](BE/experiments/README.md), [7 test thực nghiệm](BE/tests/test_linucb_quality_experiments.py), artifact và phần báo cáo này. Bảy test mới đã chạy [PASS](qa/evidence/linucb-quality/experiment-tests.txt). Kết quả 135 backend + 6 E2E cũ + 2 E2E online của vòng trước được tái sử dụng, **không báo thành một lần chạy toàn bộ 142 test mới**. Không push, deploy hay migration database nào trong vòng này.

### 13.2. Tách dữ liệu và chống chọn tham số theo test

| Tập mới | Khoảng thời gian | Dòng | Vai trò |
|---|---|---:|---|
| FIT | 01/01–10/06/2026 | 285 | Học model, profile và Popularity |
| Validation | 11/06–03/08/2026 | 96 | Chọn alpha/lambda/decay/blend |
| Temporal test | 04/08–28/09/2026 | 93 | Chỉ mở sau khi niêm phong lựa chọn |

Đây là cutoff thời gian **toàn cục**, không chỉ sắp theo ngày trong từng người. Không chia cùng ngày sang hai tập; các cặp user–dish và source row không trùng giữa tập. Context huấn luyện chỉ dùng feedback FIT trước đó của người đó. Validation không cập nhật model; sau chọn tham số, refit FIT+validation đúng một lần để chấm test, không học từ nhãn test.

[Protocol đã khóa](qa/evidence/linucb-quality/protocol.json) lưu hash code/data, grid, seeds, metric, tie-break và tiêu chí quyết định. [Selection đã niêm phong](qa/evidence/linucb-quality/selection.json) lưu thời điểm và lineage trước [kết quả test](qa/evidence/linucb-quality/test-summary.json). Runner chặn test trước selection, chặn sửa split/code và chặn retune sau niêm phong. Test tự động xác minh validation không đọc `test.csv`.

**Giới hạn về tính độc lập:** tập dữ liệu này đã được xem trong QA trước, nên không phải external blind test mới. Khi gộp `ratings_all.csv` và chia lại theo ngày, 74 dòng của holdout cũ vào FIT, 16 vào validation, 18 vào test mới; test mới còn có 75 dòng thuộc train cũ. [CSV giao vai trò](qa/evidence/linucb-quality/legacy-split-overlap.csv) ghi rõ điều đó. Chỉ test **mới** được loại khỏi train/tune theo protocol này; không tuyên bố 108 dòng test cũ chưa từng được sử dụng. Audit đã sửa nhãn metadata phụ trợ gây mơ hồ mà không thay số đo hoặc lựa chọn.

Điều kiện chung: 25 món CSV, cùng tập món chưa được user đánh giá trong FIT, k=5, relevance rating>=4, reward policy [-.5,-.25,0,.5,1], cùng prior train-only. Không có ngày ra mắt/availability của món nên giả định catalog có sẵn. Serving cho phép gợi ý lại món từng mua; benchmark này đo **xếp hạng món chưa thấy**, chưa bao phủ toàn bộ mục tiêu mua lại.

### 13.3. Các phiên bản và tham số chọn trên validation

V2 **đã có regularization λ=1**. Biến thể “có regularization” dưới đây là tìm cường độ ridge khác, không coi V2 là unregularized.

Grid đăng ký trước: alpha `{0,.1,.25,.5,1}`, lambda `{.1,1,10,100}`, decay `{.8,.9,1}`. Hybrid thêm beta `{0,.1,.25,.5,1}`. Tổng **420 cấu hình**, không phải tối ưu toàn cục.

| Phiên bản | Chiều | Alpha | Lambda | Decay | Kết quả validation NDCG@5 |
|---|---:|---:|---:|---:|---:|
| V1 pooled cố định | 57 | .25 | 1 | 1 | .1227 |
| V2 theo user cố định | 91 | .25 | 1 | .9 | .1613 |
| Greedy matched V2 | 91 | 0 | 1 | .9 | .1610 |
| Catalog-only ablation | 35 | .25 | 1 | .9 | .1332 |
| V2 không decay | 91 | .25 | 1 | 1 | .1803 |
| Giảm chiều, đã tune | 18 | **0** | .1 | .9 | .2465 |
| V2 ridge, đã tune | 91 | 1 | .1 | 1 | .2099 |
| Hybrid, đã tune — candidate chọn trước test | 18 | **0** | .1 | 1 | **.2485** |
| Random, trung bình 50 seed | — | — | — | — | .1850 |
| Popularity | — | — | — | — | .1479 |

Vector 18 chiều cố định trước tuning gồm bias, giá chuẩn hóa, 11 ingredient indicators + unknown, affinity danh mục, affinity thích, affinity không thích, cờ có lịch sử. Không dùng test để học phép giảm chiều.

Hybrid ở đây là **ranking blend** `(1-beta)*(mean+alpha*uncertainty)+beta*popularity`, candidate chọn beta=.1. Không nhầm với một kiến trúc formal Hybrid LinUCB khác. V1/V2 đối chứng giữ prior cộng .1 hiện có. Cả reduced và hybrid tốt nhất validation đều chọn alpha=0, tức hành vi **Greedy**; không gán kết quả đó cho lợi ích exploration của LinUCB.

Xem [toàn bộ 420 cấu hình](qa/evidence/linucb-quality/validation-search.csv), [tóm tắt validation](qa/evidence/linucb-quality/validation-summary.json), [heatmap alpha/lambda](qa/evidence/linucb-quality/figures/validation-alpha-lambda.svg).

### 13.4. Test độc lập với bước tuning dưới protocol mới

Test có 38 user, trong đó **20 user có ít nhất một nhãn từ 4 sao**. NDCG/Hit Rate/Recall chính tính trên 20 user này; CSV cũng ghi Hit Rate cho toàn bộ 38 user. Không có nhãn không được diễn giải thành reward bằng 0.

| Policy | NDCG@5 | Hit Rate@5 | Recall@5 | Core scoring p50, µs/user |
|---|---:|---:|---:|---:|
| Random — trung bình 50 seed | .2150 | .4530 | .3171 | 1.77 |
| Popularity | **.3082** | .5500 | .4200 | 1.14 |
| V1 | .2524 | .4500 | .3533 | 28.35 |
| V2 hiện tại | .2355 | .5000 | .4100 | 55.00 |
| Greedy matched V2 | .2863 | **.6500** | **.5100** | 52.96 |
| Catalog-only 35 chiều | .2306 | .4500 | .3700 | 17.22 |
| V2 không decay | .1872 | .4000 | .3100 | 51.59 |
| Hybrid chọn trên validation | .2414 | .4500 | .3433 | 12.74 |
| Giảm 18 chiều, tune | .2630 | .5000 | .3933 | 11.85 |
| V2 ridge tune | .1444 | .4000 | .2683 | 54.98 |

Popularity có **điểm ước lượng** NDCG cao nhất, không tuyên bố vượt trội thống kê trên mọi policy. V2 lần này cao hơn Random về điểm ước lượng nhưng chưa phải bằng chứng thắng bền vững. Không so .2355 với .2141 vòng trước như một cải tiến code: cùng V2, khác split/người dùng/candidate/protocol.

Candidate đã chọn trước test chỉ hơn V2 **.0058**. Paired bootstrap 10.000 lần theo user, điều chỉnh ba so sánh để familywise alpha=.05:

| So sánh candidate với | Delta NDCG@5 | Khoảng tin cậy điều chỉnh |
|---|---:|---|
| Random | +.0264 | [-.1193, .1920] |
| Popularity | -.0669 | [-.3138, .1714] |
| V2 | +.0058 | [-.1018, .1042] |

Không đạt ngưỡng cải thiện thực dụng .03 và cận dưới >0 đã đăng ký. Candidate cũng có alpha=0, không chứng minh được một cơ chế LinUCB exploration tốt hơn. Không chọn lại Greedy hoặc reduced sau khi thấy test cao hơn candidate — đó sẽ là chọn theo test. Các interval chỉ phản ánh resampling user/nhãn quan sát hiện có; không sửa được bias do thiếu nhãn hoặc biến dataset này thành external validation.

[CSV metric](qa/evidence/linucb-quality/test-metrics.csv), [metric từng user](qa/evidence/linucb-quality/user-metrics.csv), [ranking model tuyến tính](qa/evidence/linucb-quality/rankings.csv), [paired CI](qa/evidence/linucb-quality/paired-confidence.csv), [Random đủ 50 seed](qa/evidence/linucb-quality/test-random-seeds.csv), [biểu đồ NDCG/CI](qa/evidence/linucb-quality/figures/test-ndcg.svg).

### 13.5. Vì sao chất lượng yếu và mức độ overfitting

**Dữ liệu sở thích quá thưa so với đặc trưng và trạng thái theo người.** FIT chỉ trung bình 7.125 rating/user, khoảng 3–13. Có 198/239 ô user–category chỉ một quan sát (**82.85%**). Affinity thích/không thích theo danh mục vì vậy thường dựa trên một rating, chưa phải sở thích ổn định.

**91 chiều không đồng nghĩa 91 tham số tự do đã fit được.** Design rank trung bình của V2 chỉ 7.125, effective degrees of freedom khoảng **4.31**, condition number khoảng **16.51** với λ=1. Ridge giữ A khả nghịch; không có bằng chứng lỗi số hay singularity. Đồng thời mỗi user có trung bình **74.2/91 cột chưa từng kích hoạt** trong FIT. Nhiều thuộc tính dinh dưỡng/cay/chay bị thiếu trong CSV nên feature không cung cấp thêm tín hiệu.

**Có khoảng cách generalization đáng kể.** Trên đúng 36 user có validation, RMSE reward train/validation:

| Model | RMSE train | RMSE validation |
|---|---:|---:|
| V2 λ=1, decay=.9 | .1666 | .4144 |
| V2 λ=1, decay=1 | .1411 | .4191 |
| V2 λ=.1, decay=1 | .0246 | .4494 |

Hai dòng cuối giữ feature/decay, alpha không ảnh hưởng mean/RMSE: λ nhỏ cho fit train gần nội suy nhưng validation kém hơn. Đây là dấu hiệu overfitting của biến thể regularization yếu, không chứng minh mọi lỗi của V2 đều do “91 quá lớn”. Objective tune là ranking NDCG, không phải RMSE, và validation chỉ có 22 user positive cho 420 cấu hình nên còn selection variance/winner's curse.

**Exploration ưu tiên vùng chưa được học.** Ở V2 mặc định, exploration trung bình .3369 lớn hơn |exploitation| trung bình .2341 trên catalog. Khoảng 93.2% vector catalog tại serving kích hoạt ít nhất một tọa độ user chưa thấy trong FIT. Biến thể tune λ=.1/alpha=1 có exploration khoảng 3.5374 so |mean| .2851; điểm dễ bị uncertainty dẫn dắt. Điều này có thể hợp lý để thu thập phản hồi online, nhưng không bảo đảm tăng NDCG tức thời trong holdout tĩnh, và bộ dữ liệu không đo được lợi ích tương lai đó.

Context V2 có affinity thay đổi sau phản hồi. Dù A đã tích lũy, x mới có thể đi vào tọa độ chưa học nên uncertainty không nhất thiết giảm theo số sự kiện. Sau khi có feedback riêng, model của user không còn dùng θ aggregate làm prior; private A/b chỉ có rất ít dữ liệu. Đây là đánh đổi data efficiency so với pooled model. V1 mượn được dữ liệu chung nhưng không đạt phản ví dụ cá nhân hóa, nên không phải phương án rollback chất lượng chấp nhận được. Chưa có thử nghiệm chứng minh partial pooling/shrinkage sẽ khắc phục được đánh đổi này.

**Giảm chiều giúp chi phí, chưa chứng minh là lời giải chất lượng.** Reduced18 nhanh hơn V2 ở kernel và cần ít phần tử ma trận, nhưng nó cũng đổi alpha/lambda. Greedy91 cố định còn đạt test cao hơn reduced18 tune; ablation catalog35 matched alpha/lambda/decay không cải thiện rõ. Không quy toàn bộ chênh lệch cho số chiều.

**Decay không có tác dụng ổn định qua các giai đoạn.** Bỏ decay tăng validation NDCG từ .1613 lên .1803 nhưng giảm test xuống .1872 so V2 .2355. Không lấy một giai đoạn thuận lợi để tự đổi decay runtime.

**Chưa thấy tín hiệu cá nhân mạnh hơn nhiễu có giữ Popularity.** Negative control đăng ký trước xáo rating trong từng món của FIT, giữ nguyên phân bố Popularity và validation thật. Trong 20 seed, 16 kết quả có NDCG validation >= V2 thật; range .1077–.2571, mean .1980 so V2 .1613. Đây chỉ là chẩn đoán sức dự báo của profile hiện tại, không kết luận người dùng thật không có sở thích hay dữ liệu là ngẫu nhiên.

Learning curve V2 trên cùng validation: 73 FIT rows → .0983; 143 → .1339; 285 → .1613. Tín hiệu có lợi khi thêm dữ liệu, chưa đủ bằng chứng model đã học tốt. Không dùng đường cong này để retune sau test.

[Diagnostics từng user](qa/evidence/linucb-quality/validation-diagnostics.csv), [dữ liệu thưa](qa/evidence/linucb-quality/data-diagnostics.json), [negative control đủ seed](qa/evidence/linucb-quality/validation-permutation-control.csv), [capacity/rank/df](qa/evidence/linucb-quality/figures/capacity-and-data.svg), [learning curve](qa/evidence/linucb-quality/figures/validation-learning-curve.svg).

### 13.6. Reward, regret và thời gian xử lý

**Reward online và cumulative regret: N/A**, các trường JSON giữ `null`. Thiếu impression/propensity và reward phản thực cho các action không được chọn nên không có ước lượng online đáng tin cậy. Không gán reward 0 cho món thiếu label, không cộng chênh lệch dự đoán để gọi thành regret.

Có thể mô tả reward của những món top5 có nhãn test: V2 .1667 ở coverage 15.79%, candidate .1897 ở 15.26%, Popularity .2054 ở 14.74%. Các policy được chấm reward trên những subset khác nhau; số này **selection-biased**, không phải bằng chứng candidate có expected reward cao hơn. [Đồ thị reward/coverage](qa/evidence/linucb-quality/figures/reward-and-label-coverage.svg).

Timing dùng cùng kernel batch NumPy/Cholesky đã parity-test với code phục vụ, chạy warm lặp lại 15 lần/user. V2 p50/p95 **55.00/104.47 µs**, reduced18 **11.85/17.70 µs**, candidate **12.74/14.53 µs**. Đây không phải latency website: không gồm feature building, database, auth, network, JSON hoặc decision logging. [CSV latency](qa/evidence/linucb-quality/latency.csv) ghi riêng thời gian build feature/fit cohort; [biểu đồ](qa/evidence/linucb-quality/figures/core-latency.svg).

### 13.7. Cá nhân hóa và cold start

Controlled correctness checks xác nhận V2 và các prototype theo user phân biệt được sở thích trái ngược; vector cho user mới/món mới hữu hạn. V1 pooled vẫn không phân biệt được phản ví dụ đó, nên không đề xuất quay lại V1 chỉ vì một metric cao hơn. Các fixture correctness được đánh dấu rõ, không trộn vào CSV accuracy.

Stress test che lịch sử/nhãn cũ của các user/item ID cố định trước validation, vẫn dùng rating test thật:

| Trường hợp | N positive | Random NDCG | Popularity | V2 | Candidate |
|---|---:|---:|---:|---:|---:|
| Cold user — ẩn lịch sử 8 user | 5 | .1551 | .2022 | .1562 | .1003 |
| Cold item — ẩn rating 5 món | 7 | .1824 | .0000 | .0553 | .1105 |

Không có cải thiện cold start đồng đều: candidate giảm cold-user NDCG, cold-item tăng so V2 nhưng vẫn dưới Random. Sample quá nhỏ để kết luận vững chắc. Các hyperparameter được chọn trên validation thường trước khi che lịch sử, nên đây là sensitivity check, **không phải nested user-/item-disjoint confirmation** cho người/món hoàn toàn mới. Catalog gốc không có user mới tự nhiên trong các split và không có ngày sinh món để nghiệm thu prospective cold start.

[Functional checks](qa/evidence/linucb-quality/functional-checks.json), [cold metrics trong CSV chung](qa/evidence/linucb-quality/test-metrics.csv).

### 13.8. Quyết định và bước tiếp theo

- **Không đổi V2, alpha, lambda, decay hoặc schema phục vụ** từ kết quả này. Candidate không qua tiêu chí CI/effect size và không chứng minh exploration tốt hơn.
- Giữ Popularity/Greedy làm đối chứng cho đợt tới. Không chọn policy theo điểm test vừa xem rồi gọi đó là kết quả độc lập.
- Thu thập thêm feedback có impression, action/candidate, propensity và timestamp; giữ một khoảng tương lai chưa xem để xác nhận. Đánh giá exploration/regret cần thiết kế dữ liệu phù hợp, không thể khôi phục bằng cách gán nhãn giả.
- Nếu nghiên cứu tiếp: regularization/shrinkage chia sẻ tín hiệu giữa user, giảm feature không có dữ liệu và thêm validation có dung lượng lớn hơn; đăng ký protocol mới trước khi đo trên dữ liệu mới. Không coi các đề xuất đó là thay thế đã được chứng minh.

Mã/tái hiện: [BE/experiments/README.md](BE/experiments/README.md). Artifact đầy đủ nằm trong `qa/evidence/linucb-quality/`, gồm split CSV, 420 trial, per-user metric/ranking, CI, latency, chẩn đoán và **6 biểu đồ xuất cả SVG/PNG**.


## 14. Mô phỏng contextual bandit dài hạn — dữ liệu tổng hợp

### 14.1. Phạm vi và cách đọc kết quả

**Giữ nguyên LinUCB online V2 và toàn bộ bản vá hiện tại. Không tìm kiếm tham số mới.**
Đây là **mô phỏng synthetic**, không phải tương tác khách hàng FoodOrder, không phải online A/B test.
Chỉ dùng 25 dòng metadata món CSV và cấu hình đã niêm phong ở mục 13; không đọc rating thật để sinh sở thích.
Không thay model bundle, nguồn phục vụ, database, migration, UI hoặc dependency production.

Đã chạy **5 kịch bản × 30 seed × 7 policy × 1.000 lượt = 1.050.000 tương tác chọn món**,
1.050 episode policy. [Run log](qa/evidence/bandit-simulation/run.txt) và
[run.json](qa/evidence/bandit-simulation/run.json) xác nhận hoàn tất trong khoảng 69,25 giây với bốn worker.
71 file hiện có được kiểm tra hash không đổi. Test/bằng chứng QA cũ giữ nguyên.

**1.000 là lượt tương tác toàn hệ thống**, không phải mỗi user. Bốn user đầu có khoảng 156 lượt/người,
bốn user mới khoảng 94. Không diễn giải kết quả thành model đã được kiểm nghiệm 1.000 lần trên từng cá nhân.

### 14.2. Môi trường, seed và cấu hình khóa trước khi chạy

[Protocol](qa/evidence/bandit-simulation/protocol.json) khóa mã, catalog, cấu hình, 30 seed `0..29`,
mốc `50/100/200/500/1000`, cách đo và điều kiện trước khi thực nghiệm chính bắt đầu.
Không bỏ seed xấu, không đổi alpha/lambda/decay sau kết quả.

- Bốn nhóm sở thích thành hai cặp đối nghịch. Bốn user đầu phủ đủ nhóm;
  bốn user mới được đưa vào lịch từ lượt 251, cũng phủ đủ nhóm.
- Lịch user cân bằng theo chu kỳ ngẫu nhiên. Trong hai kịch bản drift, user cũ chuyển sang nhóm đối nghịch
  từ lượt 501; user mới giữ nguyên làm đối chứng. Thuật toán không biết nhóm hoặc thời điểm đổi.
- Năm kịch bản: `shared_stationary`, `feature_stationary`, `latent_stationary`,
  `feature_drift`, `latent_drift`. Kịch bản shared nhấn mạnh chất lượng chung của món;
  feature dùng danh mục/nguyên liệu/giá; latent dùng sở thích group–item không được lộ cho thuật toán.
  Hệ số chất lượng và sở thích lấy độc lập với thuật toán. Không đặt generator bằng `x @ theta`
  của một model đang so sánh. Công thức/hệ số đầy đủ trong
  [thiết kế thực nghiệm](BE/experiments/BANDIT_SIMULATION.md).
- `p=.08+.84*sigmoid(utility)`, `rating=1+Binomial(4,p)`, map reward theo
  `[-.5,-.25,0,.5,1]`. Đây là giả định mô phỏng, không phải phân bố rating đã ước lượng từ khách hàng.
- Mỗi scenario/seed tạo một lịch user và bảng feedback tiềm năng cho mọi món/lượt,
  dùng chung cho cả bảy policy. Mỗi policy chỉ được nhận **feedback món đã chọn**,
  không được đọc kỳ vọng reward hoặc phản thực. Tất cả bắt đầu chưa có tương tác;
  Popularity học riêng từ feedback policy đó thật sự thu được.
- Top1, cho phép lặp lại món, cập nhật phản hồi ngay. Không mô phỏng worker delay, giỏ hàng hoặc slate top5.

| Policy | Đặc trưng | Alpha | Lambda | Decay / window | Ghi chú |
|---|---:|---:|---:|---|---|
| V1 | 57 | .25 | 1 | 1 / không giới hạn | A/b pooled |
| V2 | 91 | .25 | 1 | .9 /64 | Theo user, aggregate cho user chưa có feedback |
| Reduced18 | 18 | **0** | .1 | .9 /64 | Cấu hình chọn trước; hành vi Greedy |
| Hybrid18 | 18 | **0** | .1 | 1 /64 | Blend Popularity beta=.1; hành vi Greedy |
| Greedy | 91 | 0 | 1 | .9 /64 | Matched V2, chỉ đổi alpha |
| Random | — | — | — | — | Đồng đều trên 25 món |
| Popularity | — | — | — | Cộng dồn | Mean rating Bayesian, smoothing 5 |

Hybrid là ranking blend đã có, không tuyên bố triển khai formal shared/disjoint Hybrid LinUCB.
V1/V2/Greedy/Reduced giữ additive Popularity prior .1; Hybrid dùng blend cũ.
Không dùng kết quả alpha=0 để tuyên bố lợi ích exploration của Reduced/Hybrid.

### 14.3. Chỉ số và độ bất định

Reward tích lũy/trung bình dùng **reward đã lấy mẫu của action được chọn**.
Regret được báo cáo là **cumulative pseudo-regret**:
`sum(max_a E[r_t(a)] - E[r_t(action_chosen)])`. Kỳ vọng tính giải tích từ Binomial,
oracle biết user và sở thích hiện tại, gồm đổi sở thích. Không dùng reward lấy mẫu may mắn làm oracle.
Khác dữ liệu thật ở mục 13, môi trường tổng hợp này biết phản thực nên xác định được pseudo-regret.

Mọi CI là **Student-t 95%, df29, pointwise trên 30 seed độc lập**;
người dùng được gộp trong seed trước khi tính CI. Không coi một triệu lượt là một triệu mẫu độc lập.
CI paired giữ cùng seed; không tuyên bố thắng đồng thời sau nhiều so sánh.
CI t thô không bị clip theo miền giá trị; fraction đôi khi có cận ngoài [0,1].
Nếu mọi seed cùng giá trị, CI suy biến không chứng minh không có rủi ro ngoài mô phỏng.

### 14.4. Reward trung bình tại 1.000 lượt

Mỗi ô là **mean [95% CI]**. Reward có miền [-.5,1], không phải xác suất click.
Tại 1.000 lượt, cumulative reward và hai cận CI bằng các giá trị chưa làm tròn trong bảng nhân 1.000.
Số tích lũy đầy đủ cho từng policy/mốc nằm trong
[RESULTS.md](qa/evidence/bandit-simulation/RESULTS.md) và
[checkpoint-summary.csv](qa/evidence/bandit-simulation/checkpoint-summary.csv).

| Policy | Shared ổn định | Feature ổn định | Latent ổn định | Feature drift | Latent drift |
|---|---:|---:|---:|---:|---:|
| V1 pooled57 | 0.670 [0.632, 0.708] | 0.333 [0.302, 0.365] | 0.334 [0.305, 0.363] | 0.329 [0.295, 0.363] | 0.329 [0.298, 0.359] |
| V2 hiện tại91 | 0.612 [0.584, 0.641] | 0.570 [0.554, 0.586] | 0.539 [0.518, 0.560] | 0.544 [0.529, 0.559] | 0.514 [0.495, 0.533] |
| Reduced18 (alpha=0) | 0.577 [0.536, 0.618] | 0.502 [0.468, 0.535] | 0.516 [0.490, 0.542] | 0.445 [0.420, 0.470] | 0.463 [0.440, 0.485] |
| Hybrid18 (alpha=0) | 0.562 [0.525, 0.599] | 0.486 [0.463, 0.509] | 0.488 [0.457, 0.519] | 0.409 [0.389, 0.429] | 0.414 [0.389, 0.440] |
| Random | 0.125 [0.118, 0.133] | 0.125 [0.118, 0.132] | 0.125 [0.120, 0.130] | 0.125 [0.118, 0.133] | 0.123 [0.117, 0.129] |
| Popularity | 0.329 [0.223, 0.436] | 0.189 [0.140, 0.238] | 0.213 [0.169, 0.258] | 0.189 [0.140, 0.237] | 0.214 [0.169, 0.259] |
| Greedy91 | 0.521 [0.467, 0.575] | 0.478 [0.450, 0.507] | 0.453 [0.422, 0.483] | 0.441 [0.414, 0.468] | 0.427 [0.401, 0.453] |

V2 có điểm ước lượng reward cao nhất ở 4/5 kịch bản; V1 tốt hơn trong shared:
delta V2−V1=-.0578, paired CI[-.0865,-.0291]. Dữ liệu giả lập có tín hiệu chung phù hợp pooling,
nên không suy ra mô hình riêng luôn tốt hơn. Matched Greedy91 có reward thấp hơn V2 trong các generator này,
nhưng các CI mô tả chỉ có giá trị trong điều kiện mô phỏng đã nêu.

Không quy chênh lệch V2–Reduced18 chỉ cho số chiều: chúng còn khác alpha/lambda.
Alpha=0 trong hai cấu hình 18 chiều được giữ nguyên từ vòng trước, không tăng alpha sau khi thấy chúng kém hơn.

### 14.5. Cumulative pseudo-regret tại 1.000 lượt

Thấp hơn là tốt hơn; **mean [95% CI]**, cùng oracle động cho mọi policy trong một seed/scenario.

| Policy | Shared ổn định | Feature ổn định | Latent ổn định | Feature drift | Latent drift |
|---|---:|---:|---:|---:|---:|
| V1 pooled57 | 68.6 [35.9, 101.3] | 390.6 [358.0, 423.1] | 394.7 [365.4, 424.1] | 392.9 [358.5, 427.4] | 399.8 [369.0, 430.7] |
| V2 hiện tại91 | 124.5 [107.0, 142.0] | 154.0 [141.1, 166.9] | 186.9 [165.4, 208.3] | 180.1 [169.2, 191.0] | 213.1 [193.1, 233.0] |
| Reduced18 (alpha=0) | 154.7 [114.5, 194.9] | 221.1 [188.9, 253.2] | 209.5 [184.2, 234.8] | 278.1 [253.8, 302.3] | 265.0 [241.9, 288.1] |
| Hybrid18 (alpha=0) | 178.5 [140.5, 216.6] | 237.3 [214.2, 260.4] | 239.1 [206.8, 271.5] | 313.4 [293.4, 333.4] | 314.8 [288.4, 341.2] |
| Random | 611.5 [592.1, 630.9] | 599.7 [589.6, 609.7] | 604.0 [592.6, 615.4] | 598.6 [587.5, 609.6] | 604.6 [592.3, 616.9] |
| Popularity | 409.3 [297.1, 521.5] | 535.2 [486.5, 583.8] | 514.3 [471.4, 557.1] | 535.2 [486.6, 583.9] | 514.5 [471.6, 557.5] |
| Greedy91 | 212.2 [156.6, 267.8] | 242.3 [216.2, 268.5] | 271.6 [241.0, 302.1] | 278.0 [253.6, 302.3] | 298.7 [272.7, 324.6] |

### 14.6. Đủ năm mốc đánh giá

Tất cả bảy policy có đủ năm mốc trong [bảng đầy đủ](qa/evidence/bandit-simulation/RESULTS.md)
và [CSV checkpoint theo seed](qa/evidence/bandit-simulation/seed-checkpoints.csv).
Bảng sau giữ riêng V2 để theo dõi tiến trình; không chọn một seed đại diện hoặc chỉ chọn mốc đẹp.

| Kịch bản | Lượt | Cumulative reward [CI] | Average reward [CI] | Cumulative pseudo-regret [CI] |
|---|---:|---:|---:|---:|
| Sở thích chung, ổn định | 50 | 22.56 [19.74, 25.37] | 0.451 [0.395, 0.507] | 14.42 [12.02, 16.82] |
| Sở thích chung, ổn định | 100 | 51.42 [46.65, 56.20] | 0.514 [0.467, 0.562] | 22.91 [18.67, 27.15] |
| Sở thích chung, ổn định | 200 | 109.66 [101.58, 117.74] | 0.548 [0.508, 0.589] | 37.54 [30.99, 44.08] |
| Sở thích chung, ổn định | 500 | 296.48 [280.79, 312.17] | 0.593 [0.562, 0.624] | 72.14 [61.28, 83.01] |
| Sở thích chung, ổn định | 1000 | 612.38 [583.89, 640.86] | 0.612 [0.584, 0.641] | 124.52 [107.02, 142.03] |
| Theo thuộc tính, ổn định | 50 | 18.85 [16.98, 20.72] | 0.377 [0.340, 0.414] | 17.20 [15.77, 18.62] |
| Theo thuộc tính, ổn định | 100 | 44.92 [42.68, 47.17] | 0.449 [0.427, 0.472] | 26.70 [24.56, 28.85] |
| Theo thuộc tính, ổn định | 200 | 102.26 [98.00, 106.52] | 0.511 [0.490, 0.533] | 41.87 [38.00, 45.74] |
| Theo thuộc tính, ổn định | 500 | 270.09 [260.45, 279.73] | 0.540 [0.521, 0.559] | 91.53 [84.46, 98.60] |
| Theo thuộc tính, ổn định | 1000 | 570.20 [553.98, 586.42] | 0.570 [0.554, 0.586] | 154.01 [141.13, 166.88] |
| Sở thích ẩn, ổn định | 50 | 16.82 [14.86, 18.79] | 0.336 [0.297, 0.376] | 19.51 [17.62, 21.41] |
| Sở thích ẩn, ổn định | 100 | 41.98 [38.71, 45.24] | 0.420 [0.387, 0.452] | 30.60 [27.36, 33.84] |
| Sở thích ẩn, ổn định | 200 | 95.14 [89.34, 100.94] | 0.476 [0.447, 0.505] | 49.31 [43.49, 55.13] |
| Sở thích ẩn, ổn định | 500 | 251.83 [240.50, 263.17] | 0.504 [0.481, 0.526] | 110.61 [98.66, 122.57] |
| Sở thích ẩn, ổn định | 1000 | 539.00 [518.45, 559.55] | 0.539 [0.518, 0.560] | 186.87 [165.42, 208.32] |
| Theo thuộc tính, đổi sở thích | 50 | 18.85 [16.98, 20.72] | 0.377 [0.340, 0.414] | 17.20 [15.77, 18.62] |
| Theo thuộc tính, đổi sở thích | 100 | 44.92 [42.68, 47.17] | 0.449 [0.427, 0.472] | 26.70 [24.56, 28.85] |
| Theo thuộc tính, đổi sở thích | 200 | 102.26 [98.00, 106.52] | 0.511 [0.490, 0.533] | 41.87 [38.00, 45.74] |
| Theo thuộc tính, đổi sở thích | 500 | 270.09 [260.45, 279.73] | 0.540 [0.521, 0.559] | 91.53 [84.46, 98.60] |
| Theo thuộc tính, đổi sở thích | 1000 | 543.90 [529.10, 558.70] | 0.544 [0.529, 0.559] | 180.09 [169.19, 190.99] |
| Sở thích ẩn, đổi sở thích | 50 | 16.82 [14.86, 18.79] | 0.336 [0.297, 0.376] | 19.51 [17.62, 21.41] |
| Sở thích ẩn, đổi sở thích | 100 | 41.98 [38.71, 45.24] | 0.420 [0.387, 0.452] | 30.60 [27.36, 33.84] |
| Sở thích ẩn, đổi sở thích | 200 | 95.14 [89.34, 100.94] | 0.476 [0.447, 0.505] | 49.31 [43.49, 55.13] |
| Sở thích ẩn, đổi sở thích | 500 | 251.83 [240.50, 263.17] | 0.504 [0.481, 0.526] | 110.61 [98.66, 122.57] |
| Sở thích ẩn, đổi sở thích | 1000 | 514.33 [495.29, 533.36] | 0.514 [0.495, 0.533] | 213.06 [193.12, 233.00] |

### 14.7. Khả năng thích nghi và cold start

Gap chuẩn hóa = `(oracle_mean - chosen_mean)/(oracle_mean - worst_mean)`.
Sau đổi sở thích, theo dõi **lượt cục bộ của từng user cũ**, không lấy lượt toàn hệ thống thay thế.
Recovery được định nghĩa trước: ba rolling-window 10 liên tiếp có gap<=.2;
right-censor ở 50 lượt sau đổi. Thời gian restricted giữ cả user chưa phục hồi ở 50,
không bỏ họ để làm thời gian trông nhanh hơn. Cả 1.680 dòng user/policy/seed drift đều có đủ 50 cơ hội.
Recovery không có nghĩa hành vi không thể xấu trở lại sau đó.

| Kịch bản | Policy | Phục hồi trước hoặc ở 50 lượt, % [CI] | Restricted mean time, lượt [CI] |
|---|---|---:|---:|
| Theo thuộc tính, đổi sở thích | V1 pooled57 | 36.7 [30.8, 42.5] | 36.38 [34.16, 38.59] |
| Theo thuộc tính, đổi sở thích | V2 hiện tại91 | 93.3 [89.1, 97.5] | 24.90 [22.51, 27.29] |
| Theo thuộc tính, đổi sở thích | Reduced18 (alpha=0) | 42.5 [33.0, 52.0] | 39.84 [37.34, 42.34] |
| Theo thuộc tính, đổi sở thích | Hybrid18 (alpha=0) | 28.3 [20.7, 36.0] | 44.92 [43.01, 46.84] |
| Theo thuộc tính, đổi sở thích | Random | 0.0 [0.0, 0.0] | 50.00 [50.00, 50.00] |
| Theo thuộc tính, đổi sở thích | Popularity | 21.7 [15.3, 28.0] | 41.77 [39.35, 44.18] |
| Theo thuộc tính, đổi sở thích | Greedy91 | 45.8 [36.6, 55.0] | 38.29 [35.55, 41.03] |
| Sở thích ẩn, đổi sở thích | V1 pooled57 | 40.0 [33.2, 46.8] | 34.90 [32.35, 37.45] |
| Sở thích ẩn, đổi sở thích | V2 hiện tại91 | 84.2 [77.9, 90.4] | 28.03 [25.87, 30.19] |
| Sở thích ẩn, đổi sở thích | Reduced18 (alpha=0) | 47.5 [37.3, 57.7] | 37.29 [34.43, 40.16] |
| Sở thích ẩn, đổi sở thích | Hybrid18 (alpha=0) | 36.7 [26.1, 47.3] | 43.16 [40.73, 45.58] |
| Sở thích ẩn, đổi sở thích | Random | 0.0 [0.0, 0.0] | 50.00 [50.00, 50.00] |
| Sở thích ẩn, đổi sở thích | Popularity | 25.8 [19.6, 32.1] | 40.18 [37.81, 42.56] |
| Sở thích ẩn, đổi sở thích | Greedy91 | 46.7 [36.9, 56.4] | 37.49 [34.63, 40.35] |

V2 bị giảm chất lượng ngay sau đảo sở thích nhưng gap giảm lại theo phản hồi mới.
Các nguyên nhân khả dĩ trong thiết kế này gồm exploration, model riêng và forgetting;
chỉ đối chứng matched Greedy giữ đủ các yếu tố ngoài alpha. Chưa tách riêng mọi yếu tố gây cải thiện.

Cold start user mới của V2, gap càng thấp càng tốt, mean [CI]:

| Kịch bản | 20 lượt đầu | Lượt cục bộ51–70 |
|---|---:|---:|
| Sở thích chung, ổn định | 0.116 [0.098, 0.133] | 0.092 [0.071, 0.113] |
| Theo thuộc tính, ổn định | 0.215 [0.194, 0.236] | 0.111 [0.096, 0.126] |
| Sở thích ẩn, ổn định | 0.263 [0.233, 0.292] | 0.141 [0.120, 0.162] |
| Theo thuộc tính, đổi sở thích | 0.215 [0.194, 0.236] | 0.106 [0.092, 0.120] |
| Sở thích ẩn, đổi sở thích | 0.263 [0.233, 0.292] | 0.144 [0.121, 0.166] |

Đây là tài khoản tổng hợp mới đến sau khi hệ thống có dữ liệu, có aggregate fallback;
không phải xác nhận khả năng cold start trên khách hàng thật.
[CSV mọi policy/window](qa/evidence/bandit-simulation/window-summary.csv),
[user-level recovery/censoring](qa/evidence/bandit-simulation/user-adaptation.csv).

### 14.8. Chi phí xử lý

Choose+observe gồm tạo feature, ridge fit, score, chọn action và ghi feedback vào bộ nhớ;
không gồm DB/network/HTTP, worker publish, serialization hoặc evaluation oracle.
Đây là wall time khi chạy bốn worker đồng thời, có thể có CPU contention.
Bảng minh họa cùng kịch bản feature_drift, mean [95% CI] của microsecond/lượt:

| Policy | Processing, µs/lượt |
|---|---:|
| V1 pooled57 | 234.98 [225.17, 244.79] |
| V2 hiện tại91 | 502.23 [493.94, 510.53] |
| Reduced18 (alpha=0) | 233.26 [223.97, 242.55] |
| Hybrid18 (alpha=0) | 222.36 [214.55, 230.18] |
| Random | 2.17 [1.85, 2.48] |
| Popularity | 27.73 [26.38, 29.07] |
| Greedy91 | 505.89 [493.39, 518.39] |

[Toàn bộ timing mean/p50/p95 theo seed](qa/evidence/bandit-simulation/timing.csv),
[mean và CI cả 5 kịch bản](qa/evidence/bandit-simulation/timing-summary.csv).
Không dùng timing này làm chứng nhận SLA website hoặc so trực tiếp với kernel-only ở mục 13.
Greedy dùng cùng kernel, vẫn tính uncertainty dù alpha=0; timing không đại diện một implementation Greedy đã tối ưu.
Các điểm rolling-10 đầu tiên dùng số quan sát hiện có nếu chưa đủ 10.

### 14.9. Kiểm tra baseline và giới hạn diễn giải

Popularity ở đây là **pure Greedy, zero-history, on-policy**.
Đối chứng này hợp lệ về thông tin được cấp nhưng dễ lock vào món được đánh giá tốt ban đầu;
không tương đương Popularity có một kho rating rộng từ hệ thống thật hoặc train CSV mục 13.
Để chẩn đoán, replay **hậu kiểm** đúng 150 chuỗi Popularity, không đổi tham số/khởi tạo;
mọi hash action–feedback khớp bản chạy gốc. Không thay kết quả chính bằng replay.

| Kịch bản | Số món khác nhau đã thử/25, mean [CI] | Tỷ lệ chọn món chiếm ưu thế, mean |
|---|---:|---:|
| Sở thích chung, ổn định | 2.23 [2.07, 2.39] | 98.90% |
| Theo thuộc tính, ổn định | 2.53 [2.24, 2.82] | 99.39% |
| Sở thích ẩn, ổn định | 2.80 [2.31, 3.29] | 98.91% |
| Theo thuộc tính, đổi sở thích | 2.53 [2.24, 2.82] | 99.39% |
| Sở thích ẩn, đổi sở thích | 2.80 [2.31, 3.29] | 98.91% |

Không dùng việc Random/Popularity kém trong cold-start simulation này để kết luận V2 đã thắng
hai baseline trên dữ liệu người dùng thật. Một shared warm start cân bằng là một study khác;
không tự thêm sau khi thấy kết quả rồi gọi nó là preregistered.

Ngoài ra, số user chỉ 8, số món 25, nhóm sở thích nhân tạo, phản hồi ngay, không có exposure bias
từ logging policy thật hoặc hành vi không phản hồi. Mỗi user có nhiều cơ hội tương tác hơn CSV thưa ở mục 13,
nhưng V2 vẫn chỉ replay tối đa 64 với decay=.9. Kết quả không bác bỏ nguy cơ overfitting đã nêu ở mục 13.
Các generator/sức nhiễu không phải ước lượng đã xác nhận của hệ thống production.

### 14.10. Kiểm thử, file và quyết định

**16/16 test thực nghiệm PASS**: 9 test mới (gồm parity feature được tham số hóa) và 7 test quality cũ.
[Log chạy](qa/evidence/bandit-simulation/tests.txt). Tests kiểm tra kỳ vọng reward giải tích,
user arrival/drift, reproducibility, v1/v2/reduced feature parity, cửa sổ 64/cold aggregate so với production A/b,
chosen-feedback-only, pseudo-regret, censoring, CI theo seed và protocol tamper guard.
Python compile cho các file mới hoàn tất với exit code 0. Không báo đã chạy lại 135 backend/8 E2E;
kết quả các vòng trước được tái sử dụng vì mã phục vụ không đổi.

Chỉ thêm:

- [bandit_simulation.py](BE/experiments/bandit_simulation.py): môi trường, adapter feature/model online, metric.
- [run_bandit_simulation.py](BE/experiments/run_bandit_simulation.py): protocol, 30 seed, CI và artifact.
- [plot_bandit_simulation.py](BE/experiments/plot_bandit_simulation.py): 6 figure PNG/SVG.
- [audit_bandit_simulation.py](BE/experiments/audit_bandit_simulation.py): kiểm tra hash và diagnostic Popularity.
- [BANDIT_SIMULATION.md](BE/experiments/BANDIT_SIMULATION.md): phương pháp, giới hạn, tái hiện.
- [test_bandit_simulation.py](BE/tests/test_bandit_simulation.py): 9 test mới.
- `qa/evidence/bandit-simulation/`: protocol/log/CSV/biểu đồ/audit và mã tạo bảng báo cáo.

Chỉ cập nhật `QA_REPORT.md`; snapshot báo cáo trước vòng này giữ ở
`qa/evidence/linucb-quality/QA_REPORT.md`. Không sửa file source hiện có khác.
[Integrity audit](qa/evidence/bandit-simulation/integrity-audit.json) xác minh CSV đã khóa,
1.050 episode, 150 reward-table dùng chung, 150 replay và 71 file bảo vệ không đổi.

**Quyết định:** giữ nguyên V2 và cấu hình serving. Mô phỏng chứng minh hành vi học/thích nghi có thể xảy ra
trong các giả định đã công khai; không chứng minh hiệu quả production hoặc thay thế kết luận holdout ở mục 13.
Không đổi model production, không push, deploy hoặc migration database.

Biểu đồ đã lưu (mỗi hình có PNG và SVG, CI pointwise 95%):

- [Cumulative reward](qa/evidence/bandit-simulation/figures/cumulative-reward.svg).
- [Average reward / learning curves](qa/evidence/bandit-simulation/figures/average-reward.svg).
- [Cumulative pseudo-regret](qa/evidence/bandit-simulation/figures/cumulative-regret.svg).
- [Thích nghi sau đổi sở thích](qa/evidence/bandit-simulation/figures/adaptation.svg).
- [Cold start user mới](qa/evidence/bandit-simulation/figures/cold-start.svg).
- [Thời gian xử lý](qa/evidence/bandit-simulation/figures/processing-time.svg).

[Paired differences đủ seed/mốc](qa/evidence/bandit-simulation/paired-differences.csv),
[seed curves](qa/evidence/bandit-simulation/seed-curves.csv),
[environment hashes/exposure](qa/evidence/bandit-simulation/environment-audit.json),
[figure hashes](qa/evidence/bandit-simulation/figure-manifest.json).


## 15. Nghiệm thu cuối — 21/12/2026

### 15.1. Kết luận và phạm vi

**Đạt kiểm thử chức năng cục bộ trên môi trường đã kiểm tra; chưa phê duyệt production.**
Giữ nguyên toàn bộ mã ứng dụng, LinUCB online v2 và cấu hình 91 chiều/alpha=.25/lambda=1/decay=.9/window64.
Không tuning, không chạy lại benchmark để chọn policy, không ghi đè số liệu/biểu đồ đã khóa.
Không push, deploy, stage/commit hoặc migration database production.

Mục1–14 là lịch sử các vòng trước. Số 151 ở vòng này thay số 135 khi nói về bộ test **hiện tại**;
không cộng nhiều lần chạy thành số test khác nhau. Nền HEAD vẫn
`a8e3f3505c5d89461396eacdef2c00afb7b16e3a`, worktree chưa commit.
Bản báo cáo và README trước vòng này giữ tại `qa/evidence/final-acceptance/*-before.md`.

### 15.2. Kiểm thử đã thực sự chạy

| Hạng mục | Kết quả vòng cuối | Minh chứng |
|---|---|---|
| Toàn bộ backend/API/thuật toán | **151 passed**, 0 fail/skip/xfail, 31,78 giây | [stdout](qa/evidence/final-acceptance/backend-tests.txt), [JUnit](qa/evidence/final-acceptance/backend-junit.xml) |
| Frontend TypeScript | Exit 0 | [log](qa/evidence/final-acceptance/frontend-check.txt) |
| Frontend production build với API local | Thành công, các route `/`, `/admin`, `/_not-found` | [log](qa/evidence/final-acceptance/frontend-build.txt) |
| E2E chức năng Chromium desktop/Pixel 7 | **6 passed**, không retry/flaky/skip, 21,1 giây | [stdout](qa/evidence/final-acceptance/e2e-existing.txt), [JSON](qa/evidence/final-acceptance/e2e-existing-results.json) |
| E2E online v2 desktop/Pixel 7 | **2 passed**, không retry/flaky/skip, 6,6 giây | [stdout](qa/evidence/final-acceptance/e2e-online.txt), [JSON](qa/evidence/final-acceptance/e2e-online-results.json) |
| Backend compile, pip check, npm dependency tree | Exit 0 | [command results](qa/evidence/final-acceptance/dependency-and-compile-checks.json) |
| npm audit toàn cây dependency đã cài | Exit 0, 0 vulnerability được registry báo cáo tại thời điểm chạy | [JSON](qa/evidence/final-acceptance/npm-audit.json) |
| Render root/entrypoint/PORT/CORS, **local** | Health có truy vấn DB, 34 món, preflight 200 đúng origin | [smoke](qa/evidence/final-acceptance/render-config-local-smoke.json) |

Không có suite unit frontend độc lập trong `FE/package.json`; không ghi PASS cho suite không tồn tại.
Phần frontend được kiểm tra bằng TypeScript, build và browser E2E thật gọi backend local/SQLite tạm.
Backend không có wheel/build pipeline riêng; kiểm chứng bằng compile và startup thật qua E2E/smoke,
không tuyên bố đã tạo package phát hành backend.

Phân rã 151 test theo file, từ JUnit:

| Module | Ca chạy |
|---|---:|
| `test_backlog.py` — API/nghiệp vụ, phân quyền, hồi quy |111|
| `test_linucb_core.py` |6|
| `test_linucb_learning.py` |2|
| `test_linucb_personalization.py` |8|
| `test_qa_units.py` |8|
| `test_linucb_quality_experiments.py` |7|
| `test_bandit_simulation.py` |9|

**Lỗi môi trường ban đầu được giữ nguyên:** sáu E2E đầu không mở được browser vì thiếu
`libnspr4.so`, `libnss3.so`, `libnssutil3.so`, `libasound.so.2`, chưa thực thi nghiệp vụ.
[Log thất bại](qa/evidence/final-acceptance/e2e-environment-failure/e2e-existing.txt) không bị thay bằng log PASS.
Không có sudo; giải nén ba package Ubuntu chính thức vào cache user và truyền `LD_LIBRARY_PATH`
riêng cho test. Một URL update của libasound trả404; dùng bản có sẵn ở repository base.
[Thông tin package/hash](qa/evidence/final-acceptance/browser-environment.json).
Sau khắc phục mới chạy lại 6 E2E và chạy thêm 2 online, đều thành công.
Không đổi dependency/source production để xử lý lỗi thư viện browser.

Hai warning backend: OpenTelemetry `_logs` deprecated và TestClient/httpx deprecated.
Browser logs thêm warning màu console và đường dẫn Python prefix tương đối.
Các warning không làm test fail; không tự nâng dependency trong đợt nghiệm thu này.

### 15.3. Chức năng đã được kiểm tra

| Luồng | Bằng chứng/phạm vi |
|---|---|
| Đăng ký/login/logout, password spacing, thu hồi phiên | API integration và commerce E2E; public registration chỉ tạo customer |
| Khách/admin, ownership, quản lý tài khoản/món/đơn | API 111 ca; browser dùng admin riêng xử lý COD và từ chối khách vào admin |
| Thực đơn/tìm không dấu/lọc/chi tiết/món hết | API và E2E tìm `pho`, lọc ngân sách/nguyên liệu, invalid quantity |
| Giỏ/giá server/checkout/idempotency/lịch sử | API và E2E thật; admin gỡ option vẫn đọc/xóa giỏ và chặn checkout dòng lỗi |
| COD và review | Admin xác nhận preparing→completed+paid; khách lưu review đúng món/đơn; quyền sai bị chặn |
| Recommendation/refresh | Không trùng ID, đọc schema/generation đã publish, không tự tăng tương tác |
| V2 học và khôi phục | API/math/persistence tests: hai sở thích trái ngược, drift, cold user/món mới, feedback update, restart |
| Pipeline online từ UI | Browser thực hiện mua/paid/rating, worker test publish, preference ranking đổi; refresh đọc model mới |
| Mất recommendation | E2E 503 có kiểm soát xác nhận vẫn giữ auth/giỏ/đơn; đây là failure injection, không phải production outage |
| Giao diện | Desktop Chrome và Pixel 7 viewport: commerce/admin/dialog/review, không tràn ngang hoặc lỗi page runtime |

Chưa nghiệm thu Firefox/WebKit, thiết bị thật, Windows mới, tải đồng thời production,
provider LLM thật hoặc database ngoài SQLite. Browser harness dùng fixture test,
không dùng dữ liệu giả để thay thế kết quả người dùng thật hoặc chỉ số recommendation.

### 15.4. Nhất quán mã nguồn, báo cáo và số liệu

[Audit](qa/evidence/final-acceptance/acceptance-audit.json) đối chiếu inventory trước sửa 354 file:
chỉ hai file đã có được phép đổi trong vòng này là `README.md` và `QA_REPORT.md`.
Toàn bộ 153 file minh chứng cũ giữ nguyên byte/hash, gồm ảnh E2E cũ được wrapper sao lưu/khôi phục.
Mã thuật toán, application source, dependency lock và CSV gốc giữ nguyên.

Kiểm tra lại hash source/data/split và kết quả temporal quality; hash 16 CSV mô phỏng
và 24 PNG/SVG của hai vòng nghiên cứu. Tính độc lập lại mean/CI của **1.050 dòng summary**
từ 30 seed cho đủ 175 tổ hợp policy/scenario/checkpoint; không sinh reward mới hoặc tuning.
Các con số NDCG/Reward/regret ở mục 13–14 vẫn là kết quả gốc, không tráo protocol.

Manifest mô phỏng cũ có hash của `QA_REPORT.md` tại thời điểm cũ; tài liệu thay đổi
được ghi là **authorized document drift** trong audit mới. Không sửa manifest lịch sử
để giả vờ tài liệu hiện tại là đầu ra nguyên thủy. Strict audit cũ có thể phát hiện
README/report drift sau vòng nghiệm thu; final audit phân biệt rõ với source/metric drift.

README đã bỏ khẳng định server/tài khoản đang có sẵn và cập nhật mô tả v1/v2,
localStorage bearer auth, môi trường Linux/Windows, database, lệnh test và giới hạn.
Ba liên kết tài liệu không có trong checkout được thay bằng file test/experiment/credits đang tồn tại.
Các test cũ, report snapshot và dữ liệu thực nghiệm không bị sửa.

### 15.5. Git, file tạm và dữ liệu nhạy cảm

Đã kiểm tra tracked diff và cả file mới chưa tracked: không conflict marker,
`git diff --check` sạch; giữ nguyên các bản vá trước, không stage/commit/push.
[Diff stat](qa/evidence/final-acceptance/git-diff-stat.txt), [status](qa/evidence/final-acceptance/git-status.txt).
Worktree dirty là trạng thái đã có, không thể dùng riêng HEAD làm release đã test.

Không có đường dẫn `.env` thật/database/private key/cache trong tập file được phép publish.
Quét regex mục tiêu không phát hiện candidate private key/provider key/JWT/credential URL;
không in giá trị khớp ra log. Đây không phải bằng chứng tuyệt đối không có secret hoặc penetration test.
Credential test được đánh dấu trong test/harness, chỉ tồn tại trong DB tạm.
Các file DB/backup cục bộ cũ được giữ và ignore, không xóa dữ liệu để làm sạch Git.

Config Playwright tạm đã được gỡ sau mỗi suite; screenshot mới lưu riêng, ảnh cũ khôi phục.
Cache/test metadata có thể tái sinh được được dọn/quarantine ngoài source; build `.next`,
virtualenv và thư viện browser ở cache user không đưa vào Git.
CSV `seed-curves.csv` khoảng 12,8 MB là minh chứng mô phỏng được yêu cầu, không phải file tạm để xóa.
Đã dọn 15 thư mục cache có thể tái sinh và chuyển metadata `FE/test-results` ra cache ngoài source;
[cleanup.json](qa/evidence/final-acceptance/cleanup.json) xác nhận không xóa DB/backup/minh chứng cũ.
[Ba helper QA compile thành công](qa/evidence/final-acceptance/qa-helper-compile.json).

### 15.6. Render

Đã kiểm tra source/startup/env và tài liệu Render chính thức:
[FastAPI](https://render.com/docs/deploy-fastapi),
[Next.js](https://render.com/docs/deploy-nextjs-app),
[monorepo](https://render.com/docs/monorepo-support),
[health](https://render.com/docs/health-checks),
[disk](https://render.com/docs/disks), [free services](https://render.com/docs/free).
Thông số review cụ thể ở [checklist](docs/DEPLOYMENT_CHECKLIST.md).

Smoke **local** chạy entrypoint `foodorder.api.main:app --app-dir src`, cwd BE,
PORT từ env, SQLite tạm; health 200 có SELECT 1, catalog 34 món, CORS preflight 200
cho origin HTTPS frontend đã khai báo. Nó không xác minh cấu hình Dashboard đang chạy.

Chưa có `render.yaml`. Plugin Render chưa installed/kết nối; đã được gợi ý ngày 20/12 nên
không lặp lại yêu cầu cài. Chưa đọc deployed SHA/env/volume/plan/log/usage.
[Phạm vi kiểm tra](qa/evidence/final-acceptance/render-review.json).
Không request website production trong vòng này; bằng chứng 429 và phân tích cũ giữ nguyên.

Gate cần xác nhận trước triển khai: SQLite nằm trên persistence thật, backup/restore,
learner truy cập cùng database và lịch chạy được duyệt. Render disk không dùng chung giữa
service và không có ở build/pre-deploy; không mặc định tạo một worker riêng rồi cho rằng
nó đọc được cùng file SQLite. Startup `create_all()`/seed cũng cần review trước mở traffic.
Không áp dụng cấu hình, đổi flag, chạy migration hoặc deploy để kiểm tra các gate này.

### 15.7. Vấn đề còn mở trước production

Không phát hiện lỗi runtime/nghiệp vụ mới cần đổi mã sản phẩm trong vòng cuối.
Các mục sau vẫn chưa được giải quyết hoặc chưa đủ bằng chứng:

| Mức độ | Mục | Lý do/điều kiện đóng |
|---|---|---|
| High — gate vận hành | Render thực tế và nguyên nhân 429 | Chưa có quyền đọc Dashboard/log/usage, chưa xác nhận deployed commit/env |
| High — gate dữ liệu | Persistence/backup-restore/learner production | Cần minh chứng volume, restore bản backup thật, lịch worker cùng DB và owner |
| High — mục tiêu chất lượng | Chưa chứng minh recommendation hơn baseline trên dữ liệu thật | Holdout chưa đủ; mô phỏng chỉ đúng trong giả định đã nêu; giữ V2, không tuning tiếp |
| Medium | Bảo mật/tải public deployment | Bearer trong localStorage, chưa nghiệm thu rate-limit/headers/threat/load test thực; regex/npm audit không thay các kiểm tra này |
| Medium | Phạm vi môi trường | Chưa nghiệm thu DB ngoài SQLite, browser ngoài Chromium, Windows/thiết bị thật hoặc LLM provider thật |
| Low | Test frontend unit riêng và deprecation warnings | Chưa có suite unit FE độc lập; lên kế hoạch bổ sung/bảo trì sau, không auto-upgrade dependency |

Không gán các gate chưa kiểm chứng thành lỗi chắc chắn đang xảy ra trên production.
Phê duyệt local có thể dựa trên 151+8 test và giới hạn đã công khai;
phê duyệt production cần người phụ trách ký checklist, release SHA và xác nhận riêng.

### 15.8. File thay đổi trong vòng nghiệm thu

- `README.md`, `QA_REPORT.md`: hướng dẫn/nhất quán trạng thái và kết quả mới nhất.
- [DEPLOYMENT_CHECKLIST.md](docs/DEPLOYMENT_CHECKLIST.md): deploy/backup/migration/rollback và gate chưa đóng.
- [run_acceptance_e2e.py](qa/run_acceptance_e2e.py): tái sử dụng suite cũ, output riêng, giữ ảnh và gỡ config tạm.
- [audit_final_acceptance.py](qa/audit_final_acceptance.py): audit read-only source/metric/Git/secret pattern/link/CI và kết quả thật.
- [smoke_render_configuration.py](qa/smoke_render_configuration.py): kiểm tra entrypoint/PORT/CORS trên SQLite tạm local.
- `qa/evidence/final-acceptance/`: log, JUnit/JSON, ảnh, audit, phạm vi Render và snapshot tài liệu trước sửa.

Không có sửa đổi trong `BE/src`, `FE/src`, `BE/experiments`, test cũ hoặc dependency manifest/lock
so với đầu vòng nghiệm thu. Không thay dữ liệu hoặc mô hình production.
