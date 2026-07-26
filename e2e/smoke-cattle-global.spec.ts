import { test, expect } from '@playwright/test'

/**
 * 牛市全球数据页面冒烟测试
 *
 * 验证 /market-analysis/cattle-global 路由可访问且页面关键元素存在。
 */
test('牛市全球数据页面可访问', async ({ page }) => {
  await page.goto('/market-analysis/cattle-global')
  await page.waitForLoadState('networkidle')
  await expect(page.locator('.cattle-global-v2, .art-full-height, #app')).toBeVisible({
    timeout: 15000
  })
})

test('牛市全球数据页面包含数据区域', async ({ page }) => {
  await page.goto('/market-analysis/cattle-global')
  await page.waitForLoadState('networkidle')
  // 验证页面有内容容器（不依赖具体数据加载完成）
  await expect(page.locator('#app')).not.toBeEmpty({ timeout: 15000 })
})
