/**
 * Fix TypeScript `any` types in src/ — Phase 1: Safe batch replacements.
 *
 * Replacements:
 * 1. catch (e: any)     → catch (e: unknown)
 * 2. catch (error: any) → catch (error: unknown)
 * 3. catch (err: any)   → catch (err: unknown)
 *
 * For `e?.message` access on unknown, we add a type assertion:
 *   `const msg = e instanceof Error ? e.message : String(e)`
 * But this is optional — most files already use `e?.message` which
 * TypeScript allows via `--useUnknownInCatchVariables` (off by default in strict).
 *
 * Strategy: Only do the catch clause replacement. The `e?.message` pattern
 * already works with unknown in TS 4.4+ when useUnknownInCatchVariables is off.
 */

import { readFileSync, writeFileSync } from 'fs'
import { globSync } from 'glob'

const SRC = 'C:/Users/Scarcity/Desktop/Data-analysis/src'

const files = globSync(`${SRC}/**/*.{ts,vue}`, {
  ignore: ['**/node_modules/**', '**/dist/**', '**/*.d.ts']
})

let totalReplacements = 0

for (const file of files) {
  const original = readFileSync(file, 'utf-8')

  // Pattern: catch (identifier: any)
  // We need to be careful with Vue files where catch might be in template (not common)
  const patterns = [
    { regex: /catch\s*\(\s*(\w+)\s*:\s*any\s*\)/g, replacement: 'catch ($1: unknown)' }
  ]

  let modified = original
  let fileChanges = 0

  for (const { regex, replacement } of patterns) {
    const newContent = modified.replace(regex, (...args) => {
      fileChanges++
      return replacement.replace('$1', args[1])
    })
    modified = newContent
  }

  if (modified !== original) {
    writeFileSync(file, modified, 'utf-8')
    totalReplacements += fileChanges
    console.log(`[OK] ${file.replace(SRC, '')} — ${fileChanges} changes`)
  }
}

console.log(
  `\nDone. ${totalReplacements} catch(any) → catch(unknown) replacements in ${files.length} files scanned.`
)
