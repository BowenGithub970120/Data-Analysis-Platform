#!/usr/bin/env node

/**
 * new-menu.mjs — 交互式菜单脚手架
 *
 * 用法:
 *   pnpm new:menu              # 交互式模式
 *   pnpm new:menu --yes        # 跳过所有交互，使用默认值
 *   pnpm new:menu --dry-run    # 预览所有生成内容，不写入文件
 *   pnpm new:menu --yes --dry-run  # 自动化预览
 *
 * 自动生成:
 *   1. src/router/modules/<module-name>.ts — 路由模块文件
 *   2. src/views/<module-name>/ — 各子页面骨架 Vue 组件
 *   3. src/locales/langs/zh.json — 追加 menus 翻译 key
 *   4. src/locales/langs/en.json — 追加 menus 翻译 key
 *
 * 不自动修改 src/router/modules/index.ts（需手动注册）
 */

import * as fs from 'node:fs'
import * as path from 'node:path'
import * as readline from 'node:readline'
import { fileURLToPath } from 'node:url'

// ── 路径常量 ──────────────────────────────────────────────────
const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const ROOT = path.resolve(__dirname, '..')
const ROUTER_MODULES_DIR = path.join(ROOT, 'src', 'router', 'modules')
const VIEWS_DIR = path.join(ROOT, 'src', 'views')
const ZH_JSON = path.join(ROOT, 'src', 'locales', 'langs', 'zh.json')
const EN_JSON = path.join(ROOT, 'src', 'locales', 'langs', 'en.json')

// ── CLI 参数 ──────────────────────────────────────────────────
const args = process.argv.slice(2)
const DRY_RUN = args.includes('--dry-run')
const SKIP_INTERACTIVE = args.includes('--yes')

// ── 工具函数 ──────────────────────────────────────────────────

/**
 * 创建 readline 接口
 */
function createRL() {
  return readline.createInterface({
    input: process.stdin,
    output: process.stdout
  })
}

/**
 * 询问单个问题
 */
function ask(rl, question, defaultValue = '') {
  return new Promise((resolve) => {
    const prompt = defaultValue ? `${question} (${defaultValue}): ` : `${question}: `
    rl.question(prompt, (answer) => {
      resolve(answer.trim() || defaultValue)
    })
  })
}

/**
 * 中文名 → 英文名（简单拼音启发式：直接用中文名作为英文建议，
 * 实际场景中用户可自行修改）
 */
function suggestEnglishName(chineseName) {
  // 简单的英文名建议：将中文名中的常见词汇映射
  // 如果无法推断，返回空让用户自己填
  return ''
}

/**
 * 英文名 → kebab-case 路由路径
 */
function toKebabCase(str) {
  return str
    .replace(/([a-z])([A-Z])/g, '$1-$2')
    .replace(/[\s_]+/g, '-')
    .toLowerCase()
    .replace(/[^a-z0-9-]/g, '')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '')
}

/**
 * 英文名 → PascalCase
 */
function toPascalCase(str) {
  return str
    .replace(/[-_\s]+(.)?/g, (_, c) => (c ? c.toUpperCase() : ''))
    .replace(/^[a-z]/, (c) => c.toUpperCase())
    .replace(/[^a-zA-Z0-9]/g, '')
}

/**
 * 英文名 → camelCase
 */
function toCamelCase(str) {
  const pascal = toPascalCase(str)
  return pascal.charAt(0).toLowerCase() + pascal.slice(1)
}

/**
 * 扫描现有路由模块文件，获取顶级 order 最大值
 *
 * 策略：在每个文件中找到路由变量定义（如 `export const xxxRoutes: AppRouteRecord = {`），
 * 然后在该对象的顶层 meta 中匹配 order。通过追踪 `export const` 开始的
 * 顶层花括号深度来区分顶级 meta 和 children 内部的 meta。
 */
