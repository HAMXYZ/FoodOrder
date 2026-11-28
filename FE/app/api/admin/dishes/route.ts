import { NextRequest } from "next/server"
import { authenticatedRequest } from "@/lib/auth-server"
export async function GET(request: NextRequest) {
  return authenticatedRequest(request, "/api/admin/dishes")
}
