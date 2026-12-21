# Kiểm chứng merge feature và QA — 2026-12-21

Ghép `fix/full-project-qa-20261220` tại `6149c77097a0d47ff6849ef4d69f65060d6a9b5b`
vào `feature/foodorder-full-implementation` tại `db06e7ee9f5a64b40630dc0e2f1ff8a4b6853711`.
Đây là kiểm thử merge cục bộ; chưa push, chưa deploy, chưa thay đổi database production.

## Xử lý xung đột

| File | Kết quả |
| --- | --- |
| `.gitignore` | Giữ `.snapshots/`, ngoại lệ template `.env.production.example` và quy tắc bỏ trạng thái Playwright tạm. |
| `BE/src/foodorder/services/commerce.py` | Giữ cả `payment_method`, `payment_status`; giữ bản vá cart/options và đường phục vụ LinUCB online v2 của QA. Xung đột tại serializer chỉ khác xuống dòng. |
| `FE/package.json` | Giữ Next.js 16.5.3 đã nghiệm thu cùng scripts/dependency Playwright. |
| `FE/package-lock.json` | Giữ lock đã nghiệm thu tương ứng Next.js 16.5.3; `npm ci --no-audit --no-fund` thành công. Nhánh feature chỉ thay nhóm phiên bản Next.js, không có dependency riêng bị loại. |
| `FE/src/lib/api.ts` | Giữ tổng tiền nullable khi lựa chọn món không hợp lệ, `ApiError`, trường thanh toán tùy chọn của Cart và enum thanh toán của Order; loại khai báo Order trùng. |

21 file riêng nhánh feature được giữ nguyên byte. 261 file riêng nhánh QA cũng giữ nguyên byte;
file test E2E còn lại được bổ sung assertion thanh toán. Sáu file mô hình/store/recommendation
liệt kê trong `preservation-result.json` khớp nguyên byte nhánh QA. Mã và kết quả thực nghiệm cũ không đổi.
Các file chung được Git tự ghép cũng được rà soát và kiểm thử.

## Kết quả chạy thực tế

| Kiểm tra | Kết quả | Minh chứng |
| --- | --- | --- |
| Backend unit/integration, thanh toán và LinUCB chức năng | 148 passed; 2 deprecation warnings | `backend-tests.txt`, `backend-junit.xml` |
| Frontend TypeScript | PASS | `frontend-check.txt` |
| Frontend production build | PASS, Next.js 16.5.3 | `frontend-build.txt` |
| Desktop/mobile commerce E2E | 6 passed | `e2e-existing.txt`, `e2e-existing-results.json` |
| Desktop/mobile online v2 E2E | 2 passed | `e2e-online.txt`, `e2e-online-results.json` |
| Dependency consistency | `npm ci`, `pip check` thành công | nhật ký thao tác; lock đối chiếu trong `verification.json` |

Backend được chạy bằng:

```bash
BE/.venv/bin/python -m pytest BE/tests --ignore=BE/tests/test_bandit_simulation.py --ignore=BE/tests/test_linucb_quality_experiments.py -q -ra
```

Hai module thực nghiệm trên được chủ động loại khỏi lần chạy này; không chạy lại tuning,
benchmark hoặc mô phỏng LinUCB. Test chức năng/mô hình online vẫn chạy trên SQLite tạm.
5 ca backend mới kiểm tra chuyển khoản và attribution decision cùng hoạt động, quyền xác nhận
thanh toán, xác nhận COD sau hoàn thành, và 3 phương thức chưa sẵn sàng không làm mất giỏ/tạo đơn.
E2E bổ sung kiểm tra lựa chọn COD, gateway bị khóa và trường trạng thái thanh toán hiển thị.

E2E dùng `qa/run_acceptance_e2e.py` với output thư mục này. Địa chỉ frontend/backend là
`127.0.0.1:3001` / `127.0.0.1:8001`, database dùng một lần. Thư viện Chromium từ cache được
tái sử dụng theo `qa/evidence/final-acceptance/browser-environment.json` bằng `LD_LIBRARY_PATH`.
Build sử dụng `NEXT_PUBLIC_API_URL=http://127.0.0.1:8001`; cấu hình test không dùng để deploy.

Lượt đầu có 6 lỗi khởi động Chromium do thiếu thư viện, chưa chạy nghiệp vụ. Sau khi bổ sung
library path, 4 ca đạt và 2 ca thất bại do locator mới dùng `getByLabel` chính xác; sửa riêng
locator sang role combobox rồi chạy lại đạt 6/6 và 2/2. Chẩn đoán/trace thất bại được giữ riêng
trong `.git/foodorder-merge-review/`, không đưa vào commit vì có thể chứa phiên đăng nhập test.
Minh chứng và ảnh QA trước đó được wrapper khôi phục, không ghi đè.

## Giới hạn và điểm dừng

- Chưa có Render CLI/connector trong môi trường hiện tại; chưa xác minh Auto-Deploy hay branch mapping. Dừng trước push.
- `main` không đổi; merge commit chỉ nằm trên nhánh feature cục bộ. Không force push.
- Chưa kiểm thử production hoặc PostgreSQL thực tế; kết quả SQLite không chứng minh tương thích database production.
- Next.js cảnh báo `next start` khi `output: standalone`; lần E2E vẫn phục vụ thành công. Khi triển khai phải đối chiếu entrypoint thực tế (Docker đang dùng standalone); chưa sửa cấu hình triển khai.
- Còn cảnh báo deprecation FastAPI/Starlette và cảnh báo môi trường chạy; không có assertion thất bại ở lượt cuối.
- Không thay thuật toán, tham số hoặc số liệu LinUCB. Số liệu QA lịch sử vẫn thuộc commit/ngữ cảnh được ghi trong báo cáo cũ.
