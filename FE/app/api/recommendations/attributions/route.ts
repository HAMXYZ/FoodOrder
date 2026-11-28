import { NextRequest } from "next/server"
import { authenticatedRequest } from "@/lib/auth-server"

export async function POST(request: NextRequest) {
  return authenticatedRequest(request, "/api/recommendations/attributions", {
    errorMessages: { 409: "Phản hồi không khớp quyết định gợi ý.", 422: "Liên kết phản hồi chưa hợp lệ." },
    unavailableMessage: "Chưa thể liên kết phản hồi gợi ý.",
  })
}
