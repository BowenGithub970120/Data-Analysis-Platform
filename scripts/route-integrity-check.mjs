#!/usr/bin/env node

/**
 * Route Integrity Check — CI Script
 *
 * Pure Node.js ESM, no external dependencies.
 * Checks: i18n keys, authMark uniqueness/format, component paths, order conflicts.
 *
 * Usage: node scripts/route-integrity-check.mjs
 *   exit 0: all pass or warnings only
 *   exit 1: errors found (missing i18n keys, nonexistent components, etc.)
 */

import { readFileSync, existsSync } from 'node:fs'
import { readdirSync } from 'node:fs'
import { resolve, dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

// ── Paths ──────────────────────────────────────────────────
const __dirname = dirname(fileURLToPath(import.meta.url))
const PROJECT_ROOT = resolve(__dirname, '..')
const ROUTER_MODULES_DIR = resolve(PROJECT_ROOT, 'src/router/modules')
const LOCALE_FILE = resolve(PROJECT_ROOT, 'src/locales/langs/zh.json')
const VIEWS_DIR = resolve(PROJECT_ROOT, 'src/views')

// ── Utilities ──────────────────────────────────────────────

/** Recursively collect all .ts files from a directory */
function collectTsFiles(dir) {
  const results = []
  try {
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      const full = join(dir, entry.name)
      if (entry.isDirectory()) {
        results.push(...collectTsFiles(full))
      } else if (entry.isFile() && entry.name.endsWith('.ts')) {
        results.push(full)
      }
    }
  } catch {
    // directory may not exist — that's an error we'll report elsewhere
  }
  return results
}

/** Flatten a nested object with dot-separated keys */
function flattenObject(obj, prefix = '') {
  const result = {}
  for (const [key, value] of Object.entries(obj)) {
    const fullKey = prefix ? `${prefix}.${key}` : key
    if (value !== null && typeof value === 'object' && !Array.isArray(value)) {
      Object.assign(result, flattenObject(value, fullKey))
    } else {
      result[fullKey] = value
    }
  }
  return result
}

/** Extract all route records from a TypeScript source file using regex */
function extractRoutesFromFile(filePath) {
  const source = readFileSync(filePath, 'utf-8')
  const routes = []

  // Match route objects at any nesting level.
  // We look for `meta:` blocks and extract the surrounding route object.
  // Strategy: split on `{` / `}` and use regex on meta blocks.

  // More robust: use a state machine to find route entries.
  // Each route entry has: path, name, component, meta (at minimum)
  const routeRegex = /\{\s*(?:path|name|component|meta)[^}]*meta:\s*\{[^}]*(?:\{[^}]*\}[^}]*)*\}/gs

  // Better approach: find all blocks that contain both `path:` and `meta:`
  // by scanning the file character by character.
  const entries = extractRouteEntries(source)
  return entries
}

