# LinUCB online v2 — migration SQLite cục bộ và rollback

Phạm vi được duyệt: mã nguồn và môi trường cục bộ. Không chạy tài liệu này trên database production; không tự push/deploy. CLI mới chỉ nhận một **file SQLite đã có**, yêu cầu xác nhận đúng đường dẫn tuyệt đối và không dùng `DATABASE_URL` để chọn đích.

## Thay đổi dữ liệu

- Schema đặc trưng v1 `foodorder.contextual-catalog-v1`: 57 chiều; bundle v1 có một mô hình chung.
- Schema v2 `foodorder.personalized-catalog-v2`: 91 chiều, giữ nguyên 57 tọa độ cũ và thêm 17 affinity thích + 17 affinity không thích theo danh mục (có unknown).
- Bundle v2 lưu A/b theo user, profile sở thích và một model aggregate chỉ dùng khi user chưa có phản hồi đủ điều kiện. Cùng user luôn chọn đúng model từ ID do backend xác thực.
- Cập nhật là weighted LinUCB với λ=1, alpha=.25, w=.9^số_phản_hồi_mới_hơn, tối đa 64 quan sát đủ điều kiện mỗi user. Đây là giảm trọng số theo thứ tự phản hồi, không phải decay theo ngày.
- Không có ALTER/DROP/DELETE hoặc bảng mới. Vẫn sử dụng bốn bảng online đã có. Migration chỉ INSERT generation mới và UPDATE con trỏ config; generation/decision/binding v1 được giữ nguyên.
- Dữ liệu v1 có attribution hợp lệ được replay **theo đúng user sở hữu**. 57 giá trị snapshot được giữ nguyên, 34 giá trị sở thích chưa có trong quá khứ đặt bằng 0 (unknown), không suy ngược từ phản hồi tương lai. Không sao chép model pooled v1 vào mọi user.
- Raw Interaction không có decision/binding được giữ trong DB nhưng không tự gán attribution. Dữ liệu đó không được biến thành feedback online đã xác minh.
- Chính sách reward và điều kiện completed + paid, ownership, cửa sổ attribution được giữ. Rating mới nhất trong cùng decision thay thế tín hiệu yếu hơn; chỉnh review không cộng thêm bản sao.

## Chuẩn bị

1. Dừng backend và worker của bản cục bộ cần chuyển. Giữ nguyên source v1/commit hoặc bản sao công việc nếu cần đối chiếu.
2. Dùng bản sao SQLite cục bộ. Nếu sao chép từ một SQLite đang chạy ở chế độ WAL, dùng SQLite backup API; không chỉ copy file `.db` rồi bỏ các file WAL.
3. Xác nhận file đã có bảng ứng dụng và bốn bảng online. Đối với cài mới, migration `migrate_linucb_learning.py` khởi tạo bundle v2 mặc định. Thêm `--schema-version 1` chỉ để dựng fixture/legacy có chủ đích. Script đó **không nâng một config v1 đang tồn tại**.
4. Chuẩn bị thư mục backup đủ dung lượng. Mật khẩu/token/người mua có thể nằm trong backup, không đưa `.db` hoặc backup vào Git.

Các ví dụ dưới dùng placeholder; thay bằng đúng đường dẫn file **cục bộ**. `--confirm-database` phải bằng đường dẫn đã resolve, không chỉ tên file.

```bash
BE/.venv/bin/python BE/scripts/migrate_linucb_personalization.py \
  --database /absolute/local/path/foodorder-copy.db \
  --confirm-database /absolute/local/path/foodorder-copy.db \
  --action status
```

Nếu status là bundle 1, thực hiện upgrade:

```bash
BE/.venv/bin/python BE/scripts/migrate_linucb_personalization.py \
  --database /absolute/local/path/foodorder-copy.db \
  --confirm-database /absolute/local/path/foodorder-copy.db \
  --action upgrade \
  --backup-dir /absolute/local/path/private-backups
```

CLI giữ khóa SQLite `BEGIN IMMEDIATE` trong lúc tạo snapshot và chuyển generation. Backup được tạo bằng `sqlite3.Connection.backup` từ kết nối chỉ đọc riêng, kiểm tra `PRAGMA quick_check`, xác nhận generation và ghi SHA-256. File backup và manifest có mode 0600. Manifest ban đầu phải ghi thành công trước khi thay đổi DB; bản cuối được thay thế nguyên tử sau commit. Nếu chỉ bước ghi manifest cuối lỗi, CLI báo rõ **DB đã commit**, giữ manifest ban đầu với backup/con trỏ rollback và yêu cầu chạy status, không báo nhầm DB đã rollback.

