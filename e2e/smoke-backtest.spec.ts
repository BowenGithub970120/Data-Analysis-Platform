import { test, expect } from '@playwright/test'

test('backtest page loads', async ({ page }) => {
  await page.goto('/backtest')
  await page.waitForLoadState('networkidle')
  await expect(page.locator('.page-content, .art-full-height, .backtest-page')).toBeVisible()
})
