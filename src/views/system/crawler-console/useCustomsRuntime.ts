/**
 * useCustomsRuntime — 海关双源（CIFER / 输华肉类）运行态与启停控制
 *
 * 从 ConsoleCustomsPanel.vue 抽出的运行态切片（行数上限拆分，语义不改）：
 * - 状态读取沿用现网 read(data, nested?.cifer) 兼容链
 * - B4：消费唯一调度器的 viewModel（bridge.tickSeq），不自启轮询
 * - 启停消息文案逐字保留（「CIFER爬取已启动」「输华肉类爬取已启动」「已发送停止信号」）
 */
import { computed, reactive, ref } from 'vue'
import { ElMessage } from '@/utils/element'
import api from '@/api/beef/beef-cattle'
import type { useConsoleBridge } from './composables/useConsoleBridge'

export interface CrawlerItem {
  running: boolean
  progress: number
  current_page: number
  total_pages: number
  last_run?: string | null
}

export type CustomsSourceKey = 'cifer' | 'meat'

export function clampPercent(value: number | undefined): number {
  if (value === undefined || !Number.isFinite(value)) return 0
  return Math.max(0, Math.min(100, Math.round(value)))
}

export function pageLabel(item: CrawlerItem): string {
  if (!item.total_pages || item.total_pages <= 0) return '—'
  return `${item.current_page}/${item.total_pages} 页`
}

export function useCustomsRuntime(bridge: ReturnType<typeof useConsoleBridge> | undefined) {
  const status = reactive<Record<CustomsSourceKey, CrawlerItem>>({
    cifer: { running: false, progress: 0, current_page: 0, total_pages: 0, last_run: null },
    meat: { running: false, progress: 0, current_page: 0, total_pages: 0, last_run: null }
  })
  const wasRunning = ref(false)

  const ciferState = computed(() => (status.cifer.running ? 'running' : 'idle'))
  const meatState = computed(() => (status.meat.running ? 'running' : 'idle'))

  async function refreshStatus(): Promise<void> {
    try {
      const [ciferRes, meatRes] = await Promise.all([
        api.getMonitorStatus(),
        api.getMeatMonitorStatus()
      ])
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003）
      const read = (data: any, nested?: { cifer?: any }): CrawlerItem => {
        const raw = nested?.cifer ?? data ?? {}
        return {
          running: !!raw.running,
          progress: raw.progress ?? 0,
          current_page: raw.current_page ?? 0,
          total_pages: raw.total_pages ?? 0,
          last_run: raw.last_run ?? null
        }
      }
      if (ciferRes.code === 200) status.cifer = read(ciferRes.data, ciferRes.data)
      if (meatRes.code === 200) status.meat = read(meatRes.data)
    } catch (error: unknown) {
      console.error('[useCustomsRuntime] status error:', error)
    }
  }

  async function handleStart(type: CustomsSourceKey): Promise<void> {
    try {
      const res = type === 'cifer' ? await api.triggerMonitor() : await api.triggerMeatMonitor()
      if (res.code === 200) {
        ElMessage.success(type === 'cifer' ? 'CIFER爬取已启动' : '输华肉类爬取已启动')
        status[type].running = true
        wasRunning.value = true
      } else {
        ElMessage.warning(res.message || '启动失败')
      }
    } catch {
      ElMessage.error('网络错误')
    }
  }

  async function handleStop(type: CustomsSourceKey): Promise<void> {
    try {
      const res = type === 'cifer' ? await api.cancelMonitor() : await api.cancelMeatMonitor()
      if (res.code === 200) {
        ElMessage.success('已发送停止信号')
        status[type].running = false
      } else {
        ElMessage.warning(res.message || '取消失败')
      }
    } catch {
      ElMessage.error('网络错误')
    }
  }

  /** 双源进度自 viewModel 同步（不自启 2s 轮询）；运行态翻转沿发「爬取完成」 */
  function syncFromViewModel(): void {
    const sources = bridge?.viewModel.value.sources ?? []
    for (const [key, target] of [
      ['customs_cifer', status.cifer],
      ['customs_meat', status.meat]
    ] as const) {
      const source = sources.find((s) => s.nativeKey === key)
      if (!source) continue
      target.running = source.state === 'running'
      target.progress = source.progress?.percent ?? 0
      target.current_page = source.progress?.current ?? 0
      target.total_pages = source.progress?.total ?? 0
      target.last_run = source.stats.lastUpdate
    }
    const anyRunning = status.cifer.running || status.meat.running
    if (wasRunning.value && !anyRunning) ElMessage.success('爬取完成，数据已更新')
    wasRunning.value = Boolean(anyRunning)
  }

  return {
    status,
    ciferState,
    meatState,
    refreshStatus,
    handleStart,
    handleStop,
    syncFromViewModel,
    clampPercent,
    pageLabel
  }
}
