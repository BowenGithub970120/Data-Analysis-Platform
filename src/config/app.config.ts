/**
 * 前端统一配置管理
 *
 * 所有前端运行时配置从此模块导出，禁止在组件中直接 import.meta.env.XXX。
 * 修改配置只需改此文件和 .env.development。
 *
 * 用法：
 *   import { appConfig } from '@/config/app.config'
 *   appConfig.apiBaseUrl
 *   appConfig.supabaseUrl
 */

// ━━━ 服务端口 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
export const appConfig = {
  /** 前端开发端口 */
  port: Number(import.meta.env.VITE_PORT) || 5173,

  /** 应用版本 */
  version: import.meta.env.VITE_VERSION || '3.0.1',

  // ━━━ API 基础路径 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  /** API 基础 URL（Vite 代理前缀） */
  apiBaseUrl: import.meta.env.VITE_API_URL || '/api',

  /** Python 后端代理 URL */
  pythonApiUrl: import.meta.env.VITE_PYTHON_API_URL || 'http://127.0.0.1:8002',

  /** 市场数据 API URL */
  marketDataApiUrl: import.meta.env.VITE_MARKET_DATA_API_URL || '',

  // ━━━ Supabase ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  /** Supabase 项目 URL */
  supabaseUrl: import.meta.env.VITE_SUPABASE_URL || '',

  /** Supabase 匿名 Key */
  supabaseKey: import.meta.env.VITE_SUPABASE_KEY || '',

  // ━━━ 访问模式 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  /** 访问模式 */
  accessMode: import.meta.env.VITE_ACCESS_MODE || 'rbac',

  // ━━━ 构建配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  /** 输出目录 */
  outDir: import.meta.env.VITE_OUT_DIR || 'dist',

  // ━━━ 运行环境 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  /** 是否开发环境 */
  get isDev(): boolean {
    return import.meta.env.DEV
  },

  /** 是否生产环境 */
  get isProd(): boolean {
    return import.meta.env.PROD
  }
} as const

/**
 * API 路径常量
 * 后端各模块的 URL 前缀，统一在此定义
 */
export const API_PREFIX = {
  /** 回测引擎 */
  BACKTRADER: '/api/v1/backtrader',
  /** 回测管理（DDD 轨道：CRUD 端点） */
  BACKTEST: '/api/v1/backtest',
  /** 风控管理 */
  RISK_MANAGER: '/api/v1/risk',
  /** 因子分析 */
  FACTOR: '/api/v1/factor',
  /** 模拟交易 */
  PAPER_TRADE: '/api/v1/paper',
  /** 数据中心（顶层 data-center 菜单：DDD 数据源注册管理） */
  DATA_CENTER: '/api/v1/datacenter',
  /** 量化数据中心（quant-analysis/data-center 菜单：真实库浏览/预览/质检） */
  QUANT_DATA_CENTER: '/api/v1/quant/datacenter',
  /** 策略模板库 */
  STRATEGY_TEMPLATE: '/api/v1/strategy-templates',
  /** 策略管理（Legacy 轨道：registry/code/library 端点） */
  STRATEGY: '/api/v1/strategy',
  /** 策略管理（DDD 轨道：CRUD 列表端点） */
  STRATEGIES: '/api/v1/strategies',
  /** 绩效分析 */
  PERFORMANCE: '/api/v1/performance',
  /** 量化告警 */
  ALERTS: '/api/v1/alerts',
  /** 回测对比 */
  COMPARISON: '/api/v1/comparison',
  /** 报告导出 */
  REPORTS: '/api/v1/reports',
  /** 实盘网关 */
  GATEWAY: '/api/v1/gateway',
  /** 市场环境 */
  REGIME: '/api/v1/regime',
  /** 实盘交易 */
  EXCHANGE: '/api/v1/exchange',
  /** 实验管道 */
  EXPERIMENT: '/api/v1/experiment',
  /** 工作流 */
  WORKFLOW: '/api/v1/workflow',
  /** 通知推送 */
  NOTIFICATION: '/api/v1/notification',
  /** 策略评分 */
  SCORING: '/api/v1/scoring',
  /** EasyXT 统一 */
  EASYXT: '/api/v1/easyxt',
  /** 仪表盘 */
  DASHBOARD: '/api/v1/quant/dashboard',
  /** 量化桥接 */
  QUANT_BRIDGE: '/api/v1/quant-bridge',
  /** 市场洞察 */
  MARKET_INSIGHT: '/api/v1/market-insight',
  /** 时间序列 */
  MARKET_SKTIME: '/api/v1/market-sktime',
  /** 市场数据 */
  MARKET_DATA: '/api/v1/market-data',
  /** 利润分析 */
  PROFIT: '/api/v1/business/profit',
  /** 系统监控 */
  MONITOR: '/api/v1/monitor',
  /** 实时行情 */
  REALTIME: '/api/v1/realtime',
  /** 盈亏平衡 */
  BREAK_EVEN: '/api/v1/break-even',
  /** 字典管理 */
  DICT: '/api/v1/dict',
  /** 基础数据 */
  BASE_DATA: '/api/v1/base-data',
  /** 牛肉文章管理（beef 域） */
  BEEF_ARTICLES: '/api/v1/beef/articles',
  /** 资讯爬虫（beef 域） */
  ARTICLE_CRAWLER: '/api/v1/article-crawler',
  /** 综合价格数据 */
  MARKET_PRICES: '/api/v1/market-data/prices',
  /** 宏观数据 */
  MACRO_DATA: '/api/v1/market-data/macro',
  /** 宏观分析 */
  MACRO_ANALYSIS: '/api/v1/macro-analysis',
  /** 期货折价现货模型 */
  FUTURES_DISCOUNT: '/api/v1/futures-discount',
  /** Ollama AI 聊天 */
  OLLAMA: '/api/v1/ollama',
  /** 大模型 API 设置 */
  LLM: '/api/v1/llm',
  /** Cattle Global 数据查询 API（DDD 重构后的新接口） */
  CATTLE_GLOBAL: '/api/v1/cattle-global',
  /** 海运运价数据采集与查询 API（挂载在 cattle-global 路由下） */
  SHIPPING: '/api/v1/cattle-global/shipping',
  /** 爬虫进程管理 */
  CRAWLER_PROCESS: '/api/v1/crawler/process'
} as const
