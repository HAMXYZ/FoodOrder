"use client"
import { useState } from "react"
import { useApp } from "./app-state"
import { useAuth } from "./auth-state"
import { validateDeliveryRecipient } from "@/lib/delivery-recipient"
import { isOrderId } from "@/lib/orders-api"
import { formatVND } from "@/lib/menu-data"
import { OrderTrackingModal } from "./order-tracking-modal"

export function CheckoutButton({ payment, voucher }: { payment: string; voucher: string | null }) {
  const app = useApp(), auth = useAuth()
  const [error, setError] = useState("")
  const [tracking, setTracking] = useState(false)
  const order = app.checkoutReceipt?.owner === auth.user?.id ? app.checkoutReceipt : null
  async function submit() {
    // Shared across drawer remounts. Never create a second key while a result is unknown.
    if (app.checkoutSending.current || auth.loading) return
    setError("")
    if (!auth.user || auth.user.role !== "customer") { setError("Vui lòng đăng nhập bằng tài khoản khách hàng trước khi đặt."); return }
    const owner = auth.user.id
    if (app.checkoutAttempt.current && app.checkoutAttempt.current.owner !== owner) {
      setError("Yêu cầu đang chờ thuộc tài khoản trước. Đăng nhập lại tài khoản đó để xác minh."); return
    }
    if (!app.checkoutAttempt.current) {
      const recipient = validateDeliveryRecipient(app.recipient)
      if (!recipient.ok || !app.cart.length) { setError("Vui lòng kiểm tra thông tin nhận hàng và giỏ hàng."); return }
      if (payment !== "cod" || voucher || app.cart.some(line => line.size.id !== "S" || line.toppings.length)) {
        setError("Chỉ hỗ trợ COD, size S không topping và không voucher. Vui lòng điều chỉnh trước khi đặt."); return
      }
      const body = JSON.stringify({ request_key: crypto.randomUUID(), recipient: recipient.data,
        payment_method: "COD", items: app.cart.map(line => ({ dish_id: line.food.id, quantity: line.quantity,
          size: line.size.id, topping_ids: [], note: line.note })) })
      if (!app.beginCheckout()) { setError("Đợi thao tác thêm món hoàn tất rồi thử lại."); return }
      app.checkoutAttempt.current = { owner, body }
    }
    const attempt = app.checkoutAttempt.current
    app.checkoutSending.current = true; app.setCheckoutBusy(true)
    try {
      const response = await fetch("/api/orders", { method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json" }, body: attempt.body,
        signal: AbortSignal.timeout(12000) })
      if (!response.ok) {
        // These responses guarantee rejection before creation. Auth errors, conflict,
        // timeouts and 5xx retain the key: a previous attempt may already have committed.
        if ([400, 422].includes(response.status)) app.finishCheckout(attempt)
        if ([401, 403].includes(response.status)) {
          void auth.refreshUser()
          throw new Error("Phiên hết hạn. Đăng nhập lại cùng tài khoản để xác minh đơn; không gửi đơn mới.")
        }
        throw new Error([400, 422].includes(response.status)
          ? "Món hoặc thông tin chưa hợp lệ. Kiểm tra lại giỏ và thông tin nhận hàng."
          : "Chưa xác nhận được đơn. Thử lại cùng yêu cầu; không tải lại trang hoặc tạo đơn mới.")
      }
      const data = await response.json()
      if (typeof data.id !== "string" || !isOrderId(data.id) || typeof data.order_code !== "string" || !data.order_code.trim()
        || typeof data.final_amount !== "string" || !/^\d+(\.\d{1,2})?$/.test(data.final_amount)
        || !Number.isFinite(Number(data.final_amount))) throw new Error("Phản hồi chưa hợp lệ; thử lại cùng yêu cầu.")
      app.finishCheckout(attempt, { id: data.id, order_code: data.order_code, final_amount: data.final_amount, owner })
    } catch (e) { setError(e instanceof Error ? e.message : "Lỗi kết nối. Thử lại cùng yêu cầu.") }
    finally { app.checkoutSending.current = false; app.setCheckoutBusy(false) }
  }
  return <div className="space-y-2 text-sm">
    {error && <p role="alert" className="text-destructive">{error}</p>}
    {app.checkoutAttempt.current && <p role="status">Đang xác minh đơn đã gửi. Giỏ tạm khóa; thử lại giữ nguyên nội dung và mã yêu cầu. Không tải lại trang.</p>}
    {!!app.cart.length && <button type="button" disabled={app.checkoutBusy || auth.loading} onClick={() => void submit()} className="min-h-12 w-full rounded-full bg-primary px-3 font-bold text-primary-foreground disabled:opacity-50">
      {app.checkoutBusy ? "Đang đặt hàng..." : "Xác nhận đặt hàng COD"}
    </button>}
    {order && <div role="status" className="break-words">Đã tạo đơn {order.order_code}. Tổng tiền: {formatVND(Number(order.final_amount))}. Thanh toán khi nhận hàng.
      <p>Mã tra cứu: {order.id}</p>
      <button type="button" className="min-h-11 underline" onClick={() => setTracking(true)}>Theo dõi đơn vừa đặt</button>
    </div>}
    <OrderTrackingModal isOpen={tracking && !!order} onClose={() => setTracking(false)} initialOrderId={order?.id} onRequestLogin={() => setTracking(false)} />
  </div>
}
