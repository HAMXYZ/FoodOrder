# US3.4 – Nhập thông tin nhận hàng

## Phạm vi và trạng thái

Hoàn thiện ngày 2026-11-14 trên nhánh `feature/linucb-restart`.
Tiêu chí nghiệm thu là yêu cầu US3.4 của người dùng cùng quy tắc COD trong
`PROJECT_CONTEXT.md`; repository chưa có bộ AC US3.4 chi tiết riêng.

**DONE trong phạm vi thu thập/kiểm tra thông tin nhận hàng và hợp đồng checkout.**
Chưa tạo đơn thật hoặc triển khai US3.5. Không có endpoint mới, migration, seed,
thay đổi models/database, JWT, recorder tương tác hay thuật toán LinUCB.

Trước đây giỏ chỉ có địa chỉ mặc định từ dữ liệu mẫu. Nút đặt hàng tạo mã local rồi
xóa giỏ và mở tracking demo. Nay giỏ có form bốn trường, không tự điền địa chỉ mẫu;
nút **Kiểm tra thông tin nhận hàng** chỉ xác minh dữ liệu và giữ nguyên giỏ.
Thông báo hợp lệ nói rõ **chưa tạo đơn hàng hoặc thực hiện thanh toán**.
Tracking thật vẫn mở được từ header như trước.

## Hợp đồng và validation

TypeScript `DeliveryRecipient` và Pydantic `DeliveryRecipient` dùng cùng bốn tên:

| Trường | Quy tắc |
|---|---|
| `recipient_name` | Bắt buộc, 1–100 ký tự sau trim |
| `recipient_phone` | Bắt buộc, tối đa 32 ký tự đã trim trước bỏ dấu phân cách; output là số đầu 0 |
| `delivery_address` | Bắt buộc, 5–1000 ký tự sau trim |
| `delivery_note` | Không bắt buộc, 0–500 ký tự; bỏ qua/để trống trả chuỗi rỗng |

Quy tắc số điện thoại của ứng dụng:

- Di động: 10 chữ số, bắt đầu bằng 03, 05, 07, 08 hoặc 09.
- Cố định: 11 chữ số, bắt đầu bằng 02.
- Chấp nhận tiền tố `+84` thay cho `0`. Ví dụ `+84 901 234 567` → `0901234567`.
- Bỏ dấu cách ASCII, dấu chấm, gạch nối và ngoặc khi chuẩn hóa.
- Từ chối chữ, chữ số Unicode thay ASCII, số quá ngắn/dài, mã nước khác,
  `+840...`, số kiểu number/null/bool. Đây là kiểm tra định dạng, không xác minh
  số có tồn tại, đang hoạt động hoặc thuộc người nhận; không có OTP trong US này.

Hai phía dùng chung tập ký tự trim Unicode và chuẩn hóa CRLF/CR về LF. Độ dài
được tính theo Unicode code point. Không cho control characters; địa chỉ/ghi chú
được chứa tab và xuống dòng. Không tự cắt nội dung dài hoặc sửa raw input khi lỗi.
Tên và điện thoại không cho xuống dòng ở giữa.

Schema `strict=True`, `extra="forbid"`: từ chối `customer_id`, `user_id`, số tiền,
trạng thái đơn/thanh toán và mọi trường ngoài hợp đồng. Không sử dụng `OrderCreate`
làm request public. DTO không được lưu trực tiếp vào `UserAddress`: model đó có
`address_line` 255 ký tự, district/city riêng; hợp đồng này dành cho snapshot giao
hàng của đơn tương lai và cần mapping rõ khi US3.5 được triển khai.

## Giao diện và giữ dữ liệu

- Bốn trường có label, dấu bắt buộc, hướng dẫn độ dài, autocomplete và input tel.
- Lỗi hiển thị bằng tiếng Việt sau blur hoặc submit; sửa trường đã báo lỗi cập nhật
  thông báo ngay. Submit lỗi đưa focus đến trường sai đầu tiên, không dùng alert().
- Chỉ khi toàn bộ hợp lệ mới ghi dữ liệu đã trim/chuẩn hóa về state.
- Sửa dữ liệu sau khi xác minh làm mất thông báo hợp lệ cũ.
- Bản nháp nằm trong AppProvider React state, tách khỏi cart state/ref và giữ khi
  đóng/mở drawer hoặc xóa hết món. Tải lại trang sẽ mất bản nháp, giống giỏ local.
- Không lưu thông tin cá nhân vào localStorage/sessionStorage hoặc gửi lên mạng.
- Header và form dùng cùng `delivery_address`; chọn địa chỉ ở header không thay
  tên/điện thoại/ghi chú. Danh sách địa chỉ mẫu sẵn có ở header không được viết lại.
- Giữ bố cục giỏ, voucher, tính tiền và lựa chọn thanh toán hiện có. Các lựa chọn
  này chưa tạo thanh toán thật; toàn bộ bước cuối chỉ kiểm tra thông tin nhận hàng.

Không gọi thêm/xóa/sửa giỏ từ form. Không phát `view`, `add_to_cart`, `purchase`
hay rating khi nhập, sửa hoặc xác minh thông tin. Loại bỏ riêng callback tạo receipt
demo và clearCart ở bước xác nhận cũ; các handler giỏ US3.1–US3.3 không đổi.

