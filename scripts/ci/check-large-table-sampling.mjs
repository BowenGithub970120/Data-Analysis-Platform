#!/usr/bin/env node
/**
 * check-large-table-sampling.mjs
 * CP3 T07 / AC-04 / 架构 §4.3
 * 4 大表（>1万行）必须走 sample* 函数，禁止 pageSize>=5000 的全量拉取
 */
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs'
import { join, extname } from 'node:path'
const ROOT = process.cwd()
const SRC = join(ROOT, 'src')
const API = join(SRC, 'api', 'market', 'cattle-global.ts')
const TABLES = ['nass_cattle_data', 'euro_meat_prod', 'mla_report6_indicators_by_saleyard', 'inac_weekly_dressing_dcp3_bdd']
const FUNCS = ['sampleUsaNassCattleData', 'sampleEuropeMeatProd', 'sampleAustraliaMlaSaleyard', 'sampleUruguayWeeklyDressing']
function walk(d, o = []) { for (const e of readdirSync(d)) {
  if (e === 'node_modules' || e === 'dist' || e.startsWith('.')) continue
  const p = join(d, e); const s = statSync(p)
  if (s.isDirectory()) walk(p, o); else if (['.ts', '.vue'].includes(extname(e))) o.push(p)
}; return o }
if (!existsSync(API)) { console.error('✗ API client 不存在'); process.exit(1) }
let fail = 0
const api = readFileSync(API, 'utf8')
for (const fn of FUNCS) {
  if (!api.includes(fn)) { console.error(`✗ sample 函数缺失: ${fn}`); fail = 1 }
  else console.log(`✓ sample 函数存在: ${fn}`)
}
const re = new RegExp(`getTableData\\s*\\([^)]*['"\`](${TABLES.join('|')})['"\`][^)]*pageSize\\s*[:=]\\s*([5-9]\\d{3}|\\d{5,})`, 'g')
for (const f of walk(SRC)) {
  if (f === API) continue
  const c = readFileSync(f, 'utf8'); re.lastIndex = 0
  let m; while ((m = re.exec(c))) {
    console.error(`✗ 大表 ${m[1]} pageSize=${m[2]}: ${f.replace(ROOT, '')}`); fail = 1
  }
}
if (fail) { console.error('── 大表采样卡口失败 ──'); process.exit(1) }
console.log('✓ 4 大表无 pageSize >= 5000 危险调用')
console.log('── 大表采样卡口全绿 ──')
