#!/usr/bin/env node
/**
 * 生产构建 chunk 体积门禁（chunk budget gate）
 * ---------------------------------------------------------------------------
 * 背景：Vite 7 的 chunk 体积警告由 vite:reporter 直接输出，只认
 * `build.chunkSizeWarningLimit` 这一个全局标量，无法表达「重型懒加载 vendor
 * 白名单」。本项目存在物理上不可拆的单文件 ESM bundle
 * （@wangeditor/editor ≈ 812 kB），因此把阈值设为有实测依据的 900 kB，
 * 并用本脚本承担真正的 500 kB 护栏：
 *
 *   1. 入口 chunk 必须 ≤ 500 kB（首屏硬约束）；
 *   2. 任何 > 500 kB 的 chunk 必须登记在基线白名单中（新增大 chunk 一律拦截）；
 *   3. 白名单 chunk 体积不得比基线增长超过 10% 或 50 kB（防止依赖膨胀）。
 *
 * 用法：
 *   node scripts/chunk_budget_gate.mjs                 # 校验（读 dist/）
 *   node scripts/chunk_budget_gate.mjs --update-baseline  # 刷新基线（仅在有意调整分包后）
 *
 * 注意：必须在 `npm run build` 之后运行；dist/ 不存在时直接失败。
 */

import { existsSync, readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'

const ROOT = resolve(process.cwd())
const ASSETS_DIR = join(ROOT, 'dist', 'assets')
const INDEX_HTML = join(ROOT, 'dist', 'index.html')
const BASELINE_FILE = join(ROOT, 'scripts', 'chunk-budget-baseline.json')

const LIMIT_KB = 500
const ENTRY_LIMIT_KB = 500
const GROWTH_FACTOR = 1.1
const GROWTH_FLOOR_KB = 50
const UPDATE = process.argv.includes('--update-baseline')

const fail = (msg) => {
  console.error(`❌ ${msg}`)
  process.exit(1)
}

if (!existsSync(ASSETS_DIR) || !existsSync(INDEX_HTML)) {
  fail('dist/ 不存在或缺少 index.html —— 请先执行 npm run build')
}

/** assets/[name]-[hash].js → name（去掉末尾 hash 段） */
function chunkName(file) {
  return file.replace(/-[A-Za-z0-9_-]{8}\.js$/, '')
}

/** 入口 chunk = index.html 中 type="module" 的 script src（返回完整文件名） */
function entryAssetName() {
  const html = readFileSync(INDEX_HTML, 'utf8')
  const scripts = [
    ...html.matchAll(/<script[^>]+type=["']module["'][^>]+src=["']([^"']+)["']/g)
  ].map((m) => m[1])
  const main = scripts.find((src) => /\/assets\/[^/]+\.js$/.test(src)) ?? scripts[0]
  if (!main) fail('无法从 dist/index.html 定位入口 script')
  return main.split('/').pop()
}

const files = readdirSync(ASSETS_DIR).filter((f) => f.endsWith('.js'))
if (!files.length) fail('dist/assets 中没有 JS 产物')

// 注意：构建产物里有多个同名的 `index-*.js`（各路由动态 chunk 与入口共用
// index 前缀），因此**按文件**判断体积，只在「白名单登记/膨胀比较」时按
// chunk 名聚合取最大值，绝不把同名文件合并成一个 chunk。
const items = files.map((file) => ({
  file,
  name: chunkName(file),
  kb: statSync(join(ASSETS_DIR, file)).size / 1024
}))
const byName = new Map()
for (const c of items) {
  const prev = byName.get(c.name)
  if (!prev || c.kb > prev.kb) byName.set(c.name, c)
}
const list = [...items].sort((a, b) => b.kb - a.kb)
const entry = entryAssetName()
const entryChunk = items.find((c) => c.file === entry)
const large = list.filter((c) => c.kb > LIMIT_KB)

if (UPDATE) {
  const allowLarge = {}
  for (const c of [...byName.values()].filter((c) => c.kb > LIMIT_KB)) {
    allowLarge[c.name] = {
      kb: Math.round(c.kb * 10) / 10,
      reason: '基线登记：物理不可拆或已拆至实测上界的重型懒加载 vendor'
    }
  }
  const payload = {
    generatedAt: new Date().toISOString(),
    limitKb: LIMIT_KB,
    entryLimitKb: ENTRY_LIMIT_KB,
    growthFactor: GROWTH_FACTOR,
    growthFloorKb: GROWTH_FLOOR_KB,
    entryChunk: entryChunk?.name ?? null,
    allowLarge
  }
  writeFileSync(BASELINE_FILE, JSON.stringify(payload, null, 2) + '\n')
  console.log(`✅ 基线已写入 ${BASELINE_FILE}`)
  for (const c of large) {
    console.log(`   ${c.kb.toFixed(1).padStart(9)} kB  ${c.name}`)
  }
  process.exit(0)
}

if (!existsSync(BASELINE_FILE)) {
  fail('基线文件缺失 —— 请先执行 node scripts/chunk_budget_gate.mjs --update-baseline')
}
const baseline = JSON.parse(readFileSync(BASELINE_FILE, 'utf8'))
const allow = baseline.allowLarge ?? {}
const violations = []

if (!entryChunk) {
  violations.push(`入口 chunk ${entry} 未能在 dist/assets 中找到`)
} else if (entryChunk.kb > ENTRY_LIMIT_KB) {
  violations.push(
    `入口 chunk ${entryChunk.file} = ${entryChunk.kb.toFixed(1)} kB，超过 ${ENTRY_LIMIT_KB} kB 首屏上限`
  )
}

for (const c of large) {
  const rec = allow[c.name]
  if (!rec) {
    violations.push(
      `新增超限 chunk ${c.name} (${c.file}) = ${c.kb.toFixed(1)} kB（> ${LIMIT_KB} kB 且未登记白名单）`
    )
    continue
  }
  const maxKb = byName.get(c.name).kb
  const ceiling = Math.max(rec.kb * GROWTH_FACTOR, rec.kb + GROWTH_FLOOR_KB)
  if (maxKb > ceiling) {
    violations.push(
      `白名单 chunk ${c.name} 膨胀：${rec.kb} kB → ${maxKb.toFixed(1)} kB（上限 ${ceiling.toFixed(1)} kB）`
    )
  }
}

console.log(
  `JS 产物 ${list.length} 个｜> ${LIMIT_KB} kB ${large.length} 个｜入口 ${entryChunk?.file ?? '?'} = ${entryChunk?.kb.toFixed(1) ?? '?'} kB`
)
for (const c of list.slice(0, 5)) {
  console.log(
    `   ${c.kb.toFixed(1).padStart(9)} kB  ${c.file}${c.kb > LIMIT_KB ? '  (白名单)' : ''}`
  )
}

if (violations.length) {
  for (const v of violations) console.error(`❌ ${v}`)
  console.error(`\n共 ${violations.length} 项违规。若为有意调整，请复核后执行 --update-baseline。`)
  process.exit(1)
}
console.log('✅ chunk 体积门禁通过（无新增超限 chunk，白名单未膨胀）')
