/**
 * R6 回归锁：路由 component 必须用字符串路径，菜单同步不得写空串
 *
 * 背景（2026-11-11）：
 *   量化模块有 4 个路由写成函数式 component（`() => import('@/views/...')`）。
 *   生产构建后 Vite 把它编译成
 *     `() => __vitePreload(() => import("./index-XXXX.js"), __vite__mapDeps([...]))`
 *   源码路径 `@/views/...` 已被 hash 化 chunk 名替换，
 *   `normalizeRouteComponent()` 的正则 `/['"]@\/([^'"]+)['"]/` 匹配落空 → 返回 ''，
 *   同步到 sys_menu 时 component 写成空串 → rbac 模式下被 MenuProcessor 过滤成幽灵菜单。
 *
 * 本文件锁死：
 *   1) 路由模块一律使用字符串 component
 *   2) 同步链路遇到无法解析的函数式 component 时跳过该条，而不是写空串
 */
import { describe, it, expect } from 'vitest'
import { readFileSync, readdirSync } from 'node:fs'
import { resolve } from 'node:path'

const read = (relPath: string): string => readFileSync(resolve(process.cwd(), relPath), 'utf8')

const MODULES_DIR = resolve(process.cwd(), 'src/router/modules')

describe('R6 回归锁 — 路由 component 必须是字符串路径', () => {
  const moduleFiles = readdirSync(MODULES_DIR).filter((f) => f.endsWith('.ts'))

  it('src/router/modules 下存在待检文件', () => {
    expect(moduleFiles.length).toBeGreaterThan(0)
  })

  it.each(moduleFiles)('src/router/modules/%s 不得使用函数式 component', (file) => {
    const src = readFileSync(resolve(MODULES_DIR, file), 'utf8')
    const functionStyle = src.match(/component:\s*(async\s*)?(\(\)|function)/g) || []
    expect(functionStyle).toEqual([])
  })

  it('量化模块 4 个原函数式路由已改为字符串路径', () => {
    const src = read('src/router/modules/quant-analysis.ts')
    for (const p of [
      '/quant-analysis/dashboard/index',
      '/quant-analysis/data-center/index',
      '/quant-analysis/performance/index',
      '/quant-analysis/trading/index'
    ]) {
      expect(src).toContain(`component: '${p}'`)
    }
  })
})

describe('R6 回归锁 — 菜单同步不得写空 component', () => {
  const src = read('src/api/system/system-manage-menus.ts')

  it('normalizeRouteComponent 对无法解析的函数式 component 有显式告警', () => {
    expect(src).toMatch(/logger\.warn\(/)
    expect(src).toMatch(/函数式 component/)
  })

  it('buildFrontendMenuList 对无法解析的叶子菜单整条跳过', () => {
    // 跳过分支必须存在，且不能退化成「写空串」
    expect(src).toMatch(/unresolvableFunctionComponent/)
    expect(src).toMatch(/if\s*\(unresolvableFunctionComponent\s*&&\s*!hasChildren\)\s*\{\s*return/)
  })

  it('upsert 前仍保留 component 兜底为空串的防御（不改 DB schema 语义）', () => {
    expect(src).toMatch(/component:\s*row\.component\s*\?\?\s*''/)
  })
})
