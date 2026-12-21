# FoodOrder — kế hoạch phát hành đang chờ dữ liệu Render

Ngày 21/12/2026. **Trạng thái: NO-GO, chưa xin xác nhận deploy.**
Production chỉ được kiểm tra chỉ đọc. Không đổi env/plan/service, restart, chạy learner hoặc migration/deploy production.
Nhánh QA đã được công bố theo xác nhận riêng; việc đó không cho phép merge main hoặc triển khai.

## 1. Những gì đã xác minh

- Manifest nghiệm thu 61 file khớp; code sản phẩm/LinUCB và kết quả nghiên cứu giữ nguyên.
  Kết quả 151 backend/thuật toán  + 6 E2E chức năng  + 2 online được tái sử dụng.
- GitHub `main` hiện trỏ `a8e3f3505c5d89461396eacdef2c00afb7b16e3a`.
  Bản vá đã nghiệm thu được publish trên `fix/full-project-qa-20261220` tại
  `dee46debbe27e049b56a2f318d896ee6f41c8e43`; không merge vào main.
  Commit dọn metadata/tài liệu của PR giữ nguyên mã sản phẩm. Trước deploy phải chốt SHA đích cụ thể.
- Một GET công khai lúc `2026-12-21 04:42:00 UTC` vẫn nhận HTTP 429,
  `x-render-routing: hibernate-rate-limited`, body `Too Many Requests`.
  Request ID `f8a45933-df14-420c`; không retry, redirect hoặc gửi auth/cookie.
  [Minh chứng](../qa/evidence/release-readiness/public-frontend-once.json).
- Repository có learner một chu kỳ `BE/scripts/learn_linucb.py --enable`;
  lịch chạy production chưa được xác minh. Không dùng worker .5 giây của E2E làm scheduler thật.
- Có CLI migration/backup/rollback SQLite đã test local. Không tự suy ra nó tương thích
  database production trước khi biết vendor, schema và bundle thực tế.

Kết nối Render chưa hiện trong bộ công cụ; CLI/token/connection sẵn có không tìm thấy.
Chủ dự án đã chọn kết nối Render chỉ đọc. Việc chọn đó chưa thay thế kết nối công cụ có hiệu lực.

## 2. Điều kiện cần đóng trước khi xin duyệt triển khai

| Điều kiện | Minh chứng cần đọc | Hiện tại |
|---|---|---|
| Đúng FE/BE/service/branch/commit | Services/settings/deploy history | Chờ kết nối |
| Frontend build/API/CORS | NEXT_PUBLIC_API_URL công khai, CORS origin, build/start/root | Mới xác minh cấu hình tham chiếu local |
| Database tương thích | Vendor/driver/schema/constraints và bản backup nhất quán | Chưa kiểm tra production |
| Trạng thái online | Bốn bảng, active generation, bundle/policy/context thực | Chưa đọc production |
| Persistence | DATABASE_URL đã che credential, mount và loại lưu trữ | Chưa xác minh |
| Learner | Lịch/process, cùng DB, heartbeat/generation age, lỗi publish | Chưa xác minh |
| HTTP 429 | Events/log/metrics/usage quanh thời điểm/request ID trên | Đã tái hiện, chưa xác định nguyên nhân tài khoản |
| Backup/rollback | Snapshot đã kiểm tra/restore riêng, from_generation, owner/RPO/RTO | Mới có bằng chứng fixture local |
| Release cụ thể | Bản vá tại `dee46de`, review head PR và kiểm soát auto-deploy | Đã publish QA; chưa duyệt deploy |

Đọc env chỉ báo giá trị công khai hoặc metadata đã che; không lưu password/key/full
DATABASE_URL vào report/chat. Chỉ đọc service FoodOrder, không truy vấn dữ liệu dự án khác.
Không chạy startup/create_all, migration hoặc learner để dò database production.

## 3. Frontend/backend — cấu hình cần đối chiếu

| Mục | Backend | Frontend |
|---|---|---|
| Root | `BE` | `FE` |
| Build | `pip install -r requirements-lock.txt` | `npm ci && npm run build` |
| Start | `uvicorn foodorder.api.main:app --app-dir src --host 0.0.0.0 --port $PORT --workers 1` | `npm run start -- --hostname 0.0.0.0 --port $PORT` |
| Runtime đã kiểm tra | Python 3.14.4 | Node 24.22.2/npm 11.19.1 |
| Public configuration | CORS đúng FE HTTPS origin | API backend HTTPS nhúng tại build |
| Readiness | `/api/health` truy vấn DB | `/` và trình duyệt gọi đúng backend |