function getMaxTopLevelOrder() {
  if (!fs.existsSync(ROUTER_MODULES_DIR)) {
    return 0
  }
  const files = fs
    .readdirSync(ROUTER_MODULES_DIR)
    .filter((f) => f.endsWith('.ts') && f !== 'index.ts')
  let maxOrder = 0

  for (const file of files) {
    const content = fs.readFileSync(path.join(ROUTER_MODULES_DIR, file), 'utf-8')
    const lines = content.split('\n')

    // 找到 `export const xxxRoutes: AppRouteRecord = {` 这行，从该行开始追踪
    let inRouteObject = false
    let depth = 0 // 相对于 export const 行的花括号深度

    for (const line of lines) {
      const trimmed = line.trim()

      // 检测路由对象开始
      if (
        !inRouteObject &&
        trimmed.includes('export const') &&
        trimmed.includes('Routes: AppRouteRecord')
      ) {
        inRouteObject = true
        // 从该行开始计数花括号
        for (const ch of line) {
          if (ch === '{') depth++
          if (ch === '}') depth--
        }
        continue
      }

      if (!inRouteObject) continue

      // 追踪花括号
      for (const ch of line) {
        if (ch === '{') depth++
        if (ch === '}') depth--
      }

      // 路由对象结束
      if (depth <= 0) {
        inRouteObject = false
        depth = 0
        continue
      }

      // 深度为 1 时在路由对象的顶层属性中（如 meta: { ... }）
      // 深度为 2 时在 meta 对象内部 — 这就是我们要找的顶级 order
      // 注意：children 数组本身在深度 1，children 内的对象在深度 >= 2
      // 我们需要区分：meta 内的 order（深度2，在 children 之前）和 children 内的 order
      if (depth === 2) {
        const match = trimmed.match(/^order:\s*(\d+(?:\.\d+)?)/)
        if (match) {
          // 确保这不是 children 内部的 order
          // 检查前文是否在 children 块内 — 简单策略：如果 depth===2 且行缩进约4个空格，是 meta 内的
          const indent = line.match(/^(\s*)/)[1].length
          if (indent === 4) {
            const val = parseFloat(match[1])
            if (val > maxOrder) maxOrder = val
          }
        }
      }
    }
  }

  return maxOrder
}

/**
 * 读取 JSON 文件
 */
function readJSON(filePath) {
  if (!fs.existsSync(filePath)) return null
  try {
    return JSON.parse(fs.readFileSync(filePath, 'utf-8'))
  } catch {
    return null
  }
}

// ── 生成函数 ──────────────────────────────────────────────────

/**
 * 生成路由模块文件内容
 */
function generateRouteModule(config) {
  const {
    moduleName, // kebab-case 目录名，如 financial-analysis
    pascalName, // PascalCase，如 FinancialAnalysis
    camelName, // camelCase，如 financialAnalysis
    routePath, // 路由路径，如 /financial-analysis
    icon, // Remix Icon，如 ri:funds-line
    order, // 自动计算的 order
    hasAuth, // 是否启用权限控制
    keepAlive, // 是否缓存列表页
    subPages // [{ path, name, pascalName, titleKey }]
  } = config

  const children = subPages
    .map((sp, idx) => {
      const componentPath = `/${moduleName}/${sp.path}`
      const lines = []
      lines.push(`    {`)
      lines.push(`      path: '${sp.path}',`)
      lines.push(`      name: '${sp.pascalName}',`)
      lines.push(`      component: '${componentPath}',`)
      lines.push(`      meta: {`)
      lines.push(`        title: 'menus.${camelName}.${sp.name}',`)
      lines.push(`        icon: 'ri:file-list-3-line',`)

      if (idx === 0 && keepAlive) {
        lines.push(`        keepAlive: true,`)
      }

      if (hasAuth) {
        lines.push(`        roles: ['R_SUPER', 'R_ADMIN'],`)
      }
      lines.push(`        pageWrapperClass: 'is-full-width',`)

      if (hasAuth) {
        lines.push(`        authMark: '${moduleName}:${sp.path}',`)
      }

      lines.push(`      }`)
      lines.push(`    }`)
      return lines.join('\n')
    })
    .join(',\n')

  const topLevelMeta = []
  topLevelMeta.push(`    title: 'menus.${camelName}.title',`)
  topLevelMeta.push(`    icon: '${icon}',`)
  topLevelMeta.push(`    order: ${order},`)
  if (hasAuth) {
    topLevelMeta.push(`    roles: ['R_SUPER', 'R_ADMIN']`)
  }

  return `import { type AppRouteRecord } from '@/types/router'

export const ${camelName}Routes: AppRouteRecord = {
  path: '${routePath}',
  name: '${pascalName}',
  component: '/index/index',
  meta: {
${topLevelMeta.join('\n')}
  },
  children: [
${children}
  ]
}
`
}

