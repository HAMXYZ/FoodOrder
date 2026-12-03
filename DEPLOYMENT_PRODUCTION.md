# FoodOrder – triển khai production bằng Docker Compose

Tài liệu này mô tả cấu hình triển khai mẫu trên máy chủ Linux có Docker Engine/Compose và một tên miền do nhóm quản lý. Có thể chuẩn bị mã nguồn trên Windows 11; máy chủ chạy ứng dụng là môi trường production riêng.

## Kiến trúc

- Caddy: reverse proxy, tự cấp và gia hạn HTTPS cho tên miền.
- Next.js: frontend, build standalone; trình duyệt gọi API cùng origin qua `/api`.
- FastAPI: backend, chỉ nằm trong mạng Docker nội bộ.
- PostgreSQL 16: database production, lưu bền vững bằng Docker volume.

Không publish cổng PostgreSQL hoặc FastAPI ra Internet. Chỉ publish 80/443 của Caddy.

## Yêu cầu trước khi triển khai

1. Máy chủ có Docker Engine và Docker Compose plugin.
2. Tên miền trỏ bản ghi DNS A/AAAA về máy chủ.
3. Tường lửa cho phép TCP 80 và 443 (UDP 443 tùy chọn cho HTTP/3).
4. Người quản trị dự án có quyền quản lý máy chủ, tên miền và bản sao lưu.
5. Nếu dùng thanh toán trực tuyến, cần merchant credentials đúng môi trường và callback/IPN HTTPS đã đăng ký với nhà cung cấp. Không đưa khóa bí mật vào Git, ZIP hoặc frontend.

## Chuẩn bị cấu hình

Tại thư mục gốc dự án, sao chép `.env.production.example` thành `.env`. Chỉnh tối thiểu:

- `DOMAIN`: tên miền thực tế.
- `POSTGRES_PASSWORD`: mật khẩu dài, ngẫu nhiên; chỉ dùng chữ và số để tránh lỗi URL-encoding trong ví dụ compose.
- `SEED_MENU=1` khi muốn khởi tạo catalog từ dữ liệu đi kèm. Seed hiện có kiểm tra dữ liệu và không chủ động ghi đè catalog đang có.
- `DEMO_RATINGS=0` trên website thật để không hiển thị số liệu đánh giá minh họa.

Giữ `AI_PROVIDER`, `AI_MODEL`, `OPENAI_API_KEY`, `GEMINI_API_KEY` trống nếu chưa cấu hình dịch vụ AI. Không cần khóa AI để chạy chế độ tư vấn theo dữ liệu/quy tắc hiện có.

`CORS_ORIGINS` có thể để trống khi frontend và `/api` cùng origin qua Caddy. Nếu tách frontend/API sang hai domain, khai báo chính xác origin frontend, không dùng `*`.

## Khởi chạy

```bash
docker compose -f compose.production.yml config
docker compose -f compose.production.yml build
docker compose -f compose.production.yml up -d
docker compose -f compose.production.yml ps
docker compose -f compose.production.yml logs -f backend
```

Khi DNS và cổng mạng đã đúng, truy cập `https://DOMAIN`. Kiểm tra `https://DOMAIN/healthz` trả trạng thái khỏe. API docs bị tắt trong `APP_ENV=production`.

## Cập nhật phiên bản

Sao lưu database trước, sau đó cập nhật source từ phiên bản đã kiểm thử:

```bash
docker compose -f compose.production.yml build --pull
docker compose -f compose.production.yml up -d
```

Không dùng `down -v`: thao tác đó xóa volume database.

## Sao lưu và khôi phục PostgreSQL

Tạo bản sao lưu:

```bash
docker compose -f compose.production.yml exec -T db sh -c 'pg_dump -U foodorder foodorder' > foodorder-backup.sql
```

Khôi phục vào database đã chuẩn bị (thực hiện trong cửa sổ bảo trì và xác nhận đúng đích trước khi chạy):

```bash
cat foodorder-backup.sql | docker compose -f compose.production.yml exec -T db psql -U foodorder -d foodorder
```

Lưu bản sao lưu ngoài máy chủ và kiểm tra khả năng khôi phục định kỳ. Docker volume không thay thế backup.

## Chuyển dữ liệu từ SQLite local

Compose production dùng PostgreSQL mới và **không tự động chuyển** `BE/.local/foodorder.db`. Không trỏ production về SQLite và không chép file SQLite vào volume PostgreSQL. Nếu cần giữ tài khoản/đơn hàng local, phải lập kế hoạch chuyển dữ liệu có đối chiếu số bản ghi, quan hệ khóa ngoại và tổng tiền; chạy thử trên bản sao database trước. Không chạy migration trên database duy nhất.

## Thanh toán

Bản source hiện giữ VNPay/MoMo ở trạng thái tắt. Model `payment_transactions` chỉ là nền tảng lưu dấu vết giao dịch, chưa phải luồng thanh toán hoàn chỉnh. Không nhập credentials rồi kỳ vọng phương thức tự bật. Chỉ bật sau khi hoàn tất API tạo giao dịch, xác minh chữ ký IPN, đối chiếu mã đơn/số tiền/tiền tệ/merchant, chống callback lặp và có bộ test provider. Trang redirect của trình duyệt không phải bằng chứng thanh toán.

Tài khoản merchant và các khóa thanh toán cần do chủ thể kinh doanh/người đại diện hợp pháp quản lý. Không gửi secret vào hội thoại hoặc commit vào repository.

## Các giới hạn còn phải nghiệm thu trước website kinh doanh thật

- Chưa có migration framework như Alembic; `create_all` chỉ tạo bảng còn thiếu, không thay thế migration cho thay đổi schema.
- Chưa có email verification, quên mật khẩu, rate limiting chuyên dụng, giám sát lỗi tập trung hoặc quy trình phản hồi sự cố.
- Cần kiểm thử tải, backup/restore, quyền truy cập máy chủ, chính sách riêng tư, điều khoản bán hàng và quy trình vận hành thực tế.
- Cần xác minh các nội dung, giá, ảnh, thông tin dị ứng, quyền sử dụng tài nguyên và thông tin cửa hàng trước khi công khai.
- Không coi trạng thái build thành công là chứng nhận an toàn hoặc nghiệm thu production.
