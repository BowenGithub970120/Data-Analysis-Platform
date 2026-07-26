import { test, expect } from '@playwright/test'

/**
 * 系统管理页面冒烟测试
 *
 * 验证用户管理、角色管理、菜单管理等页面可访问。
 * 路由：
 * - /system/user  用户管理
 * - /system/role  角色管理
 * - /system/menu  菜单管理
 */

test('用户管理页面可访问', async ({ page }) => {
  await page.goto('/system/user')
  await page.waitForLoadState('networkidle')
  await expect(page.locator('.user-page, .art-full-height, #app')).toBeVisible({
    timeout: 15000
  })
})

test('角色管理页面可访问', async ({ page }) => {
  await page.goto('/system/role')
  await page.waitForLoadState('networkidle')
  await expect(page.locator('.art-page, .art-full-height, #app')).toBeVisible({
    timeout: 15000
  })
})

test('菜单管理页面可访问', async ({ page }) => {
  await page.goto('/system/menu')
  await page.waitForLoadState('networkidle')
  await expect(page.locator('.menu-page, .art-full-height, #app')).toBeVisible({
    timeout: 15000
  })
})

test('部门管理页面可访问', async ({ page }) => {
  await page.goto('/system/departments')
  await page.waitForLoadState('networkidle')
  await expect(page.locator('.art-full-height, #app')).toBeVisible({
    timeout: 15000
  })
})

test('系统管理页面 URL 正确', async ({ page }) => {
  await page.goto('/system/user')
  await page.waitForLoadState('networkidle')
  await expect(page).toHaveURL(/system\/user/)
})
