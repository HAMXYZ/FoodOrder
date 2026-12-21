import { test, expect } from '@playwright/test';

const api = 'http://127.0.0.1:8001';

test('online v2 learns verified opposite rewards and refresh reads published state', async ({ page }) => {
  await page.goto('/');
  await page.locator('.fo-header').getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: 'Đăng ký', exact: true }).click();
  await dialog.getByLabel('Họ tên', { exact: true }).fill('QA Online V2');
  await dialog.getByLabel('Số điện thoại', { exact: true }).fill('0901234567');
  const email = `online-${crypto.randomUUID()}@example.com`;
  await dialog.getByLabel('Email', { exact: true }).fill(email);
  await dialog.getByLabel('Mật khẩu', { exact: true }).fill('Online-test-2026');
  await dialog.getByLabel('Xác nhận mật khẩu', { exact: true }).fill('Online-test-2026');
  await dialog.getByRole('button', { name: 'Đăng ký tài khoản', exact: true }).click();
  await expect(dialog.getByRole('heading', { name: 'Đăng nhập', exact: true })).toBeVisible();
  await dialog.getByLabel('Email', { exact: true }).fill(email);
  await dialog.getByLabel('Mật khẩu', { exact: true }).fill('Online-test-2026');
  await dialog.locator('form').getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await expect(page.locator('.fo-rec-grid .fo-card')).toHaveCount(6);
  const token = await page.evaluate(() => localStorage.getItem('foodorder.session.v4'));
  const headers = { Authorization: `Bearer ${token}` };
  const admin = await (await page.request.post(api + '/api/admin/auth/login', {
    data: { email: 'qa-admin@example.com', password: 'QA-browser-2026' },
  })).json();
  const adminHeaders = { Authorization: `Bearer ${admin.access_token}` };
  const items: {id: string}[] = [];
  for (const category of ['com', 'do-uong']) {
    const result = await page.request.post(api + '/api/admin/dishes', { headers: adminHeaders, data: {
      name: `QA online ${category} ${crypto.randomUUID().slice(0, 6)}`, description: 'QA local catalog',
      category, base_price: 50000, image_url: '/images/com-tam.png',
    }});
    expect(result.status()).toBe(201);
    items.push(await result.json());
  }
  const initial = await (await page.request.get(api + '/api/recommendations?limit=50', { headers })).json();
  expect(initial.feature_schema).toBe('foodorder.personalized-catalog-v2');
  for (let index = 0; index < items.length; index++) {
    const item = items[index];
    const ranking = await (await page.request.get(api + '/api/recommendations?limit=50', { headers })).json();
    const decision = ranking.items.find((row: {id: string}) => row.id === item.id).decision_id;
    expect((await page.request.post(api + '/api/cart/items', { headers, data: {
      dish_id: item.id, decision_id: decision, request_key: crypto.randomUUID(),
    }})).ok()).toBe(true);
    const ordered = await page.request.post(api + '/api/orders', { headers, data: {
      recipient_name: 'QA Online V2', phone_number: '0901234567', delivery_address: '12 QA Local Test',
      request_key: crypto.randomUUID(), payment_method: 'COD',
    }});
    expect(ordered.status()).toBe(201);
    const order = await ordered.json();
    for (const status of ['preparing', 'completed']) {
      expect((await page.request.patch(api + `/api/admin/orders/${order.id}/status`, {
        headers: adminHeaders, data: { status, payment_received: status === 'completed' },
      })).ok()).toBe(true);
    }
    expect((await page.request.put(api + `/api/dishes/${item.id}/reviews`, { headers, data: {
      order_id: order.id, stars: index === 0 ? 5 : 1,
    }})).ok()).toBe(true);
  }
  await expect.poll(async () => {
    const ranking = await (await page.request.get(api + '/api/recommendations?limit=50', { headers })).json();
    if (ranking.model_generation <= initial.model_generation) return false;
    const first = ranking.items.find((row: {id: string}) => row.id === items[0].id);
    const second = ranking.items.find((row: {id: string}) => row.id === items[1].id);
    return first.score > second.score;
  }, { timeout: 10000 }).toBe(true);
  const read = page.waitForResponse(response => response.url().endsWith('/api/recommendations') && response.ok());
  await page.getByRole('button', { name: 'Làm mới gợi ý', exact: true }).click();
  const refreshed = await (await read).json();
  expect(refreshed.feature_schema).toBe('foodorder.personalized-catalog-v2');
  expect(refreshed.model_generation).toBeGreaterThan(initial.model_generation);
  expect(new Set(refreshed.items.map((row: {id: string}) => row.id)).size).toBe(refreshed.items.length);
  await expect(page.locator('.fo-success').first()).toContainText('Đã làm mới gợi ý');
});
