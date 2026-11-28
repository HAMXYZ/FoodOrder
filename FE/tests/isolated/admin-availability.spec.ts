import { test, expect } from '@playwright/test'
for (const mobile of [false,true]) test(`availability success and failure ${mobile?'mobile':'desktop'}`, async ({page}) => {
 if(mobile) await page.setViewportSize({width:390,height:844})
 const id='00000000-0000-4000-8000-000000000001'
 let available=true; let fail=false; let writes=0
 await page.route('**/api/**', async route => {
  const url=new URL(route.request().url())
  if(url.pathname===`/api/admin/dishes/${id}/availability`) {
   writes++
   if(fail) return route.fulfill({status:503,json:{detail:'fixture failure'}})
   available=route.request().postDataJSON().is_available
   return route.fulfill({json:{id,is_available:available}})
  }
  if(url.pathname==='/api/admin/dishes') return route.fulfill({json:[{id,name:'Món kiểm thử',is_available:available}]})
  throw new Error(`Unexpected API ${url.pathname}`)
 })
 await page.goto('/admin')
 await page.getByRole('button',{name:'Ngừng bán Món kiểm thử',exact:true}).click()
 await expect(page.getByText('Đã cập nhật Món kiểm thử.',{exact:true})).toBeVisible()
 await page.getByRole('button',{name:'Bật bán Món kiểm thử',exact:true}).click()
 await expect(page.getByText('Đang bán',{exact:true})).toBeVisible()
 fail=true
 await page.getByRole('button',{name:'Ngừng bán Món kiểm thử',exact:true}).click()
 await expect(page.getByRole('alert')).toBeVisible()
 await expect(page.getByText('Đang bán',{exact:true})).toBeVisible()
 await expect(page.getByText('Đã cập nhật Món kiểm thử.',{exact:true})).not.toBeVisible()
 expect(writes).toBe(3)
})
