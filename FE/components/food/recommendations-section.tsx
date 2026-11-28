"use client"

import { useEffect, useState } from "react"
import { fetchRecommendations, RecommendationApiError, type Recommendations } from "@/lib/recommendations-api"
import { useAuth } from "./auth-state"
import { FoodCard } from "./food-card"

export function RecommendationsSection() {
  const { user, loading } = useAuth()
  return <section id="recommendations" aria-labelledby="recommendations-title" className="flex flex-col gap-4">
    <h2 id="recommendations-title" className="text-xl font-bold md:text-2xl">Gợi ý món ăn dành cho bạn</h2>
    {loading ? <p role="status">Đang kiểm tra phiên đăng nhập…</p>
      : !user ? <p>Đăng nhập để xem gợi ý món ăn dành cho bạn.</p>
      : user.role !== "customer" ? <p>Gợi ý món ăn dành cho tài khoản khách hàng.</p>
      : <CustomerRecommendations key={user.id} />}
  </section>
}

function CustomerRecommendations() {
  const { refreshUser } = useAuth()
  const [attempt, setAttempt] = useState(0)
  const [data, setData] = useState<Recommendations | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  useEffect(() => {
    const controller = new AbortController()
    setLoading(true); setError(null); setData(null)
    void fetchRecommendations(controller.signal).then(result => {
      if (!controller.signal.aborted) setData(result)
    }).catch(reason => {
      if (controller.signal.aborted) return
      setError(reason instanceof RecommendationApiError ? reason.message : "Chưa thể tải gợi ý. Vui lòng thử lại.")
      if (reason instanceof RecommendationApiError && [401, 403].includes(reason.status)) void refreshUser()
    }).finally(() => { if (!controller.signal.aborted) setLoading(false) })
    return () => controller.abort()
  }, [attempt, refreshUser])
  return <>
    <button type="button" disabled={loading} onClick={() => setAttempt(value => value + 1)}
      className="min-h-11 self-start rounded-xl border px-4 font-semibold disabled:opacity-50">Làm mới gợi ý</button>
    {loading && <p role="status">Đang tải gợi ý món ăn…</p>}
    {error && <p role="alert">{error}</p>}
    {data && <>
      <p className="text-sm text-muted-foreground">{data.modelState === "initial"
        ? "LinUCB đang khởi tạo, chưa học từ phản hồi thực tế."
        : "LinUCB sử dụng mô hình đã lưu; chất lượng gợi ý chưa được đánh giá."}
        {data.coldStart && " Bạn chưa có lịch sử xem hoặc thêm món đủ điều kiện; đây là gợi ý ban đầu."}</p>
      {data.foods.length === 0 ? <p role="status">Hiện chưa có món phù hợp để gợi ý.</p>
        : <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:gap-5">
          {data.foods.map(food => <FoodCard key={food.id} food={food} />)}
        </div>}
    </>}
  </>
}
