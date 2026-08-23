/**
 * 客户分析模块路由定义
 *
 * @note 暂未上线：此模块未注册到 routeModules（见 index.ts）
 * 原因：3个子页面全部 isHide:true，功能尚未完成开发
 * 上线条件：完成页面开发后在 index.ts 重新添加 customerAnalysisRoutes
 */
import { type AppRouteRecord } from '@/types/router'

export const customerAnalysisRoutes: AppRouteRecord = {
  path: '/customer-analysis',
  name: 'CustomerAnalysis',
  component: '/index/index',
  meta: {
    title: 'menus.customerAnalysis.title',
    icon: 'ri:user-search-line',
    isHide: true,
    order: 3,
    roles: ['R_SUPER', 'R_ADMIN'],
    keepAlive: false,
    authMark: 'customeranalysis'
  },
  children: [
    {
      path: 'basic-info',
      name: 'CustomerBasicInfo',
      component: '/customer-analysis/basic-info',
      meta: {
        title: 'menus.customerAnalysis.basicInfo',
        icon: 'ri:user-3-line',
        keepAlive: true,
        isHide: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'customer-analysis:basic-info',
        authActions: ['import', 'operation'],
        order: 3.1
      }
    },
    {
      path: 'business-analysis',
      name: 'CustomerBusinessAnalysis',
      component: '/customer-analysis/business-analysis',
      meta: {
        title: 'menus.customerAnalysis.businessAnalysis',
        icon: 'ri:line-chart-line',
        keepAlive: true,
        isHide: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'customer-analysis:business-analysis',
        authActions: ['import', 'operation'],
        order: 3.11
      }
    },
    {
      path: 'risk-management',
      name: 'CustomerRiskManagement',
      component: '/customer-analysis/risk-management',
      meta: {
        title: 'menus.customerAnalysis.riskManagement',
        icon: 'ri:alert-line',
        keepAlive: true,
        isHide: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width',
        authMark: 'customer-analysis:risk-management',
        authActions: ['import', 'operation'],
        order: 0
      }
    }
  ]
}