## Kiểm thử đã chạy

| Nhóm | Kết quả |
|---|---|
| Backend đầy đủ | **236/236 PASS**: 228 ca cũ + 8 phương thức test US3.4, gồm nhiều subtest |
| Frontend unit | **69/69 PASS**: 40 ca cũ + 29 ca recipient |
| TypeScript | `tsc --noEmit --incremental false` PASS |
| E2E cô lập | **6/6 PASS**, UI Next.js thật, Chromium desktop/mobile, API/auth/telemetry mock |
| Bộ E2E live cũ | Không chạy vì có thể ghi tài khoản/event vào foodorder_dev |
| Production build | Không chạy trong nhiệm vụ này |

Các test FE/BE đọc chung 25 fixture hợp đồng để kiểm tra chuẩn hóa và lỗi tương
đương. Có test riêng cho biên độ dài Unicode, điện thoại quá dài do formatting,
optional note, field bị thiếu, strict types và giả identity/giá/trạng thái.

Backend chạy với DATABASE_URL SQLite `:memory:` và secret ngẫu nhiên chỉ trong
process; bỏ nạp dotenv, chặn socket.connect, dùng `python -B`. Các test nghiệp vụ
cũ tạo fixture ở SQLite tạm rồi tự dọn, không kết nối MariaDB. Test migration chỉ
dùng mock, không thực thi DDL lên database phát triển.

### Đối chiếu 12 trường hợp bắt buộc

| Trường hợp | Bằng chứng |
|---|---|
| Thông tin hợp lệ | Fixture FE/BE, E2E normalize và giữ giỏ |
| Thiếu tên | Fixture, E2E required/focus |
| Thiếu điện thoại | Fixture, E2E required |
| Điện thoại sai | Fixture các dạng sai, E2E sửa lỗi trực tiếp |
| Thiếu địa chỉ | Fixture, E2E required |
| Chỉ khoảng trắng | Fixture từng trường, E2E 3 trường cùng sai |
| Vượt độ dài | Unit FE/BE boundary; E2E giữ nguyên nội dung dài ở cả 4 trường |
| Note hợp lệ/trống | Fixture và E2E, gồm note nhiều dòng |
| Lỗi rồi sửa vẫn giữ dữ liệu | Unit không mutate raw; E2E giữ tên/note và đóng/mở drawer |
| Form lỗi không mất giỏ | E2E huy hiệu 2, hai dòng còn nguyên |
| Tăng/giảm/xóa hoạt động | 32 unit cart cũ PASS; E2E tăng/giảm, giữ dòng khác, xóa cuối, tổng/badge |
| Không thêm sự kiện AI | Mọi E2E dùng mock customer đã đăng nhập; sau 2 lần thêm món ban đầu, nhập/sửa/xác minh/tăng/giảm/xóa phát 0 mutation |

### Chạy lại an toàn

Frontend dùng dependencies đã có, không cần cài thêm package:

```bash
cd /home/giang/FoodOrder/FE
pnpm test:unit
pnpm exec tsc --noEmit --incremental false
pnpm test:recipient
```

`test:recipient` dùng config riêng, không chạy các test trong `tests/e2e`.
Server test sao chép các thư mục/file FE được chỉ định vào thư mục tạm, không sao
chép `.env`, và dùng node_modules đã có. API stub trong bộ nhớ chỉ hỗ trợ GET,
trả 405 cho mutation. FOODORDER_API_URL bị ghi đè riêng cho child process trỏ vào
stub loopback. Browser chặn origin ngoài server test, mock auth/telemetry tại chỗ.
Không khởi động FastAPI, không đọc BE/.env, không có đường truy cập MariaDB.
Test dùng fallback font local thay tải Google Fonts; không nghiệm thu typography
font production. Server không tái sử dụng server đang chạy; cổng 3104 cần trống.

Chromium của WSL hiện thiếu libnss3/libnspr4/libasound. Lượt nghiệm thu dùng các
gói được tải và giải nén vào `/tmp`, không cài package hệ thống. Nếu thư mục còn:

```bash
LD_LIBRARY_PATH=/tmp/foodorder-us34-browser-fiptr2em/libs/usr/lib/x86_64-linux-gnu pnpm test:recipient
```

Đường dẫn tạm có thể mất sau reboot. Nếu thiếu thư viện thì E2E cần môi trường
browser phù hợp; không chạy thay bằng bộ E2E live. Artifacts E2E nằm trong `/tmp`,
không ghi trace/video/screenshot thông tin nhận hàng.

## Phần US3.5 chưa làm

Chưa có API tạo đơn, lưu Order/OrderItem, snapshot recipient/name món, tính giá
server, idempotency đặt hàng hoặc xác nhận COD. Bước đó phải lấy customer từ JWT,
đọc món/giá/tùy chọn ở server, validate DeliveryRecipient, tạo đơn pending/unpaid
trong transaction và chỉ clear giỏ sau khi xác nhận lưu thành công. Không được tin
giá/trạng thái hoặc customer_id phía client. Không dùng trạng thái form hợp lệ
làm bằng chứng đã đặt hàng hoặc đã thanh toán.

Các thay đổi Git có sẵn được giữ nguyên. Không sửa `.env`, dữ liệu thật, migrations,
models, dịch vụ AI hoặc token/cookie. Không commit, push, merge hay restore stash.
