"use client"
import Link from "next/link"
import { useEffect, useRef, useState } from "react"
type Dish = { id: string; name: string; is_available: boolean }
export default function AdminAvailability() {
  const [dishes, setDishes] = useState<Dish[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const lock = useRef(false)
  const [error, setError] = useState("")
  const [notice, setNotice] = useState("")
  async function load() {
    setLoading(true); setError("")
    try {
      const response = await fetch("/api/admin/dishes", { cache: "no-store" })
      if (!response.ok) throw new Error(response.status === 401 || response.status === 403 ? "Vui lòng đăng nhập bằng tài khoản quản trị tại trang chủ." : "Không tải được danh sách món.")
      setDishes(await response.json())
    } catch (e) { setError(e instanceof Error ? e.message : "Không tải được dữ liệu."); setDishes([]) }
    finally { setLoading(false) }
  }
  useEffect(() => { void load() }, [])
  async function toggle(dish: Dish) {
    if (lock.current) return
    lock.current = true; setBusy(true); setError(""); setNotice("")
    try {
      const response = await fetch(`/api/admin/dishes/${dish.id}/availability`, { method: "PATCH", headers: {"Content-Type": "application/json"}, body: JSON.stringify({is_available: !dish.is_available}) })
      if (!response.ok) throw new Error(response.status === 401 || response.status === 403 ? "Phiên đăng nhập hoặc quyền quản trị không hợp lệ." : "Chưa xác nhận được thay đổi. Hãy tải lại danh sách.")
      const saved = await response.json()
      if (saved.id !== dish.id || typeof saved.is_available !== "boolean") throw new Error("Phản hồi không hợp lệ. Hãy tải lại danh sách.")
      setDishes(current => current.map(row => row.id === saved.id ? {...row, is_available: saved.is_available} : row))
      setNotice(`Đã cập nhật ${dish.name}.`)
    } catch (e) { setError(e instanceof Error ? e.message : "Không cập nhật được trạng thái.") }
    finally { lock.current = false; setBusy(false) }
  }
  return <main className="mx-auto max-w-3xl space-y-5 p-4 sm:p-8">
    <Link href="/">← Trang chủ / Đăng nhập</Link>
    <h1 className="text-2xl font-bold">Trạng thái kinh doanh món ăn</h1>
    <button className="rounded border p-3" disabled={busy || loading} onClick={() => { setNotice(""); void load() }}>Tải lại danh sách</button>
    {loading && <p role="status">Đang tải…</p>}
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!loading && !error && dishes.length === 0 && <p>Chưa có món ăn.</p>}
    <ul className="space-y-3">{dishes.map(dish => <li key={dish.id} className="flex flex-wrap items-center justify-between gap-3 rounded border p-4">
      <div><h2 className="font-semibold">{dish.name}</h2><p>{dish.is_available ? "Đang bán" : "Ngừng bán"}</p></div>
      <button className="rounded border px-4 py-3 disabled:opacity-50" disabled={busy || loading} onClick={() => void toggle(dish)} aria-label={`${dish.is_available ? "Ngừng bán" : "Bật bán"} ${dish.name}`}>{busy ? "Đang xử lý…" : dish.is_available ? "Ngừng bán" : "Bật bán"}</button>
    </li>)}</ul>
  </main>
}
