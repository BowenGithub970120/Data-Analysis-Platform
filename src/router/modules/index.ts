import { type AppRouteRecord } from '@/types/router'
import { dashboardRoutes } from './dashboard'
import { businessAnalysisRoutes } from './business-analysis'
// customerAnalysisRoutes 整模块全部 isHide: true，暂未上线，不注册到路由中
// 路由定义文件 ./customer-analysis.ts 和 views/customer-analysis/ 保留供后续开发
import { inventoryAnalysisRoutes } from './inventory-analysis'
import { marketAnalysisRoutes } from './market-analysis'
import { systemRoutes } from './system'
import { monitorRoutes } from './monitor'
import { dataCenterRoutes } from './data-center'
import { articleRoutes } from './article'
import { quantAnalysisRoutes } from './quant-analysis'

/**
 * 导出所有模块化路由（仪表盘之后为：经营分析、库存分析、行情分析）
 * 注：客户分析模块暂未上线，已从注册列表移除
 */
export const routeModules: AppRouteRecord[] = [
  dashboardRoutes,
  businessAnalysisRoutes,
  inventoryAnalysisRoutes,
  marketAnalysisRoutes,
  quantAnalysisRoutes,
  systemRoutes,
  monitorRoutes,
  dataCenterRoutes,
  articleRoutes
]
