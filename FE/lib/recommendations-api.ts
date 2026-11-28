import { type ApiDish, toFood } from "./menu-api"
import type { Food } from "./menu-data"

export type Recommendations = { foods: Food[]; coldStart: boolean; modelState: "initial" | "checkpoint" }
export class RecommendationApiError extends Error {
  constructor(public status: number, message: string) { super(message) }
}

export async function fetchRecommendations(signal: AbortSignal): Promise<Recommendations> {
  const response = await fetch("/api/recommendations?top_k=6", {
    method: "GET", credentials: "same-origin", cache: "no-store", signal,
  })
  if (response.status === 401 || response.status === 403) {
    throw new RecommendationApiError(response.status, "Phiên đã hết hạn. Vui lòng đăng nhập lại để xem gợi ý.")
  }
  if (!response.ok) throw new RecommendationApiError(response.status, "Chưa thể tải gợi ý. Vui lòng thử lại.")
  let data
  try { data = await response.json() } catch { throw new RecommendationApiError(502, "Dữ liệu gợi ý chưa hợp lệ.") }
  const invalid = () => new RecommendationApiError(502, "Dữ liệu gợi ý chưa hợp lệ.")
  if (!data || data.algorithm !== "shared_linucb" || !["initial", "checkpoint"].includes(data.model_state)
      || typeof data.cold_start !== "boolean" || !Number.isSafeInteger(data.model_revision) || data.model_revision < 0
      || (data.model_state === "initial") !== (data.model_revision === 0)
      || !Array.isArray(data.items) || data.items.length > 6) throw invalid()
  const seen = new Set<string>()
  const foods = data.items.map((dish: ApiDish & { decision_id?: string | null }) => {
    if (!dish || typeof dish.id !== "string" || !/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(dish.id)
        || seen.has(dish.id.toLowerCase()) || dish.is_available !== true
        || typeof dish.name !== "string" || !dish.name.trim() || typeof dish.description !== "string"
        || typeof dish.category_name !== "string" || !Number.isInteger(dish.category_id) || dish.category_id <= 0
        || typeof dish.base_price !== "number" || !Number.isFinite(dish.base_price) || dish.base_price < 0
        || typeof dish.calories !== "number" || !Number.isFinite(dish.calories) || dish.calories < 0
        || !Number.isInteger(dish.spiciness_level) || dish.spiciness_level < 0 || dish.spiciness_level > 3
        || typeof dish.is_vegetarian !== "boolean" || !(dish.image_url === null || typeof dish.image_url === "string")) throw invalid()
    seen.add(dish.id.toLowerCase())
    if (dish.decision_id != null && (typeof dish.decision_id !== "string"
        || !/^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(dish.decision_id))) throw invalid()
    return { ...toFood(dish), ...(dish.decision_id ? { recommendationDecisionId: dish.decision_id } : {}) }
  })
  return { foods, coldStart: data.cold_start, modelState: data.model_state }
}
