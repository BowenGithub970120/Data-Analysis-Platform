/**
 * useInsightSettings
 * 版本管理 + 运行时配置保存 + 设置面板回调
 */
import { ElMessage, ElMessageBox } from '@/utils/element'
import { nextTick } from 'vue'
import {
  saveMarketInsightForecastVersion,
  deleteMarketInsightForecastVersion,
  saveMarketInsightRuntimeConfig
} from '@/api/market/market-insight'
import { useMarketInsightStore } from '@/store/modules/market-insight'
import { buildRuntimePayload } from './useInsightActions'

/** 保存当前预测版本 */
export function saveCurrentVersion(): () => Promise<void> {
  const store = useMarketInsightStore()
  return async (): Promise<void> => {
    if (!store.forecastVersion) {
      ElMessage.warning('当前没有可保存的预测版本')
      return
    }
    store.savingVersion = true
    try {
      const result = await saveMarketInsightForecastVersion(store.forecastVersion)
      if (result.error) throw new Error(result.error)
      store.forecastVersion = result.data?.saved_version || store.forecastVersion
      store.forecastVersionList = result.data?.versions || store.forecastVersionList
      ElMessage.success('预测版本已保存')
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '保存预测版本失败')
    } finally {
      store.savingVersion = false
    }
  }
}

/** 删除预测版本 */
export function deleteForecastVersionFn(): (
  versionId: string,
  versionLabel?: string
) => Promise<void> {
  const store = useMarketInsightStore()
  return async (versionId: string, versionLabel?: string): Promise<void> => {
    if (!versionId) return
    const label =
      versionLabel ||
      store.forecastVersionList.find((v) => v.version_id === versionId)?.version_label ||
      versionId
    try {
      await ElMessageBox.confirm(`确定要删除预测版本「${label}」吗？删除后无法恢复。`, '确认删除', {
        confirmButtonText: '删除',
        cancelButtonText: '取消',
        type: 'warning',
        confirmButtonClass: 'el-button--danger'
      })
    } catch {
      return
    }
    store.deletingVersionId = versionId
    try {
      const result = await deleteMarketInsightForecastVersion(versionId)
      if (result.error) throw new Error(result.error)
      store.forecastVersionList = result.data?.versions || []
      if (store.forecastVersion?.version_id === versionId) {
        store.forecastVersion = result.data?.draft_version || store.forecastVersion
      }
      ElMessage.success('预测版本已删除')
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '删除预测版本失败')
    } finally {
      store.deletingVersionId = ''
    }
  }
}

/** 回滚：把历史版本重新标记为当前采用版本 */
export function restoreForecastVersionFn(): (versionId: string) => Promise<void> {
  const store = useMarketInsightStore()
  return async (versionId: string): Promise<void> => {
    const target = store.forecastVersionList.find((item) => item.version_id === versionId)
    if (!target) return
    try {
      await ElMessageBox.confirm(
        `回滚到「${target.version_label}」后，该版本会被标记为当前采用版本。预测数值仍以最新一次训练结果为准，是否继续？`,
        '确认回滚',
        { confirmButtonText: '回滚', cancelButtonText: '取消', type: 'warning' }
      )
    } catch {
      return
    }
    store.savingVersion = true
    try {
      const payload = { ...target, adopted: true }
      const result = await saveMarketInsightForecastVersion(payload)
      if (result.error) throw new Error(result.error)
      const saved = result.data?.saved_version
      store.forecastVersion = saved ?? payload
      store.forecastVersionList = result.data?.versions || store.forecastVersionList
      // 后端若不支持按 version_id 覆盖，会新建一条版本，这里显式提示避免误判
      if (saved && saved.version_id && saved.version_id !== target.version_id) {
        ElMessage.warning('当前后端不支持覆盖同版本，已生成一条新版本记录，请在列表中确认')
        return
      }
      ElMessage.success('已回滚并设为当前采用版本')
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '回滚预测版本失败')
    } finally {
      store.savingVersion = false
    }
  }
}

/** 保存运行参数并重载缓存 */
export function saveRuntimeConfigAndReload(
  loadCache: (opts?: { force?: boolean }) => Promise<boolean>
): () => Promise<void> {
  const store = useMarketInsightStore()
  return async (): Promise<void> => {
    if (!store.runtimeConfig) return
    store.savingRuntimeConfig = true
    try {
      const payload = buildRuntimePayload(true)
      const result = await saveMarketInsightRuntimeConfig(payload)
      if (result.error) throw new Error(result.error)
      store.runtimeConfig = payload
      ElMessage.success('运行参数已保存')
      store.settingsPanelVisible = false
      const cacheHit = await loadCache({ force: true })
      if (cacheHit) {
        const runtimeMode = store.runtimeConfig?.model_mode
        const cacheMode = store.modelMode === '自动优选' ? 'auto' : store.modelMode || 'auto'
        if (runtimeMode && runtimeMode !== cacheMode) {
          ElMessage.warning(
            `检测到模型模式变更（缓存 ${cacheMode} → 当前 ${runtimeMode}），请点「训练模型」重训`
          )
        }
      }
      return
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '保存运行参数失败')
    } finally {
      store.savingRuntimeConfig = false
    }
  }
}

/** 设置面板保存后回调 */
export function onSettingsSaved(): () => Promise<void> {
  const store = useMarketInsightStore()
  return async (): Promise<void> => {
    await nextTick()
    if (!store.summary) {
      console.warn('[Insight] onSettingsSaved → 缓存空, 不自动训练, 等用户点「训练模型」')
      ElMessage.info('暂无训练结果，请点击「训练模型」开始首次训练')
      return
    }
    const runtimeMode = store.runtimeConfig?.model_mode
    const newMode = store.modelMode
    const newModeKey =
      newMode === '自动优选' ? 'auto' : newMode === '系统推荐' ? 'recommended' : newMode
    if (runtimeMode && newModeKey && runtimeMode !== newModeKey) {
      ElMessage.warning(
        `检测到模型模式变更（${runtimeMode} → ${newModeKey}），请点击「训练模型」重新训练以应用新参数`
      )
    }
    const runtimeHistoryWindow = (store.runtimeConfig as Record<string, unknown>)
      ?.history_window as number | undefined
    if (runtimeHistoryWindow && runtimeHistoryWindow !== store.historyWindow) {
      ElMessage.warning(
        `检测到历史窗口变更（${runtimeHistoryWindow} → ${store.historyWindow} 期），图表已即时调整，建议点击「训练模型」重新训练以同步模型拟合区间`
      )
    }
  }
}
