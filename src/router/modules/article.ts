import { type AppRouteRecord } from '@/types/router'

export const articleRoutes: AppRouteRecord = {
  path: '/article',
  name: 'Article',
  component: '/index/index',
  meta: {
    title: 'menus.article.title',
    icon: 'ri:article-line',
    order: 10,
    roles: ['R_SUPER', 'R_ADMIN'],
    keepAlive: false,
    authMark: 'article'
  },
  children: [
    {
      path: 'list',
      name: 'ArticleList',
      component: '/article/list/index',
      meta: {
        title: 'menus.article.list',
        icon: 'ri:file-list-3-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'article',
        order: 10.1
      }
    },
    {
      path: 'detail/:id',
      name: 'ArticleDetail',
      component: '/article/detail/index',
      meta: {
        title: 'menus.article.detail',
        icon: 'ri:file-text-line',
        isHide: true, // 隐藏路由，不在菜单中显示,
        keepAlive: false,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'article',
        order: 10.11
      }
    },
    {
      path: 'publish',
      name: 'ArticlePublish',
      component: '/article/publish/index',
      meta: {
        title: 'menus.article.publish',
        icon: 'ri:send-plane-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'article',
        order: 0
      }
    },
    {
      path: 'content',
      name: 'ContentManagement',
      component: '/article/content/index',
      meta: {
        title: 'menus.article.content',
        icon: 'ri:file-edit-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'article:content',
        order: 0.01
      }
    },
    {
      path: 'statistics',
      name: 'ArticleStatistics',
      component: '/article/statistics/index',
      meta: {
        title: 'menus.article.statistics',
        icon: 'ri:bar-chart-grouped-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        authMark: 'article:statistics',
        order: 0.02
      }
    },
    {
      path: 'recycle',
      name: 'ArticleRecycle',
      component: '/article/recycle/index',
      meta: {
        title: 'menus.article.recycle',
        icon: 'ri:delete-bin-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'article:recycle',
        authActions: ['restore', 'clear', 'operation'],
        order: 0.03
      }
    }
  ]
}
