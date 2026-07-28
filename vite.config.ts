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
    // 所有 DDD 模块已统一为 /api/v1/<domain> 前缀，
    // 被 /api/v1 透传规则自动覆盖，新增模块无需改此文件。
    //
    // 核心设计：
    //   前端调用                 →   rewrite               →  后端实际路径
    //   /api/python/api/xxx      →   /api/v1/xxx           （剥离双前缀）
    //   /api/python/xxx          →   /api/v1/xxx
    //   /api/v1/xxx              →   /api/v1/xxx           （透传，覆盖所有 DDD 模块）
    //   /api/xxx                 →   /api/v1/xxx           （兜底通配）
    //
    // 特殊规则（覆盖通行则的少数情况）：
    //   保护规则      inventory/market-data  含 /v1 前缀，避免被剥离规则误改
    //   复杂 rewrite  articles   query-string 特殊处理（→ /api/v1/beef/articles）
    //   SSE 处理     backtrader 事件流不缓冲
    //
    // ⚠️ 新增 /api/v1/* 后端路由：无需改此文件，已被 /api/v1 透传规则覆盖
    // ⚠️ 顺序敏感：保护 → python-api → python → 特殊 rewrite → /api/v1 → 兜底 /api
    // ═══════════════════════════════════════════════════════════════

    // ── 1. 保护规则：含 /v1 前缀的路径（必须排在剥离规则前，避免双 /v1）──
    '/api/python/v1/market-data': {
      target: pythonApiTarget,
      changeOrigin: true,
      rewrite: (p: string) => p.replace(/^\/api\/python\/v1\/market-data\//, '/api/v1/market-data/')
    },

    // ── 2. Python API 代理（按路径长度排序）──
    '/api/python/api': {
      target: pythonApiTarget,
      changeOrigin: true,
      rewrite: (p: string) => p.replace(/^\/api\/python\/api\//, '/api/v1/')
    },
    '/api/python': {
      target: pythonApiTarget,
      changeOrigin: true,
      ws: true,
      rewrite: (p: string) => p.replace(/^\/api\/python\//, '/api/v1/')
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
        let base = raw.replace(/^\/api\/articles/, '/api/v1/beef/articles')
        // 确保以 / 结尾（FastAPI router 要求），且避免出现 /api/v1/?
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
        let base = raw.replace(/^\/api\/beef/, '/api/v1/beef')
        // 路径以 router prefix 本身结尾（如 /api/v1/beef/articles、/api/v1/beef/cifer-monitor）
        // 说明是 @get("/") 根路由，需要尾部斜杠
        // 否则是子路由（如 filter-options），不需要斜杠
        if (!base.endsWith('/') && !raw.match(/\/api\/beef\/[^/]+\/[^/]+$/)) {
          base += '/'
        }
        return qs ? `${base}?${qs.slice(1)}` : base
      }
    },
    '/api/backtrader': {
      target: pythonApiTarget,
      changeOrigin: true,
      rewrite: (p: string) => p.replace(/^\/api\//, '/api/v1/'),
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

    // ── 4. /api/v1/* 透传（覆盖所有 DDD 模块，新增模块无需改此文件）──
    // 必须在通用 /api 前，避免误 rewrite 为 /api/v1/v1/*
    // ws:true 支持爬虫等模块的 WebSocket 连接
    '/api/v1': {
      target: pythonApiTarget,
      changeOrigin: true,
      ws: true
    },

    // ── 5. 通用兜底：/api/XXX → /api/v1/XXX（覆盖所有未匹配的 /api/* 路由）──
    '/api': {
      target: pythonApiTarget,
      changeOrigin: true,
      // FastAPI router 要求尾部斜杠，不加会 302 重定向导致 CORS
      // 在 proxy 层直接补齐尾部斜杠，避免浏览器直连后端
      rewrite: (p: string) => {
        const qi = p.indexOf('?')
        const raw = qi >= 0 ? p.slice(0, qi) : p
        const qs = qi >= 0 ? p.slice(qi) : ''
        let base = raw.replace(/^\/api\//, '/api/v1/')
        // 确保以 / 结尾（FastAPI router 要求），且避免出现 /api/v1/?
        if (!base.endsWith('/')) base += '/'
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
      chunkSizeWarningLimit: 500,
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
            // 仅对大体积 vendor 做固定分组，app 代码由 Rollup 自动 code-split
            if (id.includes('node_modules')) {
              if (id.includes('echarts')) return 'echarts'
              if (id.includes('element-plus') || id.includes('@element-plus')) return 'element-plus'
              if (id.includes('monaco-editor') || id.includes('monaco-sql')) return 'monaco'
              if (id.includes('@wangeditor')) return 'editor'
              if (id.includes('xlsx') || id.includes('exceljs')) return 'xlsx'
              if (id.includes('jspdf')) return 'jspdf'
              if (id.includes('vue') || id.includes('pinia') || id.includes('vue-router'))
                return 'vue-vendor'
              if (id.includes('dayjs')) return 'dayjs'
            }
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
