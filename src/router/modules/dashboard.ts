import { type AppRouteRecord } from '@/types/router'

export const dashboardRoutes: AppRouteRecord = {
  name: 'Dashboard',
  path: '/dashboard',
  component: '/index/index',
  meta: {
    title: 'menus.dashboard.title',
    icon: 'ri:pie-chart-line',
    order: 1,
    roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
    keepAlive: false,
    authMark: 'dashboard'
  },
  children: [
    {
      path: 'console',
      name: 'Console',
      component: '/dashboard/console',
      meta: {
        title: 'menus.dashboard.console',
        icon: 'ri:dashboard-3-line',
        keepAlive: false,
        fixedTab: true,
        pageWrapperClass: 'is-full-width',
        authMark: 'dashboard',
        authExcludeActions: ['add', 'edit', 'delete', 'export'],
        order: 1.1
      }
    }
  ]
}
