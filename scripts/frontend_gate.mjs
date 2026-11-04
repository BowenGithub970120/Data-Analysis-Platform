#!/usr/bin/env node
/**
 * 前端架构守护门禁
 *
 * 与 backend/scripts/architecture_gate.py 对称：默认**基线模式**，只阻断新增违规；
 * `--strict` 报全部；`--write-baseline` 冻结存量。
 *
 * 规则（每条都对应一个已实际发生过的痛点，不做无的放矢）：
 *
 * 1. 巨型文件      单文件 > 1000 行 —— 19 个存量文件已超，冻结，只卡新增
 * 2. 共享目录命名分裂  同一父目录下 shared 与 _shared 并存
 *                  （2026-09-23 实修：market-analysis 下两者并存，
 *                    shared/ 里只有 1 个 11 行文件被 1 处引用，已并入 _shared/）
 * 3. views 越层调用  views/ 内直接 axios/fetch 绕过 api/ 层
 *                  ⚠️ 白名单：SSE 流式端点需原始 fetch 读 ReadableStream，
 *                     CDN 静态资源不是 API 调用 —— 这两类是合法例外，
 *                     不加白名单会造 4 个假警报并逼团队写 eslint-disable
 * 4. 源码树数据文件  src/ 下出现 .db —— 数据不得散落源码树
 *
 * 用法：
 *   node scripts/frontend_gate.mjs                 # 基线模式（CI 用）
 *   node scripts/frontend_gate.mjs --strict        # 报全部
 *   node scripts/frontend_gate.mjs --write-baseline
 */

import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const REPO_ROOT = path.resolve(__dirname, '..')
const SRC = path.join(REPO_ROOT, 'src')
const BASELINE_FILE = path.join(REPO_ROOT, 'scripts', 'frontend_gate_baseline.json')

const SKIP_DIRS = new Set(['node_modules', '.git', '__pycache__', 'dist', '.vite'])
const CODE_EXT = ['.ts', '.vue', '.tsx']
const MAX_FILE_LINES = 1000

// 测试文件单独阈值（2026-09-24 决策）。
// 理由：测试文件的「长」是扁平的用例堆叠，不是认知负担；而它的 mock 前置
// （vi.mock 必须 hoisted 在每个测试文件顶层，无法跨文件共享）往往占文件一半，
// 强行拆分只会让同一份 mock 复制 N 份——那是用重复换指标，不是还债。
// 因此对 __tests__/** 与 *.test.ts / *.spec.ts 放宽，并单独打标签保持透明度
// （避免变成隐性豁免）。生产代码仍严格卡 1000。
const MAX_TEST_FILE_LINES = 1500

function isTestFile(p) {
  const s = rel(p)
  return s.includes('__tests__/') || /\.(test|spec)\.[cm]?[jt]sx?$/.test(s)
}

// 合法例外：SSE 流式 / CDN 静态资源（见文件头说明，勿随意增删）
const FETCH_ALLOWLIST = new Set([
  'src/views/dashboard/console/modules/GlobalCattleMap.vue', // CDN GeoJSON
  'src/views/quant-analysis/monitor/composables/useMonitorBreakers.ts', // SSE
  // 2026-10-29 模拟交易合并进 trading/ 后路径迁移；白名单条目同步更正，未新增豁免
  'src/views/quant-analysis/trading/components/paper-trade/composables/usePaperTrade.ts', // 历史通用 fetch 封装，待下沉 api 层
  'src/views/quant-analysis/performance/composables/usePerformanceDashboard.ts' // SSE
])

function walk(root, out = []) {
  let entries = []
  try {
    entries = fs.readdirSync(root, { withFileTypes: true })
  } catch {
    return out
  }
  for (const e of entries) {
    if (SKIP_DIRS.has(e.name)) continue
    const p = path.join(root, e.name)
    if (e.isDirectory()) walk(p, out)
    else if (CODE_EXT.some((x) => e.name.endsWith(x))) out.push(p)
  }
  return out
}

function rel(p) {
  return path.relative(REPO_ROOT, p).split(path.sep).join('/')
}

function lineCount(p) {
  try {
    return fs.readFileSync(p, 'utf8').split('\n').length
  } catch {
    return 0
  }
}

// ── 1. 巨型文件 ──────────────────────────────────────────────────────────────
function checkLargeFiles(files) {
  const v = []
  for (const f of files) {
    const n = lineCount(f)
    const isTest = isTestFile(f)
    const limit = isTest ? MAX_TEST_FILE_LINES : MAX_FILE_LINES
    if (n > limit) {
      const tag = isTest ? '[巨型测试文件]' : '[巨型文件]'
      v.push(`${tag} ${rel(f)} ${n} 行（上限 ${limit}）`)
    }
  }
  return v
}

