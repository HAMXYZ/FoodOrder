# Checklist triển khai, backup, migration và rollback

Chuẩn bị ngày **21/12/2026**, nhánh `fix/full-project-qa-20261220`.
Tài liệu chưa cho phép push, deploy hoặc migration production. Các ô còn trống
cần người phụ trách xác nhận với minh chứng trước khi thực hiện.

## 1. Ứng viên phát hành

- [x] 151 test backend/thuật toán, không skip/xfail; frontend typecheck/build,
  backend compile/pip check; 6 E2E chức năng và 2 E2E online desktop/Pixel 7.
- [x] Giữ code/tham số v2 và số liệu thực nghiệm. Lưu cả lỗi thư viện Chromium ban đầu.
- [ ] Duyệt toàn bộ diff, gồm file mới chưa tracked. Chọn commit phát hành cụ thể
  khi được phép; HEAD hiện không đại diện toàn bộ bản vá chưa commit.
- [ ] Đối chiếu release SHA với manifest đã test; kiểm tra auto-deploy trước push.
- [ ] Có xác nhận riêng cho push/deploy/migration. Worktree hiện chưa được phát hành.

Minh chứng: [QA_REPORT.md](../QA_REPORT.md), mục 15, và `qa/evidence/final-acceptance/`.

## 2. Render — cấu hình tham chiếu chưa áp dụng

Repository chưa có `render.yaml`, Dockerfile hoặc Procfile triển khai.
Chưa có kết nối đọc Dashboard; chưa xác nhận service/env/plan/volume/commit/log thực.
Không kết luận dịch vụ hiện dùng free tier hoặc đang mất dữ liệu.

| Mục | Backend | Frontend |
|---|---|---|
| Service | Python Web Service | Node Web Service |
| Root Directory | `BE` | `FE` |
| Build | `pip install -r requirements-lock.txt` | `npm ci && npm run build` |
| Start | `uvicorn foodorder.api.main:app --app-dir src --host 0.0.0.0 --port $PORT --workers 1` | `npm run start -- --hostname 0.0.0.0 --port $PORT` |
| Health path | `/api/health` có SELECT 1 | `/` |
| Runtime đã test | Python 3.14.4 | Node 24.22.2, npm 11.19.1 |
| Env công khai | CORS origin frontend đã duyệt | `NEXT_PUBLIC_API_URL=https://<backend-domain>` tại build |

- [ ] Xác nhận ID service, branch/SHA, root/build/start, runtime, health path.
- [ ] Build FE riêng với API HTTPS thật; không deploy `.next` của E2E loopback.
- [ ] CORS chứa đúng frontend origin; không thêm wildcard để che lỗi.
- [ ] Xác nhận `DATABASE_URL` đúng và giữ kín. SQLite trên mount `/var/data` có URL
  tham chiếu `sqlite+aiosqlite:////var/data/foodorder.db`; thư mục phải ghi được và bền vững.
- [ ] `DEMO_RATINGS=0`; review seed/startup. `SEED_MENU=0` không ngăn `create_all()`.
- [ ] Giữ online flag đã duyệt; nếu bật, cần đủ bốn bảng online và active generation.
- [ ] Secrets chỉ ở server; không đặt key trong `NEXT_PUBLIC_*`, source hoặc log.
- [ ] Entry point dùng app thật; harness test/demo-account/pytest chỉ chạy local.

