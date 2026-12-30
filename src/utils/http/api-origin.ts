/**
 * 静态部署下的 API origin 解析（零依赖层）
 * ------------------------------------
 * 本地开发 VITE_API_URL 为空，同源 /api/* 走 Vite 代理；
 * 静态部署（如 GitHub Pages）构建时注入 VITE_API_URL，把 /api/* 重写到公网后端。
 * 独立成零依赖模块，供 authFetch、日志健康检查、埋点等统一复用，避免循环依赖。
 */

const apiOrigin =
  typeof import.meta !== 'undefined'
    ? String(import.meta.env?.VITE_API_URL || '').replace(/\/+$/, '')
    : ''

/** 将同源 /api/* 重写到 VITE_API_URL 指向的公网后端 origin */
export function resolveApiUrl(url: string): string {
  if (!apiOrigin || !url.startsWith('/api/')) return url
  return `${apiOrigin}${url}`
}
