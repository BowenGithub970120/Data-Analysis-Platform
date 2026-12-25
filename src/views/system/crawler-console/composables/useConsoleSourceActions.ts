/**
 * useConsoleSourceActions — 状态表 / 摘要条动作的统一分发（B5）
 *
 * 职责：
 *   1. start / retry：按域分发（核心 6 源 → startCrawler；资讯 → store.triggerCrawl；
 *      小程序 → startCrawler('wechat_miniapp', { miniapp_id })；海关 → triggerMonitor /
 *      triggerMeatMonitor；CG 单源 → startCGDDDFetch，聚合 → startCGDDDFetchAll）。
 *   2. stop：核心 / 小程序 / 海关（cancelMonitor / cancelMeatMonitor）/ CG 单源；
 *      海运 5 源与 usda_psd 无独立 stop（supportsIndividualStop 供 UI 禁用 + tooltip）。
 *   3. auth：经 openMooketAuth 回调上抛 index.vue（打开设置弹窗 mooket-auth 域）。
 *   4. 乐观更新：行状态先置 starting / stopping，失败回滚；成功后 1.5s 延迟 refresh(true)。
 *   5. WARN_AUTH / 启动失败含 MOOKET_RELOGIN_REQUIRED 或 401 → 引导去授权。
 */

import { onUnmounted, ref, type Ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  getCrawlerConfig,
  startCrawler,
  stopCrawler,
  startCGDDDFetch,
  startCGDDDFetchAll,
  stopCGDDDFetch,
  type CrawlerConfig,
  type CrawlerName
} from '@/api/system/crawler-manage'
import customsApi from '@/api/beef/beef-cattle'
import { useCrawlerStore } from '@/store/modules/industry-news'
import type {
  ConsoleActionKey,
  ConsoleRegistryViewModel,
  ConsoleSourceState,
  ConsoleTableRow
} from './console-source-registry'

type CoreStartParams = NonNullable<Parameters<typeof startCrawler>[1]>

/** 一键采集中 CG 域的聚合勾选项 key（走 startCGDDDFetchAll 子集契约）。 */
export const CG_FETCH_ALL_KEY = 'cg:__all__'

/** 海运 5 源与 usda_psd 由批量任务统一调度，无独立 stop。 */
const NO_INDIVIDUAL_STOP_GROUPS = new Set(['shipping'])
const NO_INDIVIDUAL_STOP_SOURCES = new Set(['usda_psd'])

/** 该行是否支持单独停止（供按钮禁用 + tooltip「该数据源不支持单独停止」）。 */
export function supportsIndividualStop(row: {
  domainKey: string
  group?: string
  nativeKey?: string
  name?: string
}): boolean {
  if (row.domainKey !== 'cg-global') return true
  const group = row.group ?? ''
  const key = row.nativeKey ?? row.name ?? ''
  return !NO_INDIVIDUAL_STOP_GROUPS.has(group) && !NO_INDIVIDUAL_STOP_SOURCES.has(key)
}

/**
 * 核心 6 源启动参数装配（纯函数）。
 * 与 CrawlerManager.handleStart 的参数语义保持一致；mooket_macro 归牧集子组，
 * 启动时按其配置装配 keyword / limit / page_size / category。
 */
export function buildCoreStartParams(
  name: CrawlerName,
  config: CrawlerConfig | null
): CoreStartParams {
  const params: CoreStartParams = {}
  if (name === 'roujiaosuo' && config?.roujiaosuo.catid?.length) {
    params.catid = config.roujiaosuo.catid
  }
  if (name === 'beeftochina') {
    const startDate = config?.beeftochina.start_date?.trim()
    const endDate = config?.beeftochina.end_date?.trim()
    if (startDate) params.start_date = startDate
    if (endDate) params.end_date = endDate
  }
  if (name === 'mooket_macro' && config?.mooket_macro) {
    params.keyword = config.mooket_macro.keyword || ''
    params.limit = config.mooket_macro.limit ?? 0
    params.page_size = config.mooket_macro.page_size ?? 20
    params.category = [1, 2, 3, 4, 5, 6, 7, 8]
  }
  if (name === 'wechat_price') {
    if (config?.wechat_price.accounts.length) params.accounts = config.wechat_price.accounts
    if (config?.wechat_price.keywords.length) params.keywords = config.wechat_price.keywords
  }
  if (name === 'niuxiaohao') {
    if (config?.niuxiaohao.max_records) params.max_records = config.niuxiaohao.max_records
    const startDate = config?.niuxiaohao.start_date?.trim()
    const endDate = config?.niuxiaohao.end_date?.trim()
    if (startDate) params.start_date = startDate
    if (endDate) params.end_date = endDate
  }
  return params
}

