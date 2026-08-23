import { type AppRouteRecord } from '@/types/router'

export const businessAnalysisRoutes: AppRouteRecord = {
  path: '/business-analysis',
  name: 'BusinessAnalysis',
  component: '/index/index',
  meta: {
    title: 'menus.businessAnalysis.title',
    icon: 'ri:bar-chart-box-line',
    order: 2,
    roles: ['R_SUPER', 'R_ADMIN'],
    keepAlive: false,
    authMark: 'businessanalysis'
  },
  children: [
    {
      path: 'profit-analysis',
      name: 'ProfitAnalysis',
      component: '/business-analysis/profit-analysis',
      meta: {
        title: 'menus.businessAnalysis.profitAnalysis',
        icon: 'ri:money-dollar-circle-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'business-analysis:profit-analysis',
        authActions: ['import', 'export-detail', 'operation'],
        order: 2.1
      }
    },
    {
      path: 'break-even-analysis',
      name: 'BreakEvenAnalysis',
      component: '/business-analysis/break-even-analysis',
      meta: {
        title: 'menus.businessAnalysis.breakEvenAnalysis',
        icon: 'ri:calculator-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'business-analysis:break-even-analysis',
        authActions: ['import', 'operation'],
        order: 2.11
      }
    }
  ]
}