Nếu backup/manifest đầu lỗi, giao dịch DB bị rollback. Nếu không có thay đổi schema vì đang v2, upgrade giữ generation hiện tại; CLI vẫn tạo backup cho thao tác đã yêu cầu.

## Nghiệm thu cục bộ sau upgrade

1. Kiểm tra status báo `to_version: 2` và lưu `from_generation`, `to_generation`, đường dẫn backup/manifest.
2. Bật `FOODORDER_ONLINE_LEARNING=1` **trong môi trường cục bộ**, cấu hình backend/worker cùng bản sao SQLite đó. Không thêm flag/key vào môi trường production từ báo cáo này.
3. Hai tài khoản có cùng món đã mua nhưng rating 5/1 sao đảo ngược phải có điểm/thứ hạng nghiêng về sở thích riêng. Không chỉ so sánh decision_id ngẫu nhiên.
4. Đổi hoặc thêm feedback, chạy một worker cycle có xác nhận:

```bash
# Chỉ thực hiện sau khi đã xác nhận DATABASE_URL trỏ đúng bản sao local.
FOODORDER_ONLINE_LEARNING=1 BE/.venv/bin/python BE/scripts/learn_linucb.py --enable
```

Worker production không tự được lên lịch. Harness E2E có worker .5 giây chỉ trên DB tạm để kiểm tra luồng; không phải daemon triển khai của ứng dụng.

5. API `/api/recommendations` phải báo `feature_schema=foodorder.personalized-catalog-v2`; generation tăng khi feedback đủ điều kiện đổi. GET refresh không thay Interaction. Chu kỳ không đổi dữ liệu phải idempotent.
6. Restart backend và kiểm tra điểm/generation không đổi; món hết bán không xuất hiện; món chưa review/cold user vẫn có điểm hữu hạn.

## Rollback logic — giữ đơn mới

Dừng worker/backend cục bộ. Để tránh dùng lại cơ chế pooled v1 trong nghiệm thu cá nhân hóa, có thể tắt online flag sau rollback và dùng chế độ mặc định trong lúc xử lý nguyên nhân.

Lấy **from_generation của lần upgrade** trong manifest. Ví dụ generation 1:

```bash
BE/.venv/bin/python BE/scripts/migrate_linucb_personalization.py \
  --database /absolute/local/path/foodorder-copy.db \
  --confirm-database /absolute/local/path/foodorder-copy.db \
  --action rollback --target-generation 1 \
  --backup-dir /absolute/local/path/private-backups
```

Rollback cũng tạo backup trước. Nó chỉ chuyển con trỏ về generation được yêu cầu; không xóa generation v2, decisions, bindings, tài khoản, review hoặc đơn hàng mới. Reader hiện tại đọc được cả hai phiên bản. Worker hiện tại ở chế độ v1 không diễn giải context v2 thành v1; các binding v2 được giữ và chỉ học lại khi nâng v2.

**Không chép đè toàn bộ database từ backup chỉ để rollback model:** làm vậy có thể mất đơn phát sinh sau backup. Backup toàn bộ file là phương án khôi phục sự cố, chỉ thực hiện offline sau khi đã giữ bản DB mới nhất và có kế hoạch phục hồi các thay đổi nghiệp vụ. Chưa cung cấp lệnh tự động ghi đè database.

Upgrade lần nữa tạo generation lớn hơn MAX đã tồn tại, không đè generation v2 cũ sau rollback. Nếu quay về executable v1 cũ không hiểu context v2, giữ online flag tắt; ưu tiên code hiện tại có reader hai phiên bản để rollback logic.

## Minh chứng diễn tập

`qa/evidence/online-v2/migration-cli.json` ghi các lệnh thực tế đã chạy trên fixture riêng dưới `BE/.local/qa-online-v2-*`. Đã diễn tập status → upgrade → thêm một đơn sau upgrade → rollback → upgrade lại → status. Hai đơn (trước và sau migration) còn nguyên; backup quick_check đều ok. Fixture và backup được giữ cục bộ, đã bị `.gitignore` loại.

Test tự động kiểm tra thêm: sai xác nhận, backup thất bại, manifest đầu thất bại, manifest cuối lỗi sau commit, generation v1 không bị sửa, mixed contexts, restart/restore và worker idempotency. Chưa chạy migration MariaDB/PostgreSQL hay production.
