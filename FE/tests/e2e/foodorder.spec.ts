import { test, expect, type Page } from '@playwright/test';

const api = 'http://127.0.0.1:8001';
const password = '  QA-browser-2026  ';

async function login(page: Page, email: string, value = password, admin = false) {
  await page.goto(admin ? '/admin' : '/');
  await page.locator('.fo-header').getByRole('button', { name: admin ? 'Đăng nhập admin' : 'Đăng nhập', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Email', { exact: true }).fill(email);
  await dialog.getByLabel('Mật khẩu', { exact: true }).fill(value);
  await dialog.locator('form').getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Đăng xuất', exact: true })).toBeVisible();
  await expect(dialog).toHaveCount(0);
}

async function register(page: Page) {
  const email = `qa-${crypto.randomUUID()}@example.com`;
  await page.goto('/');
  await page.locator('.fo-header').getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: 'Đăng ký', exact: true }).click();
  await dialog.getByLabel('Họ tên', { exact: true }).fill('QA Browser Customer');
  await dialog.getByLabel('Số điện thoại', { exact: true }).fill('0901234567');
  await dialog.getByLabel('Email', { exact: true }).fill(email);
  await dialog.getByLabel('Mật khẩu', { exact: true }).fill(password);
  await dialog.getByLabel('Xác nhận mật khẩu', { exact: true }).fill(password);
  await dialog.getByRole('button', { name: 'Đăng ký tài khoản', exact: true }).click();
  await expect(dialog.getByRole('heading', { name: 'Đăng nhập', exact: true })).toBeVisible();
  await dialog.getByLabel('Email', { exact: true }).fill(email);
  await dialog.getByLabel('Mật khẩu', { exact: true }).fill(password);
  await dialog.locator('form').getByRole('button', { name: 'Đăng nhập', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Đăng xuất', exact: true })).toBeVisible();
  await expect(page.locator('.fo-rec-grid .fo-card')).toHaveCount(6);
  return email;
}

async function authHeaders(page: Page) {
  const token = await page.evaluate(() => localStorage.getItem('foodorder.session.v4'));
  return { Authorization: `Bearer ${token}` };
}

test('real browser commerce, admin, reviews, recommendations and logout', async ({ page, browser }, info) => {
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.message));
  const email = await register(page);
  const headers = await authHeaders(page);
  // Check that passwords retain spaces at both browser and API boundaries.
  const badLogin = await page.request.post(api + '/api/auth/login', { data: { email, password: password.trim() } });
  expect(badLogin.status()).toBe(401);
  expect((await page.request.get(api + '/api/admin/users', { headers })).status()).toBe(403);
  await page.goto('/admin');
  await expect(page.getByRole('heading', { name: 'Cần tài khoản quản trị viên' })).toBeVisible();
  await page.goto('/');
  await expect(page.locator('.fo-rec-grid .fo-card')).toHaveCount(6);
  const before = await (await page.request.get(api + '/api/recommendations', { headers })).json();
  const response = page.waitForResponse(r => r.url().includes('/api/recommendations') && r.status() === 200);
  await page.getByRole('button', { name: 'Làm mới gợi ý', exact: true }).click();
  const refreshed = await (await response).json();
  expect(refreshed.interaction_count).toBe(before.interaction_count);
  expect(refreshed.items.map((d: {id: string}) => d.id)).toEqual(before.items.map((d: {id: string}) => d.id));
  expect(new Set(refreshed.items.map((d: {id: string}) => d.id)).size).toBe(6);
  await expect(page.locator('.fo-success').first()).toContainText('Đã làm mới gợi ý');
  await page.getByLabel('Tìm món theo tên').fill('zzzz-no-such-dish');
  await expect(page.getByRole('heading', { name: 'Không tìm thấy món phù hợp' })).toBeVisible();
  await page.getByLabel('Tìm món theo tên').fill('pho');
  await expect(page.locator('#thuc-don .fo-card').first()).toBeVisible();
  await page.getByLabel('Lọc ngân sách').selectOption('50000');
  await page.getByLabel('Lọc nguyên liệu chính').selectOption('Gà');
  await expect(page.locator('#thuc-don .fo-card')).toHaveCount(1);
  await page.locator('#thuc-don .fo-photo').first().click();
  await expect(page.getByRole('dialog').getByRole('heading', { name: 'Chi tiết món ăn' })).toBeVisible();
  await page.getByRole('dialog').getByLabel('Số lượng', { exact: true }).fill('0');
  await expect(page.getByRole('button', { name: /^Thêm giỏ/ })).toBeDisabled();
  await page.getByRole('dialog').getByLabel('Số lượng', { exact: true }).fill('2');
  await page.getByRole('button', { name: /^Thêm giỏ/ }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.getByRole('button', { name: /^Giỏ hàng/ }).click();
  const paymentMethod = page.getByRole('combobox', { name: 'Phương thức thanh toán', exact: true });
  await expect(paymentMethod).toHaveValue('COD');
  await expect(paymentMethod.getByRole('option', { name: /^VNPay/ })).toBeDisabled();
  await expect(paymentMethod.getByRole('option', { name: /^MoMo/ })).toBeDisabled();
  await page.getByLabel('Địa chỉ giao hàng', { exact: true }).fill('12 Đường Kiểm Thử, Hà Nội');
  await page.getByRole('button', { name: 'Kiểm tra thông tin đặt hàng', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Xác nhận đơn hàng', exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Xác nhận đặt hàng', exact: true }).click();
  const orderDialog = page.getByRole('dialog');
  await expect(orderDialog.locator('.fo-status')).toHaveText('Chờ xác nhận');
  await expect(orderDialog).toContainText('Phương thức: Tiền mặt khi nhận hàng');
  await expect(orderDialog).toContainText('Trạng thái thanh toán: Chưa thanh toán');
  const orders = await (await page.request.get(api + '/api/orders', { headers })).json();
  expect(orders).toHaveLength(1);
  const order = orders[0];
  expect(order.items[0].quantity).toBe(2);
  expect((await (await page.request.get(api + '/api/cart', { headers })).json()).items).toEqual([]);
  const adminContext = await browser.newContext({ viewport: page.viewportSize()! });
  const adminPage = await adminContext.newPage();
  await login(adminPage, 'qa-admin@example.com', 'QA-browser-2026', true);
  await adminPage.getByRole('button', { name: 'Đơn hàng', exact: true }).click();
  const row = adminPage.getByRole('row').filter({ hasText: order.order_code });
  await row.getByRole('button', { name: 'Xem đơn', exact: true }).click();
  expect(await adminPage.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
  await adminPage.getByRole('button', { name: 'Xác nhận và chế biến', exact: true }).click();
  await expect(adminPage.getByRole('dialog').locator('.fo-status')).toHaveText('Đang chế biến');
  await adminPage.getByRole('button', { name: 'Hoàn thành · Đã thu tiền COD', exact: true }).click();
  await expect(adminPage.getByRole('dialog').locator('.fo-status')).toHaveText('Hoàn thành');
  expect((await (await page.request.get(api + '/api/orders/' + order.id, { headers })).json()).payment_status).toBe('paid');
  await adminPage.screenshot({ path: `../qa/evidence/${info.project.name}-admin.png`, scale: 'css' });
  await adminContext.close();
  await orderDialog.getByRole('button', { name: 'Đóng', exact: true }).click();
  await page.reload();
  await expect(page.locator('.fo-rec-grid .fo-card')).toHaveCount(6);
  // Header navigation is hidden on narrow screens; open history through profile when needed.
  const historyButton = page.getByRole('button', { name: 'Đơn của tôi', exact: true });
  if (await historyButton.isVisible()) await historyButton.click();
  else {
    await page.locator('.fo-account').getByRole('button', { name: /QA Browser Customer/ }).click();
    await page.getByRole('button', { name: /Đơn hàng của tôi|Đơn của tôi/ }).last().click();
  }
  await page.getByRole('dialog').getByRole('button').filter({ hasText: order.order_code }).click();
  await page.getByRole('dialog').getByLabel(/^Điểm /).selectOption('1');
  await page.getByRole('dialog').getByLabel('Nhận xét', { exact: true }).fill('QA đánh giá thật trong database kiểm thử');
  await page.getByRole('button', { name: 'Lưu đánh giá', exact: true }).click();
  await expect(page.getByRole('dialog').getByRole('status')).toContainText('Đã lưu đánh giá');
  const reviews = await (await page.request.get(api + '/api/dishes/' + order.items[0].dish_id + '/reviews')).json();
  expect(reviews.items.some((r: { stars: number, comment: string }) => r.stars === 1 && r.comment.includes('QA đánh giá'))).toBe(true);
  await page.getByRole('dialog').getByRole('button', { name: 'Đóng', exact: true }).click();
  await page.getByLabel('Tìm món theo tên').fill('');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: `../qa/evidence/${info.project.name}.png`, fullPage: true, scale: 'css' });
  const token = (await authHeaders(page)).Authorization;
  await page.getByRole('button', { name: 'Đăng xuất', exact: true }).click();
  await expect(page.locator('.fo-header').getByRole('button', { name: 'Đăng nhập', exact: true })).toBeVisible();
  expect((await page.request.get(api + '/api/users/me', { headers: { Authorization: token } })).status()).toBe(401);
  expect(errors).toEqual([]);
});

