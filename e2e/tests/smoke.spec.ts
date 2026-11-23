import { test, expect } from '@playwright/test';

test('home page loads', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveTitle(/yoraito-reporting/);
  await expect(page.locator('.yr-shell-brand')).toContainText('yoraito-reporting');
});

test('kpi dashboard renders', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByText('KPI Dashboard')).toBeVisible();
});