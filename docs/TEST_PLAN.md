# Kế hoạch kiểm thử nghiệm thu FoodOrder

| ID | Nhóm | Kịch bản | Kết quả mong đợi |
|---|---|---|---|
| AUTH-01 | Auth | Đăng ký hợp lệ | Tạo tài khoản customer |
| AUTH-02 | Auth | Email đã tồn tại | Từ chối, không tạo bản ghi trùng |
| AUTH-03 | Auth | Customer gọi API admin | HTTP 403 |
| AUTH-04 | Auth | Đăng xuất rồi dùng token cũ | HTTP 401 |
| MENU-01 | Menu | Tìm món có dấu/không dấu | Kết quả đúng |
| MENU-02 | Menu | Món hết hàng được thêm giỏ | Bị từ chối phía server |
| CART-01 | Cart | Thêm món và topping hợp lệ | Giá được tính phía server |
| CART-02 | Cart | Gửi topping không hợp lệ | Bị từ chối |
| ORDER-01 | Checkout | Đặt đơn với tổng tiền hiện tại | Tạo đơn và item nhất quán |
| ORDER-02 | Checkout | Lặp request_key | Không tạo đơn trùng |
| ORDER-03 | Checkout | Client gửi expected_total sai | Yêu cầu bị từ chối |
| ORDER-04 | Privacy | Khách đọc đơn người khác | HTTP 404/không tiết lộ dữ liệu |
| ADMIN-01 | Admin | Chuyển trạng thái đúng quy trình | Thành công |
| ADMIN-02 | Admin | Chuyển trạng thái sai quy trình | HTTP 409 |
| REVIEW-01 | Review | Đánh giá món trong đơn hoàn thành của mình | Lưu đánh giá |
| REVIEW-02 | Review | Đánh giá đơn của người khác/chưa hoàn thành | Bị từ chối |
| AI-01 | FoodAI | Hỏi món theo ngân sách | Chỉ gợi ý món khớp dữ liệu |
| AI-02 | FoodAI | Hỏi tiếp về món vừa gợi ý | Trả lời đúng ngữ cảnh hoặc hỏi lại |
| REC-01 | LinUCB | Khách mới chưa có lịch sử | Có fallback hợp lệ |
| REC-02 | LinUCB | Khách có tương tác | Chỉ dùng lịch sử tài khoản đó |
| PAY-01 | Payment | VNPay/MoMo chưa cấu hình | Phương thức vẫn tắt |
| PAY-02 | Payment | Callback chữ ký sai | Không đổi payment_status |
| PAY-03 | Payment | Callback hợp lệ nhưng sai số tiền | Không đổi payment_status |
| PAY-04 | Payment | Callback thành công lặp lại | Idempotent, không ghi nhận hai lần |
| DEPLOY-01 | Deploy | Truy cập `/healthz` qua HTTPS | Trả trạng thái khỏe |
| DEPLOY-02 | Deploy | Restart container | Dữ liệu DB còn nguyên |
| DEPLOY-03 | Deploy | Backup và restore thử | Khôi phục được dữ liệu |

Chỉ đánh dấu PASS khi có log hoặc ảnh minh chứng từ đúng bản build đang nghiệm thu. Các kịch bản PAY-02 đến PAY-04 cần được bổ sung khi hoàn tất API gateway; hiện không được xem là đã triển khai.
