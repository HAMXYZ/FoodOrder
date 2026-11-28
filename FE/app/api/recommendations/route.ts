import { NextRequest } from "next/server"
import { authenticatedRequest, authResponse } from "@/lib/auth-server"

export async function GET(request: NextRequest) {
  const query = request.nextUrl.searchParams
  const value = query.get("top_k") ?? "6"
  if ([...query.keys()].some(key => key !== "top_k") || query.getAll("top_k").length > 1
      || !/^\d+$/.test(value) || Number(value) < 1 || Number(value) > 20) {
    return authResponse({ detail: "top_k phải là số nguyên từ 1 đến 20." }, 422)
  }
  return authenticatedRequest(request, `/api/recommendations?top_k=${Number(value)}`, {
    errorMessages: { 422: "Số lượng gợi ý không hợp lệ." },
    unavailableMessage: "Chưa thể tải gợi ý. Vui lòng thử lại.",
  })
}