Đây là cấu hình tham chiếu, chưa phải cấu hình Dashboard đã đọc.
Build E2E dùng loopback chỉ dành local; cần build artifact production mới với API thật.
Giữ DEMO_RATINGS=0; review SEED_MENU và startup create_all trước mọi cutover.
Online v2 cần flag được duyệt và generation hợp lệ; deploy code với flag tắt không chứng minh
learner v2 đang học trên website. Tham số model 91 chiều/alpha=.25/lambda=1/decay=.9/window64 giữ nguyên.

## 4. Kiểm tra database và model không ghi dữ liệu

Đã chuẩn bị [check_sqlite_release.py](../qa/check_sqlite_release.py) cho **backup SQLite offline**:

```bash
BE/.venv/bin/python qa/check_sqlite_release.py \
  --database /absolute/private/path/production-copy.db \
  --confirm-database /absolute/private/path/production-copy.db --integrity
```

Không chạy ví dụ trước khi có backup được phép sử dụng. Script không chọn DB từ DATABASE_URL,
không import engine/API, mở `mode=ro&immutable=1` + query_only, từ chối WAL/journal đang chờ.
Chỉ xuất metadata/schema/count, không xuất email, token, địa chỉ hoặc từng record khách hàng.
Không dùng immutable để đọc file DB live; phải có backup nhất quán trước.

Kiểm tra 17 bảng ứng dụng/bốn bảng online theo inventory đã nghiệm thu, cột/type/nullability/PK,
policy reward, active generation và khả năng restore aggregate/private A/b bằng core hiện tại.
Theta được tái tính từ A/b khi restore; không cần file theta riêng.
`--integrity` thêm quick_check/foreign_key_check; đây là scan trên bản offline được phép.
Giới hạn đọc bundle 32MiB; bundle lớn hơn cần phiên kiểm tra offline có ngân sách phù hợp.

Tool này không kiểm chứng toàn bộ trigger/index/constraint hoặc mọi context/binding/ledger lịch sử.
Phải diễn tập full upgrade/learner/restart trên bản sao production mới đóng được gate tương thích.
Tests của tool dùng fixture local, không được báo thành kiểm tra production.

- Nếu SQLite/bundle 1: review kết quả rồi diễn tập upgrade trên bản sao; giữ snapshot 57 tọa độ
  cũ, 34 tọa độ mới chưa biết bằng 0; không suy ngược sở thích từ dữ liệu tương lai.
- Nếu SQLite/bundle 2 hợp lệ: không tạo migration mới chỉ vì deploy release.
- Nếu thiếu/partial schema: phân biệt provision bốn bảng online với upgrade bundle;
  không tự ALTER/create_all trên production để làm báo cáo xanh.
- Nếu MariaDB/PostgreSQL/khác: dừng nhánh SQLite. Driver/migration thực tế chưa nghiệm thu;
  cần đề xuất tương thích riêng trước khi sửa kiến trúc hoặc chạy migration.

## 5. Persistence và learner

Model online nằm trong `linucb_learning_generations.bundle`; active pointer ở
`linucb_learning_config`. Quyền sở hữu, decision/binding và generation cũng ở cùng DB.
Model không bền nếu nơi lưu DB không bền; không giải quyết bằng cách chỉ lưu thêm ma trận ra file.

