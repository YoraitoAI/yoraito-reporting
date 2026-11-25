import { test, expect } from '@playwright/test';
import path from 'path';

test('yoraito-reporting full demo', async ({ page }) => {
  test.setTimeout(900000);

  await page.goto('/');
  await page.waitForTimeout(10000);
  await expect(page).toHaveTitle(/yoraito-reporting/);
  await page.waitForTimeout(8000);

  // Upload input file
  const fileInput = page.locator('input[type="file"]');
  await fileInput.setInputFiles(path.resolve('fixtures/upload.json'));
  await page.waitForTimeout(8000);
  await expect(page.getByText('Ingested')).toBeVisible();
  await page.waitForTimeout(6000);

  // Generate MIS workbook
  await page.getByRole('button', { name: 'Generate MIS' }).click();
  await page.waitForTimeout(8000);
  await page.waitForTimeout(6000);

  // Generate Board Pack PDF
  await page.getByRole('button', { name: 'Generate Board Pack' }).click();
  await page.waitForTimeout(8000);
  await page.waitForTimeout(6000);

  // Drill-down on first KPI
  const firstRow = page.locator('.yr-grid tbody tr').first();
  await firstRow.click();
  await page.waitForTimeout(12000);
  await expect(page.getByText('Drill-down:')).toBeVisible();
  await page.waitForTimeout(8000);
  await page.getByRole('button', { name: 'Close' }).click();
  await page.waitForTimeout(6000);

  // Reports tab
  await page.getByRole('button', { name: 'Reports' }).click();
  await page.waitForTimeout(6000);
  await page.getByRole('button', { name: 'Trend Analysis' }).click();
  await page.waitForTimeout(10000);
  await page.getByRole('button', { name: 'Comparison' }).click();
  await page.waitForTimeout(10000);
  await page.getByRole('button', { name: 'Forecast' }).click();
  await page.waitForTimeout(10000);
  await page.getByRole('button', { name: 'P&L Statement' }).click();
  await page.waitForTimeout(10000);

  // AI tab
  await page.getByRole('button', { name: 'AI' }).click();
  await page.waitForTimeout(6000);
  await page.getByRole('button', { name: 'AI Commentary' }).click();
  await page.waitForTimeout(12000);
  await page.locator('input[placeholder="Ask a question..."]').fill('how many trial balance rows?');
  await page.waitForTimeout(3000);
  await page.getByRole('button', { name: 'AI Query' }).click();
  await page.waitForTimeout(12000);

  // Back to dashboard
  await page.getByRole('button', { name: 'Dashboard' }).click();
  await page.waitForTimeout(10000);
});