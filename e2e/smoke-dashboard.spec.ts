import { test, expect } from '@playwright/test'

test('dashboard renders', async ({ page }) => {
  await page.goto('/')
  await page.waitForLoadState('networkidle')
  await expect(page.locator('.layout-content, .app-main, #app')).toBeVisible()
})
