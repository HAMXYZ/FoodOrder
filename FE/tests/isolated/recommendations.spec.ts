import { test, expect, type BrowserContext, type Page } from "@playwright/test"
import menu from "./menu.json"

const origin = "http://127.0.0.1:3109"
const section = (page: Page) => page.locator("#recommendations")
async function session(context: BrowserContext, owner = "fixture-a") {
  // Deliberately unsigned fixture accepted ONLY by disposable stub, never FastAPI.
  const token = `fixture.${Buffer.from(JSON.stringify({ sub: owner, exp: Math.floor(Date.now()/1000)+3600 })).toString("base64url")}.fixture`
  await context.addCookies([{ name: "foodorder_session", value: token, url: origin, httpOnly: true, sameSite: "Lax" }])
}
let mutations: string[]
test.beforeEach(async ({ page }) => {
  mutations = []
  await page.route("**/*", async route => {
    const req = route.request(), url = new URL(req.url())
    if (url.origin !== origin) { await route.abort(); return }
    if (req.method() !== "GET") {
      mutations.push(url.pathname)
      await route.fulfill({ status: ["/api/interactions/views", "/api/interactions/add-to-cart"].includes(url.pathname) ? 201 : 405,
        contentType: "application/json", body: "{}" }); return
    }
    await route.continue()
  })
})

test("HttpOnly BFF returns ordered fixture data; detail/cart reuse existing actions", async ({ page, context }) => {
  await session(context)
  await page.goto("/")
  await expect(section(page).locator("h3")).toHaveText([menu[1].name, menu[0].name])
  await expect(section(page)).toContainText("chưa học từ phản hồi thực tế")
  await expect(section(page)).toContainText("gợi ý ban đầu")
  expect(await page.evaluate(() => document.cookie)).not.toContain("foodorder_session")
  expect(mutations).toEqual([])
  await section(page).getByRole("button", { name: menu[1].name, exact: true }).click()
  await expect(page.getByRole("dialog").filter({ has: page.getByRole("heading", { name: menu[1].name, exact: true }) })).toBeVisible()
  await expect.poll(() => mutations.filter(p => p === "/api/interactions/views").length).toBe(1)
  await page.keyboard.press("Escape")
  await section(page).getByRole("button", { name: `Thêm ${menu[1].name} vào giỏ`, exact: true }).click()
  await expect(page.getByRole("button", { name: "Giỏ hàng, 1 món", exact: true })).toBeVisible()
  await expect.poll(() => mutations.filter(p => p === "/api/interactions/add-to-cart").length).toBe(1)
  await section(page).getByRole("button", { name: "Làm mới gợi ý" }).click()
  await expect(section(page).locator("article")).toHaveCount(2)
  expect(mutations).toHaveLength(2)
})

test("guest has clear prompt; BFF rejects spoofing and missing sessions", async ({ page }) => {
  await page.goto("/")
  await expect(section(page)).toContainText("Đăng nhập để xem gợi ý")
  const response = await page.request.get("/api/recommendations")
  expect(response.status()).toBe(401)
  expect((await page.request.get("/api/recommendations?user_id=fixture-b")).status()).toBe(422)
  expect(mutations).toEqual([])
})

test("two cookies see independent rankings through actual BFF", async ({ page, context, browser }) => {
  await session(context)
  await page.goto("/")
  await expect(section(page).locator("h3")).toHaveText([menu[1].name, menu[0].name])
  const other = await browser.newContext()
  try {
    await session(other, "fixture-b")
    const second = await other.newPage()
    await second.goto(origin)
    await expect(section(second).locator("h3")).toHaveText(menu.map(d => d.name))
    await expect(section(second)).not.toContainText("gợi ý ban đầu")
  } finally { await other.close() }
})

test("loading, API error, retry and empty result preserve menu and cart", async ({ page, context }) => {
  await session(context)
  let finish!: () => void
  const gate = new Promise<void>(resolve => { finish = resolve })
  await page.route("**/api/recommendations?*", async route => {
    await gate
    await route.fulfill({ status: 503, json: {} })
  })
  await page.goto("/")
  await expect(section(page).getByRole("status")).toHaveText("Đang tải gợi ý món ăn…")
  finish()
  await expect(section(page).getByRole("alert")).toContainText("Chưa thể tải gợi ý")
  await page.locator("#popular").getByRole("button", { name: `Thêm ${menu[0].name} vào giỏ`, exact: true }).click()
  await expect(page.getByRole("button", { name: "Giỏ hàng, 1 món", exact: true })).toBeVisible()
  await page.unroute("**/api/recommendations?*")
  await page.route("**/api/recommendations?*", route => route.fulfill({ json: {
    items: [], algorithm: "shared_linucb", model_state: "initial", model_revision: 0, cold_start: true,
  } }))
  await section(page).getByRole("button", { name: "Làm mới gợi ý" }).click()
  await expect(section(page)).toContainText("Hiện chưa có món phù hợp")
  await expect(page.getByRole("button", { name: "Giỏ hàng, 1 món", exact: true })).toBeVisible()
})

test("expired cookie is cleared by BFF and previous recommendations disappear", async ({ page, context }) => {
  await session(context)
  await page.goto("/")
  await expect(section(page).locator("article")).toHaveCount(2)
  await session(context, "expired-fixture")
  await section(page).getByRole("button", { name: "Làm mới gợi ý" }).click()
  await expect(section(page)).toContainText("Đăng nhập để xem gợi ý")
  await expect(section(page).locator("article")).toHaveCount(0)
  expect((await context.cookies()).some(c => c.name === "foodorder_session")).toBe(false)
})

test.describe("mobile", () => {
  test.use({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true })
  test("cards and refresh fit narrow screens", async ({ page, context }) => {
    await session(context)
    await page.goto("/")
    await expect(section(page).locator("article")).toHaveCount(2)
    await section(page).getByRole("button", { name: "Làm mới gợi ý" }).tap()
    await expect(section(page).locator("article")).toHaveCount(2)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
    expect((await section(page).getByRole("button", { name: "Làm mới gợi ý" }).boundingBox())!.height).toBeGreaterThanOrEqual(44)
    expect(mutations).toEqual([])
  })
})

test("US9.5 decision attribution retries after cart success without duplicate event", async ({ page, context }) => {
  await session(context)
  const decision = "00000000-0000-0000-0000-000000000095"
  await page.route("**/api/recommendations?*", route => route.fulfill({ json: {
    items: [{ ...menu[0], decision_id: decision }], algorithm: "shared_linucb", model_state: "initial",
    model_revision: 0, cold_start: true,
  } }))
  const links: any[] = []
  await page.route("**/api/recommendations/attributions", route => {
    links.push(route.request().postDataJSON())
    return route.fulfill({ status: links.length === 1 ? 503 : 200, json: { linked: true } })
  })
  await page.goto("/")
  await expect(section(page).locator("article")).toHaveCount(1)
  expect(links).toEqual([]); expect(mutations).toEqual([])
  await section(page).getByRole("button", { name: `Thêm ${menu[0].name} vào giỏ`, exact: true }).click()
  await expect(page.getByRole("button", { name: "Giỏ hàng, 1 món", exact: true })).toBeVisible()
  await expect.poll(() => links.length).toBe(2)
  expect(links[0]).toEqual(links[1]); expect(links[0].decision_id).toBe(decision)
  expect(Object.keys(links[0]).sort()).toEqual(["decision_id", "event_id"])
  expect(mutations).toEqual(["/api/interactions/add-to-cart"])
})
