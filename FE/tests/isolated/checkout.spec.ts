import { test, expect, type Page } from "@playwright/test"
import menu from "./menu.json"
import contract from "../fixtures/delivery-recipient.json"

const origin = "http://127.0.0.1:3104"
const owner = "f9a51077-055e-4621-942c-8feac0f27584"
const id = "5aeaa6db-be61-4bb3-b09f-ce535e158719"
const receipt = { id, order_code: "FO-isolated-checkout", final_amount: "71000.00" }
const trackingOrder = { ...receipt, order_status: "pending", payment_method: "COD", payment_status: "unpaid",
  delivery_address: "12 đường thử nghiệm", created_at: "2026-11-15T10:00:00Z", updated_at: "2026-11-15T10:00:00Z",
  cancellation_reason: null, total_amount: "56000.00", shipping_fee: "15000.00", discount_amount: "0.00",
  items: [{ id, dish_id: menu[0].id, dish_name: menu[0].name, quantity: 1, unit_price: "30000.00", subtotal: "30000.00", options_selected: {} }] }
const drawer = (page: Page) => page.getByRole("dialog", { name: /^Giỏ hàng/ })
const badge = (page: Page, count: number) => page.getByRole("button", { name: `Giỏ hàng, ${count} món`, exact: true })
const submit = (page: Page) => drawer(page).getByRole("button", { name: "Xác nhận đặt hàng COD", exact: true })
let mutations: string[]
let loggedIn: boolean

test.beforeEach(async ({ page }) => {
  mutations = []; loggedIn = true
  await page.route("**/*", async route => {
    const req = route.request(), url = new URL(req.url())
    if (url.origin !== origin) { await route.abort(); return }
    if (url.pathname === "/api/users/me") {
      await route.fulfill(loggedIn ? { json: { user: { id: owner, full_name: "Khách fixture", email: "fixture@example.test", role: "customer", status: "active" }, expires_at: Date.now()+1800000 } }
        : { status: 401, json: { code: "session_expired" } }); return
    }
    if (req.method() !== "GET") {
      mutations.push(url.pathname)
      await route.fulfill({ status: url.pathname === "/api/interactions/add-to-cart" ? 201 : 405, json: {} }); return
    }
    await route.continue()
  })
  await page.goto("/")
  await expect(page.getByRole("button", { name: "Khách fixture", exact: true })).toBeVisible()
  for (const dish of menu) await page.locator("#popular").getByRole("button", { name: `Thêm ${dish.name} vào giỏ`, exact: true }).click()
  await expect(badge(page, 2)).toBeVisible()
  await expect.poll(() => mutations.length).toBe(2)
  mutations = []
  await badge(page, 2).click()
  for (const [name,value] of Object.entries(contract.valid)) await drawer(page).locator(`[name="${name}"]`).fill(value)
})
test.afterEach(() => { expect(mutations ?? []).toEqual([]) })

test("one confirmation, server receipt, cart clears only after success and tracking refreshes", async ({ page }) => {
  const bodies: any[] = []
  let release!: () => void
  const gate = new Promise<void>(resolve => { release = resolve })
  await page.route("**/api/orders", async route => {
    bodies.push(route.request().postDataJSON()); await gate; await route.fulfill({ status: 201, json: receipt })
  })
  await submit(page).dblclick()
  await expect.poll(() => bodies.length).toBe(1)
  await expect(badge(page, 2)).toBeVisible()
  await drawer(page).getByRole("button", { name: "Đóng giỏ hàng", exact: true }).click()
  await badge(page, 2).click()
  await expect(drawer(page).getByRole("button", { name: "Đang đặt hàng..." })).toBeDisabled()
  release()
  await expect(badge(page, 0)).toBeVisible()
  await expect(drawer(page)).toContainText(receipt.order_code)
  await expect(drawer(page)).toContainText("71.000")
  expect(Object.keys(bodies[0]).sort()).toEqual(["items", "payment_method", "recipient", "request_key"])
  expect(bodies[0].items[0]).not.toHaveProperty("unit_price")
  expect(bodies[0].payment_method).toBe("COD")
  await drawer(page).getByRole("button", { name: "Đóng giỏ hàng", exact: true }).click()
  await badge(page, 0).click()
  await expect(drawer(page)).toContainText(receipt.order_code)
  let state = "pending"
  await page.route(`**/api/orders/${id}`, route => route.fulfill({ json: { ...trackingOrder, order_status: state } }))
  await page.getByRole("button", { name: "Theo dõi đơn vừa đặt" }).click()
  await expect(page.getByTestId("order-status")).toHaveText("Chờ xác nhận")
  state = "preparing"
  await page.getByRole("button", { name: "Làm mới trạng thái" }).click()
  await expect(page.getByTestId("order-status")).toHaveText("Đang chuẩn bị")
})

