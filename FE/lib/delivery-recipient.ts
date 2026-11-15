/** US3.4 contract only: no customer identity, prices, payment or order status. */
export type DeliveryRecipient = {
  recipient_name: string
  recipient_phone: string
  delivery_address: string
  delivery_note: string
}
export type DeliveryField = keyof DeliveryRecipient
export type DeliveryErrors = Partial<Record<DeliveryField, string>>
export const DELIVERY_FIELDS: DeliveryField[] = ["recipient_name", "recipient_phone", "delivery_address", "delivery_note"]
export const EMPTY_RECIPIENT: DeliveryRecipient = {
  recipient_name: "", recipient_phone: "", delivery_address: "", delivery_note: "",
}
export const DELIVERY_LIMITS = { recipient_name: 100, recipient_phone: 32, delivery_address: 1000, delivery_note: 500 } as const

// Explicit trim set matches the Python schema (including Unicode spaces/BOM).
const EDGE_SPACE = /^[\u0009-\u000d\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]+|[\u0009-\u000d\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]+$/g
export function normalizeDeliveryText(value: string): string {
  return value.replace(/\r\n?/g, "\n").replace(EDGE_SPACE, "")
}

type Validation = { ok: true; data: DeliveryRecipient } | { ok: false; errors: DeliveryErrors }
export function validateDeliveryRecipient(input: Omit<DeliveryRecipient, "delivery_note"> & { delivery_note?: string }): Validation {
  const errors: DeliveryErrors = {}
  const data = { ...EMPTY_RECIPIENT }
  const labels: Record<DeliveryField, string> = {
    recipient_name: "họ và tên người nhận", recipient_phone: "số điện thoại người nhận",
    delivery_address: "địa chỉ giao hàng", delivery_note: "ghi chú giao hàng",
  }
  for (const field of DELIVERY_FIELDS) {
    const raw = field === "delivery_note" && input[field] === undefined ? "" : input[field]
    if (typeof raw !== "string") { errors[field] = "Thông tin phải là văn bản."; continue }
    const value = normalizeDeliveryText(raw)
    data[field] = value
    if (field !== "delivery_note" && !value) {
      errors[field] = `Vui lòng nhập ${labels[field]}.`
    } else if (Array.from(value).length > DELIVERY_LIMITS[field]) {
      errors[field] = `Tối đa ${DELIVERY_LIMITS[field]} ký tự.`
    } else if ((field === "delivery_address" || field === "delivery_note"
      ? /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/
      : /[\u0000-\u001f\u007f]/).test(value)) {
      errors[field] = "Thông tin chứa ký tự điều khiển không hợp lệ."
    } else if (field === "delivery_address" && Array.from(value).length < 5) {
      errors[field] = "Vui lòng nhập địa chỉ chi tiết, ít nhất 5 ký tự."
    } else if (field === "recipient_phone") {
      const phone = value.replace(/[ .()\-]/g, "").replace(/^\+84/, "0")
      // Application policy: VN mobile 10 digits; landline 02 + 9 digits.
      if (!/^(0[35789][0-9]{8}|02[0-9]{9})$/.test(phone)) {
        errors[field] = "Nhập số di động 10 số hoặc số cố định 11 số, bắt đầu bằng 0 hoặc +84."
      } else data[field] = phone
    }
  }
  return Object.keys(errors).length ? { ok: false, errors } : { ok: true, data }
}