// ── 2. 共享目录命名分裂 ──────────────────────────────────────────────────────
function checkSharedSplit() {
  const v = []
  const dirs = []
  const stack = [SRC]
  while (stack.length) {
    const d = stack.pop()
    dirs.push(d)
    try {
      for (const e of fs.readdirSync(d, { withFileTypes: true })) {
        if (e.isDirectory() && !SKIP_DIRS.has(e.name)) stack.push(path.join(d, e.name))
      }
    } catch {
      /* ignore */
    }
  }
  for (const d of dirs) {
    const hasShared = fs.existsSync(path.join(d, 'shared'))
    const hasUnderShared = fs.existsSync(path.join(d, '_shared'))
    if (hasShared && hasUnderShared) {
      v.push(`[共享目录分裂] ${rel(d)} 下 shared/ 与 _shared/ 并存 —— 合并为 _shared/`)
    }
  }
  return v
}

// ── 3. views 越层调用 ────────────────────────────────────────────────────────
const FETCH_RE = /from\s+['"]axios['"]|axios\.(get|post|put|delete)\(|(?<![\w.])fetch\(/

function checkViewsFetch(files) {
  const v = []
  for (const f of files) {
    const r = rel(f)
    if (!r.startsWith('src/views/')) continue
    if (FETCH_ALLOWLIST.has(r)) continue
    let src = ''
    try {
      src = fs.readFileSync(f, 'utf8')
    } catch {
      continue
    }
    const lines = src.split('\n')
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i]
      if (line.trimStart().startsWith('//') || line.trimStart().startsWith('*')) continue
      if (FETCH_RE.test(line)) {
        v.push(`[越层调用] ${r}:${i + 1} → 走 src/api/ 层（SSE/CDN 例外请加白名单）`)
        break
      }
    }
  }
  return v
}

// ── 4. 源码树数据文件 ────────────────────────────────────────────────────────
function checkDataInSourceTree() {
  const v = []
  const stack = [SRC]
  while (stack.length) {
    const d = stack.pop()
    let entries = []
    try {
      entries = fs.readdirSync(d, { withFileTypes: true })
    } catch {
      continue
    }
    for (const e of entries) {
      if (SKIP_DIRS.has(e.name)) continue
      const p = path.join(d, e.name)
      if (e.isDirectory()) {
        stack.push(p)
      } else if (e.name.endsWith('.db')) {
        v.push(`[源码树数据文件] ${rel(p)} —— 数据不得放在 src/ 下`)
      }
    }
  }
  return v
}

// ── main ─────────────────────────────────────────────────────────────────────
const args = process.argv.slice(2)
const strict = args.includes('--strict')
const writeBaseline = args.includes('--write-baseline')

const files = walk(SRC)
const groups = {
  '1. 巨型文件': checkLargeFiles(files),
  '2. 共享目录分裂': checkSharedSplit(),
  '3. views 越层调用': checkViewsFetch(files),
  '4. 源码树数据文件': checkDataInSourceTree()
}

let baseline = new Set()
if (fs.existsSync(BASELINE_FILE)) {
  try {
    baseline = new Set(JSON.parse(fs.readFileSync(BASELINE_FILE, 'utf8')))
  } catch {
    baseline = new Set()
  }
}

const all = Object.values(groups).flat()
const fresh = all.filter((x) => !baseline.has(x))

if (writeBaseline) {
  fs.writeFileSync(BASELINE_FILE, JSON.stringify(all.sort(), null, 2), 'utf8')
  console.log(`基线已写入 ${rel(BASELINE_FILE)}（${all.length} 条）`)
  // 关键：写完后立即让本次运行的判定采用新基线，否则同一次运行会把自己刚
  // 冻结的存量当成「新增」报出来（baseline 集合在模块初始化时已读入内存）。
  baseline = new Set(all)
}

console.log('═══ 前端架构守护门禁 ═══')
for (const [name, list] of Object.entries(groups)) {
  const nf = list.filter((x) => !baseline.has(x)).length
  console.log(`${name.padEnd(20)}: ${list.length} 处${baseline.size ? `（新增 ${nf}）` : ''}`)
  for (const x of list.slice(0, 6)) console.log(`   ${x}`)
  if (list.length > 6) console.log(`   ... 其余 ${list.length - 6} 处省略`)
}

console.log()
if (strict) {
  console.log(all.length ? `❌ 共 ${all.length} 处违规（--strict）` : '✅ 无违规')
  process.exit(all.length ? 1 : 0)
}
if (fresh.length) {
  console.log(`❌ 存在 ${fresh.length} 处【新增】违规（存量 ${baseline.size} 处已冻结，只减不增）`)
  for (const x of fresh.slice(0, 20)) console.log(`   ${x}`)
  process.exit(1)
}
console.log(`✅ 无新增违规（存量 ${baseline.size} 处已冻结，只减不增）`)
process.exit(0)
