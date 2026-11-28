import { test, expect } from "@playwright/test"
import { fetchRecommendations, RecommendationApiError } from "../../lib/recommendations-api"
import menu from "../isolated/menu.json"

const fixture = () => ({ items: [...menu].reverse(), algorithm: "shared_linucb", model_state: "initial",
  model_revision: 0, cold_start: true, history_source: "view_add_to_cart_current_dish_attributes" })
async function mock(body: unknown, status: number, run: (calls: RequestInit[]) => Promise<void>) {
  const original = globalThis.fetch, calls: RequestInit[] = []
  globalThis.fetch = async (input, init) => {
    expect(input).toBe("/api/recommendations?top_k=6")
    calls.push(init!)
    return new Response(JSON.stringify(body), { status })
  }
  try { await run(calls) } finally { globalThis.fetch = original }
}
const load = () => fetchRecommendations(new AbortController().signal)
test("preserves server ranking and uses same-origin cookie without client identity", async () => {
  await mock(fixture(), 200, async calls => {
    const result = await load()
    expect(result.foods.map(f => f.id)).toEqual([...menu].reverse().map(d => d.id))
    expect(result.foods[0].price).toBe(menu[1].base_price)
    expect(result.coldStart).toBe(true)
    expect(result.modelState).toBe("initial")
    expect(calls[0]).toMatchObject({ method: "GET", credentials: "same-origin", cache: "no-store" })
    expect(calls[0].headers).toBeUndefined(); expect(calls[0].body).toBeUndefined()
  })
})
test("expired and missing sessions fail explicitly", async () => {
  for (const status of [401, 403]) await mock({}, status, async () => {
    await expect(load()).rejects.toMatchObject({ status, message: expect.stringContaining("đăng nhập lại") })
  })
})
test("database errors do not become empty successful recommendations", async () => {
  await mock({ detail: "private" }, 503, async () => {
    await expect(load()).rejects.toMatchObject({ status: 503, message: "Chưa thể tải gợi ý. Vui lòng thử lại." })
  })
})
test("empty, cold-start and checkpoint metadata stay truthful", async () => {
  await mock({ ...fixture(), items: [] }, 200, async () => { expect((await load()).foods).toEqual([]) })
  await mock({ ...fixture(), model_state: "checkpoint", model_revision: 4, cold_start: false }, 200, async () => {
    expect(await load()).toMatchObject({ modelState: "checkpoint", coldStart: false })
  })
})
test("rejects malformed, unavailable, duplicate or invented model results", async () => {
  for (const data of [null, {}, { ...fixture(), algorithm: "popular" }, { ...fixture(), model_state: "initial", model_revision: 1 },
    { ...fixture(), items: [menu[0], menu[0]] }, { ...fixture(), items: [{ ...menu[0], is_available: false }] },
    { ...fixture(), items: [{ ...menu[0], base_price: -1 }] }, { ...fixture(), items: [{ ...menu[0], id: "bad" }] }]) {
    await mock(data, 200, async () => { await expect(load()).rejects.toBeInstanceOf(RecommendationApiError) })
  }
})
