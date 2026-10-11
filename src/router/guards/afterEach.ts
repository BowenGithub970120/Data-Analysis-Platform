import { nextTick } from 'vue'
import { useSettingStore } from '@/store/modules/setting'
import { type Router } from 'vue-router'
import NProgress from 'nprogress'
import { useCommon } from '@/composables'
import { loadingService } from '@/utils/ui'
import { getPendingLoading, resetPendingLoading } from './beforeEach'

/** 路由全局后置守卫 */
export function setupAfterEachGuard(router: Router) {
  const { scrollToTop } = useCommon()

  router.afterEach(() => {
    scrollToTop()

    // 关闭进度条
    const settingStore = useSettingStore()
    if (settingStore.showNprogress) {
      NProgress.done()
      // 缩短延迟时间，加快页面切换速度
      setTimeout(() => {
        NProgress.remove()
      }, 200)
    }

    // 关闭 loading 效果
    if (getPendingLoading()) {
      nextTick(() => {
        loadingService.hideLoading()
        resetPendingLoading()
      })
    }
  })
}
