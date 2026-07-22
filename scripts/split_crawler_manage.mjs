/**
 * Split crawler-manage.ts (1670 lines) into 4 domain-specific files.
 *
 * Segments:
 * 1. crawler-core.ts     (lines 1-224, 351-467, 473-516) — types + core operations
 * 2. mooket-auth.ts      (lines 224-350) — Mooket authentication
 * 3. cattle-global-scripts.ts (lines 553-755, 807-1396) — Cattle Global script management
 * 4. cattle-global-ddd.ts (lines 1398-1670) — Cattle Global DDD API
 *
 * Original file becomes a barrel re-export.
 */

import { readFileSync, writeFileSync, mkdirSync, existsSync } from 'fs'
import { join, dirname } from 'path'

const SRC = 'C:/Users/Scarcity/Desktop/Data-analysis/src/api/system'
const file = join(SRC, 'crawler-manage.ts')

const original = readFileSync(file, 'utf-8')
const lines = original.split('\n')

console.log(`Total lines: ${lines.length}`)

// Backup original
const backupDir = 'C:/Users/Scarcity/Desktop/db_backup_2026-07-21/code_fix_crawler_manage'
if (!existsSync(backupDir)) mkdirSync(backupDir, { recursive: true })
writeFileSync(join(backupDir, 'crawler-manage.ts'), original, 'utf-8')
console.log('Backup saved.')

// ─── 1. crawler-core.ts ───
// Lines 1-224: imports + core types + fetchJSON + startCrawler
// Lines 351-467: stopCrawler through getAggregateCrawlerStats
// Lines 467-497: getCrawlerStats + createLogWebSocket (NO Cattle Global content)
const coreLines = [
  ...lines.slice(0, 224), // 1-224: imports through startCrawler
  '',
  '// ─── Core operations ───',
  '',
  ...lines.slice(350, 466), // 351-466: stopCrawler through getAggregateCrawlerStats (excludes line 467 getCrawlerStats)
  '',
  '// ─── WebSocket ───',
  '',
  ...lines.slice(466, 495) // 467-495: getCrawlerStats + createLogWebSocket (excludes line 496+ Cattle Global header)
]

// Add import for authFetch at top if not already there
const coreContent = coreLines.join('\n')
writeFileSync(join(SRC, 'crawler-core.ts'), coreContent, 'utf-8')
console.log(`crawler-core.ts: ${coreLines.length} lines`)

// ─── 2. mooket-auth.ts ───
// Lines 224-350: MooketAuthStatus through captureMooketAuthAfterScan
const mooketLines = [
  `import { authFetch } from '@/utils/http/auth-fetch';`,
  '',
  ...lines.slice(224, 350)
]
writeFileSync(join(SRC, 'mooket-auth.ts'), mooketLines.join('\n'), 'utf-8')
console.log(`mooket-auth.ts: ${mooketLines.length} lines`)

// ─── 3. cattle-global-scripts.ts ───
// Lines 499-552: Cattle Global header comment + SCRIPT_KEY_TO_SOURCE + AGGREGATE_SCRIPT_KEYS + helper functions
// Lines 553-755: startCattleGlobalScript through createCattleGlobalLogWebSocket
// Lines 755-1396: CattleGlobalScriptKey through CATTLE_GLOBAL_UNREACHABLE
const cgScriptsLines = [
  `import { authFetch } from '@/utils/http/auth-fetch';`,
  `import { getBalanceSheetStatus } from '@/api/market/global-balance';`,
  `import { startCGDDDFetchAll, startCGDDDFetch, stopCGDDDFetch, fetchCGDDDSources, fetchCGDDDSourceStatus, fetchCGDDDJSON } from './cattle-global-ddd';`,
  `import type { CrawlLogsResult, CrawlLogsClearResult, CGDDDWSMessage } from './cattle-global-ddd';`,
  `import { formatCrawlLogLine, CG_DDD_BASE } from './cattle-global-ddd';`,
  '',
  ...lines.slice(498, 552), // 499-552: header + SCRIPT_KEY_TO_SOURCE + helpers
  '',
  ...lines.slice(552, 755), // 553-755: startCattleGlobalScript through createCattleGlobalLogWebSocket
  '',
  ...lines.slice(754, 1396) // 755-1396: CattleGlobalScriptKey type through CATTLE_GLOBAL_UNREACHABLE
]
writeFileSync(join(SRC, 'cattle-global-scripts.ts'), cgScriptsLines.join('\n'), 'utf-8')
console.log(`cattle-global-scripts.ts: ${cgScriptsLines.length} lines`)

// ─── 4. cattle-global-ddd.ts ───
// Lines 1397-1670: CG_DDD_BASE through isCGDDDMode
// formatCrawlLogLine (line 1454 in original) needs to be exported for cattle-global-scripts.ts
let cgDddContent = [
  `import { authFetch } from '@/utils/http/auth-fetch';`,
  '',
  ...lines.slice(1396, 1670) // 1397-1670: CG_DDD_BASE through isCGDDDMode
].join('\n')

// Make formatCrawlLogLine and fetchCGDDDJSON exported (used by cattle-global-scripts.ts)
cgDddContent = cgDddContent.replace(
  'function formatCrawlLogLine',
  'export function formatCrawlLogLine'
)
cgDddContent = cgDddContent.replace(
  'async function fetchCGDDDJSON',
  'export async function fetchCGDDDJSON'
)
writeFileSync(join(SRC, 'cattle-global-ddd.ts'), cgDddContent, 'utf-8')
console.log(`cattle-global-ddd.ts: ${cgDddContent.split('\n').length} lines`)

// ─── Original file → barrel re-export ───
const barrel = `/**
 * 爬虫管理 API — Barrel re-export
 * 
 * 原 1670 行文件已按功能域拆分为 4 个子模块：
 * - crawler-core.ts          — 核心类型 + 通用爬虫操作
 * - mooket-auth.ts           — 牧集认证
 * - cattle-global-scripts.ts — Cattle Global 脚本管理
 * - cattle-global-ddd.ts     — Cattle Global DDD API
 * 
 * 外部 import 路径不变：import { ... } from '@/api/system/crawler-manage'
 */

export * from './crawler-core'
export * from './mooket-auth'
export * from './cattle-global-scripts'
export * from './cattle-global-ddd'
`

writeFileSync(file, barrel, 'utf-8')
console.log(`crawler-manage.ts: barrel re-export (${barrel.split('\n').length} lines)`)

console.log('\nDone. Verify with: npx vue-tsc --noEmit')