/** Simple brace-matching to extract top-level route entries */
function extractRouteEntries(source) {
  const entries = []
  // Find all `meta:` positions and walk back to find the opening brace
  const metaPattern = /meta:\s*\{/g
  let match
  while ((match = metaPattern.exec(source)) !== null) {
    const metaStart = match.index

    // Walk back to find the opening `{` of the route object
    let depth = 0
    let routeStart = metaStart
    let inString = false
    let stringChar = ''
    for (let i = metaStart - 1; i >= 0; i--) {
      const ch = source[i]
      if (inString) {
        if (ch === stringChar && source[i - 1] !== '\\') inString = false
        continue
      }
      if (ch === '"' || ch === "'" || ch === '`') {
        inString = true
        stringChar = ch
        continue
      }
      if (ch === '}') {
        depth++
        continue
      }
      if (ch === '{') {
        if (depth === 0) {
          routeStart = i
          break
        }
        depth--
      }
    }

    // Walk forward from routeStart to find the closing `}`
    // We need to find the route object, not just the meta.
    // Actually, the simplest approach: extract from routeStart to the matching closing brace.
    const routeBlock = extractBraceBlock(source, routeStart)
    if (routeBlock) {
      entries.push({ raw: routeBlock, startIndex: routeStart })
    }
  }
  return entries
}

function extractBraceBlock(source, start) {
  let depth = 0
  let inString = false
  let stringChar = ''
  for (let i = start; i < source.length; i++) {
    const ch = source[i]
    if (inString) {
      if (ch === stringChar && source[i - 1] !== '\\') inString = false
      continue
    }
    if (ch === '"' || ch === "'" || ch === '`') {
      inString = true
      stringChar = ch
      continue
    }
    if (ch === '{') depth++
    if (ch === '}') {
      depth--
      if (depth === 0) {
        return source.substring(start, i + 1)
      }
    }
  }
  return null
}

/** Parse a route block into a structured record */
function parseRouteBlock(block) {
  const record = {}

  // Extract path
  const pathMatch = block.match(/path:\s*(['"`])([^'"]+)\1/)
  if (pathMatch) record.path = pathMatch[2]

  // Extract name
  const nameMatch = block.match(/name:\s*(['"`])([^'"]+)\1/)
  if (nameMatch) record.name = nameMatch[2]

  // Extract component (string or dynamic import)
  const compMatch = block.match(/component:\s*(['"`]\/)([^'"]+)\1/)
  if (compMatch) {
    record.component = compMatch[1] + compMatch[2] // e.g. '/system/user'
  } else if (block.includes('component: () => import(')) {
    record.componentIsDynamic = true
  } else {
    // Empty component or other form
    const emptyComp = block.match(/component:\s*(['"`])(\s*)\1/)
    if (emptyComp) {
      record.component = ''
    }
  }

  // Extract meta fields
  const metaMatch = block.match(/meta:\s*(\{[^}]*(?:\{[^}]*\}[^}]*)*\})/s)
  if (metaMatch) {
    const metaBlock = metaMatch[1]

    const titleMatch = metaBlock.match(/title:\s*(['"`])([^'"]+)\1/)
    if (titleMatch) record.title = titleMatch[2]

    const orderMatch = metaBlock.match(/order:\s*([\d.]+)/)
    if (orderMatch) record.order = parseFloat(orderMatch[1])

    const iconMatch = metaBlock.match(/icon:\s*(['"`])([^'"]+)\1/)
    if (iconMatch) record.icon = iconMatch[2]

    const authMarkMatch = metaBlock.match(/authMark:\s*(['"`])([^'"]+)\1/)
    if (authMarkMatch) record.authMark = authMarkMatch[2]

    const isHideMatch = metaBlock.match(/isHide:\s*(true|false)/)
    if (isHideMatch) record.isHide = isHideMatch[1] === 'true'

    const isIframeMatch = metaBlock.match(/isIframe:\s*(true|false)/)
    if (isIframeMatch) record.isIframe = isIframeMatch[1] === 'true'
  }

  // Check for children
  record.hasChildren = block.includes('children:')

  return record
}

/** Get the parent route name from the file context */
function getParentName(filePath, record) {
  // For children routes, the parent is determined by the file's exported const
  const source = readFileSync(filePath, 'utf-8')
  // If this record's name matches a child, find the parent from the file's top-level export
  const parentMatch = source.match(/export const (\w+)Routes/)
  if (parentMatch) {
    // Try to find the parent's name from the route definition
    const parentNameMatch = source.match(/name:\s*(['"`])(\w+)\1/)
    if (parentNameMatch) return parentNameMatch[2]
  }
  return null
}

// ── Main Collection ────────────────────────────────────────

function collectAllRoutes() {
  const files = collectTsFiles(ROUTER_MODULES_DIR)
  const allRoutes = []

  for (const file of files) {
    const source = readFileSync(file, 'utf-8')
    const entries = extractRouteEntries(source)
    const parentName = getParentNameFromSource(source)

    for (const entry of entries) {
      const route = parseRouteBlock(entry.raw)
      if (route.path !== undefined) {
        route._file = file
        route._parentFile = parentName
        allRoutes.push(route)
      }
    }
  }

  return allRoutes
}

function getParentNameFromSource(source) {
  const match = source.match(/export const (\w+)Routes/)
  if (!match) return null

  // Find the name in the top-level route object
  const nameMatch = source.match(/name:\s*(['"`])(\w+)\1/)
  return nameMatch ? nameMatch[2] : null
}

// ── Check 1: i18n Key Existence ────────────────────────────

function checkI18nKeys(routes) {
  const missing = []
  let localeData
  try {
    localeData = JSON.parse(readFileSync(LOCALE_FILE, 'utf-8'))
  } catch (err) {
    return { errors: [], fatal: `Cannot read locale file: ${LOCALE_FILE} — ${err.message}` }
  }

  const flatLocale = flattenObject(localeData)

  for (const route of routes) {
    if (!route.title) continue
    const key = route.title
    // Check exact match first, then check without 'menus.' prefix
    if (!(key in flatLocale)) {
      missing.push({
        title: key,
        name: route.name || '(unknown)',
        path: route.path || '(unknown)',
        file: route._file
      })
    }
  }

  return { missing }
}

// ── Check 2: authMark Uniqueness + Format ──────────────────

function checkAuthMarks(routes) {
  const seen = new Map() // authMark -> [{name, path, file}]
  const badFormat = []

  for (const route of routes) {
    if (!route.authMark) continue

    // Format check: must contain at least one colon (domain:resource)
    if (!route.authMark.includes(':')) {
      badFormat.push({
        authMark: route.authMark,
        name: route.name || '(unknown)',
        path: route.path || '(unknown)',
        file: route._file
      })
    }

    // Uniqueness check
    if (!seen.has(route.authMark)) {
      seen.set(route.authMark, [])
    }
    seen.get(route.authMark).push({
      name: route.name || '(unknown)',
      path: route.path || '(unknown)',
      file: route._file
    })
  }

  const duplicates = []
  for (const [authMark, occurrences] of seen) {
    if (occurrences.length > 1) {
      duplicates.push({ authMark, occurrences })
    }
  }

  return { duplicates, badFormat }
}

// ── Check 3: Component Path Existence ──────────────────────

function checkComponentPaths(routes) {
  const missing = []

  for (const route of routes) {
    // Skip dynamic imports — TypeScript compiler checks those
    if (route.componentIsDynamic) continue
    // Skip empty component (e.g. iframe links)
    if (!route.component || route.component === '') continue
    // Skip Layout container
    if (route.component === '/index/index') continue

    const componentPath = route.component

    // Try .vue and .tsx extensions
    const vuePath = resolve(VIEWS_DIR, `.${componentPath}.vue`)
    const tsxPath = resolve(VIEWS_DIR, `.${componentPath}.tsx`)
    // Also try with /index suffix
    const vueIndexPath = resolve(VIEWS_DIR, `.${componentPath}/index.vue`)
    const tsxIndexPath = resolve(VIEWS_DIR, `.${componentPath}/index.tsx`)

    const exists =
      existsSync(vuePath) ||
      existsSync(tsxPath) ||
      existsSync(vueIndexPath) ||
      existsSync(tsxIndexPath)

    if (!exists) {
      missing.push({
        component: componentPath,
        name: route.name || '(unknown)',
        path: route.path || '(unknown)',
        file: route._file
      })
    }
  }

  return { missing }
}

// ── Check 4: Order Conflict Detection ──────────────────────

function checkOrderConflicts(routes) {
  // Group routes by parent (file)
  const byParent = new Map()

  for (const route of routes) {
    const parent = route._parentFile || route._file
    if (!byParent.has(parent)) {
      byParent.set(parent, [])
    }
    byParent.get(parent).push(route)
  }

  const duplicateOrders = []
  const missingOrders = []

  for (const [parent, groupRoutes] of byParent) {
    // Group children by their parent path
    // For each parent route that has children, we check the children's orders.
    // We need to know which route is a parent vs child.

    // Separate parents from children
    const parents = groupRoutes.filter((r) => r.hasChildren)
    const children = groupRoutes.filter((r) => !r.hasChildren)

    // For each parent, check its children
    // We can't easily associate children to parents without more parsing,
    // so we check all non-parent routes in the file together

    // Check duplicate orders among children in same file
    const orderMap = new Map() // order -> [{name, path}]
    for (const child of children) {
      if (child.order !== undefined && child.order !== null) {
        if (!orderMap.has(child.order)) {
          orderMap.set(child.order, [])
        }
        orderMap.get(child.order).push({
          name: child.name || '(unknown)',
          path: child.path || '(unknown)',
          order: child.order
        })
      } else {
        missingOrders.push({
          name: child.name || '(unknown)',
          path: child.path || '(unknown)',
          file: child._file,
          parent: parent
        })
      }
    }

    // Also check parent routes themselves for missing order
    for (const parentRoute of parents) {
      if (parentRoute.order === undefined || parentRoute.order === null) {
        missingOrders.push({
          name: parentRoute.name || '(unknown)',
          path: parentRoute.path || '(unknown)',
          file: parentRoute._file,
          parent: '(root)'
        })
      }
    }

    for (const [order, occurrences] of orderMap) {
      if (occurrences.length > 1) {
        duplicateOrders.push({ order, parent, occurrences })
      }
    }
  }

  return { duplicateOrders, missingOrders }
}

// ── Run All Checks ─────────────────────────────────────────

function main() {
  console.log('🔍 Route Integrity Check')
  console.log('='.repeat(60))

  const routes = collectAllRoutes()
  console.log(`📋 Scanned ${routes.length} route entries from ${ROUTER_MODULES_DIR}\n`)

  let hasErrors = false
  let hasWarnings = false

  // ── Check 1: i18n Keys ──
  console.log('─'.repeat(60))
  console.log('📝 Check 1: i18n Key Existence')
  const i18nResult = checkI18nKeys(routes)

  if (i18nResult.fatal) {
    console.log(`  ❌ FATAL: ${i18nResult.fatal}`)
    hasErrors = true
  } else if (i18nResult.missing.length > 0) {
    console.log(`  ❌ ${i18nResult.missing.length} missing i18n key(s):`)
    for (const m of i18nResult.missing) {
      console.log(`     - "${m.title}" (route: ${m.name}, path: ${m.path})`)
    }
    hasErrors = true
  } else {
    console.log('  ✅ All i18n keys found')
  }

  // ── Check 2: authMark ──
  console.log('─'.repeat(60))
  console.log('🔐 Check 2: authMark Uniqueness + Format')
  const authResult = checkAuthMarks(routes)

  if (authResult.badFormat.length > 0) {
    console.log(
      `  ❌ ${authResult.badFormat.length} authMark(s) with bad format (missing <domain>:<resource>):`
    )
    for (const bf of authResult.badFormat) {
      console.log(`     - "${bf.authMark}" (route: ${bf.name}, path: ${bf.path})`)
    }
    hasErrors = true
  }

  if (authResult.duplicates.length > 0) {
    console.log(`  ❌ ${authResult.duplicates.length} duplicate authMark(s):`)
    for (const dup of authResult.duplicates) {
      console.log(`     - "${dup.authMark}" used by:`)
      for (const occ of dup.occurrences) {
        console.log(`       • ${occ.name} (${occ.path})`)
      }
    }
    hasErrors = true
  }

  if (authResult.badFormat.length === 0 && authResult.duplicates.length === 0) {
    console.log('  ✅ All authMarks unique and correctly formatted')
  }

  // ── Check 3: Component Paths ──
  console.log('─'.repeat(60))
  console.log('📁 Check 3: Component Path Existence')
  const compResult = checkComponentPaths(routes)

  if (compResult.missing.length > 0) {
    console.log(`  ❌ ${compResult.missing.length} nonexistent component path(s):`)
    for (const m of compResult.missing) {
      console.log(`     - "${m.component}" (route: ${m.name}, path: ${m.path})`)
    }
    hasErrors = true
  } else {
    console.log('  ✅ All component paths exist')
  }

  // ── Check 4: Order Conflicts ──
  console.log('─'.repeat(60))
  console.log('🔢 Check 4: Order Conflict Detection')
  const orderResult = checkOrderConflicts(routes)

  if (orderResult.duplicateOrders.length > 0) {
    console.log(`  ❌ ${orderResult.duplicateOrders.length} duplicate order value(s):`)
    for (const dup of orderResult.duplicateOrders) {
      console.log(`     - order ${dup.order} in ${dup.parent}:`)
      for (const occ of dup.occurrences) {
        console.log(`       • ${occ.name} (${occ.path})`)
      }
    }
    hasErrors = true
  }

  if (orderResult.missingOrders.length > 0) {
    console.log(`  ⚠️  ${orderResult.missingOrders.length} route(s) missing order:`)
    for (const m of orderResult.missingOrders) {
      console.log(`     - ${m.name} (${m.path}) in ${m.parent}`)
    }
    hasWarnings = true
  }

  if (orderResult.duplicateOrders.length === 0 && orderResult.missingOrders.length === 0) {
    console.log('  ✅ All orders unique and present')
  }

  // ── Summary ──
  console.log('\n' + '='.repeat(60))

  if (hasErrors) {
    console.log('❌ Errors found — please fix before merging.')
    console.log('='.repeat(60))
    process.exit(1)
  }

  if (hasWarnings) {
    console.log('⚠️  Warnings found — review recommended but not blocking.')
    console.log('='.repeat(60))
    process.exit(0)
  }

  console.log('✅ All route integrity checks passed')
  console.log('='.repeat(60))
  process.exit(0)
}

main()
