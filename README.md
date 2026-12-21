# FoodOrder

Website đặt đồ ăn dùng Next.js/React/TypeScript, FastAPI/SQLAlchemy và SQLite.
LinUCB online v2 gợi ý theo tài khoản; pipeline online là tùy chọn, mặc định tắt.

Nhánh nghiệm thu: `fix/full-project-qa-20261220`. Xem [QA_REPORT.md](QA_REPORT.md),
mục 15, và [checklist triển khai](docs/DEPLOYMENT_CHECKLIST.md).
Báo cáo nghiệm thu ghi trạng thái trước khi công bố Git; xem [ghi chú công bố](qa/evidence/publication/README.md).
Phạm vi phát hành Git là nhánh QA. Production chưa được deploy hoặc migration trong các vòng QA này.

## Chức năng và cấu trúc

Đăng ký/đăng nhập/đăng xuất, hồ sơ và thu hồi phiên; phân quyền khách/admin;
thực đơn/tìm kiếm/lọc; giỏ có tùy chọn; đặt COD với giá server và khóa chống trùng;
lịch sử đơn; đánh giá sau mua; gợi ý và làm mới; trợ lý thực đơn theo dữ liệu.
Admin quản lý món, trạng thái bán, đơn, tài khoản, danh mục và báo cáo.
Purchase/rating online chỉ hợp lệ khi đơn của đúng chủ đã hoàn thành và `PAID`.

| Đường dẫn | Nội dung |
|---|---|
| `FE/src/` | Trang `/`, `/admin`, UI và REST client |
| `BE/src/foodorder/api/main.py` | Entry point FastAPI |
| `BE/src/foodorder/models/` | Bảng ứng dụng và bốn bảng online tùy chọn |
| `BE/src/foodorder/services/` | Nghiệp vụ, dữ liệu, chat, LinUCB |
| `BE/scripts/` | Admin, learner một chu kỳ, migration, đánh giá |
| `BE/tests/`, `FE/tests/` | Backend/thuật toán và E2E |
| `BE/experiments/` | Nghiên cứu tách khỏi serving |
| `BE/data/`, `qa/evidence/` | CSV nguồn và minh chứng từng vòng |

Frontend gọi REST trực tiếp, dùng bearer token và `localStorage`; không có BFF
hoặc phiên HttpOnly-cookie trong checkout này. `/` và `/admin` chia sẻ phiên.
Dùng cửa sổ riêng khi cần hai tài khoản đồng thời. Cần đánh giá rủi ro token
client-readable trước public production.

## Chạy Linux/WSL

Môi trường đã nghiệm thu: Python 3.14.4, Node 24.22.2, npm 11.19.1,
Next.js 16.5.3 và Playwright 1.66.1. Dùng npm với `FE/package-lock.json`.

```bash
python3 -m venv BE/.venv
BE/.venv/bin/python -m pip install -r BE/requirements-lock.txt
npm ci --prefix FE
```

Terminal backend:

```bash
BE/.venv/bin/python -m uvicorn foodorder.api.main:app --app-dir BE/src --host 127.0.0.1 --port 8001
```

Terminal frontend:

```bash
NEXT_PUBLIC_API_URL=http://127.0.0.1:8001 npm run dev --prefix FE -- --port 3001
```

Sau khi khởi chạy, mở `http://127.0.0.1:3001`, admin `/admin`, API docs
`http://127.0.0.1:8001/docs`. Không khẳng định server đang mở sẵn.
Database mặc định: `BE/.local/foodorder.db`.
Tạo admin **local**, sau khi xác nhận đúng database:

```bash
BE/.venv/bin/python BE/scripts/create_admin.py
```

Không có admin mặc định trong ứng dụng. Credential ở test/harness chỉ dùng DB tạm.
Windows có `CAI-DAT.cmd`, `TAO-ADMIN.cmd`, `CHAY-DU-AN.cmd`; các script đó dùng
`.venv` tại root, ưu tiên Python 3.12. Vòng cuối không kiểm chứng lại Windows.

## Cấu hình và dữ liệu

- Backend: `BE/.env.example` → `BE/.env`; `DATABASE_URL`, `CORS_ORIGINS`,
  `SEED_MENU`, cấu hình AI. Frontend: `FE/.env.example` → `FE/.env.local`.
- `NEXT_PUBLIC_API_URL` được nhúng khi **build**; đổi URL phải build lại.
- `init_db()` gọi `create_all()` lúc startup cho bảng ứng dụng; không phải schema
  migration có version. `SEED_MENU=1` mặc định; review startup/seed trước triển khai.
- `DEMO_RATINGS=0`. Điểm tham khảo CSV tách khỏi review mua hàng. Không tạo khách
  hoặc feedback online từ 40 ID nguồn. Cài mới có 9 món seed và 25 món CSV;
  không khẳng định số món/tài khoản của database người dùng hiện tại.
