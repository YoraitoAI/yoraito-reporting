import { test, expect } from '@playwright/test';

test('home page loads', async ({ page }) => {
  await page.goto('/');
  await expect(page).toHaveTitle(/yoraito-reporting/);
  await expect(page.locator('#status')).toContainText('Status: ok');
});

test('kpi list renders', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('#kpis')).toContainText('KPIs');
});