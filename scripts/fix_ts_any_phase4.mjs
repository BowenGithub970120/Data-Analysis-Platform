/**
 * Fix TypeScript any — Phase 4: Record<string, any[]> → Record<string, unknown[]>
 */

import { readFileSync, writeFileSync } from 'fs'
import { globSync } from 'glob'

const SRC = 'C:/Users/Scarcity/Desktop/Data-analysis/src'

const files = globSync(`${SRC}/**/*.{ts,vue}`, {
  ignore: ['**/node_modules/**', '**/dist/**', '**/*.d.ts', '**/__tests__/**']
})

let totalReplacements = 0

for (const file of files) {
  const original = readFileSync(file, 'utf-8')

  // Only replace Record<string, any[]> (not Record<string, any> which was already done)
  const modified = original.replace(/Record<string,\s*any\[\]>/g, () => {
    totalReplacements++
    return 'Record<string, unknown[]>'
  })

  if (modified !== original) {
    writeFileSync(file, modified, 'utf-8')
    console.log(`[OK] ${file.replace(SRC, '')}`)
  }
}

console.log(`\nDone. ${totalReplacements} replacements.`)
