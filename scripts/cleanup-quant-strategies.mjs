import { readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'

const TARGET_IDS = new Set([
  'market-sentiment-stability',
  'sijia-four-price',
  'turtle-donchian',
  'sma-hold',
  'atr-intraday-breakout',
  'rumi-zero-cross',
  'signal-sma-cross',
  'ma-crossover',
  'boll-revert',
  'rsi',
  'momentum',
  'if-spread',
  'atr'
])

const [, , inputPath, backupPath, outputPath] = process.argv

if (!inputPath || !backupPath || !outputPath) {
  console.error('Usage: node scripts/cleanup-quant-strategies.mjs <input> <backup> <output>')
  process.exit(1)
}

const source = resolve(inputPath)
const backup = resolve(backupPath)
const output = resolve(outputPath)

const raw = readFileSync(source, 'utf8')
writeFileSync(backup, raw, 'utf8')

const state = JSON.parse(raw)
const original = Array.isArray(state.researchStrategies) ? state.researchStrategies : []
const filtered = original.filter((strategy) => {
  const id = String(strategy?.id || '')
  if (TARGET_IDS.has(id)) return true
  if (strategy?.source === 'library') return true
  if (strategy?.templateSource === 'backtrader-library') return true
  return false
})

state.researchStrategies = filtered
writeFileSync(output, JSON.stringify(state, null, 2), 'utf8')

console.log(
  JSON.stringify(
    {
      originalCount: original.length,
      filteredCount: filtered.length,
      removedCount: original.length - filtered.length,
      removedIds: original
        .filter((strategy) => !filtered.includes(strategy))
        .map((strategy) => String(strategy?.id || ''))
    },
    null,
    2
  )
)
