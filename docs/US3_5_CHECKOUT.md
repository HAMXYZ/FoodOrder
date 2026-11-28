# US3.5 – Xác nhận đặt hàng thật

## Phạm vi đã triển khai

Ngày kiểm thử: 2026-11-15. Nhánh `feature/linucb-restart`.
Tái sử dụng code checkout đang dở; không thay đổi JWT/cookie, models Order/OrderItem,
US8.* hoặc thuật toán LinUCB. Chưa chạy migration hoặc kết nối foodorder_dev.

`POST /api/orders` bắt buộc JWT hợp lệ, tài khoản customer hoạt động; customer_id
lấy từ dependency xác thực. DTO CheckoutRequest/CheckoutLine cấm trường ngoài
hợp đồng (identity, giá, discount, trạng thái...). DeliveryRecipient tái sử dụng
schema US3.4. Mỗi dòng có dish_id UUID, quantity nguyên 1–99, size S, danh sách
topping rỗng và ghi chú tối đa 200 ký tự; tối đa 100 dòng. Trùng món/ghi chú phải
được gộp trước; các dòng khác ghi chú độc lập.

Backend khóa user và món theo thứ tự ổn định, kiểm tra món tồn tại/còn bán,
giá hữu hạn không âm và không có option bắt buộc chưa hỗ trợ. Tính tiền Decimal
bằng giá trong DB: phí giao hàng 15.000, miễn phí khi tạm tính >=150.000, discount=0.
Tổng không vượt Numeric(10,2). Tên món, giá, quantity, ghi chú được snapshot vào
OrderItem. Order bắt đầu pending, COD/unpaid. Không gọi service purchase/rating,
không ghi UserInteraction hoặc reward.

## Transaction và chống trùng

Bảng phụ `checkout_records` có:

- PK `(customer_id, request_key)`; request_key UUID do FE tạo một lần mỗi ý định đặt.
- `payload_hash`: SHA-256 của DTO đã chuẩn hóa, không chứa request_key.
- `order_id`: FK orders, UNIQUE.
- `recipient`: JSON snapshot tên/điện thoại/địa chỉ/ghi chú; FK customer_id → users.

Order, OrderItem và checkout_records commit chung một transaction. Lỗi trước
commit rollback toàn bộ. Cùng key/nội dung trả lại đơn cũ, ngay cả khi món đổi giá
hoặc hết bán sau đó. Cùng key khác nội dung trả 409. Hai khách có namespace key
riêng. Khóa InnoDB và PK/UNIQUE bảo vệ concurrent requests. Replay dùng locking
read và kết thúc snapshot cũ trước khi đọc chi tiết để tương thích repeatable-read.
Deadlock/lỗi DB trả 503 và yêu cầu retry cùng key, không tự tạo key mới.

`migrate_checkout.migrate(connection)` chỉ là hàm được chuẩn bị cho bước triển khai
riêng. Guard kiểm tra mysql+asyncmy, foodorder_app, foodorder_dev và SELECT DATABASE()/
CURRENT_USER(); kiểm tra prerequisites InnoDB, PK/FK/unique của bảng tồn tại.
Không tự sửa bảng sai cấu trúc, không seed, không chạy khi import/startup.
**Chưa thực thi hàm này.** Thiếu bảng trả 503 và không tạo đơn dở dang.

## Frontend

Next Route Handler POST /api/orders dùng authenticatedRequest, cookie HttpOnly,
kiểm tra origin, không gửi JWT cho JavaScript. Form US3.4 và giỏ vẫn là React state/ref.

Nút Xác nhận đặt hàng COD chụp DTO không có giá/identity; chặn gửi khi thêm món
còn pending, khóa giỏ trong lúc xác minh. Request body/key và cờ đang gửi đặt tại
AppProvider để đóng/mở drawer không tạo thêm request. Chỉ clear giỏ khi response
thành công có ID/code/tổng tiền hợp lệ. Phản hồi cũ không được clear một giỏ mới.

400/422 xác nhận từ chối trước tạo đơn: giữ giỏ, mở khóa cho sửa và gửi ý định mới.
401/403, 409, lỗi mạng, timeout, 5xx và response hỏng: giữ nguyên key/body, giỏ khóa,
retry cùng request. Hết phiên yêu cầu đăng nhập lại cùng tài khoản; tài khoản khác
không được retry ý định cũ. Sửa form trong khi kết quả chưa rõ không đổi DTO đã gửi.

