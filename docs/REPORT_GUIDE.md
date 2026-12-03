# Khung báo cáo dự án FoodOrder

Nội dung dưới đây là khung để nhóm điền kết quả đã kiểm chứng. Không ghi một tính năng là hoàn thành nếu chưa chạy demo hoặc có bằng chứng kiểm thử.

## Chương 1. Tổng quan
- Bối cảnh và vấn đề đặt hàng trực tuyến.
- Mục tiêu, phạm vi và đối tượng sử dụng.
- Vai trò: khách hàng và quản trị viên.
- Phạm vi chưa thực hiện: giao vận bên thứ ba, cổng thanh toán live, vận hành cửa hàng thực tế (nếu chưa tích hợp).

## Chương 2. Phân tích yêu cầu
- Yêu cầu chức năng: tài khoản, thực đơn, giỏ hàng, đặt hàng, thanh toán được hỗ trợ, đánh giá, quản trị, trợ lý chọn món và gợi ý.
- Yêu cầu phi chức năng: phân quyền, kiểm tra dữ liệu phía máy chủ, bảo vệ bí mật, khả năng sao lưu, tính sẵn sàng.
- Use Case tổng quan và đặc tả các luồng chính.

## Chương 3. Thiết kế hệ thống
- Kiến trúc: Next.js frontend → FastAPI backend → SQL database.
- ERD: users, sessions, dishes, categories, carts, orders, order_items, reviews, interactions và các bảng mở rộng.
- Sequence: đăng nhập, thêm giỏ, checkout, admin xử lý đơn, chat/gợi ý.
- Thiết kế API và phân quyền.

## Chương 4. Xây dựng và triển khai
- Frontend: Next.js, React, TypeScript, Tailwind CSS.
- Backend: FastAPI, SQLAlchemy, Pydantic.
- Database: SQLite cho local; PostgreSQL trong cấu hình Docker production.
- FoodAI: mô tả chính xác chế độ quy tắc/dữ liệu và provider AI tùy chọn.
- LinUCB: mô tả đặc trưng, reward, cold-start và giới hạn dữ liệu.
- RAG: trình bày riêng nếu nhóm đã chạy được ingestion, retrieval và API; nêu rõ điểm tích hợp với FoodAI nếu có.
- Thanh toán: COD/chuyển khoản theo trạng thái thực tế; VNPay/MoMo chỉ ghi Sandbox khi đã có giao dịch kiểm chứng và IPN hợp lệ.

## Chương 5. Kiểm thử và đánh giá
- Môi trường, phiên bản phần mềm và cấu hình.
- Test API: đăng ký, đăng nhập, phân quyền, menu, cart, checkout, order, review.
- Test bảo mật: truy cập chéo tài khoản, sửa giá từ client, request lặp, callback sai chữ ký.
- Test giao diện: desktop/mobile, loading, empty state, lỗi mạng.
- Test triển khai: health check, restart, backup/restore.
- Bảng kết quả: mã test, dữ liệu đầu vào, kết quả mong đợi, kết quả thực tế, trạng thái, ảnh/log minh chứng.
- Hạn chế và hướng phát triển.

## Phụ lục
- Hướng dẫn cài đặt local và production.
- Danh sách API.
- Tài khoản demo không dùng mật khẩu thật.
- Ảnh chụp màn hình các luồng đã chạy.
- Link repository và lịch sử phiên bản.
