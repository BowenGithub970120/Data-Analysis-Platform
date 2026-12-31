#!/usr/bin/env node
/**
 * 量化分析设计系统门禁
 * ---------------------------------------------------------------------------
 * 与 frontend_gate.mjs 同构：默认**只看暂存区新增行**（基线模式），
 * 存量违规不阻断提交，只拦截继续漂移。`--strict` 扫描全量源码。
 *
 * 规则（每条对应一次已发生的设计漂移）：
 *  1. 间距裸 px      padding/margin/gap 必须使用 --qa-space-* 或 4px 刻度值
 *  2. 圆角裸 px      border-radius 只能使用 --radius-* 令牌
 *  3. 对话框定宽     el-dialog 的 width 必须含 min(..., calc(100vw - 32px))
 *  4. 主题令牌复制   --qa-bg/--qa-text 等只允许在 quant-common.scss 定义
 *  5. 页头硬编码     <PageHeader> 不得再写 eyebrow/title/description 字面量
 *  6. Beta 标签手写   状态标签由 PageHeader 依 status 统一渲染
 *  7. 页头动效       prefers-reduced-motion 与 :focus-visible 必须存在于设计底座
 *
 * 用法：
 *   node scripts/quant_design_gate.mjs              # 基线模式（pre-commit 用）
 *   node scripts/quant_design_gate.mjs --strict     # 全量扫描，输出所有存量
 *   node scripts/quant_design_gate.mjs --worktree   # 检查未暂存改动（开发中自验）
 *   node scripts/quant_design_gate.mjs --base <ref> # CI：检查 base...HEAD 新增行
 */