Mã đơn, UUID tra cứu, tổng tiền backend và nút mở US4.1 được giữ qua đóng/mở giỏ.
Biên nhận chỉ hiển thị cho tài khoản đã gửi. Không tạo sự kiện AI từ checkout.

## Kiểm thử cô lập

- Backend: **253/253 PASS** (236 hồi quy + 15 checkout + 2 guard migration).
  ASGI thật, transaction SQLite tạm; biến môi trường override SQLite trong process,
  vô hiệu load_dotenv, chặn socket.connect; không startup FastAPI.
- Frontend unit: **69/69 PASS** (giỏ, recipient, order tracking).
- TypeScript: `tsc --noEmit --incremental false` PASS.
- E2E: **13/13 PASS**: 7 checkout + 6 hồi quy recipient/giỏ, gồm mobile.
  `pnpm exec playwright test --config=playwright-checkout.config.ts`.
  UI thật trong copy tạm không chứa .env, API stub chỉ đọc, browser mock checkout;
  test proxy thật xác nhận thiếu cookie=401 và foreign origin=403.
- Production build: PASS trong copy tạm, `next build --webpack`, API URL trỏ port
  đóng, font mock local. Config có ignoreBuildErrors sẵn nên TypeScript chạy riêng.

Backend kiểm tra giá/owner từ DB/JWT, dữ liệu sai, role/expired token, món thiếu/hết
bán, option bắt buộc, giới hạn tiền/quantity, snapshot recipient và tên món, rollback,
commit thành công nhưng mất phản hồi, cùng key hai tài khoản, concurrent cùng payload
và xung đột payload. Các bộ US4.1, US8.1–8.4, US9.2 đều nằm trong full backend suite.
Frontend kiểm tra double click/remount, 422 sửa lại, 503→401→retry cùng body,
lỗi mạng/response hỏng không xóa giỏ, mã đơn/tổng server/refresh tracking, mobile,
không phát thêm AI events; US3.1–US3.4 hồi quy unit và E2E.

Browser WSL dùng thư viện đã giải nén trong /tmp từ lần US3.4; không cài thêm dependency
hệ thống. E2E live không chạy. Không có bằng chứng nghiệm thu với MariaDB thật.

## Giới hạn và kết luận

**PARTIAL nếu nghiệm thu US3.5 toàn bộ trên website phát triển.** Luồng COD món cơ bản
và các cơ chế bảo vệ đã triển khai, kiểm thử cô lập đạt. Chưa đánh dấu Done end-to-end:

1. Chưa provision checkout_records trên foodorder_dev theo yêu cầu không migration.
   Cần duyệt migration và kiểm thử MariaDB/InnoDB cô lập trước khi bật checkout thật.
2. Size/topping trong FE là catalog demo, API món chưa cung cấp DishOption/Item ID.
   Checkout từ chối size khác S, topping, option bắt buộc và voucher thay vì tin giá
   client hoặc âm thầm bỏ lựa chọn. Cần ánh xạ catalog tùy chọn thật trước mở rộng.
3. Giỏ, request đang chờ và biên nhận chỉ sống trong React state; tải lại trang sẽ mất
   state. UI cảnh báo không reload khi kết quả chưa rõ; chưa có khôi phục checkout sau
   reload/đóng trình duyệt, hoặc đồng bộ ý định đặt giữa nhiều tab.
4. E2E thành công dùng response mock; API tạo/đọc thật kiểm tra riêng bằng ASGI/SQLite.
   Không coi đây là E2E trình duyệt → MariaDB hay kiểm chứng locking InnoDB thực tế.

Chưa triển khai admin xử lý đơn, thanh toán COD hoàn tất, purchase, hoặc US mới.
Không commit/push; giữ nguyên thay đổi ngoài phạm vi.

## Rà soát MariaDB tiếp theo — 2026-11-15

**MariaDB integration: NOT RUN / chưa xác minh.** WSL không có mariadbd/mysqld,
client mariadb/mysql, Docker/Podman hoặc socket container. Không tìm thấy cấu hình
endpoint database test riêng trong môi trường/repository. Không mở BE/.env hoặc
kết nối MariaDB Windows để tìm database; không dùng foodorder_dev thay thế.
Không tự cài server/container runtime hoặc provision database thật.

### Lỗi đã tái hiện và sửa

