import { test, expect } from '@playwright/test'

/**
 * 宏观分析页面冒烟测试
 *
 * 验证 /market-analysis/macro-analysis 路由可访问且页面关键元素存在。
 * 对应组件：/market-analysis/macro-analysis/index.vue
 */
test('宏观分析页面可访问', async ({ page }) => {
  await page.goto('/market-analysis/macro-analysis')
  await page.waitForLoadState('networkidle')
  await expect(page.locator('.art-full-height, #app')).toBeVisible({
    timeout: 15000
  })
})

test('宏观分析页面 URL 正确', async ({ page }) => {
  await page.goto('/market-analysis/macro-analysis')
  await page.waitForLoadState('networkidle')
  await expect(page).toHaveURL(/market-analysis\/macro-analysis/)
})

test('宏观分析页面有内容', async ({ page }) => {
  await page.goto('/market-analysis/macro-analysis')
  await page.waitForLoadState('networkidle')
  await expect(page.locator('#app')).not.toBeEmpty({ timeout: 15000 })
})