Với SQLite, xác minh file DB thực sự thuộc persistent mount. Trước khi biết nơi lưu,
không redeploy/restart/suspend vì file ephemeral có thể mất cả đơn và model.
Render disk không dùng chung giữa service, không có ở build/pre-deploy/one-off job;
cron Render cũng không truy cập được persistent disk.
[Disk](https://render.com/docs/disks), [cron](https://render.com/docs/cronjobs).

Nếu production đúng SQLite đơn instance, phương án cần duyệt là API và scheduler/learner
cùng instance/mount, gọi chu kỳ hiện có; có shutdown/khóa/idempotency/backoff/monitoring và owner.
Chưa tự thêm supervisor hoặc chọn nhịp chạy khi chưa biết cấu hình thực.
Nếu DB dùng chung qua network, đánh giá worker riêng sau khi driver và migration được kiểm chứng.
Không thay đổi alpha/lambda/decay để xử lý vấn đề scheduler.

## 6. Xử lý 429 trước cutover

Đối chiếu `f8a45933-df14-420c` và `04:42 UTC 21/12` với service events/log, wake/restart,
health failures, inbound metrics, plan và usage/billing. Header hiện phù hợp lỗi routing/hibernate;
chưa đủ để kết luận hết quota, crash loop hoặc polling frontend gây lỗi.
[Render troubleshooting](https://render.com/docs/troubleshooting-deploys).

Không dùng retry loop, đổi IP, đổi domain/service hoặc upgrade plan để thử vượt giới hạn.
Chỉ đưa ra biện pháp sau khi biết nguyên nhân; mọi thay đổi plan/env/restart cần xác nhận riêng.
Không sửa LinUCB để che lỗi hạ tầng.

## 7. Kế hoạch cutover sẽ trình xác nhận sau khi đủ gate

1. Chốt ID FE/BE, DB/mount, deployed SHA và lỗi 429; điền hết giá trị thật còn thiếu ở trên.
2. Nhánh QA đã publish. PR nháp và commit dọn metadata dùng `[skip render]` để tránh preview/auto-deploy.
   Xác nhận cấu hình auto-deploy thực tế trước merge hoặc bất kỳ bước phát hành nào.
   Render có `autoDeployTrigger: off`; nếu cần đổi, đó là thao tác phải được duyệt,
   không cấu hình sẵn qua Blueprint tự động. [Spec](https://render.com/docs/blueprint-spec).
3. Trước thay đổi có thể restart/cutover: tạo backup nhất quán đã được cho phép, SHA256,
   quyền hạn chế, bản ngoài instance; ghi counts/IDs kiểm chứng nội bộ và current generation.
   Restore vào DB riêng, chạy probe, full migration/learner/restart và đối chiếu dữ liệu.
4. Review bản vá `dee46de` và commit dọn metadata, giữ nguyên lịch sử khác; chốt SHA release cuối.
   Source/CSV/biểu đồ đã nghiệm thu giữ nguyên. Mọi merge/deploy cần xác nhận riêng sau khi đóng các gate.
5. Lập maintenance window, owner, RPO/RTO và ngưỡng rollback. Dừng writer/learner theo kế hoạch;
   giữ DB gốc. Thực hiện đúng tác vụ migration đã diễn tập nếu version thực cần upgrade.
6. Deploy backend release SHA được duyệt, kiểm tra schema/generation/health/ownership;
   bật lịch learner được duyệt trên đúng DB. Build/deploy frontend với URL API tương ứng.
7. Smoke đăng ký/login/logout, tìm/lọc, giỏ, order/idempotency/COD paid, review, quyền admin,
   hai sở thích đối nghịch, cold start, refresh, restart và worker publish. Theo dõi lỗi/lock/429/503.
8. Chỉ đóng maintenance khi smoke và bảo toàn dữ liệu đạt; lưu commit, generation, backup,
   kết quả và người duyệt. Nếu không đạt, rollback đã chốt; không tạo DB trống thay dữ liệu thật.

## 8. Rollback được ưu tiên

- Rollback model: dùng reader hiện tại hỗ trợ v1/v2, đổi con trỏ về from_generation
  ghi trong manifest, giữ mọi đơn/review/decision/binding và generation mới.
- Rollback executable: xác minh binary đích hiểu schema/context 91; nếu không, cần kế hoạch
  flag tương thích được duyệt. Không để worker cũ diễn giải nhầm context mới.
- Restore toàn DB chỉ là phương án sự cố dữ liệu riêng, phải giữ DB mới nhất và bảo toàn
  thay đổi sau backup. Không chép đè snapshot cũ để rollback model vì sẽ mất đơn/review mới.

Hiện chưa có production backup hoặc from_generation được kiểm chứng, nên chưa điền giá trị giả.
Runbook local chi tiết: [LINUCB_ONLINE_V2_MIGRATION.md](LINUCB_ONLINE_V2_MIGRATION.md).

## 9. Review PR trước triển khai

PR được chuẩn bị ở trạng thái Draft với `[skip render]`; không bật auto-merge, không gọi deploy hook.
Dấu skip được giữ vì Render PR preview có thể sao chép env của dịch vụ gốc, kể cả DB connection.
[Service previews](https://render.com/docs/service-previews), [skip auto-deploy](https://render.com/docs/deploys#skipping-an-auto-deploy).
Giữ nguyên giới hạn: kết quả local không xác nhận schema, volume, backup, learner hoặc lỗi429 của production.
Không chạy lại các thực nghiệm đã hoàn thành để làm review.