Lệnh chạy tương đối theo Root Directory, bind `0.0.0.0:$PORT`:
[monorepo](https://render.com/docs/monorepo-support),
[FastAPI](https://render.com/docs/deploy-fastapi),
[Next.js](https://render.com/docs/deploy-nextjs-app),
[health checks](https://render.com/docs/health-checks).

## 3. Persistence và learner

- [ ] Kiểm chứng nơi lưu SQLite: filesystem mặc định Render là ephemeral;
  free web service không gắn persistent disk. Không dùng file tạm lưu đơn.
  [Free services](https://render.com/docs/free).
- [ ] Mount chứa DB/WAL. Disk chỉ có ở runtime, không truy cập qua build/pre-deploy.
- [ ] API/learner cùng source, flag và database. Disk không chia sẻ sang một Render
  service/worker/cron khác. Cần lịch chạy/supervisor trên cùng instance được duyệt;
  repository chỉ có learner một chu kỳ, không tự chạy theo lịch.
- [ ] Có owner theo dõi generation, feedback tồn đọng và lỗi publish.
  Chu kỳ .5 giây của E2E không phải cấu hình production.
- [ ] Chấp nhận một instance và maintenance window khi dùng SQLite/disk. Đổi DB
  để scale cần đề xuất/xác nhận riêng; chưa nghiệm thu MariaDB/PostgreSQL.

Disk gắn với một service instance, không dùng chung, không có ở build/pre-deploy;
deploy có disk có gián đoạn. [Render persistent disks](https://render.com/docs/disks).

## 4. Backup và restore

- [ ] Owner/maintenance window; dừng writer/learner theo kế hoạch được duyệt.
- [ ] Ghi DB path/schema/bundle, active generation, release SHA, timestamp và
  dữ liệu nghiệp vụ cần bảo toàn; tránh ghi PII/token vào báo cáo.
- [ ] Dùng SQLite Backup API/snapshot nhất quán; không copy riêng `.db` đang có WAL.
- [ ] Backup/manifest quyền hạn chế, SHA256, `quick_check=ok`, có bản ngoài instance;
  không đưa backup vào Git. CLI v2 tạo file 0600 nhưng không thay backup định kỳ.
- [ ] Restore vào DB **khác**, kiểm tra tài khoản/đơn/review/generation và thời gian
  phục hồi. Chưa diễn tập restore backup production thực tế.
- [ ] Chủ vận hành xác nhận RPO/RTO và retention; không tự đặt thay chủ dự án.

## 5. Migration — chỉ sau xác nhận riêng

- [ ] Review [runbook local](LINUCB_ONLINE_V2_MIGRATION.md); xác nhận absolute path,
  backup-dir. Không chạy lệnh từ runbook lên production trong đợt nghiệm thu này.
- [ ] Diễn tập trên bản sao đúng schema/dữ liệu được phép dùng trước khi xin duyệt.
- [ ] Phân biệt: provision bốn bảng online là DDL opt-in; nâng **bundle v1→v2**
  khi đã có bảng chỉ thêm generation/chuyển con trỏ, giữ decisions/bindings cũ.
- [ ] Nếu đã v2 hoạt động, không cần migration mới chỉ vì có báo cáo nghiệm thu.
- [ ] Giữ 91 chiều, alpha=.25, lambda=1, decay=.9/window64; không đưa prototype
  Reduced/Hybrid hoặc dữ liệu mô phỏng vào serving.
- [ ] Ghi from/to_generation và manifest thật; nếu ghi manifest cuối lỗi sau commit,
  đọc status trước retry, không giả định DB đã rollback.
- [ ] Kiểm tra ownership, completed+paid, latest review, restart, đơn sau migration.

## 6. Rollback giữ dữ liệu mới

- [ ] Chuẩn bị release/reader hiểu v2 và generation đích từ **manifest thực tế**.
- [ ] Dừng learner/bảo vệ writer trong maintenance; backup DB hiện tại trước thao tác.
- [ ] Ưu tiên đổi con trỏ model bằng reader v1/v2 hiện tại; giữ generation,
  decision/binding/tài khoản/đơn/review phát sinh sau upgrade.
- [ ] Nếu executable cũ không hiểu context91, xử lý flag theo kế hoạch đã duyệt.
- [ ] Không ghi đè toàn DB từ backup chỉ để rollback model: có thể mất đơn mới.
  Full restore cần giữ DB mới nhất và phương án phục hồi delta nghiệp vụ.
- [ ] Kiểm tra health/auth/giỏ/đơn/review/payment/admin/recommendation và worker sau rollback.

Các test và diễn tập local trước đây đã kiểm tra giữ đơn mới; chưa rollback production.

## 7. Smoke test sau triển khai được duyệt

- [ ] HTTPS, FE→BE, CORS và health kết nối DB; trang HTML 200 chưa đủ nghiệm thu.
- [ ] Đăng ký/login/logout; khách không đọc/sửa dữ liệu admin hoặc đơn người khác.
- [ ] Tìm/lọc, món hết, giỏ/tùy chọn, giá server, chống tạo trùng, lịch sử và COD paid.
- [ ] Review đúng chủ/đơn; recommendation schema/generation, không trùng ID;
  refresh không sinh reward, feedback đủ điều kiện được learner xử lý.
- [ ] Hai sở thích đối nghịch, cold user/món mới, restart; lỗi gợi ý vẫn giữ giỏ/phiên.
- [ ] Desktop/mobile, runtime; giám sát 401/403/409/429/503, lock/disk và generation age.
- [ ] Điều tra 429 bằng request ID/thời gian cũ với Render events/log/usage;
  không retry liên tục hoặc đổi IP. Nguyên nhân tài khoản vẫn chưa xác minh.

## 8. Quyết định

**Local:** có bằng chứng chức năng. **Production:** chưa phê duyệt; còn gate Render
thực tế, persistence/backup-restore, worker, staging smoke, tải và bảo mật phù hợp.
Chất lượng recommendation trên dữ liệu thật chưa thắng baseline chắc chắn;
mô phỏng không thay thế bằng chứng đó.

| Vai trò | Cần xác nhận | Trạng thái |
|---|---|---|
| Chủ sản phẩm | Phạm vi/rủi ro/chất lượng recommendation | Chưa ký |
| Vận hành | Render/env/disk/worker/backup/RPO/RTO | Chưa ký |
| QA | Smoke môi trường triển khai được duyệt | Chưa chạy |
| Người duyệt phát hành | Commit/rollback/quyền push-deploy-migrate | Chưa duyệt |