test('recommendation outage preserves authenticated cart and orders', async ({ page }) => {
  await register(page);
  await page.locator('#thuc-don .fo-add').first().click();
  await expect(page.locator('.fo-success').first()).toContainText('vào giỏ');
  await page.route('**/api/recommendations*', route => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ detail: 'QA recommendation outage' }) }));
  await page.reload();
  await expect(page.getByRole('alert').first()).toContainText('QA recommendation outage');
  await expect(page.getByRole('button', { name: 'Đăng xuất', exact: true })).toBeVisible();
  await expect(page.locator('.fo-cart-button b')).toHaveText('1');
  await page.unroute('**/api/recommendations*');
  await page.reload();
  await expect(page.locator('.fo-rec-grid .fo-card')).toHaveCount(6);
});

test('cart remains usable when admin removes selected options', async ({ page }) => {
  await register(page);
  const menu = await (await page.request.get(api + '/api/dishes')).json();
  const dish = menu.find((item: { customizable: boolean, is_available: boolean }) => item.customizable && item.is_available);
  const login = await (await page.request.post(api + '/api/admin/auth/login', {
    data: { email: 'qa-admin@example.com', password: 'QA-browser-2026' },
  })).json();
  const headers = { Authorization: `Bearer ${login.access_token}` };
  await page.getByLabel('Tìm món theo tên').fill(dish.name);
  await page.locator('#thuc-don').getByRole('button', { name: `Xem ${dish.name}`, exact: true }).click();
  await page.getByRole('dialog').getByRole('radio', { name: /^Lớn/ }).check();
  await page.getByRole('button', { name: /^Thêm giỏ/ }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  const payload = {
    name: dish.name, description: dish.description, base_price: dish.base_price,
    image_url: dish.image_url, category: dish.categories[0], is_available: dish.is_available,
    calories: dish.calories, spiciness_level: dish.spiciness_level,
    is_vegetarian: dish.is_vegetarian, main_ingredient: dish.main_ingredient,
    customizable: false,
  };
  expect((await page.request.put(api + '/api/admin/dishes/' + dish.id, { headers, data: payload })).status()).toBe(200);
  try {
    await page.reload();
    await expect(page.locator('.fo-cart-button b')).toHaveText('1');
    await page.getByRole('button', { name: 'Giỏ hàng', exact: true }).click();
    await expect(page.getByRole('dialog')).toContainText('Lựa chọn món đã thay đổi');
    await expect(page.getByRole('button', { name: 'Kiểm tra thông tin đặt hàng', exact: true })).toBeDisabled();
    await page.getByRole('dialog').getByRole('button', { name: 'Xóa', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Giỏ hàng đang trống' })).toBeVisible();
  } finally {
    expect((await page.request.put(api + '/api/admin/dishes/' + dish.id, {
      headers, data: { ...payload, customizable: true },
    })).status()).toBe(200);
  }
});
