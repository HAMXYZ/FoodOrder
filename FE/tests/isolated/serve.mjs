/** Run the real UI in a disposable copy with a read-only in-memory API stub.
 * Never starts FastAPI, reads .env, or imports any database code.
 */
import { createServer } from "node:http"
import { cpSync, mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { dirname, join, resolve } from "node:path"
import { fileURLToPath } from "node:url"
import { spawn } from "node:child_process"

const frontend = resolve(dirname(fileURLToPath(import.meta.url)), "../..")
const menu = JSON.parse(readFileSync(join(frontend, "tests/isolated/menu.json"), "utf8"))
const temporary = mkdtempSync(join(tmpdir(), "foodorder-us34-ui-"))
for (const name of ["app", "components", "lib", "public", "package.json", "tsconfig.json", "postcss.config.mjs", "next.config.mjs", "next-env.d.ts"]) {
  cpSync(join(frontend, name), join(temporary, name), { recursive: true })
}
symlinkSync(join(frontend, "node_modules"), join(temporary, "node_modules"), "dir")
const fontMock = join(temporary, "font-mock.cjs")
writeFileSync(fontMock, `module.exports = new Proxy({}, {get: () => "@font-face {font-family: 'Plus Jakarta Sans'; src: local('Arial');}"});`)
const api = createServer((request, response) => {
  response.setHeader("Content-Type", "application/json")
  // Deliberately no mutations, even if a UI test forgets to intercept a request.
  if (request.method !== "GET") { response.writeHead(405); response.end('{}'); return }
  const path = new URL(request.url, "http://fixture.invalid").pathname
  if (path === "/api/dishes") { response.end(JSON.stringify(menu)); return }
  if (path === "/api/categories") { response.end(JSON.stringify([{id: 1, name: "Cơm", image_url: null}])); return }
  const dish = menu.find(row => path === `/api/dishes/${row.id}`)
  response.writeHead(dish ? 200 : 404)
  response.end(JSON.stringify(dish || {}))
})
await new Promise((resolve, reject) => { api.once("error", reject); api.listen(0, "127.0.0.1", resolve) })
const child = spawn(process.execPath, [join(frontend, "node_modules/next/dist/bin/next"), "dev", "--webpack", "--hostname", "127.0.0.1", "--port", "3104"], {
  cwd: temporary, stdio: "inherit", env: {
    ...process.env, FOODORDER_API_URL: `http://127.0.0.1:${api.address().port}`,
    NEXT_TELEMETRY_DISABLED: "1", NEXT_FONT_GOOGLE_MOCKED_RESPONSES: fontMock,
  },
})
let closing = false
const stop = () => { if (!closing) { closing = true; child.kill("SIGTERM") } }
process.on("SIGTERM", stop)
process.on("SIGINT", stop)
child.on("exit", code => {
  api.close()
  rmSync(temporary, { recursive: true, force: true }) // Only our mkdtemp copy.
  process.exit(closing ? 0 : code || 1)
})
