"use client"

import { useState, type FormEvent } from "react"
import { MapPin } from "lucide-react"
import { DELIVERY_FIELDS, DELIVERY_LIMITS, validateDeliveryRecipient, type DeliveryField, type DeliveryRecipient } from "@/lib/delivery-recipient"

export const DELIVERY_FORM_ID = "delivery-recipient-form"
const fields = {
  recipient_name: { label: "Họ và tên người nhận", autoComplete: "shipping name", placeholder: "Nhập họ và tên" },
  recipient_phone: { label: "Số điện thoại người nhận", autoComplete: "shipping tel", placeholder: "0901234567 hoặc +84 901 234 567" },
  delivery_address: { label: "Địa chỉ giao hàng chi tiết", autoComplete: "shipping street-address", placeholder: "Số nhà, đường, phường/xã, tỉnh/thành phố" },
  delivery_note: { label: "Ghi chú giao hàng", autoComplete: "off", placeholder: "Ví dụ: Gọi trước khi giao" },
} as const

export function DeliveryRecipientForm({ value, onChange }: {
  value: DeliveryRecipient; onChange: (value: DeliveryRecipient) => void
}) {
  const [touched, setTouched] = useState<Partial<Record<DeliveryField, boolean>>>({})
  const [submitted, setSubmitted] = useState(false)
  const [verified, setVerified] = useState<DeliveryRecipient | null>(null)
  const result = validateDeliveryRecipient(value)
  const errors = result.ok ? {} : result.errors
  const stillVerified = verified && DELIVERY_FIELDS.every(field => verified[field] === value[field])

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setSubmitted(true)
    setVerified(null)
    if (!result.ok) {
      const first = DELIVERY_FIELDS.find(field => result.errors[field])!
      const element = event.currentTarget.elements.namedItem(first)
      if (element instanceof HTMLElement) element.focus()
      return
    }
    onChange(result.data)
    setVerified(result.data)
  }

  return (
    <form id={DELIVERY_FORM_ID} noValidate onSubmit={submit} aria-labelledby="delivery-title" className="flex flex-col gap-4">
      <h3 id="delivery-title" className="flex items-center gap-2 text-sm font-bold">
        <MapPin className="size-4 text-primary" aria-hidden="true" />Thông tin nhận hàng
      </h3>
      <p className="text-xs text-muted-foreground">Các trường có dấu * là bắt buộc. Thông tin được giữ tạm khi đóng/mở giỏ, chưa gửi thành đơn hàng.</p>
      {DELIVERY_FIELDS.map(field => {
        const { label, autoComplete, placeholder } = fields[field]
        const error = (submitted || touched[field]) ? errors[field] : undefined
        const id = field === "delivery_address" ? "delivery-address" : field
        const props = {
          id, name: field, value: value[field], autoComplete, placeholder,
          required: field !== "delivery_note",
          "aria-invalid": !!error, "aria-describedby": `${id}-hint${error ? ` ${id}-error` : ""}`,
          onChange: (event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
            setVerified(null)
            onChange({ ...value, [field]: event.target.value })
          },
          onBlur: () => setTouched(previous => ({ ...previous, [field]: true })),
          className: "w-full min-w-0 rounded-xl border bg-card px-3 py-3 text-base outline-none focus:border-primary focus:ring-4 focus:ring-primary/15 aria-[invalid=true]:border-destructive",
        }
        return <div key={field} className="flex flex-col gap-1.5">
          <label htmlFor={id} className="text-sm font-medium">{label}{field !== "delivery_note" ? " *" : " (không bắt buộc)"}</label>
          {field === "delivery_address" || field === "delivery_note"
            ? <textarea {...props} rows={2} />
            : <input {...props} type={field === "recipient_phone" ? "tel" : "text"} inputMode={field === "recipient_phone" ? "tel" : "text"} />}
          <p id={`${id}-hint`} className="text-xs text-muted-foreground">Tối đa {DELIVERY_LIMITS[field]} ký tự.{field === "recipient_phone" && " Số +84 sẽ được đổi về đầu 0."}</p>
          {error && <p id={`${id}-error`} role="alert" className="text-xs text-destructive">{error}</p>}
        </div>
      })}
      {stillVerified && <p role="status" className="rounded-xl bg-success/10 p-3 text-sm text-success">
        Thông tin nhận hàng hợp lệ. Chưa tạo đơn hàng hoặc thực hiện thanh toán.
      </p>}
    </form>
  )
}
