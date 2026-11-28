import { NextRequest, NextResponse } from "next/server"
import { authenticatedRequest } from "@/lib/auth-server"
export async function PATCH(request: NextRequest, context: { params: Promise<{ dishId: string }> }) {
  const { dishId } = await context.params
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(dishId))
    return NextResponse.json({ detail: "Mã món không hợp lệ." }, { status: 400 })
  return authenticatedRequest(request, `/api/admin/dishes/${dishId}/availability`, {
    errorMessages: {404: "Không tìm thấy món.", 422: "Trạng thái không hợp lệ."},
    unavailableMessage: "Chưa xác nhận được trạng thái. Hãy tải lại danh sách."
  })
}