/** 统一提取后端错误 message（兼容 AxiosError.response.data.detail / msg）。 */
function extractErrorMessage(e: unknown, fallback: string): string {
  if (e instanceof Error && e.message) return e.message
  if (e && typeof e === 'object') {
    const obj = e as Record<string, unknown>
    const response = obj.response as Record<string, unknown> | undefined
    const data = (response?.data ?? obj.data) as Record<string, unknown> | undefined
    if (data && typeof data === 'object') {
      for (const key of ['detail', 'msg', 'message']) {
        const value = data[key]
        if (typeof value === 'string' && value) return value
      }
    }
    if (typeof obj.message === 'string' && obj.message) return obj.message
  }
  return fallback
}

function isMooketAuthError(e: unknown, message: string): boolean {
  if (message.includes('MOOKET_RELOGIN_REQUIRED')) return true
  if (e && typeof e === 'object') {
    const response = (e as Record<string, unknown>).response as { status?: number } | undefined
    if (response?.status === 401) return true
  }
  return false
}

const MINIAPP_PREFIX = 'miniapp:'
const CG_PREFIX = 'cg:'

/** store.triggerCrawl / stopCrawl 的运行时返回结构（与 CrawlerPanel 消费口径一致）。 */
interface CrawlActionResult {
  code: number
  data?: { triggered?: boolean; stopped?: boolean }
  msg?: string
}

export interface ConsoleSourceActionsOptions {
  viewModel: Ref<ConsoleRegistryViewModel>
  refresh: (force?: boolean) => void | Promise<void>
  /** 牧集授权入口：打开设置弹窗 mooket-auth 域（index.vue 提供） */
  openMooketAuth: () => void
}

