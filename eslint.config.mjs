// 从 URL 和路径模块中导入必要的功能
import fs from 'fs'
import path, { dirname } from 'path'
import { fileURLToPath } from 'url'

// 从 ESLint 插件中导入推荐配置
import pluginJs from '@eslint/js'
import eslintPluginPrettierRecommended from 'eslint-plugin-prettier/recommended'
import pluginVue from 'eslint-plugin-vue'
import globals from 'globals'
import tseslint from 'typescript-eslint'

// 导入本地自定义规则
import routeNameConvention from './eslint-local-rules/route-name-convention.js'
import requireRouteMetaFields from './eslint-local-rules/require-route-meta-fields.js'
import noHardcodedApiInRoute from './eslint-local-rules/no-hardcoded-api-in-route.js'
import routeOrderUnique from './eslint-local-rules/route-order-unique.js'
// 架构守护规则
import noHooksImport from './eslint-local-rules/no-hooks-import.js'
import noApiInView from './eslint-local-rules/no-api-in-view.js'
import noHardcodedColors from './eslint-local-rules/no-hardcoded-colors.js'

// 使用 import.meta.url 获取当前模块的路径
const __filename = fileURLToPath(import.meta.url)
const __dirname = dirname(__filename)

// 读取 .auto-import.json 文件的内容，并将其解析为 JSON 对象
let autoImportConfig = { globals: {} }
try {
  autoImportConfig = JSON.parse(
    fs.readFileSync(path.resolve(__dirname, '.auto-import.json'), 'utf-8')
  )
} catch {
  // .auto-import.json 是构建产物，首次运行前可能不存在，忽略错误
}

export default [
  // 指定文件匹配规则
  {
    files: ['**/*.{js,mjs,cjs,ts,vue}']
  },
  // 指定全局变量和环境
  {
    languageOptions: {
      globals: {
        ...globals.browser,
        ...globals.node
      }
    }
  },
  // 扩展配置
  pluginJs.configs.recommended,
  ...tseslint.configs.recommended,
  ...pluginVue.configs['flat/recommended'],
  // 自定义规则
  {
    // 针对所有 JavaScript、TypeScript 和 Vue 文件应用以下配置
    files: ['**/*.{js,mjs,cjs,ts,vue}'],

    languageOptions: {
      globals: {
        // 合并从 autoImportConfig 中读取的全局变量配置
        ...autoImportConfig.globals,
        // TypeScript 全局命名空间
        Api: 'readonly'
      }
    },
    rules: {
      quotes: ['error', 'single'], // 使用单引号
      semi: ['error', 'never'], // 语句末尾不加分号
      'no-var': 'error', // 要求使用 let 或 const 而不是 var
      '@typescript-eslint/no-explicit-any': 'error', // B3（2026-08-21）：存量已全部标注/收口，升级为 error；新增由 scripts/check-new-any.mjs 拦截
      '@typescript-eslint/no-unused-vars': [
        'warn',
        {
          argsIgnorePattern: '^_',
          varsIgnorePattern: '^_',
          caughtErrorsIgnorePattern: '^_' // catch (_e) 豁免（错误对象常无需使用）
        }
      ],
      '@typescript-eslint/no-empty-object-type': 'off',
      '@typescript-eslint/no-require-imports': 'off',
      '@typescript-eslint/consistent-type-imports': [
        'warn',
        { prefer: 'type-imports', fixStyle: 'inline-type-imports' }
      ],
      '@typescript-eslint/ban-ts-comment': 'warn', // @ts-nocheck 存量文件逐步移除，暂不阻断
      'vue/no-mutating-props': 'error', // 禁止直接修改 Props，请使用 v-model 或 emit
      'vue/multi-word-component-names': 'off', // 禁用对 Vue 组件名称的多词要求检查
      'vue/no-unused-vars': ['warn', { ignorePattern: '^_' }],
      'vue/no-v-html': 'error', // v-html 有 XSS 风险，使用时必须确保内容已经 DOMPurify 净化
      'vue/require-default-prop': 'warn', // props 尽量提供默认值
      'vue/attribute-hyphenation': ['warn', 'always'], // prop 名使用 kebab-case
      'no-multiple-empty-lines': ['warn', { max: 1 }],
      'no-unexpected-multiline': 'error',
      'no-empty': 'off',
      'no-console': ['error', { allow: ['warn', 'error'] }],
      'no-debugger': 'error'
    }
  },
  // vue 规则
  {
    files: ['**/*.vue'],
    languageOptions: {
      parserOptions: {
        parser: tseslint.parser,
        ecmaFeatures: {
          jsx: true
        }
      }
    }
  },
  // 忽略文件
  {
    ignores: [
      'node_modules',
      'dist',
      'public',
      '.vscode/**',
      '.recycle-bin/**',
      'src/assets/**',
      'src/types/import/auto-imports.d.ts', // unplugin-auto-import 生成，勿 lint
      'src/types/import/components.d.ts', // unplugin-vue-components 生成，勿 lint
      'backend/**',
      'scripts/**',
      'htmlcov/**',
      'coverage/**',
      'artifacts/**',
      'deliverables/**',
      'src/views/system/gen-codes/**'
    ]
  },
  // 路由模块自定义规则
  {
    files: ['src/router/modules/**/*.ts'],
    plugins: {
      'local-rules': {
        rules: {
          'require-route-meta-fields': requireRouteMetaFields,
          'no-hardcoded-api-in-route': noHardcodedApiInRoute,
          'route-order-unique': routeOrderUnique,
          'route-name-convention': routeNameConvention
        }
      }
    },
    rules: {
      'local-rules/require-route-meta-fields': 'warn',
      'local-rules/no-hardcoded-api-in-route': 'error',
      'local-rules/route-order-unique': 'error',
      'local-rules/route-name-convention': 'warn'
    }
  },
  // ── 架构守护规则 ──────────────────────────────────────────────────────
  // 全局架构守护插件（只在此处定义一次）
  {
    files: ['src/**/*.{js,ts,vue}'],
    plugins: {
      'arch-guard': {
        rules: {
          'no-hooks-import': noHooksImport,
          'no-api-in-view': noApiInView,
          'no-hardcoded-colors': noHardcodedColors
        }
      }
    },
    rules: {
      'arch-guard/no-hooks-import': 'warn',
      'arch-guard/no-hardcoded-colors': 'warn'
    }
  },
  // views 层专属规则（插件已在上方定义，此处只设级别）
  {
    files: ['src/views/**/*.{js,ts,vue}'],
    rules: {
      'arch-guard/no-api-in-view': 'warn'
    }
  },
  // prettier 配置
  eslintPluginPrettierRecommended
]
