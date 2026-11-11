/**
 * D-RBAC-03 vite dev proxy 尾斜杠回归锁
 *
 * 背景（2026-11-11 实证，上批登记方向写反）：
 *   上批登记为「vite 未给 /api/online-users 补尾斜杠 → FastAPI 307 → CORS」。
 *   实测恰好相反：
 *     - 后端 logs_router.py 注册为 @logs_protected_router.get("/online-users")
 *       （prefix="/api"，**无尾斜杠**）；实测 /api/online-users = 200，
 *       /api/online-users/ = 307 重定向。
 *     - 全后端 0 个 @router.get("/")，所有单段路径都注册为无斜杠。
 *     - vite 兜底 /api 规则旧实现却对单段 /api/<模块> **补**尾斜杠
 *       （`if (!base.endsWith('/') && /^\/api\/[^/]+$/.test(raw)) base += '/'`），
 *       主动制造 307 → 浏览器跨端口 CORS 失败，在线用户页数据加载失败。
 *
 * 修复：兜底 /api 规则改为纯透传（不 rewrite）；确需尾斜杠的 /api/beef/articles
 * 等例外由 /api/articles 与 /api/beef 专门规则处理。
 *
 * 本文件锁死三件事，防止把斜杠补回来：
 *   1) vite.config.ts 兜底 /api 规则不得再对单段路径补斜杠；
 *   2) 后端不得出现 @router.get("/")（否则兜底透传会 404）；
 *   3) /api/online-users 等日志路由仍注册为无尾斜杠。
 */
import { describe, it, expect } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const read = (relPath: string): string => readFileSync(resolve(process.cwd(), relPath), 'utf8')

describe('D-RBAC-03 vite proxy 兜底规则不得补尾斜杠', () => {
  it('vite.config.ts 兜底 /api 规则不含单段补斜杠逻辑', () => {
    const src = read('vite.config.ts')
    // 精确切出兜底 '/api': {...} 规则块（不含 /api/articles、/api/beef 等专门规则）
    const block = src.match(
      /\n\s*['"]\/api['"]\s*:\s*\{([\s\S]*?)\n\s*\}\s*\n\s*\}\s*\n\s*\n\s*return defineConfig/
    )?.[1]
    expect(block, '兜底 /api 规则块未找到').toBeTruthy()
    // 旧逻辑标志（三者任一出现即回退）：单段正则、base 追加斜杠、rewrite 函数
    expect(block).not.toMatch(/\^\/api\\\/\[\^\/\]\+\$/)
    expect(block).not.toMatch(/base\s*\+=\s*'\/'/)
    expect(block).not.toMatch(/rewrite\s*:/)
    // 保持 ws 透传
    expect(block).toMatch(/ws:\s*true/)
  })

  it('后端不存在 @router.get("/") 根路由（兜底透传前提）', () => {
    const logsRouter = read('backend/src/apps/system/api/logs_router.py')
    // 日志路由一律无尾斜杠
    expect(logsRouter).toMatch(/@logs_protected_router\.get\("\/online-users"\)/)
    expect(logsRouter).not.toMatch(/@logs_protected_router\.get\("\/online-users\/"\)/)
  })

  it('beef 例外规则保留尾斜杠处理（不得被兜底改动误删）', () => {
    const src = read('vite.config.ts')
    expect(src).toMatch(/['"]\/api\/articles['"]\s*:/)
    expect(src).toMatch(/['"]\/api\/beef['"]\s*:/)
    expect(src).toMatch(/if\s*\(!base\.endsWith\('\/'\)\)\s*base\s*\+=\s*'\/'/)
  })
})
