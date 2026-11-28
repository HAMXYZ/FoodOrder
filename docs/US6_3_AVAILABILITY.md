# US6.3 – Trạng thái kinh doanh món ăn

Tái sử dụng nghiệp vụ availability/toggleDish từ snapshot deploy/admin-public,
không sao chép auth, catalog, giỏ hoặc hệ thống AI của nguồn tham khảo.

GET /api/admin/dishes trả tất cả món thật, gồm món ngừng bán.
PATCH /api/admin/dishes/{UUID}/availability nhận duy nhất
`{"is_available": true}` hoặc false (boolean nghiêm ngặt).
Response: `{"id": "UUID", "is_available": true}`.
JWT xác định user trong database; chỉ ADMIN đang hoạt động được truy cập.
Không cấp quyền admin từ request. UUID sai 422, món thiếu 404, quyền sai 403,
thiếu/sai JWT 401, dữ liệu sai 422, lỗi ghi DB rollback và trả 503.
Khóa dòng rồi commit; chỉ đổi is_available (updated_at theo model).

Trang /admin nay dùng component trạng thái bán tối thiểu với dữ liệu thật.
Mã trang demo cũ giữ trong LegacyAdminPage, không render; chưa tích hợp US6.1–6.2/US7.
Đăng nhập tại trang chủ bằng tài khoản admin đã được cấp quyền hợp lệ.
BFF sử dụng authenticatedRequest hiện có, cookie HttpOnly và kiểm tra Origin.
Không cập nhật optimistic; chỉ hiển thị trạng thái mới sau response thành công.
Lỗi/response không rõ cần tải lại danh sách. Khóa thao tác bằng ref tránh bấm kép.
Proxy hiện có xóa cookie cả khi backend trả 403; đây là hành vi có sẵn, không sửa auth.

US9.4 đọc database qua session mới mỗi request; tắt bán loại ứng viên, bật bán
cho phép ứng viên quay lại. Không sửa context 28 chiều, ranking, checkpoint,
reward, checkout, orders hoặc phát interaction.

Kiểm thử cô lập: 3 test backend mới (nhiều trường hợp trong mỗi test), kiểm tra
JWT/role/input, toggle/DB/menu/nguồn US9.4, lỗi database rollback.
Frontend unit 79 PASS, TypeScript PASS, build webpack bản sao tạm không .env PASS.
Browser API mock 2 PASS: desktop/mobile, bật/tắt và lỗi 503 giữ trạng thái cũ;
chặn API ngoài danh sách mong đợi nên không có interaction phát sinh.
Toàn bộ backend chạy với SQLite fixture, chặn socket.connect và vô hiệu dotenv.

Giới hạn: chưa nghiệm thu MariaDB và browser qua BFF tới backend thật;
E2E mock không chứng minh quyền backend, quyền được kiểm thử riêng bằng JWT.
Không migration, seed hoặc ghi foodorder_dev. Không commit/push.
Kết luận PARTIAL về nghiệm thu end-to-end; code luồng US6.3 và kiểm thử cô lập đã có.

Lượt backend cuối: 361/361 PASS (358 cũ + 3 mới), 24.784s.
Lượt đầu lỗi test mới gọi sai tên phương thức và cwd gây lỗi import subprocess;
đã sửa test và chạy từ BE. Không sửa learner để xử lý lỗi môi trường.
Git đối chiếu bản trước nhiệm vụ: chỉ main.py và trang admin thay đổi trong các
file đã tồn tại; các thay đổi US3.5/US9.* giữ nguyên. Diff check với HEAD còn báo
CRLF ở phần main.py có từ trước; không chuẩn hóa toàn file để tránh đổi ngoài phạm vi.
