export type DishInteractionEvent = { event_id: string; dish_id: string; decision_id?: string }
export type DishViewEvent = DishInteractionEvent
type InteractionResult = "recorded" | "expired" | "failed" | "cancelled"

// One best-effort retry for transient errors. Reuse the original event ID even
// when the first INSERT succeeded but its HTTP response was lost.
async function recordInteraction(
  path: string, event: DishInteractionEvent, signal: AbortSignal, sameViewer: () => boolean,
): Promise<InteractionResult> {
  for (let attempt = 0; attempt < 2; attempt++) {
    if (signal.aborted || !sameViewer()) return "cancelled"
    try {
      const response = await fetch(path, {
        method: "POST", credentials: "same-origin", cache: "no-store",
        headers: { "Content-Type": "application/json" }, body: JSON.stringify({ event_id: event.event_id, dish_id: event.dish_id }),
        signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
      })
      if (response.ok) {
        // Attribution retry never repeats the cart action or creates another event.
        if (event.decision_id) await linkFeedback(event, signal, sameViewer)
        return "recorded"
      }
      if (response.status === 401 || response.status === 403) return "expired"
      if (response.status < 500) return "failed"
    } catch {
      if (signal.aborted) return "cancelled"
    }
    if (attempt === 0) await new Promise(resolve => setTimeout(resolve, 250))
  }
  return "failed"
}

export function recordDishView(event: DishViewEvent, signal: AbortSignal, sameViewer: () => boolean) {
  return recordInteraction("/api/interactions/views", event, signal, sameViewer)
}

export function recordDishAddToCart(event: DishInteractionEvent, signal: AbortSignal, sameViewer: () => boolean) {
  return recordInteraction("/api/interactions/add-to-cart", event, signal, sameViewer)
}

async function linkFeedback(event: DishInteractionEvent, signal: AbortSignal, sameViewer: () => boolean) {
  for (let attempt = 0; attempt < 2; attempt++) {
    if (signal.aborted || !sameViewer()) return
    try {
      const response = await fetch("/api/recommendations/attributions", {
        method: "POST", credentials: "same-origin", cache: "no-store",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ decision_id: event.decision_id, event_id: event.event_id }),
        signal: AbortSignal.any([signal, AbortSignal.timeout(5000)]),
      })
      if (response.ok || response.status < 500) return
    } catch { if (signal.aborted) return }
  }
  // Source event remains recorded; no fabricated fallback or optimistic learning.
}
