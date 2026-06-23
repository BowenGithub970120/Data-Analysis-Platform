/**
 * 菜单角标管理 Composable
 *
 * 用于管理菜单角标的显示，如未读通知数量、待办事项等
 *
 * ## 使用场景
 *
 * - 告警中心未读数量角标
 * - 通知中心未读数量角标
 * - 其他需要动态显示的菜单角标
 *
 * ## 使用示例
 *
 * ```ts
 * // 在 App.vue 或 layout 组件中
 * import { useMenuBadge } from '@/composables/useMenuBadge'
 *
 * const { startBadgeRefresh, stopBadgeRefresh } = useMenuBadge()
 *
 * onMounted(() => {
 *   startBadgeRefresh()
 * })
 *
 * onUnmounted(() => {
 *   stopBadgeRefresh()
 * })
 * ```
 *
 * @module composables/useMenuBadge
 */
import { getCurrentInstance, onUnmounted } from 'vue'
import { useMenuStore } from '@/store/modules/menu'
import { quantMonitorApi } from '@/api/quant/quant-monitor'
import type { MenuBadge } from '@/store/modules/menu'
import { logger } from '@/utils/logger'

/**
 * 菜单角标管理 Composable
 * @returns 角标管理方法和状态
 */
export function useMenuBadge() {
  const menuStore = useMenuStore()

  /** 刷新定时器 */
  let refreshTimer: ReturnType<typeof setInterval> | null = null

  /**
   * 刷新告警中心角标
   * 获取今日告警数量，如果 > 0 则显示角标
   */
  const refreshAlertBadge = async () => {
    try {
      const summary = await quantMonitorApi.summary()
      const todayAlerts = summary.alerts.today_alert_total || 0

      if (todayAlerts > 0) {
        // 设置告警中心菜单项的角标
        const badge: MenuBadge = {
          showTextBadge: todayAlerts > 99 ? '99+' : todayAlerts.toString()
        }
        // 告警中心的路径是 /quant-analysis/monitor
        menuStore.setMenuBadge('/quant-analysis/monitor', badge)
      } else {
        // 清除角标
        menuStore.clearMenuBadge('/quant-analysis/monitor')
      }

      // 应用角标到菜单列表
      menuStore.applyBadgesToMenu()
    } catch (error) {
      console.error('[useMenuBadge] 刷新告警角标失败:', error)
    }
  }

  /**
   * 启动角标自动刷新
   * @param interval 刷新间隔（毫秒），默认 60000ms (1分钟)
   */
  const startBadgeRefresh = (interval: number = 60000) => {
    // 先立即刷新一次（捕获异步错误）
    refreshAlertBadge().catch((err) => logger.error('[useMenuBadge] 初始刷新失败:', err))

    // 设置定时器
    refreshTimer = setInterval(() => {
      refreshAlertBadge().catch((err) => logger.error('[useMenuBadge] 定时刷新失败:', err))
    }, interval)

    logger.info(`[useMenuBadge] 角标自动刷新已启动，间隔 ${interval}ms`)
  }

  /**
   * 停止角标自动刷新
   */
  const stopBadgeRefresh = () => {
    if (refreshTimer) {
      clearInterval(refreshTimer)
      refreshTimer = null
      logger.info('[useMenuBadge] 角标自动刷新已停止')
    }
  }

  /**
   * 手动刷新所有角标
   */
  const refreshAllBadges = async () => {
    await Promise.all([refreshAlertBadge()])
  }

  // 组件卸载时自动停止定时器（仅在有活动组件实例时注册）
  const instance = getCurrentInstance()
  if (instance) {
    onUnmounted(() => {
      stopBadgeRefresh()
    })
  }

  return {
    /** 启动角标自动刷新 */
    startBadgeRefresh,
    /** 停止角标自动刷新 */
    stopBadgeRefresh,
    /** 手动刷新所有角标 */
    refreshAllBadges,
    /** 刷新告警中心角标 */
    refreshAlertBadge
  }
}