export function useConsoleSourceActions(options: ConsoleSourceActionsOptions) {
  const busyKeys = ref<Set<string>>(new Set())
  let refreshTimer: ReturnType<typeof setTimeout> | null = null

  function scheduleRefresh(): void {
    if (refreshTimer !== null) clearTimeout(refreshTimer)
    refreshTimer = setTimeout(() => {
      refreshTimer = null
      void options.refresh(true)
    }, 1500)
  }

  onUnmounted(() => {
    if (refreshTimer !== null) clearTimeout(refreshTimer)
  })

  /** 乐观更新：按 key 找状态表行并改写 state，返回原值供回滚。 */
  function patchRowState(key: string, state: ConsoleSourceState): ConsoleSourceState | null {
    const row = options.viewModel.value.rows.find(
      (item) => item.key === key || item.nativeKey === key
    )
    if (!row) return null
    const previous = row.state
    row.state = state
    return previous
  }

  function markBusy(key: string, busy: boolean): void {
    const next = new Set(busyKeys.value)
    if (busy) next.add(key)
    else next.delete(key)
    busyKeys.value = next
  }

  function resolveCoreName(row: {
    domainKey: string
    nativeKey?: string
    key: string
  }): CrawlerName | null {
    const name = (row.nativeKey ?? row.key) as CrawlerName
    const CORE_NAMES: CrawlerName[] = [
      'roujiaosuo',
      'beeftochina',
      'mooket',
      'mooket_macro',
      'wechat_price',
      'niuxiaohao'
    ]
    return row.domainKey === 'market-price' && CORE_NAMES.includes(name) ? name : null
  }

  async function startCore(name: CrawlerName): Promise<void> {
    const config = await getCrawlerConfig()
    await startCrawler(name, buildCoreStartParams(name, config))
  }

  /** 单源启动：按域分发；动作语义与各存量面板的启动路径一致。 */
  async function dispatchStart(row: {
    domainKey: string
    nativeKey?: string
    key: string
    isAggregate?: boolean
  }): Promise<void> {
    switch (row.domainKey) {
      case 'article': {
        const store = useCrawlerStore()
        const res = (await store.triggerCrawl()) as CrawlActionResult
        if (res.code !== 200) throw new Error(res.msg || '资讯采集启动失败')
        return
      }
      case 'market-price': {
        const name = resolveCoreName(row)
        if (!name) throw new Error('该数据源不支持启动操作')
        await startCore(name)
        return
      }
      case 'mini-program': {
        if (row.isAggregate) {
          // 后端一次只跑一个小程序：聚合行启动 = 启用的源逐个串行
          const enabled = options.viewModel.value.sources.filter(
            (s) =>
              s.domainKey === 'mini-program' && s.enabled && s.nativeKey.startsWith(MINIAPP_PREFIX)
          )
          for (const source of enabled) {
            await startCrawler('wechat_miniapp', {
              miniapp_id: source.nativeKey.slice(MINIAPP_PREFIX.length)
            })
          }
          return
        }
        const id = (row.nativeKey ?? '').slice(MINIAPP_PREFIX.length)
        await startCrawler('wechat_miniapp', { miniapp_id: id })
        return
      }
      case 'customs': {
        if (row.nativeKey === 'customs_meat') await customsApi.triggerMeatMonitor()
        else await customsApi.triggerMonitor()
        return
      }
      case 'cg-global': {
        const sourceName = (row.nativeKey ?? '').slice(CG_PREFIX.length)
        if (row.isAggregate || !sourceName) {
          await startCGDDDFetchAll(enabledCgSourceNames())
          return
        }
        await startCGDDDFetch(sourceName)
        return
      }
      default:
        throw new Error('该数据源不支持启动操作')
    }
  }

  function enabledCgSourceNames(): string[] {
    return options.viewModel.value.sources
      .filter((s) => s.domainKey === 'cg-global' && s.enabled)
      .map((s) => s.name)
  }

  async function runStart(row: ConsoleTableRow): Promise<void> {
    if (row.state === 'running' || row.state === 'starting') {
      try {
        await ElMessageBox.confirm(`「${row.name}」正在运行，是否重新启动？`, '重复启动确认', {
          confirmButtonText: '重新启动',
          cancelButtonText: '取消',
          type: 'warning'
        })
      } catch {
        return
      }
    }
    markBusy(row.key, true)
    const previous = patchRowState(row.key, 'starting')
    try {
      await dispatchStart(row)
      ElMessage.success(`「${row.name}」启动指令已下发`)
    } catch (e: unknown) {
      if (previous) patchRowState(row.key, previous)
      const message = extractErrorMessage(e, '启动失败')
      if (isMooketAuthError(e, message)) {
        ElMessage.warning('牧集授权失效，请重新授权')
        options.openMooketAuth()
        return
      }
      ElMessage.error(`${row.name}：${message}`)
      return
    } finally {
      markBusy(row.key, false)
    }
    scheduleRefresh()
  }

  async function runStop(row: ConsoleTableRow): Promise<void> {
    if (!supportsIndividualStop(row)) {
      ElMessage.warning('该数据源不支持单独停止')
      return
    }
    markBusy(row.key, true)
    const previous = patchRowState(row.key, 'stopping')
    try {
      switch (row.domainKey) {
        case 'article': {
          const store = useCrawlerStore()
          const res = (await store.stopCrawl()) as CrawlActionResult
          if (res.code !== 200) throw new Error(res.msg || '资讯采集停止失败')
          return
        }
        case 'market-price': {
          const name = resolveCoreName(row)
          if (!name) throw new Error('该数据源不支持停止操作')
          await stopCrawler(name)
          return
        }
        case 'mini-program': {
          const id = (row.nativeKey ?? '').slice(MINIAPP_PREFIX.length)
          await stopCrawler('wechat_miniapp', id)
          return
        }
        case 'customs': {
          if (row.nativeKey === 'customs_meat') await customsApi.cancelMeatMonitor()
          else await customsApi.cancelMonitor()
          return
        }
        case 'cg-global': {
          const sourceName = (row.nativeKey ?? '').slice(CG_PREFIX.length)
          if (!sourceName) throw new Error('Cattle Global 聚合任务请在面板中停止')
          await stopCGDDDFetch(sourceName)
          return
        }
        default:
          throw new Error('该数据源不支持停止操作')
      }
    } catch (e: unknown) {
      if (previous) patchRowState(row.key, previous)
      ElMessage.error(`${row.name}：${extractErrorMessage(e, '停止失败')}`)
      return
    } finally {
      markBusy(row.key, false)
    }
    scheduleRefresh()
  }

  /**
   * 一键采集：按所选 key 分组分发（key 为源 nativeKey，CG 聚合为 CG_FETCH_ALL_KEY）。
   * 返回成功下发的源数；CG 409 视为「已有任务在跑」→ Toast 提示不重试。
   */
  async function runBatchFetch(selectedKeys: string[]): Promise<number> {
    let started = 0
    const failures: string[] = []
    const wantsCgAll = selectedKeys.includes(CG_FETCH_ALL_KEY)
    const coreKeys = selectedKeys.filter((key) => key !== CG_FETCH_ALL_KEY)

    // 核心价格源共用一次配置拉取
    const coreNames = coreKeys
      .map((key) => resolveCoreName({ domainKey: 'market-price', nativeKey: key, key }))
      .filter((name): name is CrawlerName => name !== null)
    let config: CrawlerConfig | null = null
    if (coreNames.length > 0) {
      try {
        config = await getCrawlerConfig()
      } catch (e: unknown) {
        failures.push(`核心价格源：${extractErrorMessage(e, '配置读取失败')}`)
      }
    }

    for (const key of coreKeys) {
      const source = options.viewModel.value.sources.find((s) => s.nativeKey === key)
      const label = source?.name ?? key
      try {
        if (key === 'article') {
          const store = useCrawlerStore()
          const res = (await store.triggerCrawl()) as CrawlActionResult
          if (res.code !== 200) throw new Error(res.msg || '启动失败')
        } else if (key.startsWith(MINIAPP_PREFIX)) {
          await startCrawler('wechat_miniapp', { miniapp_id: key.slice(MINIAPP_PREFIX.length) })
        } else if (key === 'customs_cifer') {
          await customsApi.triggerMonitor()
        } else if (key === 'customs_meat') {
          await customsApi.triggerMeatMonitor()
        } else {
          const name = resolveCoreName({ domainKey: 'market-price', nativeKey: key, key })
          if (!name || !config) throw new Error('该数据源不支持启动操作')
          await startCrawler(name, buildCoreStartParams(name, config))
        }
        started += 1
      } catch (e: unknown) {
        failures.push(`${label}：${extractErrorMessage(e, '启动失败')}`)
      }
    }

    if (wantsCgAll) {
      try {
        await startCGDDDFetchAll(enabledCgSourceNames())
        started += 1
      } catch (e: unknown) {
        const status = (e as { status?: number }).status
        if (status === 409) {
          ElMessage.warning('Cattle Global 已有采集任务在运行，本次跳过')
        } else {
          failures.push(`Cattle Global：${extractErrorMessage(e, '批量采集触发失败')}`)
        }
      }
    }

    if (failures.length > 0) {
      ElMessage.error(failures.slice(0, 3).join('；') + (failures.length > 3 ? ' 等' : ''))
    }
    if (started > 0) {
      ElMessage.success(`已下发 ${started} 个采集任务`)
      scheduleRefresh()
    }
    return started
  }

  /** 统一动作入口：index.vue 仅保留 config / locate / log 的本地语义。 */
  async function runAction(payload: {
    action: ConsoleActionKey
    row: ConsoleTableRow
  }): Promise<void> {
    const { action, row } = payload
    if (action === 'auth') {
      options.openMooketAuth()
      return
    }
    if (action === 'start' || action === 'retry') {
      await runStart(row)
      return
    }
    if (action === 'stop') {
      await runStop(row)
    }
  }

  return { runAction, runStart, runStop, runBatchFetch, busyKeys, supportsIndividualStop }
}
