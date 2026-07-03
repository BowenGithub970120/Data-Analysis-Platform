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
const realParts = readFileSync('C:/Users/Scarcity/Desktop/Data-analysis/real_raw_parts.txt','utf8').split('\n').filter(Boolean)

const hit = new Map()
const miss = []
for (const r of realParts) {
  const n = norm(r)
  if (n === r.trim()) miss.push(r)
  else hit.set(n, (hit.get(n) || 0) + 1)
}
console.log('=== 真实数据 ' + realParts.length + ' 个品名 映射结果 ===')
console.log('命中(改名):', realParts.length - miss.length)
console.log('未命中(保留原值):', miss.length)
console.log('\n=== 未命中 (' + miss.length + ') ===')
miss.forEach(m => console.log('  ' + JSON.stringify(m)))
console.log('\n=== 命中的标准名 (' + hit.size + ' 种) ===')
Array.from(hit.entries()).sort((a,b)=>b[1]-a[1]).forEach(([k,v]) => console.log('  ' + k + '  x' + v))
