import { test, expect } from '@playwright/test'

test('monitor page loads', async ({ page }) => {
  await page.goto('/monitor')
  await page.waitForLoadState('networkidle')
  await expect(page.locator('.page-content, .art-full-height, .monitor-page')).toBeVisible()
})
