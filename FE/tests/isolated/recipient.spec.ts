import { test, expect, type Page } from "@playwright/test"
import menu from "./menu.json"
import contract from "../fixtures/delivery-recipient.json"

const origin = "http://127.0.0.1:3104"
const cart = (page: Page) => page.getByRole("dialog", { name: /^Giỏ hàng/ })
const form = (page: Page) => cart(page).getByRole("form", { name: "Thông tin nhận hàng" })
const check = (page: Page) => cart(page).getByRole("button", { name: "Kiểm tra thông tin nhận hàng", exact: true })
const field = (page: Page, name: string) => form(page).locator(`[name="${name}"]`)
const verified = (page: Page) => form(page).getByRole("status")
const badge = (page: Page, count: number) => page.getByRole("button", { name: `Giỏ hàng, ${count} món`, exact: true })
let mutations: string[]

test.beforeEach(async ({ page }) => {
  mutations = []
  await page.route("**/*", async route => {
    const request = route.request(), url = new URL(request.url())
    if (url.origin !== origin) { await route.abort(); return }
    if (request.method() !== "GET") {
      mutations.push(url.pathname)
      // Controlled telemetry response only; all other mutations fail closed.
      await route.fulfill({ status: url.pathname === "/api/interactions/add-to-cart" ? 201 : 405,
        contentType: "application/json", body: "{}" })
      return
    }
    if (url.pathname === "/api/users/me") {
      // Mock authenticated UI makes accidental telemetry observable. No JWT/DB needed.
      await route.fulfill({ json: { user: { id: "f9a51077-055e-4621-942c-8feac0f27584", full_name: "Khách fixture",
        email: "fixture@example.test", phone_number: null, role: "customer", status: "active" }, expires_at: Date.now() + 1800000 } })
      return
    }
    await route.continue()
  })
  await page.goto("/")
  await expect(page.getByRole("button", { name: "Khách fixture", exact: true })).toBeVisible()
  for (const dish of menu) {
    await page.locator("#popular").getByRole("button", { name: `Thêm ${dish.name} vào giỏ`, exact: true }).click()
  }
  await expect(badge(page, 2)).toBeVisible()
  await expect.poll(() => mutations.length).toBe(2)
  expect(mutations).toEqual(["/api/interactions/add-to-cart", "/api/interactions/add-to-cart"])
  mutations = []
  await badge(page, 2).click()
})

test.afterEach(() => {
  expect(mutations, "recipient/quantity/removal must not create AI events or orders").toEqual([])
})

async function fillValid(page: Page) {
  for (const [name, value] of Object.entries(contract.valid)) await field(page, name).fill(value)
}

test("valid recipient normalizes without creating an order or clearing the cart", async ({ page }) => {
  await fillValid(page)
  await field(page, "recipient_name").fill("  Nguyễn An  ")
  await field(page, "recipient_phone").fill(" +84 901 234 567 ")
  await field(page, "delivery_note").fill("  Gọi trước  ")
  await check(page).click()
  await expect(verified(page)).toContainText("Thông tin nhận hàng hợp lệ. Chưa tạo đơn hàng")
  await expect(field(page, "recipient_phone")).toHaveValue("0901234567")
  await expect(field(page, "recipient_name")).toHaveValue("Nguyễn An")
  await expect(field(page, "delivery_note")).toHaveValue("Gọi trước")
  await expect(cart(page)).toBeVisible()
  await expect(badge(page, 2)).toBeVisible()
  await expect(page.getByRole("dialog", { name: "Theo dõi đơn hàng", exact: true })).toHaveCount(0)
})

test("required errors focus the first field and corrections preserve raw input and cart", async ({ page }) => {
  await check(page).click()
  await expect(form(page).getByRole("alert")).toHaveCount(3)
  await expect(field(page, "recipient_name")).toBeFocused()
  await field(page, "recipient_name").fill("  Nguyễn An  ")
  await field(page, "delivery_address").fill(contract.valid.delivery_address)
  await field(page, "delivery_note").fill("Giữ ghi chú")
  await field(page, "recipient_phone").fill("bad")
  await check(page).click()
  await expect(form(page).getByRole("alert")).toHaveCount(1)
  await expect(field(page, "recipient_name")).toHaveValue("  Nguyễn An  ")
  await expect(field(page, "delivery_note")).toHaveValue("Giữ ghi chú")
  await expect(badge(page, 2)).toBeVisible()
  await field(page, "recipient_phone").fill("0901234567")
  await expect(form(page).getByRole("alert")).toHaveCount(0)
  await check(page).click()
  await expect(verified(page)).toBeVisible()
  await field(page, "recipient_phone").fill("bad again")
  await expect(verified(page)).toHaveCount(0)
  await expect(form(page).getByRole("alert")).toHaveCount(1)
})