import fs from 'node:fs'
import path from 'node:path'
import { execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const ROOT = path.resolve(__dirname, '..')
const STRICT = process.argv.includes('--strict')
const baseIdx = process.argv.indexOf('--base')
const BASE = baseIdx >= 0 ? process.argv[baseIdx + 1] : null
// --worktree：检查未暂存的工作区改动，便于动手过程中自验
// --base <ref>：CI 模式，与 check-new-any.mjs 一致只判 base...HEAD 的新增行
const DIFF_ARGS = BASE
  ? ['diff', `${BASE}...HEAD`, '-U0']
  : process.argv.includes('--worktree')
    ? ['diff', '-U0']
    : ['diff', '--cached', '-U0']
const SCOPE = [
  'src/views/quant-analysis',
  'src/components/quant-analysis',
  'src/components/AuthButton.vue',
  'src/directives/core/auth.ts',
  'src/views/system/crawler-console'
]

// 4px 基准刻度；1px/2px 允许用于边框与光学微调
const SPACING_OK = new Set([0, 1, 2, 4, 8, 12, 16, 20, 24, 28, 32, 40, 44, 48, 64, 80, 96])
const TOKEN_RE = /var\(--qa-space-\d+\)|var\(--radius-[\w-]+\)|var\(--qa-[\w-]+\)|\$[\w-]+/

const RULES = [
  {
    id: 'spacing',
    message: '间距请使用 --qa-space-* 令牌或 4px 刻度值',
    test: (line) => {
      if (!/^\s*(padding|margin|gap|row-gap|column-gap)(\b|-[\w-]+)\s*:/.test(line)) return false
      if (TOKEN_RE.test(line)) return false
      const px = [...line.matchAll(/(\d+)px/g)].map((m) => Number(m[1]))
      return px.length > 0 && px.some((v) => !SPACING_OK.has(v))
    }
  },
  {
    id: 'radius',
    message: '圆角请只使用 --radius-sm / md / lg / xl 令牌',
    test: (line) => {
      if (!/^\s*border-radius\s*:/.test(line)) return false
      if (/var\(--radius-/.test(line) || /50%|999px|inherit/.test(line)) return false
      return /\d+px/.test(line)
    }
  },
  {
    id: 'dialog-width',
    message: 'el-dialog 宽度请用 min(Npx, calc(100vw - 32px))',
    test: (line) => /\swidth="\d+px"/.test(line)
  },
  {
    id: 'token-copy',
    message: '主题令牌只能在 quant-common.scss 定义，禁止各页复制',
    test: (line, file) =>
      /^\s*--qa-(bg|panel|border|text|text-sub)\s*:/.test(line) &&
      !file.endsWith('quant-common.scss')
  },
  {
    id: 'beta-hardcode',
    message: 'Beta 标签由 PageHeader 依 status 统一渲染',
    test: (line) => /<el-tag[^>]*>\s*Beta\s*<\/el-tag>/.test(line)
  }
]

function inScope(file) {
  return SCOPE.some((prefix) => file === prefix || file.startsWith(prefix + '/'))
}

function collect() {
  const files = new Map()
  if (STRICT) {
    const walk = (dir) => {
      let entries = []
      try {
        entries = fs.readdirSync(dir, { withFileTypes: true })
      } catch {
        return
      }
      for (const e of entries) {
        const abs = path.join(dir, e.name)
        if (e.isDirectory()) walk(abs)
        else files.set(path.relative(ROOT, abs).replace(/\\/g, '/'), null)
      }
    }
    for (const p of SCOPE) walk(path.join(ROOT, p))
  } else {
    let diff = ''
    try {
      diff = execFileSync('git', [...DIFF_ARGS, '--', ...SCOPE], {
        cwd: ROOT,
        encoding: 'utf8'
      })
    } catch {
      return files
    }
    let current = null
    for (const line of diff.split('\n')) {
      if (line.startsWith('+++ b/')) {
        current = line.slice(6)
        if (!current || !inScope(current)) {
          current = null
          continue
        }
        files.set(current, [])
      } else if (current && line.startsWith('+') && !line.startsWith('+++')) {
        files.get(current).push({ text: line.slice(1), no: 0 })
      }
    }
  }
  return files
}

function check() {
  const files = collect()
  const violations = []

  // 设计底座完整性（全量检查，与是否暂存无关）
  const base = path.join(ROOT, 'src/views/quant-analysis/quant-common.scss')
  const mixins = path.join(ROOT, 'src/views/quant-analysis/quant-mixins.scss')
  const baseText = fs.existsSync(base) ? fs.readFileSync(base, 'utf8') : ''
  const mixinText = fs.existsSync(mixins) ? fs.readFileSync(mixins, 'utf8') : ''
  if (!baseText.includes('prefers-reduced-motion')) {
    violations.push({
      file: 'quant-common.scss',
      rule: 'reduced-motion',
      message: '缺少 prefers-reduced-motion'
    })
  }
  if (!mixinText.includes(':focus-visible')) {
    violations.push({
      file: 'quant-mixins.scss',
      rule: 'focus-visible',
      message: '缺少 :focus-visible 焦点态'
    })
  }

  for (const [file, added] of files) {
    const lines = STRICT
      ? fs.existsSync(path.join(ROOT, file))
        ? fs
            .readFileSync(path.join(ROOT, file), 'utf8')
            .split('\n')
            .map((text, i) => ({ text, no: i + 1 }))
        : []
      : added || []
    for (const { text, no } of lines) {
      for (const rule of RULES) {
        if (rule.test(text, file)) {
          violations.push({
            file: file.replace('src/views/quant-analysis/', ''),
            no,
            rule: rule.id,
            message: rule.message,
            text: text.trim().slice(0, 110)
          })
        }
      }
    }

    // 页头硬编码：只检查 <PageHeader ...> 开始标签，避免误伤其它组件的 title/description
    if (STRICT || (added && added.length)) {
      const abs = path.join(ROOT, file)
      if (fs.existsSync(abs)) {
        const source = fs.readFileSync(abs, 'utf8')
        for (const m of source.matchAll(/<PageHeader\b[^>]*?>/gs)) {
          if (/\s:?(eyebrow|title|description)="[^"]+"/.test(m[0])) {
            violations.push({
              file: file.replace('src/views/quant-analysis/', ''),
              no: 0,
              rule: 'header-hardcode',
              message: '页头文案必须来自 page-config.ts，不要用字面量',
              text: m[0].split('\n')[0].trim().slice(0, 110)
            })
          }
        }
      }
    }
  }
  return violations
}

const found = check()
const MODE_LABEL = STRICT ? '（全量）' : BASE ? `（${BASE}...HEAD 新增行）` : '（暂存新增行）'
if (found.length) {
  console.error(`\n❌ 量化设计门禁：发现 ${found.length} 处违规${MODE_LABEL}\n`)
  for (const v of found.slice(0, 40)) {
    console.error(`  [${v.rule}] ${v.file}${v.no ? ':' + v.no : ''} — ${v.message}`)
    if (v.text) console.error(`      ${v.text}`)
  }
  if (found.length > 40) console.error(`  ... 另有 ${found.length - 40} 处`)
  console.error(
    '\n修法：间距/圆角用 --qa-space-* / --radius-*；页头文案改 page-config.ts；状态标签用 status。\n'
  )
  process.exit(1)
}
console.log(`✅ 量化设计门禁通过${MODE_LABEL}`)
