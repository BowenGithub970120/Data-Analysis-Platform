import { ElMessage, ElNotification } from '@/utils/element'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import {
  uploadMacroSource,
  saveMacroRuntimeConfig,
  getMacroAvailableColumns,
  checkMacroDataStatus,
  getMacroCachedResult
} from '@/api/market/macro-analysis'

export function useMacroAnalysis() {
  const store = useMacroAnalysisStore()

  /** 页面挂载时检查后端数据状态，匹配前端的持久化标记，并恢复缓存的预测结果 */
  async function checkStatusOnMount() {
    try {
      const statusResult = await checkMacroDataStatus()
      if (!statusResult.data?.has_data) {
        store.dataSourceReady = false
        store.uploadedFilename = null
        return
      }

      // 后端有数据：对齐状态
      store.dataSourceReady = true
      store.uploadedFilename = statusResult.data.filename ?? store.uploadedFilename

      // 并行拉取：可用列 + 缓存报告（如果前端没有缓存报告）
      const promises: Promise<unknown>[] = [
        getMacroAvailableColumns().then((cols) => {
          if (cols.data?.length) store.availableColumns = cols.data
        })
      ]

      // 总是从后端拉取缓存报告（report 不再持久化到 localStorage）
      // 后端有缓存结果时始终恢复，确保显示最新预测数据
      if (statusResult.data.has_cached_result) {
        promises.push(
          getMacroCachedResult().then((cached) => {
            if (cached.data) store.report = cached.data
          })
        )
      }

      await Promise.all(promises)
    } catch (error: unknown) {
      console.error('[useMacroAnalysis->statusResult] error:', error)
      // 网络异常等，保留当前前端状态不变
    }
  }

  async function handleUpload(file: File) {
    store.loading = true
    try {
      const result = await uploadMacroSource(file)
      if (result.error) {
        ElMessage.error(`上传失败: ${result.error}`)
        return
      }
      store.dataSourceReady = true
      store.uploadedFilename = file.name
      ElMessage.success('数据源上传成功')

      const columnsResult = await getMacroAvailableColumns()
      if (columnsResult.data?.length) {
        store.availableColumns = columnsResult.data
      }
    } finally {
      store.loading = false
    }
  }

  async function handleTrainAndPredict() {
    if (!store.dataSourceReady) {
      // 本地未标记有数据 → 尝试从后端恢复
      await checkStatusOnMount()
    }
    if (!store.dataSourceReady) {
      ElMessage.warning('请先上传数据源')
      return
    }

    store.loading = true
    store.savingConfig = true
    try {
      const config = store.buildRuntimeConfig()
      const result = await saveMacroRuntimeConfig(config)
      if (result.error) {
        ElNotification({
          title: '预测失败',
          message: result.error,
          type: 'error'
        })
        return
      }
      store.report = result.data
      store.settingsPanelVisible = false
      const typeLabel = store.forecastType === 'short' ? '短期' : '长期'
      ElMessage.success(
        store.mode === 'auto'
          ? `自动优化完成，${typeLabel}预测结果已生成`
          : `手动配置完成，${typeLabel}预测结果已生成`
      )
    } finally {
      store.loading = false
      store.savingConfig = false
    }
  }

  return {
    checkStatusOnMount,
    handleUpload,
    handleTrainAndPredict
  }
}
