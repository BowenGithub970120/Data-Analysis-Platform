import { type AppRouteRecord } from '@/types/router'

export const systemRoutes: AppRouteRecord = {
  path: '/system',
  name: 'System',
  component: '/index/index',
  meta: {
    title: 'menus.system.title',
    icon: 'ri:settings-3-line',
    order: 7,
    roles: ['R_SUPER', 'R_ADMIN'],
    keepAlive: false,
    authMark: 'system'
  },
  children: [
    {
      path: 'user',
      name: 'SystemUser',
      component: '/system/user',
      meta: {
        title: 'menus.system.user',
        icon: 'ri:user-settings-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        authMark: 'iam:user',
        authActions: ['resetPassword', 'operation'],
        authExcludeActions: ['export'],
        order: 7.1
      }
    },
    {
      path: 'role',
      name: 'SystemRole',
      component: '/system/role',
      meta: {
        title: 'menus.system.role',
        icon: 'ri:shield-user-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        authMark: 'iam:role',
        authActions: ['assign_menu', 'assign_button', 'assign_user', 'operation'],
        authExcludeActions: ['export'],
        order: 7.11
      }
    },
    {
      path: 'menu',
      name: 'SystemMenu',
      component: '/system/menu',
      meta: {
        title: 'menus.system.menu',
        icon: 'ri:menu-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        authMark: 'iam:menu',
        authActions: ['operation'],
        order: 0
      }
    },
    {
      path: 'departments',
      name: 'SystemDepartments',
      component: '/system/departments',
      meta: {
        title: 'menus.system.departments',
        icon: 'ri:organization-chart',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        authMark: 'iam:dept',
        authActions: ['operation'],
        order: 0.01
      }
    },
    {
      path: 'notification',
      name: 'SystemNotification',
      component: '/system/notification',
      meta: {
        title: 'menus.system.notification',
        icon: 'ri:notification-3-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        authMark: 'iam:notification',
        authActions: ['clear', 'operation'],
        authExcludeActions: ['export'],
        order: 0.02
      }
    },
    {
      path: 'crawler-console',
      name: 'SystemCrawlerConsole',
      component: '/system/crawler-console/index',
      meta: {
        title: 'menus.system.crawlerConsole',
        icon: 'ri:radar-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'system:crawler-console',
        authActions: ['start', 'stop', 'restart', 'view-log', 'operation'],
        order: 0.03
      }
    },
    {
      path: 'user-center',
      name: 'UserCenter',
      component: '/system/user-center',
      meta: {
        title: 'menus.system.userCenter',
        icon: 'ri:user-heart-line',
        isHide: true,
        keepAlive: true,
        authMark: 'system:user-center',
        authActions: ['operation'],
        order: 0.04
      }
    },
    {
      path: 'gen-codes',
      name: 'SystemGenCodes',
      component: '/system/gen-codes/index',
      meta: {
        title: 'menus.system.codeGenerator',
        icon: 'ri:file-code-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        authMark: 'system:gen-codes',
        authActions: ['generate', 'operation'],
        order: 0.05
      }
    },
    {
      path: 'llm-settings',
      name: 'SystemLLMSettings',
      component: '/system/llm-settings/index',
      meta: {
        title: 'menus.system.llmSettings',
        icon: 'ri:robot-2-line',
        order: 7.5,
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        authMark: 'system:llm-settings',
        authActions: ['operation']
      }
    }
  ]
}
