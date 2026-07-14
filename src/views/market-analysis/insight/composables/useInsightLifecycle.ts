/**
 * useInsightLifecycle
 * 行情洞察页：onMounted / onActivated 生命周期编排
 *
 * 从 index.vue 抽出，index.vue 只需调用 useInsightLifecycle() 即可。
 */
import { nextTick, onActivated, onMounted } from 'vue'
import { ElMessage } from '@/utils/element'
import {
  getMarketInsightRuntimeConfig,
  getMarketInsightAvailableColumns
} from '@/api/market/market-insight'
import { useMarketInsightStore } from '@/store/modules/market-insight'
import type { useInsightActions } from './useInsightActions'
import type { useInsightComputed } from './useInsightComputed'
import type { useInsightFormatters } from './useInsightFormatters'

interface Options {
  actionsModule: ReturnType<typeof useInsightActions>
  computedResults: ReturnType<typeof useInsightComputed>
  formatters: ReturnType<typeof useInsightFormatters>
}

export function useInsightLifecycle({ actionsModule, computedResults, formatters }: Options) {
  const store = useMarketInsightStore()

  onMounted(async () => {
    console.warn(
      '[Insight] onMounted 开始, trainingActive=',
      store.trainingActive,
      'summary=',
      !!store.summary,
      'enabledModels=',
      store.enabledModels
    )
    store.trainingActive = false

    // 一次性迁移：从后端 DB 拉取历史训练结果到 localStorage
    store.seedModelResults()

    const runtimeResult = await getMarketInsightRuntimeConfig()
    if (runtimeResult.data) {
      if (!store.runtimeConfig) {
        store.runtimeConfig = runtimeResult.data
      }
      if (store.modelMode === '自动优选' && runtimeResult.data.model_mode) {
        store.modelMode =
          runtimeResult.data.model_mode === 'auto'
            ? '自动优选'
            : runtimeResult.data.model_mode === 'recommended'
              ? '系统推荐'
              : runtimeResult.data.model_mode
      }
      store.chartFocus = runtimeResult.data.chart_focus ?? store.chartFocus
      store.chartMetricMode = runtimeResult.data.chart_metric_mode ?? store.chartMetricMode
    }

    if (!store.availableColumns.length) {
      const columnsResult = await getMarketInsightAvailableColumns()
      if (columnsResult.data?.length) {
        store.availableColumns = columnsResult.data
      }
    }
    if (!store.featureColumnSchema?.feature_tree?.length) {
      await store.loadFeatureColumnSchema(true)
    }

    const cacheHit = await actionsModule.loadInsightCache({ force: true })
    if (cacheHit) {
      console.warn('[Insight] onMounted → 命中后端缓存, 不触发训练')
      const trainingActive = await actionsModule.checkTrainingOnMount()
      if (trainingActive) {
        console.warn('[Insight] onMounted → 缓存命中但后端训练仍在跑, 接管轮询')
      }
      return
    }

    const trainingActive = await actionsModule.checkTrainingOnMount()
    if (trainingActive) {
      console.warn('[Insight] onMounted → 后端训练仍在跑, 接管轮询')
      return
    }

    // 等 Vue 响应式系统同步完成，避免竞态条件
    // 某些异步操作可能在 onMounted 执行期间填充 store.summary
    await nextTick()
    if (store.summary) {
      console.warn(
        '[Insight] onMounted → 后端缓存为空，但 store.summary 已存在（异步填充），跳过提示'
      )
      return
    }

    console.warn('[Insight] onMounted → 后端缓存为空, 等待用户点击「训练模型」')
    ElMessage.info('暂无训练结果，请点击「训练模型」开始首次训练')
    store.trainingActive = false
    store.loading = false
  })

  onActivated(async () => {
    if (store.trainingActive) {
      console.warn('[Insight] onActivated → 训练进行中，保持当前状态')
      return
    }
    if (store.summary) {
      console.warn('[Insight] onActivated → 训练已完成，刷新图表')
      await actionsModule.refreshCharts()
      return
    }
    if (!store.availableColumns.length) {
      const columnsResult = await getMarketInsightAvailableColumns()
      if (columnsResult.data?.length) {
        store.availableColumns = columnsResult.data
      }
    }
    if (!store.featureColumnSchema?.feature_tree?.length) {
      await store.loadFeatureColumnSchema(true)
    }
    const trainingActive = await actionsModule.checkTrainingOnMount()
    if (trainingActive) {
      console.warn('[Insight] onActivated → 检测到后端训练仍在跑, 接管轮询')
      await nextTick()
      return
    }
    const cacheHit = await actionsModule.loadInsightCache({ force: true })
    if (cacheHit) {
      console.warn('[Insight] onActivated → 命中后端缓存, 不触发训练')
      await nextTick()
      return
    }
    console.warn('[Insight] onActivated → 后端缓存为空, 等待用户点击「训练模型」')
    store.trainingActive = false
    store.loading = false
    await nextTick()
  })
}
