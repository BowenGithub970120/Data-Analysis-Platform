/**
 * useMiniRuntime — 小程序爬虫运行态切片（从 ConsoleMiniPanel.vue 抽出，行数上限拆分，语义不改）
 * - C5：:control 同 handler 双态（handleToggle 内部切 start/stop）
 * - WS 日志流沿用 createMiniProgramLogWs（无 token 跳过），release() 负责关闭
 * - B4：消费唯一调度器的 viewModel 运行状态，不自启轮询
 */
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage } from '@/utils/element'
import { useConsoleBridge } from './composables/useConsoleBridge'
import {
  getAllMiniProgramStatus,
  getAllMiniProgramStats,
  getMiniProgramLogs,
  type MiniProgramInfo,
  type MiniProgramCrawlerStats,
  createMiniProgramLogWs
} from '@/api/system/crawler-miniapp'
import { startCrawler, stopCrawler } from '@/api/system/crawler-manage'
import { getAccessToken } from '@/services/auth/auth-service'

export type MiniProgramEntry = MiniProgramInfo & { collapsed: boolean }

const DEFAULT_MINI_PROGRAMS: MiniProgramEntry[] = [
  {
    id: 'cokuai',
    name: '酷快',
    emoji: '',
    description: 'admin.cokuai.com · 肉类价格',
    enabled: true,
    api_url: '',
    auth_config: { tenant_id: 'cokuai', token: '' },
    collapsed: false
  },
  {
    id: 'abagui',
    name: '阿巴圭',
    emoji: '',
    description: 'api.abagui.com · 肉类价格',
    enabled: true,
    api_url: '',
    auth_config: {},
    collapsed: false
  }
]

export function useMiniRuntime() {
  const miniPrograms = ref<MiniProgramEntry[]>(DEFAULT_MINI_PROGRAMS.map((mp) => ({ ...mp })))
  const running = ref(false)
  const runningMpId = ref<string | null>(null)
  const stats = reactive<Record<string, MiniProgramCrawlerStats>>({})
  const logLines = ref<string[]>([])
  let ws: WebSocket | null = null

  const totals = computed(() =>
    miniPrograms.value.reduce(
      (acc, mp) => ({
        total: acc.total + (stats[mp.id]?.total ?? 0),
        today: acc.today + (stats[mp.id]?.today ?? 0)
      }),
      { total: 0, today: 0 }
    )
  )
  const lastUpdate = computed(() => {
    const dates = miniPrograms.value
      .map((mp) => stats[mp.id]?.last_update)
      .filter(Boolean) as string[]
    return dates.sort().reverse()[0]?.slice(5, 16) ?? null
  })

  async function refreshAll(): Promise<void> {
    try {
      const [s, st] = await Promise.all([getAllMiniProgramStatus(), getAllMiniProgramStats()])
      running.value = Object.values(s).some((v) => v?.running)
      for (const [id, status] of Object.entries(s)) {
        if (status.running) runningMpId.value = id
      }
      if (!running.value) runningMpId.value = null
      Object.assign(stats, st)
      logLines.value = await getMiniProgramLogs(200)
    } catch (error) {
      console.error('[useMiniRuntime] refresh error:', error)
    }
  }

  async function handleToggle(): Promise<void> {
    if (running.value) await handleStop()
    else await handleStartAll()
  }

  async function handleStartAll(): Promise<void> {
    for (const mp of miniPrograms.value.filter((m) => m.enabled)) {
      await handleStartOne(mp)
      while (runningMpId.value) {
        await new Promise((r) => setTimeout(r, 2000))
      }
    }
  }

  async function handleStartOne(mp: MiniProgramInfo): Promise<void> {
    try {
      const res = await startCrawler('wechat_miniapp', {
        miniapp_id: mp.id,
        page_size: 600,
        max_pages: mp.id === 'abagui' ? 5 : 1,
        incremental: true
      })
      if (res.success) {
        ElMessage.success(`${mp.name} 爬虫已启动`)
        running.value = true
        runningMpId.value = mp.id
        connectWs()
      } else {
        ElMessage.warning(res.message || '启动失败')
      }
    } catch (e: unknown) {
      ElMessage.error((e as Error)?.message || '启动失败')
    }
  }

  async function handleStopMp(mp: MiniProgramInfo): Promise<void> {
    try {
      const res = await stopCrawler('wechat_miniapp', mp.id)
      if (res.success) ElMessage.success(`${mp.name} 爬虫已停止`)
    } catch (e: unknown) {
      ElMessage.error((e as Error)?.message || '停止失败')
    }
  }

  async function handleStop(): Promise<void> {
    try {
      const res = await stopCrawler('wechat_miniapp', runningMpId.value || undefined)
      if (res.success) {
        ElMessage.success('小程序爬虫已停止')
        running.value = false
        runningMpId.value = null
      }
    } catch (e: unknown) {
      ElMessage.error((e as Error)?.message || '停止失败')
    }
  }

  async function connectWs(): Promise<void> {
    if (ws && ws.readyState === WebSocket.OPEN) return
    const accessToken = (await getAccessToken()) ?? ''
    if (!accessToken) {
      console.warn('[useMiniRuntime] 无 access token，跳过 WebSocket')
      return
    }
    ws = createMiniProgramLogWs(
      accessToken,
      (data) => {
        if (data.log) {
          logLines.value.push(data.log)
          if (logLines.value.length > 500) logLines.value = logLines.value.slice(-500)
        }
        if (data.status) running.value = data.status.running ?? running.value
      },
      () => (ws = null),
      () => (ws = null)
    )
  }

  // B4：消费唯一调度器的 viewModel 运行状态
  const bridge = useConsoleBridge()
  watch(
    () => bridge?.tickSeq.value ?? 0,
    () => {
      const mpSources = (bridge?.viewModel.value.sources ?? []).filter(
        (s) => s.domainKey === 'mini-program' && s.nativeKey.startsWith('miniapp:')
      )
      const active = mpSources.find((s) => s.state === 'running')
      running.value = Boolean(active)
      runningMpId.value = active?.nativeKey.slice('miniapp:'.length) ?? null
      if (running.value && !ws) void connectWs()
    }
  )

  function release(): void {
    if (ws) {
      ws.close()
      ws = null
    }
  }

  return {
    miniPrograms,
    running,
    runningMpId,
    stats,
    logLines,
    totals,
    lastUpdate,
    refreshAll,
    handleToggle,
    handleStartAll,
    handleStartOne,
    handleStopMp,
    handleStop,
    release
  }
}
