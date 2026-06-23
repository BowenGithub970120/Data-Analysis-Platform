import { type AppRouteRecord } from '@/types/router'

export const monitorRoutes: AppRouteRecord = {
  path: '/monitor',
  name: 'Monitor',
  component: '/index/index',
  meta: {
    title: 'menus.monitor.title',
    icon: 'ri:dashboard-line',
    order: 8,
    roles: ['R_SUPER', 'R_ADMIN']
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
        pageWrapperClass: 'is-full-width'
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
        pageWrapperClass: 'is-full-width'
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
        pageWrapperClass: 'is-full-width'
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
        pageWrapperClass: 'is-full-width'
      }
    },
    {
      path: 'cache',
      name: 'MonitorCache',
      component: '/monitor/cache',
      meta: {
        title: 'menus.monitor.cache',
        icon: 'ri:database-2-line',
        keepAlive: true
      }
    },
    {
      path: 'job',
      name: 'MonitorJob',
      component: '/monitor/job',
      meta: {
        title: 'menus.monitor.job',
        icon: 'ri:timer-2-line',
        keepAlive: true,
        pageWrapperClass: 'is-full-width'
      }
    }
  ]
}
