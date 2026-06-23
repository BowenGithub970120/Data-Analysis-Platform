import App from './App.vue'
import { createApp } from 'vue'
import { initStore } from './store'                 // Store
import { initRouter } from './router'               // Router
import language from './locales'                    // 国际化
import '@styles/core/tailwind.css'                  // tailwind
import '@styles/index.scss'                         // 样式
import 'remixicon/fonts/remixicon.css'              // Remix Icon 字体图标（仅首屏全局加载，25KB）
import '@utils/sys/console.ts'                      // 控制台输出内容
import '@utils/ui/iconify-loader'                   // 离线图标集（Iconify SVG 渲染，避免 CDN 请求）
import { setupGlobDirectives } from './directives'
import { setupErrorHandle } from './utils/sys/error-handle'
import { initLogService } from './services/logs/init' // 本地日志服务

document.addEventListener(
  'touchstart',
  function () {},
  { passive: false }
)

// 初始化本地日志服务
initLogService()

const app = createApp(App)
initStore(app)
initRouter(app)
setupGlobDirectives(app)
setupErrorHandle(app)

app.use(language)
app.mount('#app')