test("whitespace-only required fields and overlong data are rejected without truncation", async ({ page }) => {
  await fillValid(page)
  for (const name of ["recipient_name", "recipient_phone", "delivery_address"]) await field(page, name).fill("   ")
  await check(page).click()
  await expect(form(page).getByRole("alert")).toHaveCount(3)
  await fillValid(page)
  for (const [name, limit] of [["recipient_name", 100], ["recipient_phone", 32], ["delivery_address", 1000], ["delivery_note", 500]] as const) {
    const value = "x".repeat(limit + 1)
    await field(page, name).fill(value)
    await check(page).click()
    await expect(field(page, name)).toHaveValue(value)
    await expect(field(page, name)).toHaveAttribute("aria-invalid", "true")
    await field(page, name).fill(contract.valid[name])
  }
  await expect(badge(page, 2)).toBeVisible()
})

test("blank or valid notes work and closing/reopening retains the entire draft", async ({ page }) => {
  await fillValid(page)
  await check(page).click()
  await expect(verified(page)).toBeVisible()
  await field(page, "delivery_note").fill("Giao ở cổng\nGọi trước")
  await cart(page).getByRole("button", { name: "Đóng giỏ hàng", exact: true }).click()
  await badge(page, 2).click()
  await expect(field(page, "delivery_note")).toHaveValue("Giao ở cổng\nGọi trước")
  await expect(field(page, "recipient_name")).toHaveValue(contract.valid.recipient_name)
  await check(page).click()
  await expect(verified(page)).toBeVisible()
})

test("US3.2/3.3 keep quantities, independent lines, totals and draft after invalid form", async ({ page }) => {
  await field(page, "recipient_name").fill("Bản nháp")
  await check(page).click()
  const lines = cart(page).getByRole("region", { name: "Món đã chọn" }).locator(":scope > div")
  await lines.first().getByRole("button", { name: "Tăng số lượng", exact: true }).click()
  await expect(badge(page, 3)).toBeVisible()
  await expect(lines.first()).toContainText("60.000")
  await lines.first().getByRole("button", { name: "Giảm số lượng", exact: true }).click()
  await expect(badge(page, 2)).toBeVisible()
  await expect(lines.first().getByRole("button", { name: "Giảm số lượng", exact: true })).toBeDisabled()
  await lines.first().getByRole("button", { name: `Xoá ${menu[0].name}`, exact: true }).click()
  await expect(badge(page, 1)).toBeVisible()
  await expect(lines).toHaveCount(1)
  await expect(lines.first()).toContainText(menu[1].name)
  await expect(cart(page).locator("dl")).toContainText("40.000")
  await expect(field(page, "recipient_name")).toHaveValue("Bản nháp")
  await lines.first().getByRole("button", { name: `Xoá ${menu[1].name}`, exact: true }).click()
  await expect(cart(page).getByText("Giỏ hàng đang trống", { exact: true })).toBeVisible()
  await expect(check(page)).toHaveCount(0)
  await expect(badge(page, 0)).toBeVisible()
})

test.describe("mobile", () => {
  test.use({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })
  test("labels, errors and validation are usable on a narrow touch screen", async ({ page }) => {
    await check(page).tap()
    await expect(field(page, "recipient_name")).toBeFocused()
    await fillValid(page)
    await check(page).tap()
    await expect(verified(page)).toBeVisible()
    await expect(badge(page, 2)).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
    const box = await check(page).boundingBox()
    expect(box!.height).toBeGreaterThanOrEqual(44)
    expect(box!.x).toBeGreaterThanOrEqual(0)
    expect(box!.x + box!.width).toBeLessThanOrEqual(390)
  })
})
