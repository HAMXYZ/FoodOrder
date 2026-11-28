import { defineConfig } from "@playwright/test"
import recipient from "./playwright-recipient.config"

export default defineConfig({ ...recipient, testMatch: ["recipient.spec.ts", "checkout.spec.ts"] })
