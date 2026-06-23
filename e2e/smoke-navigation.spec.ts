import { test, expect } from '@playwright/test'

test('sidebar navigation exists', async ({ page }) => {
  await page.goto('/')
  await page.waitForLoadState('networkidle')
  const sidebar = page.locator('.sidebar, .el-menu, nav, .layout-sidebar')
  await expect(sidebar).toBeVisible({ timeout: 10000 })
})
