import { defineConfig } from '@playwright/test'
const build = process.env.FOODORDER_ADMIN_TEST_BUILD
if (!build) throw new Error('Set FOODORDER_ADMIN_TEST_BUILD to an isolated production build without .env')
export default defineConfig({testDir:'./tests/isolated', testMatch:'admin-availability.spec.ts', workers:1,
 use:{baseURL:'http://127.0.0.1:3196', headless:true},
 webServer:{command:'node node_modules/next/dist/bin/next start --hostname 127.0.0.1 --port 3196',cwd:build,url:'http://127.0.0.1:3196/admin',reuseExistingServer:false,env:{NEXT_PUBLIC_API_URL:'http://127.0.0.1:1'}}})