test("422 preserves cart and allows correction with a new request key", async ({ page }) => {
  const bodies: any[] = []
  await page.route("**/api/orders", route => {
    bodies.push(route.request().postDataJSON())
    return route.fulfill(bodies.length === 1 ? { status: 422, json: {} } : { status: 201, json: receipt })
  })
  await submit(page).click()
  await expect(drawer(page).getByRole("alert")).toContainText("chưa hợp lệ")
  await expect(badge(page, 2)).toBeVisible()
  await drawer(page).getByRole("button", { name: "Tăng số lượng", exact: true }).first().click()
  await expect(badge(page, 3)).toBeVisible()
  await submit(page).click()
  await expect(badge(page, 0)).toBeVisible()
  expect(bodies[0].request_key).not.toBe(bodies[1].request_key)
  expect(bodies[1].items[0].quantity).toBe(2)
})

test("ambiguous result, drawer remount, auth failure and retry retain identical body and key", async ({ page }) => {
  const bodies: any[] = []
  await page.route("**/api/orders", route => {
    bodies.push(route.request().postDataJSON())
    return route.fulfill({ status: [503, 401, 201][bodies.length-1], json: bodies.length === 3 ? receipt : {} })
  })
  await submit(page).click()
  await expect(drawer(page).getByRole("alert")).toContainText("Chưa xác nhận")
  await drawer(page).getByRole("button", { name: "Tăng số lượng", exact: true }).first().click()
  await expect(badge(page, 2)).toBeVisible()
  await drawer(page).getByRole("button", { name: `Xoá ${menu[0].name}`, exact: true }).click()
  await expect(badge(page, 2)).toBeVisible()
  await drawer(page).locator('[name="recipient_name"]').fill("Sửa sau khi gửi")
  await drawer(page).getByRole("button", { name: "Đóng giỏ hàng", exact: true }).click()
  await badge(page, 2).click()
  await submit(page).click()
  await expect(drawer(page).getByRole("alert")).toContainText("Phiên hết hạn")
  await submit(page).click()
  await expect(badge(page, 0)).toBeVisible()
  expect(bodies[1]).toEqual(bodies[0]); expect(bodies[2]).toEqual(bodies[0])
})

test("network loss and malformed success never clear cart or rotate key", async ({ page }) => {
  const bodies: any[] = []
  await page.route("**/api/orders", route => {
    bodies.push(route.request().postDataJSON())
    if (bodies.length === 1) return route.abort()
    return route.fulfill({ status: 201, json: bodies.length === 2 ? { ...receipt, id: [id] } : receipt })
  })
  for (let i = 0; i < 2; i++) {
    await submit(page).click()
    await expect(drawer(page).getByRole("alert")).toBeVisible()
    await expect(badge(page, 2)).toBeVisible()
  }
  await submit(page).click()
  await expect(badge(page, 0)).toBeVisible()
  expect(bodies[1]).toEqual(bodies[0]); expect(bodies[2]).toEqual(bodies[0])
})

test("invalid recipient and unauthenticated UI never send checkout", async ({ page }) => {
  let calls = 0
  await page.route("**/api/orders", async route => { calls++; await route.fulfill({ status: 401, json: {} }) })
  await drawer(page).locator('[name="recipient_phone"]').fill("bad")
  await submit(page).click()
  await expect(drawer(page).getByRole("alert").filter({ hasText: "kiểm tra thông tin" })).toBeVisible()
  loggedIn = false
  await page.evaluate(() => window.dispatchEvent(new Event("focus")))
  await expect(page.getByRole("button", { name: "Khách fixture", exact: true })).toHaveCount(0)
  await submit(page).click()
  await expect(drawer(page).getByRole("alert").filter({ hasText: "đăng nhập" })).toBeVisible()
  expect(calls).toBe(0)
  await expect(badge(page, 2)).toBeVisible()
})

test("actual Next proxy denies missing cookie and foreign origin without touching backend", async ({ request }) => {
  const missing = await request.post(`${origin}/api/orders`, { data: {} })
  expect(missing.status()).toBe(401)
  const foreign = await request.post(`${origin}/api/orders`, { data: {}, headers: { Origin: "https://foreign.invalid" } })
  expect(foreign.status()).toBe(403)
})

test.describe("mobile checkout", () => {
  test.use({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })
  test("confirmation and receipt fit a narrow screen", async ({ page }) => {
    await page.route("**/api/orders", route => route.fulfill({ status: 201, json: receipt }))
    await submit(page).tap()
    await expect(badge(page, 0)).toBeVisible()
    await expect(drawer(page)).toContainText(receipt.order_code)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
  })
})
