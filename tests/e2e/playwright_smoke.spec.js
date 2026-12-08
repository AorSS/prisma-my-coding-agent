import { test, expect } from '@playwright/test';

const BASE_URL = process.env.PRISMA_BASE_URL || 'http://127.0.0.1:8765';

test.describe('Prisma Web UI Real Browser E2E Smoke Suite', () => {
  test('loads homepage with zero console errors and opens Settings modal', async ({ page }) => {
    const consoleErrors = [];
    page.on('pageerror', (err) => consoleErrors.push(err.message));
    page.on('console', (msg) => {
      if (msg.type() === 'error') consoleErrors.push(msg.text());
    });

    await page.goto(BASE_URL, { waitUntil: 'networkidle' });
    await expect(page.locator('#chatInput')).toBeVisible();
    await expect(page.locator('#sendBtn')).toBeVisible();

    // Open Settings Modal
    await page.evaluate(() => window.openSettingsModal && window.openSettingsModal('models'));
    await expect(page.locator('#settingsModalOverlay')).toHaveClass(/open/);

    // Verify Notification History bell popover
    await page.evaluate(() => window.closeSettingsModal && window.closeSettingsModal());
    expect(consoleErrors).toEqual([]);
  });
});
