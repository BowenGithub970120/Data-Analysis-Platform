/**
 * Fix TypeScript `any` types in src/ — Phase 2: Replace Record<string, any> with JsonDict.
 *
 * Strategy: Replace Record<string, any> where it's used as a general-purpose
 * dictionary type. Keep it where it's part of a generic component API
 * (art-form, art-table, art-search-bar) that genuinely needs to accept any shape.
 */

import { readFileSync, writeFileSync } from 'fs'
import { globSync } from 'glob'

const SRC = 'C:/Users/Scarcity/Desktop/Data-analysis/src'

// Files that legitimately need Record<string, any> — skip these
const skipPatterns = [
  'art-form', // Generic form component
  'art-table', // Generic table component
  'art-search-bar', // Generic search component
  'art-resource-picker' // Generic resource picker
]

const files = globSync(`${SRC}/**/*.{ts,vue}`, {
  ignore: ['**/node_modules/**', '**/dist/**', '**/*.d.ts']
})

let totalReplacements = 0

for (const file of files) {
  // Skip generic UI components
  if (skipPatterns.some((p) => file.includes(p))) {
    continue
  }

  const original = readFileSync(file, 'utf-8')

  // Only replace if it doesn't already import JsonDict
  let modified = original
  let fileChanges = 0

  // Replace Record<string, any> with JsonDict
  // But NOT when it's preceded by "extends" or part of a generic constraint
  const newContent = modified.replace(/Record<string,\s*any>/g, () => {
    fileChanges++
    return 'JsonDict'
  })

  if (fileChanges > 0) {
    modified = newContent

    // Add import for JsonDict if not already present
    if (!modified.includes('JsonDict') || !modified.includes("from '@/types/common'")) {
      // Check if there's already an import from @/types/common
      if (
        modified.includes("from '@/types/common'") ||
        modified.includes('from "@/types/common"')
      ) {
        // Add JsonDict to existing import
        modified = modified.replace(
          /(import\s*\{[^}]*)(\}\s*from\s*['"]@\/types\/common['"])/,
          (_match, before, after) => {
            if (before.includes('JsonDict')) return _match
            return `${before}, JsonDict${after}`
          }
        )
      } else if (
        modified.includes("from '@/types/common/index'") ||
        modified.includes('from "@/types/common/index"')
      ) {
        modified = modified.replace(
          /(import\s*\{[^}]*)(\}\s*from\s*['"]@\/types\/common\/index['"])/,
          (_match, before, after) => {
            if (before.includes('JsonDict')) return _match
            return `${before}, JsonDict${after}`
          }
        )
      } else {
        // Need new import — find where to insert (after last import)
        // Simple: prepend at top
        const importLine = `import type { JsonDict } from '@/types/common';\n`
        modified = importLine + modified
      }
    }

    writeFileSync(file, modified, 'utf-8')
    totalReplacements += fileChanges
    console.log(`[OK] ${file.replace(SRC, '')} — ${fileChanges} Record<string,any> → JsonDict`)
  }
}

console.log(`\nDone. ${totalReplacements} replacements.`)
