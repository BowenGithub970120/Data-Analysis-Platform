/**
 * useBacktestParamsDrawer — 回测参数抽屉状态管理
 *
 * 职责：
 *  - 管理抽屉 visible 状态
 *  - 打开时从 store 同步当前参数到草稿
 *  - 提交时写回 store 并关闭抽屉
 *  - applyAndGoBacktest：提交 + 跳转回测
 */

import { ref, watch } from 'vue'
import { ElMessage } from '@/utils/element'

export type CommissionTemplate = 'custom' | 'stock_a_share' | 'futures_value' | 'futures_fixed'

export interface BacktestParams {
  startDate: string
  endDate: string
  period: string
  initialCapital: number
  commission: number
  commissionTemplate: CommissionTemplate
}

interface UseBacktestParamsDrawerOptions {
  store: {
    sharedBacktestParams: BacktestParams
    updateSharedBacktestParams: (params: Partial<BacktestParams>) => void
  }
  goToResearchBacktest: () => void
}

export function useBacktestParamsDrawer(opts: UseBacktestParamsDrawerOptions) {
  const { store, goToResearchBacktest } = opts

  const showBacktestParamsDrawer = ref(false)

  const draftBacktestParams = ref<BacktestParams>({
    startDate: store.sharedBacktestParams.startDate,
    endDate: store.sharedBacktestParams.endDate,
    period: store.sharedBacktestParams.period,
    initialCapital: store.sharedBacktestParams.initialCapital,
    commission: store.sharedBacktestParams.commission,
    commissionTemplate: (store.sharedBacktestParams.commissionTemplate ||
      'stock_a_share') as CommissionTemplate
  })

  // 打开抽屉时同步最新 store 值
  watch(showBacktestParamsDrawer, (visible) => {
    if (visible) {
      draftBacktestParams.value = {
        startDate: store.sharedBacktestParams.startDate,
        endDate: store.sharedBacktestParams.endDate,
        period: store.sharedBacktestParams.period,
        initialCapital: store.sharedBacktestParams.initialCapital,
        commission: store.sharedBacktestParams.commission,
        commissionTemplate: (store.sharedBacktestParams.commissionTemplate ||
          'stock_a_share') as CommissionTemplate
      }
    }
  })

  const applyBacktestParams = (params: BacktestParams) => {
    store.updateSharedBacktestParams({
      startDate: params.startDate,
      endDate: params.endDate,
      period: params.period,
      initialCapital: params.initialCapital,
      commission: params.commission,
      commissionTemplate: params.commissionTemplate
    })
    showBacktestParamsDrawer.value = false
    ElMessage.success('统一回测参数已更新，回测工作台将同步使用这些值')
  }

  const applyBacktestParamsAndGoBacktest = (params: BacktestParams) => {
    applyBacktestParams(params)
    goToResearchBacktest()
  }

  return {
    showBacktestParamsDrawer,
    draftBacktestParams,
    applyBacktestParams,
    applyBacktestParamsAndGoBacktest
  }
}
