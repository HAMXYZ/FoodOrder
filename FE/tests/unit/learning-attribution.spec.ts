import { test, expect } from "@playwright/test"
import { recordDishAddToCart, recordDishView } from "../../lib/interactions-api"

const event = { event_id: "00000000-0000-0000-0000-000000000001", dish_id: "00000000-0000-0000-0000-000000000002",
  decision_id: "00000000-0000-0000-0000-000000000003" }
async function mocked(statuses: number[], run: (calls: { url: string; body: any }[]) => Promise<void>) {
  const original = globalThis.fetch, calls: { url: string; body: any }[] = []
  globalThis.fetch = async (input, init) => {
    calls.push({ url: String(input), body: JSON.parse(String(init?.body)) })
    return new Response("{}", { status: statuses.shift() ?? 200 })
  }
  try { await run(calls) } finally { globalThis.fetch = original }
}
const signal = () => new AbortController().signal

test("source is persisted first; attribution accepts IDs only, no vector/reward/identity", async () => {
  await mocked([201, 200], async calls => {
    expect(await recordDishAddToCart(event, signal(), () => true)).toBe("recorded")
    expect(calls).toEqual([
      { url: "/api/interactions/add-to-cart", body: { event_id: event.event_id, dish_id: event.dish_id } },
      { url: "/api/recommendations/attributions", body: { decision_id: event.decision_id, event_id: event.event_id } },
    ])
  })
})
test("attribution retries do not repeat source event or cart action", async () => {
  await mocked([201, 503, 200], async calls => {
    expect(await recordDishAddToCart(event, signal(), () => true)).toBe("recorded")
    expect(calls.filter(c => c.url === "/api/interactions/add-to-cart")).toHaveLength(1)
    expect(calls[1]).toEqual(calls[2])
  })
})
test("failed or expired source never becomes attributed feedback", async () => {
  for (const statuses of [[503,503], [401], [404]]) await mocked(statuses, async calls => {
    expect(await recordDishView(event, signal(), () => true)).not.toBe("recorded")
    expect(calls.every(c => c.url === "/api/interactions/views")).toBe(true)
  })
})
test("normal menu events and different viewer never send attribution", async () => {
  await mocked([201], async calls => {
    await recordDishView({ event_id: event.event_id, dish_id: event.dish_id }, signal(), () => true)
    expect(calls).toHaveLength(1)
  })
  await mocked([], async calls => {
    expect(await recordDishView(event, signal(), () => false)).toBe("cancelled")
    expect(calls).toHaveLength(0)
  })
})
test("linking failure preserves successfully recorded source", async () => {
  await mocked([201,503,503], async calls => {
    expect(await recordDishView(event, signal(), () => true)).toBe("recorded")
    expect(calls).toHaveLength(3)
  })
})
