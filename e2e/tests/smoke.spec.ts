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

test('drill-down panel opens on row click', async ({ page }) => {
  await page.goto('/');
  const firstRow = page.locator('.yr-grid tbody tr').first();
  await firstRow.click();
  await expect(page.getByText('Drill-down:')).toBeVisible();
});