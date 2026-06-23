import { type AppRouteRecord } from '@/types/router'

export const inventoryAnalysisRoutes: AppRouteRecord = {
  path: '/inventory-analysis',
  name: 'InventoryAnalysis',
  component: '/index/index',
  meta: {
    title: 'menus.inventoryAnalysis.title',
    icon: 'ri:stack-line',
    order: 4,
    roles: ['R_SUPER', 'R_ADMIN']
  },
  children: [
    {
      path: 'scale',
      name: 'InventoryScale',
      component: '/inventory-analysis/scale',
      meta: {
        title: 'menus.inventoryAnalysis.scale',
        icon: 'ri:scales-3-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width'
      }
    },
    {
      path: 'structure',
      name: 'InventoryStructure',
      component: '/inventory-analysis/structure',
      meta: {
        title: 'menus.inventoryAnalysis.structure',
        icon: 'ri:layout-grid-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width'
      }
    },
    {
      path: 'location',
      name: 'InventoryLocation',
      component: '/inventory-analysis/location',
      meta: {
        title: 'menus.inventoryAnalysis.location',
        icon: 'ri:map-pin-line',
        keepAlive: true,
        roles: ['R_SUPER', 'R_ADMIN'],
        pageWrapperClass: 'is-full-width'
      }
    }
  ]
}
