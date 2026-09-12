import { type AppRouteRecord } from '@/types/router'

export const marketAnalysisRoutes: AppRouteRecord = {
  path: '/market-analysis',
  name: 'MarketAnalysis',
  component: '/index/index',
  meta: {
    title: 'menus.marketAnalysis.title',
    icon: 'ri:line-chart-line',
    order: 5,
    roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
    keepAlive: false,
    authMark: 'marketanalysis'
  },
  children: [
    {
      path: 'overview',
      name: 'MarketOverview',
      component: '/market-analysis/overview',
      meta: {
        title: 'menus.marketAnalysis.overview',
        icon: 'ri:eye-line',
        order: 1,
        keepAlive: true,
        isHide: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'market-analysis:overview',
        authExcludeActions: ['add', 'edit', 'delete', 'export']
      }
    },
    {
      path: 'data',
      name: 'MarketData',
      component: '/market-analysis/data/index',
      meta: {
        title: 'menus.marketAnalysis.data',
        icon: 'ri:database-line',
        order: 2,
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'market-analysis:market-data'
      }
    },
    {
      path: 'macro-analysis',
      name: 'MacroAnalysis',
      component: '/market-analysis/macro-analysis/index',
      meta: {
        title: 'menus.marketAnalysis.macroAnalysis',
        icon: 'ri:bar-chart-box-line',
        order: 3,
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'market-analysis:macro-analysis'
      }
    },
    {
      path: 'insight',
      name: 'MarketInsight',
      component: '/market-analysis/insight/index',
      meta: {
        title: 'menus.marketAnalysis.insight',
        icon: 'ri:search-eye-line',
        order: 4,
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'market-analysis:insight'
      }
    },
    {
      path: 'sktime',
      name: 'MarketSktime',
      component: '/market-analysis/sktime/index',
      meta: {
        title: 'menus.marketAnalysis.sktime',
        icon: 'ri:timeline-view',
        order: 5,
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'market-analysis:sktime'
      }
    },
    {
      path: 'beef-articles',
      name: 'MarketBeefArticleList',
      component: '/market-analysis/beef-articles/index',
      meta: {
        title: 'menus.marketAnalysis.beefArticleList',
        icon: 'ri:file-list-3-line',
        order: 6,
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
        pageWrapperClass: 'is-full-width',
        authMark: 'market-analysis:beef-articles'
      }
    },
    {
      path: 'cattle-global/comparison',
      name: 'CattleGlobalSourceComparison',
      component: '/market-analysis/cattle-global/multi-source-comparison/index',
      meta: {
        title: 'menus.marketAnalysis.cattleGlobalComparison',
        icon: 'ri-grid-line',
        order: 8,
        keepAlive: true,
        isHide: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'market-analysis:source-comparison'
      }
    },
    {
      path: 'cattle-global/licenses',
      name: 'CattleGlobalLicenseRegistry',
      component: '/market-analysis/cattle-global/license-registry/index',
      meta: {
        title: 'menus.marketAnalysis.cattleGlobalLicenseRegistry',
        icon: 'ri-shield-check-line',
        order: 9,
        keepAlive: true,
        isHide: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'market-analysis:license-registry'
      }
    },
    {
      path: 'bi-visualization',
      name: 'MarketBiVisualization',
      component: '',
      meta: {
        title: 'menus.marketAnalysis.biVisualization',
        icon: 'ri:dashboard-3-line',
        order: 7,
        isIframe: true,
        // 生产环境必须在 .env.production 中设置 VITE_DATAEASE_URL
        // fallback 改为空字符串，避免生产环境回落到 localhost:8100
        link: import.meta.env.VITE_DATAEASE_URL || '',
        keepAlive: false,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'market-analysis:bi-visualization'
      }
    }
  ]
}
