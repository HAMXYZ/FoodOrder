import { test, expect } from "@playwright/test"
import fixtures from "../fixtures/delivery-recipient.json"
import { DELIVERY_FIELDS, DELIVERY_LIMITS, validateDeliveryRecipient, type DeliveryRecipient } from "../../lib/delivery-recipient"

for (const example of fixtures.cases) {
  test(`recipient contract: ${example.name}`, () => {
    const raw = { ...fixtures.valid, ...example.patch } as DeliveryRecipient
    const before = structuredClone(raw)
    const result = validateDeliveryRecipient(raw)
    expect(raw).toEqual(before) // Invalid fields must not destroy the customer's input.
    if (example.error) {
      expect(result.ok).toBe(false)
      if (!result.ok) expect(Object.keys(result.errors)).toEqual([example.error])
    } else {
      expect(result).toEqual({ ok: true, data: { ...fixtures.valid, ...example.expected } })
    }
  })
}

test("complete recipient and omitted note produce the same checkout DTO", () => {
  expect(validateDeliveryRecipient(fixtures.valid)).toEqual({ ok: true, data: fixtures.valid })
  const { delivery_note: _, ...withoutNote } = fixtures.valid
  expect(validateDeliveryRecipient(withoutNote)).toEqual({ ok: true, data: fixtures.valid })
})

test("text limits are measured after trim in Unicode code points", () => {
  for (const field of ["recipient_name", "delivery_address", "delivery_note"] as const) {
    const accepted = "𠮷".repeat(DELIVERY_LIMITS[field])
    expect(validateDeliveryRecipient({ ...fixtures.valid, [field]: `  ${accepted}  ` }).ok).toBe(true)
    const result = validateDeliveryRecipient({ ...fixtures.valid, [field]: accepted + "a" })
    expect(result.ok).toBe(false)
    if (!result.ok) expect(Object.keys(result.errors)).toEqual([field])
  }
})

test("phone formatting cannot bypass the raw length limit", () => {
  expect(validateDeliveryRecipient({ ...fixtures.valid, recipient_phone: "0" + "-".repeat(22) + "901234567" }).ok).toBe(true)
  expect(validateDeliveryRecipient({ ...fixtures.valid, recipient_phone: "0" + "-".repeat(23) + "901234567" }).ok).toBe(false)
})

test("fixing one invalid field retains every other input and produces only allowed fields", () => {
  const raw = { ...fixtures.valid, recipient_phone: "bad", delivery_note: " Để ở cổng " }
  expect(validateDeliveryRecipient(raw).ok).toBe(false)
  const fixed = validateDeliveryRecipient({ ...raw, recipient_phone: fixtures.valid.recipient_phone })
  expect(fixed).toEqual({ ok: true, data: { ...fixtures.valid, delivery_note: "Để ở cổng" } })
  if (fixed.ok) expect(Object.keys(fixed.data)).toEqual(DELIVERY_FIELDS)
  expect(raw.delivery_note).toBe(" Để ở cổng ")
})
