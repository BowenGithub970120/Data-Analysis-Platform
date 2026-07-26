import { test, expect } from '@playwright/test'

/**
 * 爬虫管理页面冒烟测试
 *
 * 验证 /system/crawler-console 路由可访问且页面关键元素存在。
 * 对应组件：/system/crawler-console/index.vue
 */
test('爬虫管理页面可访问', async ({ page }) => {
  await page.goto('/system/crawler-console')
  await page.waitForLoadState('networkidle')
  await expect(page.locator('.art-full-height, #app')).toBeVisible({
    timeout: 15000
  })
})

test('爬虫管理页面 URL 正确', async ({ page }) => {
  await page.goto('/system/crawler-console')
  await page.waitForLoadState('networkidle')
  await expect(page).toHaveURL(/system\/crawler-console/)
})

test('爬虫管理页面有内容', async ({ page }) => {
  await page.goto('/system/crawler-console')
  await page.waitForLoadState('networkidle')
  await expect(page.locator('#app')).not.toBeEmpty({ timeout: 15000 })
})
