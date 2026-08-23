import { type AppRouteRecord } from '@/types/router'

export const dataCenterRoutes: AppRouteRecord = {
  path: '/data-center',
  name: 'DataCenter',
  component: '/index/index',
  meta: {
    title: 'menus.dataCenter.title',
    icon: 'ri:database-2-line',
    order: 9,
    roles: ['R_SUPER', 'R_ADMIN'],
    keepAlive: false,
    authMark: 'datacenter'
  },
  children: [
    {
      path: 'base-data',
      name: 'DataCenterBaseData',
      component: '/data-center/base-data',
      meta: {
        title: 'menus.dataCenter.baseData',
        icon: 'ri:database-2-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'data:basedata',
        authActions: ['addTab', 'editTab', 'deleteTab', 'manage', 'operation'],
        order: 9.1
      }
    },
    {
      path: 'dict',
      name: 'DataCenterDict',
      component: '/data-center/dict',
      meta: {
        title: 'menus.dataCenter.dict',
        icon: 'ri:book-2-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'data:dict',
        authActions: ['batchDelete', 'operation'],
        order: 9.11
      }
    },
    {
      path: 'sql-console',
      name: 'DataCenterSqlConsole',
      component: '/data-center/sql-console',
      meta: {
        title: 'menus.dataCenter.sqlConsole',
        icon: 'ri:terminal-box-line',
        keepAlive: true,
        roles: ['R_SUPER'],
        pageWrapperClass: 'is-full-width',
        authMark: 'data:sql-console',
        order: 0
      }
    },
    {
      path: 'attachment',
      name: 'DataCenterAttachment',
      component: '/data-center/attachment',
      meta: {
        title: 'menus.dataCenter.attachment',
        icon: 'ri:attachment-2',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'data:attachment',
        order: 0.01
      }
    }
  ]
}
