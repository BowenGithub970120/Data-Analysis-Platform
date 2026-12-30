import type { App } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import { staticRoutes } from './routes/staticRoutes'
import { configureNProgress } from '@/utils/router'
import { setupBeforeEachGuard } from './guards/beforeEach'
import { setupAfterEachGuard } from './guards/afterEach'
import { setupChunkErrorHandler } from './guards/chunkErrorHandler'
import { setupAnalyticsGuard } from './guards/analyticsGuard'

// 创建路由实例
export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: staticRoutes // 静态路由
})

// 初始化路由
export function initRouter(app: App<Element>): void {
  configureNProgress() // 顶部进度条
  setupChunkErrorHandler(router) // chunk 加载错误处理（需在 use 前注册）
  setupBeforeEachGuard(router) // 路由前置守卫
  setupAfterEachGuard(router) // 路由后置守卫
  setupAnalyticsGuard(router) // 路由级自动 PV 埋点
  app.use(router)
}

// 主页路径，登录后默认跳转 dashboard console
export const HOME_PAGE_PATH = '/dashboard/console'
