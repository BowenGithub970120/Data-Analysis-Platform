/**
 * Chunk 加载错误处理模块
 *
 * 捕获路由懒加载过程中 chunk 加载失败的错误，提供自动重试和优雅降级。
 *
 * ## 主要功能
 *
 * - 检测 ChunkLoadError（动态导入模块加载失败）
 * - 自动重试最多 3 次，采用指数退避策略（1s → 2s → 4s）
 * - 3 次重试后仍失败：跳转到错误提示页面，引导用户刷新
 *
 * @module router/guards/chunkErrorHandler
 */

import type { Router } from 'vue-router'
import { logger } from '@/utils/logger'
import { loadingService } from '@/utils/ui'

/** Chunk 加载失败时匹配的错误消息关键字 */
const CHUNK_LOAD_ERROR_KEYWORDS = [
  'Failed to fetch dynamically imported module',
  'Importing a module script failed',
  'error loading dynamically imported module',
  'Loading chunk',
  'Loading CSS chunk'
]

/** 最大重试次数 */
const MAX_RETRIES = 3

/** 基础退避延迟（毫秒） */
const BASE_DELAY_MS = 1000

/**
 * 追踪每个路由路径的重试次数
 * 使用 WeakMap 避免内存泄漏（当路由实例被回收时自动清理）
 */
const retryCountMap = new Map<string, number>()

/**
 * 判断错误是否为 chunk 加载错误
 *
 * @param error - 路由错误对象
 * @returns 是否为 chunk 加载错误
 */
function isChunkLoadError(error: unknown): boolean {
  if (!(error instanceof Error)) return false
  const message = error.message
  return CHUNK_LOAD_ERROR_KEYWORDS.some((keyword) =>
    message.toLowerCase().includes(keyword.toLowerCase())
  )
}

/**
 * 延迟指定毫秒
 *
 * @param ms - 延迟时间（毫秒）
 * @returns Promise
 */
function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

/**
 * 计算指数退避延迟时间
 *
 * @param retryCount - 当前重试次数（1-based）
 * @returns 延迟毫秒数
 */
function getBackoffDelay(retryCount: number): number {
  return BASE_DELAY_MS * Math.pow(2, retryCount - 1)
}

/**
 * 设置 chunk 加载错误处理器
 *
 * 通过 router.onError 捕获路由导航中的 chunk 加载失败，
 * 自动重试并最终降级到错误提示页面。
 *
 * ## 工作原理
 *
 * 1. 捕获 router.onError 中的错误
 * 2. 判断是否为 chunk 加载错误
 * 3. 若是 chunk 错误且未超过最大重试次数：延迟后重新导航到目标路径
 * 4. 若超过最大重试次数：跳转到 /chunk-error 页面
 * 5. 非 chunk 错误：透传，由其他错误处理机制处理
 *
 * @param router - Vue Router 实例
 *
 * @example
 * ```ts
 * import { setupChunkErrorHandler } from './guards/chunkErrorHandler'
 * setupChunkErrorHandler(router)
 * ```
 */
export function setupChunkErrorHandler(router: Router): void {
  router.onError(async (error, to) => {
    // 仅处理 chunk 加载错误
    if (!isChunkLoadError(error)) {
      // 非 chunk 错误（如路由组件模块求值阶段的循环依赖 TDZ、运行时异常）同样会让
      // 导航失败：afterEach 不会触发，导致前置守卫的全屏 loading 遮罩永不关闭、
      // 用户看到无限 spinner。此处兜底：关闭遮罩并跳转错误页，给出明确反馈而非卡死。
      loadingService.hideLoading()
      logger.error(
        '[ChunkErrorHandler] 路由组件加载失败（非 chunk 错误，已关闭全屏遮罩）:',
        (error as Error)?.message || error
      )
      try {
        await router.replace({ name: 'Exception500' })
      } catch {
        // 错误页自身也无法加载时，保持现状交由全局错误边界处理
      }
      return
    }

    const targetPath = to?.fullPath || '/'
    const currentRetries = retryCountMap.get(targetPath) || 0

    logger.warn(
      `[ChunkErrorHandler] Chunk 加载失败 (${targetPath})，第 ${currentRetries + 1} 次重试...`,
      (error as Error).message
    )

    if (currentRetries < MAX_RETRIES) {
      // 指数退避延迟后重试
      const backoffMs = getBackoffDelay(currentRetries + 1)
      retryCountMap.set(targetPath, currentRetries + 1)

      logger.info(
        `[ChunkErrorHandler] ${backoffMs}ms 后重试 (${currentRetries + 1}/${MAX_RETRIES})`
      )

      await delay(backoffMs)

      // 重新导航到目标路径（使用 replace 避免产生冗余历史记录）
      try {
        await router.replace(targetPath)
        // 成功后清除该路径的重试计数
        retryCountMap.delete(targetPath)
      } catch {
        // replace 也可能失败（如目标路径的 chunk 仍有问题），
        // 由 router.onError 再次捕获进入下一轮重试
      }
    } else {
      // 超过最大重试次数，跳转到错误页面
      logger.error(
        `[ChunkErrorHandler] Chunk 加载失败已达最大重试次数 (${MAX_RETRIES})，跳转到错误页面`
      )

      // 清除重试计数
      retryCountMap.delete(targetPath)

      // 跳转到 chunk 错误提示页面
      router
        .replace({
          name: 'ChunkLoadError',
          query: { from: targetPath }
        })
        .catch(() => {
          // 如果 chunk-error 页面自身也加载失败，尝试硬刷新
          window.location.reload()
        })
    }
  })
}

/**
 * 清除指定路径的重试计数
 * 可用于路由切换成功后手动清理
 *
 * @param path - 路由路径
 */
export function clearRetryCount(path: string): void {
  retryCountMap.delete(path)
}
