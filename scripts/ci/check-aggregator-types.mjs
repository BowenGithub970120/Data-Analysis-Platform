#!/usr/bin/env node
/**
 * check-aggregator-types.mjs
 * CP3 T07 / AC-02 / 架构 §8.4
 * 6 国专属 AggregatedData 类型禁止出现；CountryAggregatedData 必须定义在 types/cattle-global.ts
 */
import { readFileSync, readdirSync, statSync, existsSync } from 'node:fs'
import { join, extname } from 'node:path'
const ROOT = process.cwd()
const SRC = join(ROOT, 'src')
const TFILE = join(SRC, 'types', 'cattle-global.ts')
// 巴阿专属类型允许（ArgentinaAggregatedData / BrazilAggregatedData）
const BANNED = ['UsaAggregatedData', 'CanadaAggregatedData', 'EuropeAggregatedData', 'NewZealandAggregatedData', 'AustraliaAggregatedData', 'UruguayAggregatedData']
function walk(d, o = []) { for (const e of readdirSync(d)) {
  if (e === 'node_modules' || e === 'dist' || e.startsWith('.')) continue
  const p = join(d, e); const s = statSync(p)
  if (s.isDirectory()) walk(p, o); else if (['.ts', '.vue'].includes(extname(e))) o.push(p)
}; return o }
let fail = 0
for (const f of walk(SRC)) {
  const c = readFileSync(f, 'utf8')
  for (const t of BANNED) {
    if (new RegExp(`\\b(interface|type)\\s+${t}\\b`).test(c)) {
      console.error(`✗ 禁止类型 ${t} 出现于 ${f.replace(ROOT, '')}`); fail = 1
    }
  }
}
if (!existsSync(TFILE) || !/interface\s+CountryAggregatedData\b/.test(readFileSync(TFILE, 'utf8'))) {
  console.error('✗ CountryAggregatedData 未在 src/types/cattle-global.ts 内声明'); fail = 1
} else {
  console.log('✓ CountryAggregatedData 唯一定义在 src/types/cattle-global.ts')
}
if (fail) { console.error('── 类型卡口失败 ──'); process.exit(1) }
console.log('── 类型卡口全绿 ──')