- CSV gốc giữ nguyên 474 rating, split cũ 366/108. Thuộc tính chưa xác minh như
  calo/cay/chay trả `null`; không suy diễn an toàn dị ứng.
- Chat theo dữ liệu hoạt động không cần key. `AI_PROVIDER`, `AI_MODEL` và key chỉ
  đặt server-side; không đưa key vào `NEXT_PUBLIC_*`.
- Database, backup, `.env`, token, virtualenv và cache không đưa vào Git.
  Ứng dụng đã kiểm chứng SQLite; chưa nghiệm thu MariaDB/PostgreSQL hay driver của chúng.

Nguồn ảnh: [photo-credits.html](FE/public/photo-credits.html).
Không xóa database để chữa lỗi cổng hoặc cấu hình.

## LinUCB online v2

Giữ **91 đặc trưng, alpha=.25, lambda=1, decay=.9, window64**.
A/b riêng theo user; aggregate cho user chưa có feedback riêng. Worker replay
vector lúc quyết định và publish generation. Refresh không tự sinh reward.

`FOODORDER_ONLINE_LEARNING=0` mặc định. Cài mới online dùng bundle v2; database v1
không tự nâng. Xem [migration/backup/rollback local](docs/LINUCB_ONLINE_V2_MIGRATION.md).
Chỉ khi đã xác nhận DB local có đủ bảng/generation, chạy learner trong đúng môi trường:

```bash
FOODORDER_ONLINE_LEARNING=1 BE/.venv/bin/python BE/scripts/learn_linucb.py --enable
```

Backend không tự lên lịch learner. Worker .5 giây của E2E chỉ thuộc harness test;
cần kế hoạch worker/persistence được duyệt trước bật online trên Render.

- [Temporal quality](BE/experiments/README.md): V2 NDCG@5 .2355, Popularity .3082,
  Random .2150; chưa có bằng chứng thay V2 bằng candidate được chọn.
- [Mô phỏng dài hạn](BE/experiments/BANDIT_SIMULATION.md): 5 kịch bản ×30 seed,
  1.050.000 lượt của bảy policy; V2 có mean reward cao nhất ở 4/5 kịch bản.
  Đây là dữ liệu **tổng hợp**, không chứng minh hiệu quả khách hàng thật.
- Không chạy lại tuning hoặc ghi đè thư mục niêm phong. Manifest cũ là snapshot
  lịch sử; thay đổi tài liệu được ghi riêng ở audit nghiệm thu mới.

## Kiểm thử

```bash
BE/.venv/bin/python -m pytest BE/tests -q -ra
BE/.venv/bin/python -m pip check
npm run check --prefix FE
NEXT_PUBLIC_API_URL=http://127.0.0.1:8001 npm run build --prefix FE
```

E2E cần Chromium/thư viện hệ thống: từ `FE`, cài bằng
`npx playwright install --with-deps chromium` nếu thiếu; có thể cần sudo.
Cổng 8001/3001 phải trống, chạy hai suite **tuần tự**. Mỗi suite tự dùng DB tạm.
Wrapper giữ ảnh/minh chứng cũ, gỡ config tạm và chặn ghi đè kết quả cùng suite:

```bash
BE/.venv/bin/python qa/run_acceptance_e2e.py existing --output qa/evidence/my-acceptance
BE/.venv/bin/python qa/run_acceptance_e2e.py online --output qa/evidence/my-acceptance
```

Chọn tên thư mục mới mỗi đợt. Máy nghiệm thu thiếu sudo đã giải nén thư viện vào
cache người dùng; xem [browser-environment.json](qa/evidence/final-acceptance/browser-environment.json).
Trên chính máy đó cần truyền `LD_LIBRARY_PATH` trong file khi chạy browser.

Vòng cuối: **151 backend/thuật toán + 6 E2E chức năng + 2 E2E online đạt**;
frontend typecheck/build và backend compile thành công. Không có suite unit test
frontend riêng trong `package.json`; không báo PASS một suite chưa tồn tại.
Warnings và lần browser bị chặn do thiếu thư viện được giữ trong báo cáo.

[Audit nghiệm thu](qa/evidence/final-acceptance/acceptance-audit.json) kiểm tra
hash mã/dữ liệu/số liệu, CI, Git và dấu hiệu secret. Không thay penetration/load test.

## Render và tài liệu

Repository chưa có `render.yaml`; cấu hình Dashboard thực chưa được xác nhận.
Build/start, SQLite bền vững, worker, backup và rollback xem
[DEPLOYMENT_CHECKLIST.md](docs/DEPLOYMENT_CHECKLIST.md).
FE phải build riêng với API HTTPS đã duyệt; `.next` dùng cho E2E loopback không
phải artifact để deploy. HTTP429 vòng trước chưa xác định nguyên nhân tài khoản;
vòng này không request website production hoặc thay đổi Render.

Xem thêm [test theo backlog](BE/tests/test_backlog.py),
[phương pháp đánh giá dữ liệu](BE/experiments/README.md) và [QA_REPORT.md](QA_REPORT.md).
