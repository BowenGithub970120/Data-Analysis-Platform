/**
 * Fix TypeScript `any` types — Phase 3: Targeted as any replacements.
 *
 * Replace patterns that are clearly avoidable:
 * 1. `(ctx.store as any)` → use proper Pinia typing
 * 2. `(this as any)` in stores → use proper store types
 * 3. `(error as any).message` → `(error as Error).message`
 * 4. `(config as any).minWidth` → use proper type
 *
 * Skip test files and legitimate uses (Supabase, ECharts).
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
  let modified = original
  let fileChanges = 0

  // 1. (error as any).message → (error as Error).message
  // 2. (e as any).message → (e as Error).message
  // 3. (err as any).message → (err as Error).message
  const errorMessagePatterns = [
    { regex: /\(error\s+as\s+any\)\s*\.\s*message/g, replacement: '(error as Error).message' },
    { regex: /\(e\s+as\s+any\)\s*\.\s*message/g, replacement: '(e as Error).message' },
    { regex: /\(err\s+as\s+any\)\s*\.\s*message/g, replacement: '(err as Error).message' }
  ]

  for (const { regex, replacement } of errorMessagePatterns) {
    const newContent = modified.replace(regex, () => {
      fileChanges++
      return replacement
    })
    modified = newContent
  }

  // 4. (config as any)?.minWidth → config typed properly
  // This is in useHeaderBar.ts — read the context
  // 5. (error as any)?.message in useSupabase.ts

  if (modified !== original) {
    writeFileSync(file, modified, 'utf-8')
    totalReplacements += fileChanges
    console.log(`[OK] ${file.replace(SRC, '')} — ${fileChanges} changes`)
  }
}

console.log(`\nDone. ${totalReplacements} replacements.`)
