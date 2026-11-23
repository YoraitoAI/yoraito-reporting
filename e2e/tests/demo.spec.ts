import { test, expect } from '@playwright/test';

test('yoraito-reporting full demo', async ({ page }) => {
  test.setTimeout(900000);

  await page.goto('/');
  await page.waitForTimeout(15000);
  await expect(page).toHaveTitle(/yoraito-reporting/);
  await expect(page.getByText('KPI Dashboard')).toBeVisible();
  await page.waitForTimeout(12000);

  await page.locator('.yr-grid').scrollIntoViewIfNeeded();
  await page.waitForTimeout(12000);

  const firstRow = page.locator('.yr-grid tbody tr').first();
  await firstRow.click();
  await page.waitForTimeout(15000);
  await expect(page.getByText('Drill-down:')).toBeVisible();
  await page.waitForTimeout(12000);

  await page.getByRole('button', { name: 'Close' }).click();
  await page.waitForTimeout(12000);

  const secondRow = page.locator('.yr-grid tbody tr').nth(2);
  await secondRow.click();
  await page.waitForTimeout(15000);
  await page.getByRole('button', { name: 'Close' }).click();
  await page.waitForTimeout(12000);

  await page.goto('/api/health');
  await page.waitForTimeout(12000);
  await page.goBack();
  await page.waitForTimeout(10000);

  await page.goto('/api/kpis');
  await page.waitForTimeout(15000);
  await page.goBack();
  await page.waitForTimeout(10000);

  await page.goto('/api/lineage/rev');
  await page.waitForTimeout(12000);
  await page.goBack();
  await page.waitForTimeout(10000);

  await page.goto('/');
  await page.waitForTimeout(15000);

  await page.locator('.yr-grid').scrollIntoViewIfNeeded();
  await page.waitForTimeout(12000);
});