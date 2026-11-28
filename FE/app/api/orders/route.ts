import { NextRequest } from "next/server"
import { authenticatedRequest } from "@/lib/auth-server"
export async function POST(request: NextRequest) {
  return authenticatedRequest(request, "/api/orders", { errorMessages: {
    400: "Món không tồn tại, hết bán hoặc giá chưa hợp lệ. Vui lòng kiểm tra lại giỏ.",
    409: "Món đã thay đổi hoặc mã yêu cầu trùng nội dung khác. Kiểm tra lại giỏ.",
    422: "Chỉ hỗ trợ COD, size S không topping và thông tin nhận hàng hợp lệ.",
  }, unavailableMessage: "Chưa xác nhận được đơn. Vui lòng thử lại cùng yêu cầu." })
}