/**
 * 生成 Vue 骨架组件
 */
function generateVueSkeleton(config) {
  const { pageTitle, pascalName, moduleName, hasAuth } = config

  const authButtonExample = hasAuth
    ? `      <AuthButton type="primary" action="add" @click="handleCreate">
        <i class="ri-add-line"></i>
        新建
      </AuthButton>`
    : `      <ElButton type="primary" @click="handleCreate">
        <i class="ri-add-line"></i>
        新建
      </ElButton>`

  return `<!-- ${pageTitle} -->
<template>
  <div class="${moduleName}-page">
    <div class="page-header">
      <h2>${pageTitle}</h2>
${authButtonExample}
    </div>

    <div class="page-content">
      <p class="text-muted">${pageTitle}页面内容</p>
    </div>
  </div>
</template>

<script setup lang="ts">
  defineOptions({ name: '${pascalName}' })

  // TODO: 实现 ${pageTitle} 业务逻辑

  const handleCreate = () => {
    // TODO: 新建操作
  }
</script>

<style lang="scss" scoped>
  .${moduleName}-page {
    padding: 16px;

    .page-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 16px;

      h2 {
        margin: 0;
        font-size: 18px;
        font-weight: 600;
      }
    }

    .page-content {
      display: flex;
      align-items: center;
      justify-content: center;
      min-height: 400px;

      .text-muted {
        color: var(--el-text-color-secondary);
        font-size: 14px;
      }
    }
  }
</style>
`
}

/**
 * 在 i18n JSON 的 menus 对象中追加翻译 key
 */
function appendI18nKeys(jsonPath, menusData) {
  const data = readJSON(jsonPath)
  if (!data) {
    throw new Error(`无法读取 i18n 文件: ${jsonPath}`)
  }

  if (!data.menus) {
    data.menus = {}
  }

  // 深度合并 menus 数据
  data.menus = { ...data.menus, ...menusData }

  if (DRY_RUN) {
    return JSON.stringify(data, null, 2) + '\n'
  }

  fs.writeFileSync(jsonPath, JSON.stringify(data, null, 2) + '\n', 'utf-8')
  return null
}

// ── 主流程 ──────────────────────────────────────────────────

