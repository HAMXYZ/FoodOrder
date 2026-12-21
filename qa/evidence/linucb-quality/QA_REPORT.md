# FoodOrder — QA và LinUCB online v2

**Cập nhật vòng đánh giá chất lượng:** xem mục 13. Đã chạy validation riêng và temporal test; chưa có bằng chứng thay V2. Popularity đạt NDCG@5 .3082, V2 .2355, candidate chọn trên validation .2414. Đây là protocol mới, không so trực tiếp với metric lịch sử ở mục 8. Mã phục vụ và các bản vá trước được giữ nguyên.

Cập nhật ngày **20/12/2026**. Nhánh: `fix/full-project-qa-20261220`. Commit nền vẫn `a8e3f35`; thay đổi chưa commit/push/deploy. Đợt này thực hiện theo xác nhận cho phép thay đổi đặc trưng và chuẩn bị migration **cục bộ**.

Báo cáo vòng đầu, danh sách 13 nhóm lỗi đã vá và minh chứng lịch sử được giữ tại [QA vòng 1](qa/evidence/phase1/QA_REPORT.md). Các đường dẫn `qa/evidence/...` trong bản lưu đó tính từ repository root. Không thay bộ CSV hoặc dữ liệu production.

## 1. Tổng quan hiện tại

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
