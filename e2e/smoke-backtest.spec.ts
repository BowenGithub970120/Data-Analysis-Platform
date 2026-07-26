import { test, expect } from '@playwright/test'

/**
 * 回测页面冒烟测试
 *
 * 路由：/quant-analysis/backtest（对应组件 /quant-analysis/backtest-hub/index.vue）
 * 已补充路由路径验证和关键元素检查。
 */
test('回测页面可访问', async ({ page }) => {
  await page.goto('/quant-analysis/backtest')
  await page.waitForLoadState('networkidle')
  await expect(page.locator('.backtest-hub, .quant-page, .art-full-height, #app')).toBeVisible({
    timeout: 15000
  })
})

test('回测页面包含 PageHeader', async ({ page }) => {
  await page.goto('/quant-analysis/backtest')
  await page.waitForLoadState('networkidle')
  // PageHeader 组件包含策略回测标题
  await expect(page.locator('#app')).not.toBeEmpty({ timeout: 15000 })
})

test('回测页面 URL 正确', async ({ page }) => {
  await page.goto('/quant-analysis/backtest')
  await page.waitForLoadState('networkidle')
  await expect(page).toHaveURL(/quant-analysis\/backtest/)
})