async function main() {
  console.log('╔══════════════════════════════════════════╗')
  console.log('║       🚀 菜单脚手架 - 新建菜单          ║')
  console.log('╚══════════════════════════════════════════╝')
  console.log()

  if (DRY_RUN) {
    console.log('🔍 [DRY-RUN 模式] 仅预览，不写入文件\n')
  }

  const rl = createRL()

  // ── 步骤 1: 收集用户输入 ──────────────────────────────────
  let config = {}

  if (SKIP_INTERACTIVE) {
    // 使用默认值
    console.log('⚡ [--yes 模式] 使用默认值\n')
    config = {
      chineseName: '新菜单',
      englishName: 'New Menu',
      routePath: '/new-menu',
      moduleName: 'new-menu',
      icon: 'ri:apps-line',
      hasAuth: true,
      keepAlive: true,
      subPagesRaw: '列表页'
    }
  } else {
    // 交互式询问
    config.chineseName = await ask(rl, '📝 菜单中文名（如"财务分析"）', '新菜单')

    // 自动建议英文名
    const engSuggestion = suggestEnglishName(config.chineseName)
    config.englishName = await ask(
      rl,
      '🌐 菜单英文名（如"Financial Analysis"）',
      engSuggestion || 'New Menu'
    )

    // 自动建议路由路径
    const pathSuggestion = '/' + toKebabCase(config.englishName)
    config.routePath = await ask(rl, '🔗 路由路径', pathSuggestion)

    // 自动提取模块目录名
    const moduleSuggestion = config.routePath.replace(/^\//, '').replace(/[^a-z0-9-]/g, '')
    config.moduleName = await ask(rl, '📁 模块目录名', moduleSuggestion)

    config.icon = await ask(rl, '🎨 Remix Icon（如 ri:funds-line）', 'ri:apps-line')

    const authAnswer = await ask(rl, '🔐 是否需要权限控制？(y/n)', 'y')
    config.hasAuth = authAnswer.toLowerCase().startsWith('y')

    const cacheAnswer = await ask(rl, '💾 是否缓存列表页？(y/n)', 'y')
    config.keepAlive = cacheAnswer.toLowerCase().startsWith('y')

    config.subPagesRaw = await ask(
      rl,
      '📄 子页面列表（逗号分隔，如"概览,收入分析,成本分析"）',
      '列表页'
    )
  }

  rl.close()

  // ── 步骤 2: 处理数据 ──────────────────────────────────────
  const { chineseName, englishName, routePath, moduleName, icon, hasAuth, keepAlive, subPagesRaw } =
    config

  const pascalName = toPascalCase(englishName)
  const camelName = toCamelCase(englishName)

  // 解析子页面
  const subPageNames = subPagesRaw
    .split(/[,，]/)
    .map((s) => s.trim())
    .filter(Boolean)

  const subPages = subPageNames.map((name, idx) => {
    let spKebab = toKebabCase(name)
    let spPascal = toPascalCase(name)
    let spCamel = toCamelCase(name)

    // 如果转换结果为空（纯中文输入），使用序号生成唯一标识
    if (!spKebab) {
      if (subPageNames.length === 1) {
        spKebab = 'index'
      } else {
        spKebab = `page-${idx + 1}`
      }
    }
    if (!spPascal) {
      spPascal = subPageNames.length === 1 ? 'Index' : `Page${idx + 1}`
    }
    if (!spCamel) {
      spCamel = subPageNames.length === 1 ? 'index' : `page${idx + 1}`
    }

    return {
      path: spKebab,
      name: spCamel,
      pascalName: spPascal,
      displayName: name,
      titleKey: `menus.${camelName}.${spCamel}`
    }
  })

  // 计算 order
  const maxOrder = getMaxTopLevelOrder()
  const order = maxOrder + 1

  console.log(`\n📊 检测到现有最大顶级 order: ${maxOrder}，新菜单 order: ${order}`)

  // ── 步骤 3: 生成内容 ──────────────────────────────────────
  const routeContent = generateRouteModule({
    moduleName,
    pascalName,
    camelName,
    routePath,
    icon,
    order,
    hasAuth,
    keepAlive,
    subPages
  })

  const vueComponents = subPages.map((sp) => ({
    filePath: path.join(VIEWS_DIR, moduleName, sp.path, 'index.vue'),
    relativePath: `src/views/${moduleName}/${sp.path}/index.vue`,
    content: generateVueSkeleton({
      pageTitle: sp.displayName === '列表页' ? chineseName : `${chineseName} - ${sp.displayName}`,
      pascalName: sp.pascalName,
      moduleName,
      hasAuth
    })
  }))

  // i18n 数据
  const zhMenusData = {
    [camelName]: {
      title: chineseName,
      ...Object.fromEntries(subPages.map((sp) => [sp.name, sp.displayName]))
    }
  }

  const enMenusData = {
    [camelName]: {
      title: englishName,
      ...Object.fromEntries(subPages.map((sp) => [sp.name, sp.displayName]))
    }
  }

  // ── 步骤 4: 输出/写入 ──────────────────────────────────────

  // 检查是否有冲突
  const routeFilePath = path.join(ROUTER_MODULES_DIR, `${moduleName}.ts`)
  const viewDirPath = path.join(VIEWS_DIR, moduleName)

  const conflicts = []
  if (!DRY_RUN && fs.existsSync(routeFilePath)) {
    conflicts.push(`路由模块已存在: src/router/modules/${moduleName}.ts`)
  }
  if (!DRY_RUN && fs.existsSync(viewDirPath)) {
    conflicts.push(`视图目录已存在: src/views/${moduleName}/`)
  }

  if (conflicts.length > 0) {
    console.error('\n❌ 检测到冲突:')
    conflicts.forEach((c) => console.error(`   - ${c}`))
    console.error('\n请手动处理冲突后重试，或使用 --dry-run 预览')
    process.exit(1)
  }

  // ── 显示预览 ──────────────────────────────────────────────
  console.log('\n' + '═'.repeat(60))
  console.log('📋 生成预览')
  console.log('═'.repeat(60))

  console.log(`\n📁 路由模块: src/router/modules/${moduleName}.ts`)
  console.log('─'.repeat(40))
  console.log(routeContent)

  console.log(`\n📁 i18n (zh.json) 追加内容:`)
  console.log('─'.repeat(40))
  console.log(JSON.stringify(zhMenusData, null, 2))

  console.log(`\n📁 i18n (en.json) 追加内容:`)
  console.log('─'.repeat(40))
  console.log(JSON.stringify(enMenusData, null, 2))

  for (const vc of vueComponents) {
    console.log(`\n📁 视图组件: ${vc.relativePath}`)
    console.log('─'.repeat(40))
    console.log(vc.content)
  }

  if (DRY_RUN) {
    console.log('\n' + '═'.repeat(60))
    console.log('✅ [DRY-RUN] 预览完成，未写入任何文件')
    console.log('═'.repeat(60))

    // 汇总
    console.log('\n📊 生成摘要:')
    console.log(`   - 菜单中文名: ${chineseName}`)
    console.log(`   - 菜单英文名: ${englishName}`)
    console.log(`   - 路由路径: ${routePath}`)
    console.log(`   - 模块目录: ${moduleName}`)
    console.log(`   - PascalCase: ${pascalName}`)
    console.log(`   - camelCase: ${camelName}`)
    console.log(`   - Icon: ${icon}`)
    console.log(`   - 自动 Order: ${order}`)
    console.log(`   - 权限控制: ${hasAuth ? '是' : '否'}`)
    console.log(`   - 缓存列表页: ${keepAlive ? '是' : '否'}`)
    console.log(`   - 子页面: ${subPageNames.join(', ')}`)
    console.log(`   - 将生成 ${subPages.length} 个 Vue 组件`)
    console.log(`   - 将生成 1 个路由模块文件`)
    console.log(`   - 将更新 2 个 i18n 文件`)

    console.log('\n⚠️  提醒: 生成后需手动在 src/router/modules/index.ts 中注册路由模块')
    return
  }

  // ── 实际写入 ──────────────────────────────────────────────
  console.log('\n' + '═'.repeat(60))
  console.log('✍️  正在生成文件...')
  console.log('═'.repeat(60))

  // 1. 写入路由模块
  fs.mkdirSync(path.dirname(routeFilePath), { recursive: true })
  fs.writeFileSync(routeFilePath, routeContent, 'utf-8')
  console.log(`✅ 已创建: src/router/modules/${moduleName}.ts`)

  // 2. 写入 Vue 骨架组件
  for (const vc of vueComponents) {
    fs.mkdirSync(path.dirname(vc.filePath), { recursive: true })
    fs.writeFileSync(vc.filePath, vc.content, 'utf-8')
    console.log(`✅ 已创建: ${vc.relativePath}`)
  }

  // 3. 更新 i18n 文件
  appendI18nKeys(ZH_JSON, zhMenusData)
  console.log(`✅ 已更新: src/locales/langs/zh.json`)

  appendI18nKeys(EN_JSON, enMenusData)
  console.log(`✅ 已更新: src/locales/langs/en.json`)

  console.log('\n' + '═'.repeat(60))
  console.log('🎉 菜单生成完成！')
  console.log('═'.repeat(60))

  console.log('\n📊 生成摘要:')
  console.log(`   - 菜单中文名: ${chineseName}`)
  console.log(`   - 菜单英文名: ${englishName}`)
  console.log(`   - 路由路径: ${routePath}`)
  console.log(`   - 模块目录: ${moduleName}`)
  console.log(`   - 自动 Order: ${order}`)
  console.log(`   - 子页面数: ${subPages.length}`)
  console.log(`   - 权限控制: ${hasAuth ? '已启用' : '未启用'}`)
  console.log(`   - 缓存列表页: ${keepAlive ? '已启用' : '未启用'}`)

  console.log('\n📝 下一步:')
  console.log(`   1. 检查生成的路由文件: src/router/modules/${moduleName}.ts`)
  console.log(`   2. 在 src/router/modules/index.ts 中注册路由模块:`)
  console.log(`      import { ${camelName}Routes } from './${moduleName}'`)
  console.log(`      并在 routeModules 数组中添加 ${camelName}Routes`)
  console.log(`   3. 检查 i18n 翻译是否准确`)
  console.log(`   4. 实现各子页面的业务逻辑`)
}

main().catch((err) => {
  console.error('\n❌ 错误:', err.message)
  process.exit(1)
})
