/**
 * 静态部署下的 API origin 解析（零依赖层）
 * ------------------------------------
 * 本地开发 VITE_API_URL 为空，同源 /api/* 走 Vite 代理；
 * 静态部署（如 GitHub Pages）按以下优先级解析公网后端 origin：
 *   1. localStorage['art_api_origin'] — 浏览器应急覆写（一行命令切换隧道，无需重新部署）
 *   2. <meta name="art-api-origin">   — 部署时只改 index.html，无需重新构建 bundle
 *   3. VITE_API_URL                   — 构建期兜底（兼容旧构建）
 * 独立成零依赖模块，供 authFetch、日志健康检查、埋点等统一复用，避免循环依赖。
 */

const ORIGIN_STORAGE_KEY = 'art_api_origin'

function normalizeOrigin(raw: unknown): string {
  if (typeof raw !== 'string') return ''
  const value = raw.trim().replace(/\/+$/, '')
  // 过滤 Vite 未替换的 %VITE_API_URL% 占位符及非法值
  if (!value || value.startsWith('%') || !/^https?:\/\//i.test(value)) return ''
  return value
}

/** 当前生效的 API origin（`''` 表示同源 /api） */
export function getApiOrigin(): string {
  if (typeof window !== 'undefined') {
    try {
      const override = normalizeOrigin(window.localStorage?.getItem(ORIGIN_STORAGE_KEY))
      if (override) return override
    } catch {
      // 隐私模式可能禁用 localStorage
    }
  }
  if (typeof document !== 'undefined') {
    const meta = normalizeOrigin(
      document.querySelector('meta[name="art-api-origin"]')?.getAttribute('content')
    )
    if (meta) return meta
  }
  if (typeof import.meta !== 'undefined') {
    return normalizeOrigin(import.meta.env?.VITE_API_URL)
  }
  return ''
}

/** 将同源 /api/* 重写到运行时解析出的公网后端 origin */
export function resolveApiUrl(url: string): string {
  const origin = getApiOrigin()
  if (!origin || !url.startsWith('/api/')) return url
  return `${origin}${url}`
}
