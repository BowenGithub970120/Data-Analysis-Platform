import { type AppRouteRecord } from '@/types/router'

export const monitorRoutes: AppRouteRecord = {
  path: '/monitor',
  name: 'Monitor',
  component: '/index/index',
  meta: {
    title: 'menus.monitor.title',
    icon: 'ri:dashboard-line',
    order: 8,
    roles: ['R_SUPER', 'R_ADMIN'],
    keepAlive: false,
    authMark: 'monitor'
  },
  children: [
    {
      path: 'server-monitor',
      name: 'MonitorServerMonitor',
      component: '/monitor/server-monitor',
      meta: {
        title: 'menus.monitor.serverMonitor',
        icon: 'ri:server-line',
        keepAlive: true,
        pageWrapperClass: 'is-full-width',
        authMark: 'monitor:server-monitor',
        order: 8.1
      }
    },
    {
      path: 'online-users',
      name: 'MonitorOnlineUsers',
      component: '/monitor/online-users',
      meta: {
        title: 'menus.monitor.onlineUsers',
        icon: 'ri:user-line',
        keepAlive: true,
        pageWrapperClass: 'is-full-width',
        authMark: 'monitor:online-users',
        authActions: ['forceLogout', 'operation'],
        authExcludeActions: ['export'],
        order: 8.11
      }
    },
    {
      path: 'logs',
      name: 'MonitorLogs',
      component: '/monitor/logs',
      meta: {
        title: 'menus.monitor.logs',
        icon: 'ri:file-list-line',
        keepAlive: true,
        pageWrapperClass: 'is-full-width',
        authMark: 'monitor:logs',
        authActions: ['clear', 'view', 'operation'],
        order: 0
      }
    },
    {
      path: 'ip-whitelist',
      name: 'MonitorIPWhitelist',
      component: '/monitor/ip-whitelist',
      meta: {
        title: 'menus.monitor.ipWhitelist',
        icon: 'ri:shield-check-line',
        keepAlive: true,
        pageWrapperClass: 'is-full-width',
        authMark: 'monitor:ip',
        authActions: ['operation'],
        authExcludeActions: ['export'],
        order: 0.01
      }
    },
    {
      path: 'cache',
      name: 'MonitorCache',
      component: '/monitor/cache',
      meta: {
        title: 'menus.monitor.cache',
        icon: 'ri:database-2-line',
        keepAlive: true,
        authMark: 'monitor:cache',
        order: 0.02
      }
    }
  ]
}
