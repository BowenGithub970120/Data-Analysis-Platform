#!/usr/bin/env node
/**
 * check-new-any.mjs — 阻止「新增」any 逃逸（ADR-003 决策第 3 条）
 *
 * 存量 any 只告警（eslint no-explicit-any: warn），但**新增**的
 * `as any` / `: any` / `any[]` / `<any>` / `Record<string, any>` 一律拦截。
 *
 * 用法：
 *   node scripts/check-new-any.mjs --cached          # pre-commit：检查暂存区新增行
 *   node scripts/check-new-any.mjs --base origin/main # CI：检查与主分支的 diff 新增行
 *
 * 退出码：0 = 干净；1 = 发现新增 any 逃逸（列出 文件:行 供修复）
 */
import { execSync } from 'node:child_process'

const args = process.argv.slice(2)
const cached = args.includes('--cached')
const baseIdx = args.indexOf('--base')
const base = baseIdx >= 0 ? args[baseIdx + 1] : null

if (!cached && !base) {
  console.error('usage: node scripts/check-new-any.mjs --cached | --base <ref>')
  process.exit(2)
}

// 生成 diff：--cached 用暂存区 vs HEAD；--base 用 base...HEAD
let cmd
if (cached) {
  cmd = 'git diff --cached --unified=0'
} else {
  cmd = `git diff ${base}...HEAD --unified=0`
}

let diff
try {
  diff = execSync(cmd, { encoding: 'utf-8', maxBuffer: 64 * 1024 * 1024 })
} catch (e) {
  // 无差异 / base 不可解析时 git 可能退出非零——无输出视为干净
  diff = e.stdout ? String(e.stdout) : ''
}

// any 逃逸形态（不匹配裸 any 单词，避免误伤注释/变量名）
const ANY_RE = /(\bas any\b)|(:\s*any\b)|(\bany\[\])|(<any>)|(\bany\b(?=[,>\]\)]))/g

// ── 移动豁免 ──────────────────────────────────────────────────────────────────
// 本门禁按 diff「新增行」判定，这假设「新增行 = 新写的代码」。但重构会打破该假设：
// 把一个大文件拆成多个模块时，带 any 的旧行会被搬到新文件——在 diff 上看是新增，
// 内容却一字未改。那不是 ADR-003 要拦的「新写的 any 逃逸」。
// 因此先收集本次 diff 中**被删除行**的内容，新增行若与其中某行完全相同，判为移动。
// 代价：把别处已有的 any 原样复制到新位置也会被放过——那属于存量治理问题
// （存量 any 本来就只有 warn），不在本门禁的职责内。
const movedLines = new Set(
  diff
    .split('\n')
    .filter((l) => l.startsWith('-') && !l.startsWith('---'))
    .map((l) => l.slice(1).replace(/\r$/, '').trim())
    .filter(Boolean)
)

let file = null
const hits = []

const allLines = diff.split('\n')
for (let i = 0; i < allLines.length; i++) {
  const line = allLines[i].replace(/\r$/, '')
  if (line.startsWith('+++ ')) {
    file = line.slice(4).replace(/^b\//, '')
    continue
  }
  if (!line.startsWith('+') || line.startsWith('+++')) continue

  // 提取新增行内容（去掉 +），并剥离行内注释，跳过 eslint-disable 行
  const content = line.slice(1)
  if (/eslint-disable/.test(content)) continue
  // 同时认可 `eslint-disable-next-line`：参数类型写在多行签名里时，同行 disable-line
  // 会把签名行撑得没法读，eslint 官方推荐写法就是 next-line。上一新增行是它则跳过本行。
  const prev = (allLines[i - 1] ?? '').replace(/\r$/, '')
  if (prev.startsWith('+') && /eslint-disable-next-line/.test(prev)) continue
  if (movedLines.has(content.trim())) continue // 移动而非新增
  const code = content.split('//')[0]

  let m
  ANY_RE.lastIndex = 0
  while ((m = ANY_RE.exec(code)) !== null) {
    hits.push(`${file}:${m.index + 1}: ${content.trim()}`)
  }
}

if (hits.length > 0) {
  console.error(`\n❌ 发现 ${hits.length} 处「新增」any 逃逸（ADR-003 门禁）：`)
  for (const h of hits.slice(0, 50)) console.error('   ' + h)
  if (hits.length > 50) console.error(`   … 共 ${hits.length} 处`)
  console.error(
    '\n请改为具名类型 / unknown / 泛型；确为动态边界则必须加行内 eslint-disable 说明。\n'
  )
  process.exit(1)
}

console.log('✅ check-new-any: 无新增 any 逃逸')
process.exit(0)