Guard migration trước đây chỉ kiểm tra tên cột, nullability và constraints, nên bảng
có payload_hash VARCHAR(32), UUID VARCHAR thay CHAR(36), recipient VARCHAR(255),
hoặc LONGTEXT không có JSON_VALID vẫn được chấp nhận. Các trường hợp này có thể
làm mất khả năng lưu/replay hợp lệ hoặc nhận JSON không hợp lệ.

Bổ sung validate_columns trong migrate_checkout.py: yêu cầu CHAR(36) cho ba cột
UUID, VARCHAR(64) cho hash, JSON hoặc LONGTEXT kèm CHECK JSON_VALID cho recipient.
Không tự ALTER/DROP/sửa dữ liệu. MariaDB dùng JSON alias LONGTEXT; không được từ
chối một schema JSON hợp lệ chỉ vì reflection trả LONGTEXT:
https://mariadb.com/docs/server/reference/data-types/string-data-types/json

- Trước sửa: bộ 7 test offline tái hiện 6 assertion failure (gồm subtest).
- Sau sửa: **260/260 backend PASS**, gồm 7 test mới test_checkout_mariadb_schema.py.
- DDL compile qua SQLAlchemy MySQL dialect: PASS, CHAR(36), JSON, PK kép,
  UNIQUE(order_id), FK users/orders, InnoDB, utf8mb4. Đây không phải thực thi DDL.
- Các test ASGI/SQLite checkout, rollback, retry/concurrent requests, giá backend,
  COD/unpaid, owner-only tracking và không purchase tiếp tục PASS.
- Không chạy lại FE/E2E/build vì chỉ sửa guard migration; kết quả phía trên thuộc
  lượt nghiệm thu trước. Không dùng kết quả SQLite để kết luận locking MariaDB đạt.

### Cách chuẩn bị kiểm thử MariaDB thật

1. Chuẩn bị một instance MariaDB riêng (container/VM/datadir tạm), ưu tiên cùng
   phiên bản XAMPP. Bind loopback ở cổng riêng, ví dụ 3307; không mount volume,
   sao chép dữ liệu hoặc dùng tài khoản của database phát triển.
2. Trong instance đó tạo database rỗng `foodorder_checkout_test`, tài khoản
   `foodorder_test` chỉ có quyền trên database này (DDL tạo schema test, SELECT,
   INSERT, UPDATE, DELETE và dọn fixture test). Không cấp quyền foodorder_dev.
   Dùng InnoDB; cấu hình charset/collation nhất quán, kiểm tra collation các cột
   CHAR(36) của users.id/orders.id và FK checkout trước chạy CREATE TABLE.
3. Cung cấp kết nối bằng biến môi trường riêng trong process test, ví dụ
   FOODORDER_TEST_DATABASE_URL; không sửa BE/.env hoặc chia sẻ URL có mật khẩu.
4. Cần harness MariaDB riêng: xác minh URL và SELECT DATABASE()/CURRENT_USER(),
   VERSION(), storage engine/isolation; chỉ chấp nhận đúng database/account test,
   từ chối foodorder_dev trước bất kỳ DDL/DML. Tạo schema bằng chính metadata models
   và checkout_records trên kết nối test đã xác minh; fixture hoàn toàn tổng hợp.
   Các test hiện tại hardcode SQLite: chỉ đặt biến môi trường không biến chúng
   thành test MariaDB. Không nới guard migrate() vốn chỉ cho foodorder_dev để chạy
   nhầm sang database test; cần tách/harness kiểm thử logic migration có guard riêng.
5. Chạy tạo đơn + đọc lại ở session mới, rollback sau flush OrderItem, mất phản hồi
   sau commit, retry trước/sau đổi giá/hết bán, concurrent cùng key/cùng hoặc khác
   payload, hai khách độc lập. Kiểm tra số orders/order_items/checkout_records,
   JSON recipient tiếng Việt, Decimal tiền, COD/unpaid, owner-only GET và không
   interaction purchase. Chạy dưới InnoDB REPEATABLE READ bằng nhiều connection.
6. Kiểm thử migration với bảng chưa có, bảng có đúng và bảng sai cấu trúc trên
   instance cô lập; kiểm chứng thiếu quyền CREATE/INSERT, FK/unique và collation.
   DDL MariaDB có implicit commit: không dùng rollback transaction để giả lập
   cô lập migration trên database phát triển.

Chỉ sau các bước trên mới có bằng chứng MariaDB thực tế. US3.5 vẫn PARTIAL; còn
các giới hạn tùy chọn món, state sau reload và nghiệm thu E2E thật đã liệt kê.
