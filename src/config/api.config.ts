/**
 * API 路径配置模块
 * 统一管理 API 路径前缀和同源代理配置
 *
 * 使用方式：
 *   import { API_PATHS } from '@/config/api.config'
 *   const url = API_PATHS.base + '/inventory'
 */

/** API 版本配置 */
export const API_CONFIG = {
  /** 当前 API 版本 */
  version: 'v1',

  /** API 基础路径 */
  get base() {
    return `/api/${this.version}`
  }
} as const

/**
 * 同源代理路径
 * 所有 /api/* 请求走 Vite 同源代理 → Python 后端（不经过 Supabase）
 *
 * Vite proxy 规则（vite.config.ts）全部 target pythonApiTarget:
 *   保护: /api/python/api/v1/*, /api/python/v1/*
 *   Python: /api/python/api, /api/python
 *   rewrite: /api/articles, /api/backtrader
 *   透传: /api/v1 (覆盖所有 DDD 模块)
 *   兜底: /api (→ /api/v1/)
 */
export const PROXY_PATHS = ['/api'] as const

/**
 * API 路径工具函数
 */
export const API_PATHS = {
  /** API 基础路径 */
  get base() {
    return API_CONFIG.base
  },

  /**
   * 判断是否应该使用同源代理
   * @param url - 请求 URL
   */
  shouldUseProxy(url: string): boolean {
    return PROXY_PATHS.some((path) => url.startsWith(path))
  },

  /**
   * 构建完整的 API URL
   * @param path - API 路径（不含 base）
   */
  buildUrl(path: string): string {
    return `${this.base}${path}`
  }
} as const

export default API_PATHS
