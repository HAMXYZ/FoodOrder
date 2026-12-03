# FoodOrder – bản chuẩn bị triển khai

## Chạy local trên Windows 11

1. Cài Python 3.12 và Node.js tương thích Next.js 16.
2. Chạy `CAI-DAT.cmd` tại thư mục gốc.
3. Chạy `TAO-ADMIN.cmd` để tạo tài khoản admin nếu database chưa có admin.
4. Chạy `CHAY-DU-AN.cmd`.
5. Mở `http://127.0.0.1:3001` và `/admin`.

Backend mặc định dùng SQLite ở `BE/.local/foodorder.db`. Không xóa thư mục này nếu cần giữ dữ liệu local.

## Triển khai public

Xem `DEPLOYMENT_PRODUCTION.md`. Production Compose dùng PostgreSQL, Docker và Caddy HTTPS. Không dùng SQLite local làm database production. Dữ liệu SQLite hiện có không tự chuyển sang PostgreSQL.

## Trạng thái thanh toán

COD và chuyển khoản theo cấu hình hiện tại. VNPay/MoMo vẫn bị tắt cho tới khi hoàn tất toàn bộ luồng create-payment, callback/IPN và xác minh giao dịch. Có model lưu transaction attempt để làm nền tảng mở rộng, chưa có nghĩa là cổng thanh toán đã tích hợp xong.

## Bảo toàn dữ liệu

- Không chạy `docker compose down -v` trên môi trường có dữ liệu.
- Sao lưu database trước khi nâng cấp.
- Không commit `.env`, database, token, merchant secret hoặc API key.
- `create_all` chỉ tạo bảng thiếu; không thay thế migration schema.

## Tài liệu báo cáo

- `docs/REPORT_GUIDE.md`
- `docs/TEST_PLAN.md`
- `DEPLOYMENT_PRODUCTION.md`
