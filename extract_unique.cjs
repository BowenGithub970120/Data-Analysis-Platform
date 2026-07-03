// 从数据库抽取所有 product_name，过滤已有的，输出待新增
const { readFileSync } = require('fs')
const text = readFileSync('C:/Users/Scarcity/Desktop/Data-analysis/src/views/market-analysis/macro-analysis/composables/usePartNameMap.ts','utf8')
const map = new Map()
for (const line of text.split('\n')) {
  const m = line.match(/^\s*\['([^']+)',\s*'([^']+)'\],?/)
  if (!m) continue
  const k = m[1].replace(/\s+/g, '').toLowerCase()
  if (!map.has(k)) map.set(k, m[2])
}
function norm(raw) {
  if (!raw) return raw
  const t = raw.trim()
  const k = t.replace(/\s+/g, '').toLowerCase()
  if (map.has(k)) return map.get(k)
  return t
}
const real = readFileSync('C:/Users/Scarcity/Desktop/Data-analysis/real_raw_parts.txt','utf8').split('\n').filter(Boolean)
const miss = new Set()
for (const r of real) {
  const n = norm(r)
  if (n === r.trim()) miss.add(r)
}
console.log('未命中数:', miss.size)
readFileSync('C:/Users/Scarcity/Desktop/Data-analysis/real_raw_parts.txt','utf8').split('\n').filter(Boolean).forEach(r => {
  if (miss.has(r)) console.log(r)
})
