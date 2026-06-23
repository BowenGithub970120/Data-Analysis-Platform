import { type AppRouteRecord } from '@/types/router'

export const marketAnalysisRoutes: AppRouteRecord = {
  path: '/market-analysis',
  name: 'MarketAnalysis',
  component: '/index/index',
  meta: {
    title: 'menus.marketAnalysis.title',
    icon: 'ri:line-chart-line',
    order: 5,
    roles: ['R_SUPER', 'R_ADMIN']
  },
  children: [
    {
      path: 'overview',
      name: 'MarketOverview',
      component: '/market-analysis/overview',
      meta: {
        title: 'menus.marketAnalysis.overview',
        icon: 'ri:eye-line',
        keepAlive: true,
        isHide: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width'
      }
    },
    {
      path: 'data',
      name: 'MarketData',
      component: '/market-analysis/data/index',
      meta: {
        title: 'menus.marketAnalysis.data',
        icon: 'ri:database-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width'
      }
    },
    {
      path: 'macro-analysis',
      name: 'MacroAnalysis',
      component: '/market-analysis/macro-analysis/index',
      meta: {
        title: 'menus.marketAnalysis.macroAnalysis',
        icon: 'ri:bar-chart-box-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width'
      }
    },
    {
      path: 'insight',
      name: 'MarketInsight',
      component: '/market-analysis/insight/index',
      meta: {
        title: 'menus.marketAnalysis.insight',
        icon: 'ri:search-eye-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width'
      }
    },
    {
      path: 'sktime',
      name: 'MarketSktime',
      component: '/market-analysis/sktime/index',
      meta: {
        title: 'menus.marketAnalysis.sktime',
        icon: 'ri:timeline-view',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width'
      }
    },
    {
      path: 'beef-articles',
      name: 'MarketBeefArticleList',
      component: '/market-analysis/beef-articles/index',
      meta: {
        title: 'menus.marketAnalysis.beefArticleList',
        icon: 'ri:file-list-3-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width'
      }
    },
    {
      path: 'bi-visualization',
      name: 'MarketBiVisualization',
      component: '',
      meta: {
        title: 'menus.marketAnalysis.biVisualization',
        icon: 'ri:dashboard-3-line',
        isIframe: true,
        // 生产环境必须在 .env.production 中设置 VITE_DATAEASE_URL
        // fallback 改为空字符串，避免生产环境回落到 localhost:8100
        link: import.meta.env.VITE_DATAEASE_URL || '',
        keepAlive: false,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width'
      }
    }
  ]
}
