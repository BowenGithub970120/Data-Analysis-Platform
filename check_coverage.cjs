const { readFileSync } = require('fs');

// Read the map file
const text = readFileSync('src/views/market-analysis/macro-analysis/composables/usePartNameMap.ts', 'utf8');
const map = new Map();
for (const line of text.split('\n')) {
  const m = line.match(/^\s*\['([^']+)',\s*'([^']+)'\]/);
  if (!m) continue;
  const k = m[1].replace(/\s+/g, '').toLowerCase();
  if (!map.has(k)) map.set(k, m[2]);
}

// Read real parts from DB
const real = readFileSync('real_raw_parts.txt', 'utf8')
  .replace(/\r/g, '')
  .split('\n')
  .filter(Boolean);

console.log('映射表key数:', map.size, 'DB品名数:', real.length);

let matched = 0;
const missList = [];
for (const r of real) {
  const t = r.trim();
  const k = t.replace(/\s+/g, '').toLowerCase();
  if (map.has(k)) {
    matched++;
  } else {
    missList.push(r);
  }
}

console.log('覆盖率:', matched + '/' + real.length, '(' + (matched / real.length * 100).toFixed(1) + '%)');
console.log('未命中数:', missList.length);

if (missList.length > 0 && missList.length <= 50) {
  for (const m of missList) {
    const k = m.trim().replace(/\s+/g, '').toLowerCase();
    console.log('  未命中:', m, '| key:', k);
  }
}

// Also check extra keys in map not in DB
const realSet = new Set(real.map(r => r.trim().replace(/\s+/g, '').toLowerCase()));
const extra = [];
for (const [k, v] of map) {
  if (!realSet.has(k)) extra.push(k + ' => ' + v);
}
console.log('\n映射表中多余key数:', extra.length);
if (extra.length <= 30) {
  for (const e of extra) console.log('  ', e);
}
