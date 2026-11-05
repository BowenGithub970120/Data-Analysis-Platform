import { defineConfig, loadEnv } from 'vite'
import type { ProxyOptions } from 'vite'
import type { IncomingMessage } from 'http'
import vue from '@vitejs/plugin-vue'
import vueJsx from '@vitejs/plugin-vue-jsx'
import path from 'path'
import { fileURLToPath } from 'url'
import tailwindcss from '@tailwindcss/vite'
import _vueDevTools from 'vite-plugin-vue-devtools'
import viteCompression from 'vite-plugin-compression'
import Components from 'unplugin-vue-components/vite'
import AutoImport from 'unplugin-auto-import/vite'
import ElementPlus from 'unplugin-element-plus/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'
import { createNoJekyllPlugin } from './src/plugins/nojekyll'
import { visualizer } from 'rollup-plugin-visualizer'

export default ({ mode }: { mode: string }) => {
  const root = process.cwd()
  const env = loadEnv(mode, root)
  const {
    VITE_VERSION,
    VITE_PORT,
    VITE_BASE_URL,
    VITE_API_URL,
    VITE_PYTHON_API_URL,
    VITE_OUT_DIR
  } = env

  // 仅在开发模式输出配置信息（生产构建不应在 CI 日志暴露 API URL）
  if (mode === 'development') {
    console.warn(`🔧 API_URL = ${VITE_API_URL}`)
    console.warn(`🔧 VERSION = ${VITE_VERSION}`)
    console.warn(`🔧 VITE_OUT_DIR = ${VITE_OUT_DIR}`)
  }

  const pythonApiTarget = (VITE_PYTHON_API_URL || 'http://127.0.0.1:8002').trim()
  const pythonProxy = {
    // ═══════════════════════════════════════════════════════════════
    // Vite Proxy 规则 — prefix 统一后 8 条（原 11 条，-27%）
    //
    // 所有 DDD 模块已统一为 /api/<domain> 前缀，
    // 被 /api 透传规则自动覆盖，新增模块无需改此文件。
    //
    // 核心设计：
    //   前端调用                 →   rewrite               →  后端实际路径
    //   /api/python/api/xxx      →   /api/xxx           （剥离双前缀）
    //   /api/python/xxx          →   /api/xxx
    //   /api/xxx              →   /api/xxx           （透传，覆盖所有 DDD 模块）
    //   /api/xxx                 →   /api/xxx           （兜底通配）
    //
    // 特殊规则（覆盖通行则的少数情况）：
    //   保护规则      inventory/market-data  含 /v1 前缀，避免被剥离规则误改
    //   复杂 rewrite  articles   query-string 特殊处理（→ /api/beef/articles）
    //   SSE 处理     backtrader 事件流不缓冲
    //
    // ⚠️ 新增 /api/* 后端路由：无需改此文件，已被 /api 透传规则覆盖
    // ⚠️ 顺序敏感：保护 → python-api → python → 特殊 rewrite → /api → 兜底 /api
    // ═══════════════════════════════════════════════════════════════

    // ── 1. 保护规则：含 /v1 的 python 子路径（必须排在剥离规则前，避免误匹配）──
    '/api/python/v1/market-data': {
      target: pythonApiTarget,
      changeOrigin: true,
      rewrite: (p: string) => p.replace(/^\/api\/python\/v1\/market-data\//, '/api/market-data/')
    },

    // ── 2. Python API 代理（按路径长度排序）──
    '/api/python/api': {
      target: pythonApiTarget,
      changeOrigin: true,
      rewrite: (p: string) => p.replace(/^\/api\/python\/api\//, '/api/')
    },
    '/api/python': {
      target: pythonApiTarget,
      changeOrigin: true,
      ws: true,
      rewrite: (p: string) => p.replace(/^\/api\/python\//, '/api/')
    },

    // ── 3. /api/* 复杂 rewrite ──
    // /api/articles 必须在 /api/beef 前，否则 /api/beef/articles 会被 /api/beef 先匹配
    // 导致缺少尾部斜杠 → FastAPI 307 → CORS
    '/api/articles': {
      target: pythonApiTarget,
      changeOrigin: true,
      // FastAPI @router.get("/") 要求精确匹配 /.../（单斜杠结尾），
      // query string 必须用 ? 分隔，否则被当成路径一部分导致 405
      rewrite: (p: string) => {
        const qi = p.indexOf('?')
        const raw = qi >= 0 ? p.slice(0, qi) : p
        const qs = qi >= 0 ? p.slice(qi) : ''
        let base = raw.replace(/^\/api\/articles/, '/api/beef/articles')
        // 确保以 / 结尾（FastAPI router 要求），且避免出现 /api/?
        if (!base.endsWith('/')) base += '/'
        return qs ? `${base}?${qs.slice(1)}` : base
      }
    },
    // /api/beef 域（cifer-monitor、meat-import、filter、wechat 等）
    // 放在 /api/articles 之后，避免抢走 /api/beef/articles 的匹配
    // 尾部斜杠策略：只对"根路径"（路径末尾为 router prefix 本身）加斜杠
    // 例如 /api/beef/articles?page=1 → 需要斜杠（router @get("/") 要求）
    // 但 /api/beef/articles/filter-options → 不需要（@get("/filter-options") 要求无斜杠）
    '/api/beef': {
      target: pythonApiTarget,
      changeOrigin: true,
      rewrite: (p: string) => {
        const qi = p.indexOf('?')
        const raw = qi >= 0 ? p.slice(0, qi) : p
        const qs = qi >= 0 ? p.slice(qi) : ''
        // 路径以 router prefix 本身结尾（如 /api/beef/articles、/api/beef/cifer-monitor）
        // 说明是 @get("/") 根路由，需要尾部斜杠
        // 否则是子路由（如 filter-options），不需要斜杠
        let base = raw
        if (!base.endsWith('/') && !raw.match(/\/api\/beef\/[^/]+\/[^/]+$/)) {
          base += '/'
        }
        return qs ? `${base}?${qs.slice(1)}` : base
      }
    },
    '/api/backtrader': {
      target: pythonApiTarget,
      changeOrigin: true,
      configure: (proxy: ProxyOptions) => {
        proxy.on?.('proxyRes', (proxyRes: IncomingMessage, req: IncomingMessage) => {
          if ((req.headers['accept'] || '').includes('text/event-stream')) {
            if (proxyRes.headers) {
              proxyRes.headers['cache-control'] = 'no-cache'
              proxyRes.headers['x-accel-buffering'] = 'no'
            }
          }
        })
      }
    },

    // ── 4. 通用兜底：覆盖所有未匹配的 /api/* 路由（新增模块无需改此文件）──
    // ws:true 支持爬虫等模块的 WebSocket 连接
    '/api': {
      target: pythonApiTarget,
      changeOrigin: true,
      ws: true,
      // FastAPI @router.get("/") 要求根路径以单斜杠结尾，不加会 307 重定向导致 CORS
      // 策略：仅对「根路径」（/api/<模块> 单段）补齐尾部斜杠；
      // 多段子路径（/api/<模块>/<资源>/<id>）保持原样透传，避免 307 往返
      rewrite: (p: string) => {
        const qi = p.indexOf('?')
        const raw = qi >= 0 ? p.slice(0, qi) : p
        const qs = qi >= 0 ? p.slice(qi) : ''
        let base = raw
        if (!base.endsWith('/') && /^\/api\/[^/]+$/.test(raw)) base += '/'
        return qs ? `${base}?${qs.slice(1)}` : base
      }
    }
  }

  return defineConfig({
    define: {
      __APP_VERSION__: JSON.stringify(VITE_VERSION)
    },
    base: VITE_BASE_URL,
    server: {
      port: Number(VITE_PORT) || 5173,
      proxy: {
        // Python 统一后端代理（/api/python/**）
        ...pythonProxy
      },
      host: true,
      // 优化 HMR 性能
      hmr: {
        overlay: true
      },
      // 排除训练时会被后端写入的目录，防止 HMR 误触发全页刷新
      // 根因: /market-insight/report 训练耗时 ~87s，期间后端写入 database/logs/模型文件
      // Vite 检测到文件变更 → 全页刷新 → fetch promise 丢失 → 训练状态丢失
      watch: {
        ignored: [
          '**/backend/**',
          '**/database/**',
          '**/deliverables/**',
          '**/logs/**',
          '**/coverage/**',
          '**/htmlcov/**',
          '**/*.db',
          '**/*.db-shm',
          '**/*.db-wal',
          '**/*.pkl',
          '**/*.log'
        ]
      },
      // 预热常用文件
      warmup: {
        clientFiles: [
          './src/main.ts',
          './src/App.vue',
          './src/router/index.ts',
          './src/store/index.ts'
        ]
      }
    },
    // ── vite preview 代理配置（pnpm run serve）────────────────────────────
    // 复用 dev server 的代理规则，确保 preview 模式下 /api/* 请求也能转发到后端
    preview: {
      port: 8200,
      host: true,
      proxy: {
        ...pythonProxy
      }
    },
    // 路径别名
    resolve: {
      alias: {
        '@': fileURLToPath(new URL('./src', import.meta.url)),
        '@views': resolvePath('src/views'),
        '@imgs': resolvePath('src/assets/images'),
        '@icons': resolvePath('src/assets/icons'),
        '@utils': resolvePath('src/utils'),
        '@stores': resolvePath('src/store'),
        '@styles': resolvePath('src/assets/styles'),
        // Element Plus 源码路径（unplugin-element-plus useSource 需要）
        '~element-plus': resolvePath('node_modules/element-plus')
      }
    },
    build: {
      target: 'esnext',
      outDir: VITE_OUT_DIR, //dist
      // Vite 7 的 chunk 警告只认这一个全局标量，无法表达「重型懒加载 vendor 白名单」。
      // 4000 kB = 当前实测最大 chunk（monaco ≈ 3647 kB）+ 余量。
      // 2026-11-05 起 monaco 改为**单一 chunk**（原按 esm/vs 目录切成 4 块）：
      // monaco 的 esm/vs/editor 内部模块存在循环依赖，切碎后跨 chunk 初始化顺序断裂，
      // 运行时抛 TDZ（Cannot access 'monaco_editor_core_star' before initialization），
      // 进 router.onError 后导致守卫全屏 loading 遮罩永不关闭（strategy 页卡死）。
      // **monaco 不可再切碎**，故本标量随之上调以消除噪音告警。
      // **真正的硬约束不在这里**，而是 scripts/chunk_budget_gate.mjs：
      // 入口 ≤ 500 kB、> 500 kB 的 chunk 必须登记白名单且体积冻结（+10% / +50 kB），
      // 新增大 chunk 一律拦截——monaco 单块已在基线登记（3561.8 kB）。
      // 本轮真实优化：入口 1427 → 262 kB。
      chunkSizeWarningLimit: 4000,
      minify: 'terser',
      sourcemap: false,
      terserOptions: {
        compress: {
          // 生产环境去除 console.log/debug/info，保留 console.error/warn
          drop_console: false,
          pure_funcs: ['console.log', 'console.debug', 'console.info'],
          // 生产环境去除 debugger
          drop_debugger: true
        }
      },
      // 首屏不预加载重依赖 chunk（echarts/monaco 仅特定页面需要）
      modulePreload: {
        polyfill: false,
        resolveDependencies: (_filename, deps) => {
          return deps.filter((d: string) => !d.includes('monaco') && !d.includes('echarts'))
        }
      },
      dynamicImportVarsOptions: {
        warnOnError: true,
        exclude: [],
        include: ['src/views/**/*.vue']
      },
      // 优化代码分割
      rollupOptions: {
        output: {
          manualChunks(id) {
            // ── 分包纪律（2026-11-04 消除 >500 kB 既有警告）─────────────────
            // 1. 优先按「包边界」拆分，避免把同一库的 ESM 模块切散导致初始化顺序问题；
            // 2. monaco 例外：单包 3.7 MB，按 esm/vs 一级目录切分；
            // 3. app 代码（非 node_modules）交回 Rollup 自动 code-split；
            // 4. 顺序敏感：更具体的包必须先于宽泛匹配（如 vue）判断。
            const path = id.replace(/\\/g, '/')
            if (!path.includes('node_modules')) return

            // 单体不可拆：单文件 ESM bundle，Rollup 无法再切分
            if (path.includes('@wangeditor')) return 'editor'
            if (path.includes('xlsx') || path.includes('exceljs')) return 'xlsx'
            if (path.includes('html2canvas')) return 'html2canvas'
            if (path.includes('sql-formatter') || path.includes('nearley')) return 'sql-formatter'
            if (
              path.includes('jspdf') ||
              path.includes('/pako/') ||
              path.includes('fast-png') ||
              path.includes('/fflate/') ||
              path.includes('iobuffer')
            )
              return 'jspdf'

            // monaco 生态：SQL 解析器（dt-sql-parser / antlr 系）独立成块；
            // monaco-editor 本体（含 @guolao 封装、editor/ 内部 contribution）必须打包为
            // 单一 chunk —— 其 esm/vs/editor 内部模块存在循环依赖，若按目录切碎会被拆到
            // 多个 chunk，运行时出现 TDZ（Cannot access 'monaco_editor_core_star' before
            // initialization），表现为路由守卫全屏 loading 永不关闭（strategy 页实测卡死）。
            if (
              path.includes('monaco-sql-languages') ||
              path.includes('dt-sql-parser') ||
              path.includes('antlr4ng') ||
              path.includes('antlr4-c3')
            )
              return 'monaco-sql'
            if (
              path.includes('monaco-editor') ||
              path.includes('@guolao') ||
              path.includes('@monaco-editor') ||
              path.includes('state-local')
            ) {
              return 'monaco'
            }

            // 图表：zrender 是 echarts 的独立渲染层
            if (path.includes('zrender')) return 'zrender'
            if (path.includes('echarts')) return 'echarts'

            // Element Plus 生态：核心与附属库分开
            if (path.includes('lodash-es') || path.includes('/lodash/')) return 'lodash'
            if (path.includes('@element-plus/icons-vue')) return 'element-icons'
            if (
              path.includes('@floating-ui') ||
              path.includes('@sxzz/popperjs-es') ||
              path.includes('async-validator') ||
              path.includes('@ctrl/tinycolor')
            )
              return 'element-deps'
            if (path.includes('element-plus')) return 'element-plus'

            // Vue 生态：先挑出可独立的大块，再落 vue-vendor
            if (path.includes('@vue-flow')) return 'vue-flow'
            if (path.includes('vue-i18n') || path.includes('@intlify')) return 'i18n'
            if (path.includes('vue-draggable-plus') || path.includes('sortablejs'))
              return 'draggable'
            if (path.includes('vue') || path.includes('pinia') || path.includes('vue-router'))
              return 'vue-vendor'

            // 原先混在入口 chunk 里的两个大块
            if (path.includes('@supabase')) return 'supabase'
            if (path.includes('highlight.js')) return 'highlightjs'
            if (path.includes('dayjs')) return 'dayjs'
          },
          // 优化 chunk 加载优先级
          chunkFileNames: 'assets/[name]-[hash].js',
          entryFileNames: 'assets/[name]-[hash].js'
        }
      }
    },
    plugins: [
      vue(),
      vueJsx(),
      tailwindcss(),
      // 自动按需导入 API
      AutoImport({
        imports: [
          'vue',
          'vue-router',
          {
            // pinia: 排除 storeToRefs（使用 @/store 的安全版本防止 Pinia 3 null 崩溃）
            pinia: [
              'defineStore',
              'createPinia',
              'acceptHMRUpdate',
              'getActivePinia',
              'setActivePinia'
            ],
            '@/store': ['storeToRefs']
          },
          '@vueuse/core',
          {
            'element-plus': [
              // 仅保留服务类（非组件，resolver 无法自动处理）
              // 注意：显式 import 请使用 @/utils/element 以支持 tree-shaking
              'ElLoading',
              'ElMessage',
              'ElMessageBox',
              'ElNotification'
            ]
          }
        ],
        dts: 'src/types/import/auto-imports.d.ts',
        eslintrc: {
          enabled: true,
          filepath: './.auto-import.json',
          globalsPropValue: true
        }
      }),
      // 自动按需导入组件
      Components({
        dts: 'src/types/import/components.d.ts',
        resolvers: [ElementPlusResolver()]
      }),
      // 按需定制主题配置
      ElementPlus({
        useSource: true
      }),
      // 压缩
      viteCompression({
        verbose: false, // 是否在控制台输出压缩结果
        disable: false, // 是否禁用
        algorithm: 'gzip', // 压缩算法
        ext: '.gz', // 压缩后的文件名后缀
        threshold: 10240, // 只有大小大于该值的资源会被处理 10240B = 10KB
        deleteOriginFile: false // 压缩后是否删除原文件
      }),
      // 压缩
      viteCompression({
        verbose: false,
        disable: false,
        algorithm: 'brotliCompress',
        ext: '.br',
        threshold: 10240,
        deleteOriginFile: false
      }),
      // vueDevTools(),
      createNoJekyllPlugin(VITE_OUT_DIR),
      // Bundle 可视化分析
      visualizer({
        filename: './dist/stats.html',
        open: false,
        gzipSize: true,
        brotliSize: true
      })
    ],
    // 依赖预构建：避免运行时重复请求与转换，提升首次加载速度
    optimizeDeps: {
      // 明确指定入口文件，避免扫描 backend/ 等非前端目录
      entries: ['index.html', 'src/main.ts'],
      include: [
        'vue',
        'vue-router',
        'pinia',
        'element-plus/es',
        '@element-plus/icons-vue',
        'echarts/core',
        'echarts/charts',
        'echarts/components',
        'echarts/renderers',
        'dayjs',
        'nprogress',
        '@vueuse/core'
      ],
      // 排除不需要预构建的大型依赖
      exclude: ['monaco-editor', 'monaco-sql-languages'],
      // 强制预构建，即使在 node_modules 中
      force: false
    },
    css: {
      preprocessorOptions: {
        // sass variable and mixin
        scss: {
          api: 'modern-compiler',
          silenceDeprecations: ['if-function', 'legacy-js-api'],
          additionalData: `
            @use "@styles/core/variables.scss" as *;
          `
        }
      },
      postcss: {
        plugins: [
          {
            postcssPlugin: 'internal:charset-removal',
            AtRule: {
              charset: (atRule) => {
                if (atRule.name === 'charset') {
                  atRule.remove()
                }
              }
            }
          }
        ]
      }
    }
  })
}

const __dirname = path.dirname(fileURLToPath(import.meta.url))

function resolvePath(paths: string) {
  return path.resolve(__dirname, paths)
}
