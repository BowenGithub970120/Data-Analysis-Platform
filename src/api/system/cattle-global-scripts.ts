import { authFetch } from '@/utils/http/auth-fetch'
import { getBalanceSheetStatus } from '@/api/market/global-balance'
import {
  startCGDDDFetchAll,
  startCGDDDFetch,
  stopCGDDDFetch,
  fetchCGDDDSources,
  fetchCGDDDSourceStatus,
  fetchCGDDDJSON
} from './cattle-global-ddd'
import type { CrawlLogsResult, CrawlLogsClearResult, CGDDDWSMessage } from './cattle-global-ddd'
import { formatCrawlLogLine, CG_DDD_BASE } from './cattle-global-ddd'

// 2026-07-10 清理：
// - 老端点 /api/v1/crawler/cattle_global/* 已废弃（后端 services 抛 NotImplementedError）
// - 以下 6 个老方法（startCattleGlobalScript/stop/getStatus/getAllStatus/getLogs/clearLogs
//   及 createCattleGlobalLogWebSocket）改为内部调用 DDD API，保留同名签名供现有
//   Vue 组件无修改使用。
// - CattleGlobalScriptKey → DDD sourceName 通过 SCRIPT_KEY_TO_SOURCE 映射。
// ═══════════════════════════════════════════════════════════════

/**
 * 老脚本 Key → DDD sourceName 映射表。
 *
 * - run_all / acquire_all → 不映射到单一源，由 startCGDDDFetchAll() 触发
 * - climate 子脚本（drought/spei/agro_climate/state_climate）→ climate
 * - nass（USDA NASS）→ usa（NASS 是 USA 采集的子集）
 * - 其它一对一映射
 */
export const SCRIPT_KEY_TO_SOURCE: Readonly<Record<string, string>> = Object.freeze({
  europe: 'europe',
  canada: 'canada',
  new_zealand: 'new_zealand',
  comtrade: 'comtrade',
  australia: 'australia',
  argentina: 'argentina',
  climate: 'climate',
  drought: 'climate',
  spei: 'climate',
  agro_climate: 'climate',
  state_climate: 'climate',
  fao: 'fao',
  nass: 'usa',
  mars: 'mars',
  cold_storage: 'cold_storage',
  ers_feed_grains: 'ers_feed_grains',
  ers_livestock_outlook: 'ers_livestock_outlook',
  nass_cattle_inventory: 'nass_cattle_inventory',
  us_drought: 'us_drought',
  oecd: 'oecd',
  gee_ndvi: 'gee_ndvi',
  grace: 'grace',
  wasde: 'wasde',
  uk: 'uk',
  cftc_cot: 'cftc_cot',
  grain_futures: 'grain_futures',
  nass_pasture_crop: 'nass_pasture_crop',
  pasture_weather: 'pasture_weather',
  pasture_weather_125: 'pasture_weather_125',
  pasture_ndvi: 'pasture_ndvi',
  pasture_pdsi: 'pasture_pdsi',
  pasture_spei: 'pasture_spei',
  agridata: 'agridata',
  // ── 新增 adapter (2026-07-22) ──
  ams_lmr: 'ams_lmr',
  wb_pink_sheet: 'wb_pink_sheet',
  imf_weo: 'imf_weo',
  fas_gats: 'fas_gats',
  fas_psd: 'fas_psd',
  mexico: 'mexico',
  paraguay: 'paraguay',
  india: 'india',
  japan: 'japan',
  korea: 'korea',
  south_africa: 'south_africa',
  mla: 'mla',
  nass_pasture_condition: 'nass_pasture_condition',
  usa: 'usa',
  brazil: 'brazil',
  uruguay: 'uruguay',
})

/** 聚合类脚本（run_all / acquire_all），调用 fetch-all 端点。 */
export const AGGREGATE_SCRIPT_KEYS: ReadonlySet<string> = new Set(['run_all', 'acquire_all'])

/** 老脚本 Key → DDD sourceName（返回 null 表示聚合类）。 */
function mapScriptKeyToSource(scriptKey: string): string | null {
  if (AGGREGATE_SCRIPT_KEYS.has(scriptKey)) return null
  return SCRIPT_KEY_TO_SOURCE[scriptKey] ?? null
}

/** 旧 wrapper：构造与老 fetchCGJSON 兼容的 Error 对象。 */
function makeApiError(prefix: string, status: number, path: string, detail: string): Error {
  const err = new Error(`${prefix} ${status} ${path}: ${detail}`) as Error & {
    response: { data: Record<string, unknown> }
    status: number
  }
  err.response = { data: { detail } }
  err.status = status
  return err
}

/** 启动脚本（DDD 等价：POST /fetch/{sourceName} 或 fetch-all 聚合）。 */
export async function startCattleGlobalScript(
  scriptKey: string
): Promise<{ success: boolean; message: string }> {
  if (AGGREGATE_SCRIPT_KEYS.has(scriptKey)) {
    const r = await startCGDDDFetchAll()
    return {
      success: r.success,
      message: r.success ? `已发起全量采集：${r.succeeded}/${r.total} 成功` : r.error || '启动失败'
    }
  }
  const source = mapScriptKeyToSource(scriptKey)
  if (!source) {
    throw makeApiError('[cattle-global-api]', 400, `/start/${scriptKey}`, `未知脚本: ${scriptKey}`)
  }
  try {
    const r = await startCGDDDFetch(source)
    return { success: r.success, message: r.status || '已发起采集' }
  } catch (e: unknown) {
    return { success: false, message: e instanceof Error ? e.message : '启动失败' }
  }
}

/** 停止脚本（DDD 等价：POST /stop/{sourceName}）。 */
export async function stopCattleGlobalScript(
  scriptKey: string
): Promise<{ success: boolean; message: string }> {
  const source = mapScriptKeyToSource(scriptKey)
  if (!source) {
    // 聚合类无对应停止端点，直接返回成功
    return { success: true, message: '聚合类任务无需显式停止' }
  }
  try {
    const r = await stopCGDDDFetch(source)
    return { success: r.success, message: r.message }
  } catch (e: unknown) {
    return { success: false, message: e instanceof Error ? e.message : '停止失败' }
  }
}

/** 获取全部脚本状态（DDD 等价：GET /sources，转换为旧 schema）。 */
export async function getCattleGlobalAllStatus(): Promise<Record<string, CattleGlobalStatus>> {
  const r = await fetchCGDDDSources()
  const out: Record<string, CattleGlobalStatus> = {}
  if (r.success && r.data) {
    for (const src of r.data) {
      out[src.source] = {
        running: src.status === 'running',
        last_run: src.lastFetched ?? null,
        last_duration: null,
        last_result: src.tableCount > 0 ? { returncode: 0 } : null,
        start_error: null,
        pid: null
      }
    }
  }
  // usda_psd 不在 DDD source registry 里,单独从 admin 端点取状态
  try {
    const usdaStatus = await getBalanceSheetStatus()
    const latest = usdaStatus.latest
    out['usda_psd'] = {
      running: false, // 后端 admin 端点不返回 running 标志,默认 false
      last_run: latest?.pull_at ?? null,
      last_duration: latest?.duration_seconds ?? null,
      last_result: latest?.status === 'success' ? { returncode: 0 } : null,
      start_error: latest?.error_message ?? null,
      pid: null
    }
  } catch {
    // usda_psd 端点不可用时静默忽略
  }
  return out
}

/** 获取单个脚本状态（DDD 等价：GET /sources/{sourceName}）。 */
export async function getCattleGlobalStatus(scriptKey: string): Promise<CattleGlobalStatus> {
  if (scriptKey === 'usda_psd') {
    const s = await getBalanceSheetStatus()
    const latest = s.latest
    return {
      running: false,
      last_run: latest?.pull_at ?? null,
      last_duration: latest?.duration_seconds ?? null,
      last_result: latest?.status === 'success' ? { returncode: 0 } : null,
      start_error: latest?.error_message ?? null,
      pid: null
    }
  }
  const source = mapScriptKeyToSource(scriptKey)
  if (!source) {
    throw makeApiError('[cattle-global-api]', 404, `/status/${scriptKey}`, `未知脚本: ${scriptKey}`)
  }
  const src = await fetchCGDDDSourceStatus(source)
  return {
    running: src.status === 'running',
    last_run: src.lastFetched ?? null,
    last_duration: null,
    last_result: src.tableCount > 0 ? { returncode: 0 } : null,
    start_error: null,
    pid: null
  }
}

/** 获取采集日志（DDD 等价：GET /logs/{sourceName} → string[] 格式）。 */
export async function getCattleGlobalLogs(scriptKey: string, limit = 200): Promise<string[]> {
  const source = mapScriptKeyToSource(scriptKey)
  if (!source) {
    throw makeApiError('[cattle-global-api]', 404, `/logs/${scriptKey}`, `未知脚本: ${scriptKey}`)
  }
  const r = await fetchCGDDDJSON<CrawlLogsResult>(
    `/logs/${encodeURIComponent(source)}?limit=${limit}`
  )
  return (r.logs ?? []).map(formatCrawlLogLine)
}

/** 清空采集日志（DDD 等价：DELETE /logs/{sourceName}）。 */
export async function clearCattleGlobalLogs(scriptKey: string): Promise<{ success: boolean }> {
  const source = mapScriptKeyToSource(scriptKey)
  if (!source) {
    throw makeApiError('[cattle-global-api]', 404, `/logs/${scriptKey}`, `未知脚本: ${scriptKey}`)
  }
  const r = await fetchCGDDDJSON<CrawlLogsClearResult>(`/logs/${encodeURIComponent(source)}`, {
    method: 'DELETE'
  })
  return { success: r.success }
}

/**
 * 创建 WebSocket 连接（DDD 等价：连接 /ws/progress，过滤匹配 sourceName 的消息）。
 *
 * 注意：DDD /ws/progress 是全局推送（同进程所有 source 的进度都广播到该 socket），
 * 客户端需按 sourceName 字段自行过滤。
 */
export function createCattleGlobalLogWebSocket(
  scriptKey: string,
  token: string,
  onMessage: (data: { log?: string; status?: CattleGlobalStatus }) => void,
  onClose?: (event: CloseEvent) => void,
  onError?: (event: Event) => void
): WebSocket {
  const source = mapScriptKeyToSource(scriptKey)
  const protocol = location.protocol === 'https:' ? 'wss' : 'ws'
  const wsUrl = `${protocol}://${location.host}${CG_DDD_BASE}/ws/progress`
  const ws = token ? new WebSocket(wsUrl, [`bearer.${token}`]) : new WebSocket(wsUrl)
  ws.onmessage = (e) => {
    try {
      const msg = JSON.parse(e.data) as CGDDDWSMessage
      // 过滤非本 source 的消息（heartbeat/connected/pong 透传）
      if (
        source &&
        msg.sourceName &&
        msg.sourceName !== source &&
        msg.type !== 'connected' &&
        msg.type !== 'heartbeat' &&
        msg.type !== 'pong'
      ) {
        return
      }
      onMessage({
        log: msg.message || msg.type,
        status: msg.sourceName
          ? {
              running: msg.status === 'running',
              last_run: msg.timestamp,
              last_duration: null,
              last_result: null,
              start_error: msg.status === 'error' ? msg.message : null,
              pid: null
            }
          : undefined
      })
    } catch (error) {
      console.error('[cattle-global-ws] error:', error)
    }
  }
  ws.onerror = (e) => onError?.(e)
  ws.onclose = (e) => onClose?.(e)
  return ws
}

// ── Cattle Global 类型定义 ──

/** Cattle Global 脚本 Key（含 OECD 牛肉人均消费，与 _SOURCE_META 保持同步） */
export type CattleGlobalScriptKey =
  | 'run_all'
  | 'run_all'
  | 'acquire_all'
  | 'europe'
  | 'canada'
  | 'new_zealand'
  | 'comtrade'
  | 'australia'
  | 'argentina'
  | 'brazil'
  | 'climate'
  | 'drought'
  | 'spei'
  | 'agro_climate'
  | 'state_climate'
  | 'fao'
  | 'nass'
  | 'usda_psd'
  | 'mars'
  | 'cold_storage'
  | 'us_drought'
  | 'uruguay'
  | 'ers_feed_grains'
  | 'ers_livestock_outlook'
  | 'nass_cattle_inventory'
  | 'oecd'
  | 'gee_ndvi'
  | 'grace'
  | 'wasde'
  | 'uk'
  | 'cftc_cot'
  | 'grain_futures'
  | 'nass_pasture_crop'
  | 'pasture_weather'
  | 'pasture_weather_125'
  | 'pasture_ndvi'
  | 'pasture_pdsi'
  | 'pasture_spei'
  | 'scfi'
  | 'ccfi'
  | 'cicfi'
  | 'xsi_c'
  | 'fbx'
  | 'signal_ocean'
  | 'compass_maritime'
  | 'new_contex'
  | 'harpex'
  | 'bdi'
  | 'bdti'
  | 'agridata'
  // ── 新增 adapter (2026-07-22) ──
  | 'ams_lmr'
  | 'wb_pink_sheet'
  | 'imf_weo'
  | 'fas_gats'
  | 'fas_psd'
  | 'mexico'
  | 'paraguay'
  | 'india'
  | 'japan'
  | 'korea'
  | 'south_africa'
  | 'mla'
  | 'nass_pasture_condition'
  | 'usa'

/** 脚本运行状态 */
export interface CattleGlobalStatus {
  running: boolean
  last_run: string | null
  last_duration: number | null // 秒
  last_result: { returncode: number } | null
  start_error: string | null
  pid: number | null
}

/** 脚本卡片配置（前端展示用） */
export interface CattleGlobalCardConfig {
  key: CattleGlobalScriptKey
  displayName: string // 如 "🇪🇺 欧洲"
  scriptName: string // 如 "europe/fetch_agri.py"
  targetDb: string // 如 "cattle_europe.db"
  estimatedDuration: string // 如 "2-5min"
  group: 'core' | 'climate' | 'import' | 'shipping'
  disabled: boolean
  disabledReason?: string
  badges: string[] // 如 ["需VPN:127.0.0.1:17891"]
  order: number
}

// ── 脚本配置常量 ──

export const CATTLE_GLOBAL_CARDS: CattleGlobalCardConfig[] = [
  // 核心数据更新（group: 'core'）
  {
    key: 'run_all',
    displayName: '🚀 统一全量更新',
    scriptName: 'run_all.py',
    targetDb: '5个数据库',
    estimatedDuration: '5-10min',
    group: 'core',
    disabled: false,
    badges: [],
    order: 1
  },
  {
    key: 'acquire_all',
    displayName: '📡 全源采集',
    scriptName: 'acquire_all.py',
    targetDb: '全部',
    estimatedDuration: '20-60min',
    group: 'core',
    disabled: false,
    badges: ['支持 --all'],
    order: 2
  },
  {
    key: 'europe',
    displayName: '🇪🇺 欧洲',
    scriptName: 'europe/fetch_agri.py',
    targetDb: 'cattle_europe.db',
    estimatedDuration: '2-5min',
    group: 'core',
    disabled: false,
    badges: [],
    order: 3
  },
  {
    key: 'canada',
    displayName: '🇨🇦 加拿大',
    scriptName: 'canada/download_csv.py',
    targetDb: 'cattle_canada.db',
    estimatedDuration: '5-15min',
    group: 'core',
    disabled: false,
    badges: ['需VPN:127.0.0.1:17891'],
    order: 4
  },
  {
    key: 'new_zealand',
    displayName: '🇳🇿 新西兰',
    scriptName: 'new_zealand/fetch_nz.py',
    targetDb: 'cattle_new_zealand.db',
    estimatedDuration: '1-2min',
    group: 'core',
    disabled: false,
    badges: ['需API Key'],
    order: 5
  },
  {
    key: 'comtrade',
    displayName: '🌐 UN Comtrade',
    scriptName: 'comtrade/fetch_trade.py',
    targetDb: 'cattle_comtrade.db',
    estimatedDuration: '10-30min',
    group: 'core',
    disabled: false,
    badges: ['1.5s间隔'],
    order: 6
  },
  {
    key: 'australia',
    displayName: '🇦🇺 澳大利亚',
    scriptName: 'australia/fetch_v2.py',
    targetDb: 'cattle_australia.db',
    estimatedDuration: '1-3min',
    group: 'core',
    disabled: false,
    badges: [],
    order: 7
  },
  {
    key: 'argentina',
    displayName: '🇦🇷 阿根廷',
    scriptName: 'argentina/download_series.py',
    targetDb: 'cattle_argentina.db',
    estimatedDuration: '1-2min',
    group: 'core',
    disabled: false,
    badges: [],
    order: 8
  },
  // 气候数据更新（group: 'climate'）
  {
    key: 'climate',
    displayName: '🌡️ NOAA气候指数',
    scriptName: 'fetch_climate.py',
    targetDb: 'cattle_climate.db',
    estimatedDuration: '2-5min',
    group: 'climate',
    disabled: false,
    badges: ['33个指数'],
    order: 9
  },
  {
    key: 'drought',
    displayName: '🏜️ NCEI干旱指数',
    scriptName: 'fetch_drought.py',
    targetDb: 'cattle_climate.db',
    estimatedDuration: '1-2min',
    group: 'climate',
    disabled: false,
    badges: [],
    order: 10
  },
  {
    key: 'spei',
    displayName: '💧 SPEI',
    scriptName: 'fetch_spei.py',
    targetDb: 'cattle_climate.db',
    estimatedDuration: '5-30min',
    group: 'climate',
    disabled: false,
    badges: ['需netCDF4'],
    order: 11
  },
  {
    key: 'agro_climate',
    displayName: '🌾 农业气候',
    scriptName: 'fetch_agro_climate.py',
    targetDb: 'cattle_climate.db',
    estimatedDuration: '10-30min',
    group: 'climate',
    disabled: false,
    badges: ['ERA5'],
    order: 12
  },
  {
    key: 'state_climate',
    displayName: '🗺️ NCEI州级气候',
    scriptName: 'fetch_state_climate.py',
    targetDb: 'cattle_climate.db',
    estimatedDuration: '1-2min',
    group: 'climate',
    disabled: false,
    badges: [],
    order: 13
  },
  // 批量导入（group: 'import'）
  {
    key: 'fao',
    displayName: '🌐 FAO',
    scriptName: 'import_fao_extra.py',
    targetDb: 'cattle_fao.db',
    estimatedDuration: '10-60min',
    group: 'import',
    disabled: false,
    badges: ['极低频'],
    order: 14
  },
  {
    key: 'nass',
    displayName: '🇺🇸 USDA NASS',
    scriptName: 'import_nass_full.py',
    targetDb: 'cattle_usa.db',
    estimatedDuration: '10-30min',
    group: 'import',
    disabled: false,
    badges: ['极低频'],
    order: 15
  },
  {
    key: 'usda_psd',
    displayName: '🌍 USDA PS&D (供需平衡)',
    scriptName: 'usda_psd/fetch_all.py',
    targetDb: 'global_psd.db',
    estimatedDuration: '30-60s',
    group: 'import',
    disabled: false,
    badges: ['需API Key', '独立DB'],
    order: 16
  },
  {
    key: 'mars',
    displayName: '🇺🇸 MARS 市场价格',
    scriptName: 'mars/fetch_mars.py',
    targetDb: 'cattle_usa.db',
    estimatedDuration: '2-5min',
    group: 'core',
    disabled: false,
    badges: ['需API Key'],
    order: 8.6
  },
  {
    key: 'cold_storage',
    displayName: '🧊 美国冻肉库存',
    scriptName: 'nass_cold_storage/fetch.py',
    targetDb: 'cattle_usa.db',
    estimatedDuration: '1-3min',
    group: 'core',
    disabled: false,
    badges: ['需API Key'],
    order: 8.7
  },
  {
    key: 'us_drought',
    displayName: '🏜️ 美国干旱监测',
    scriptName: 'us_drought/fetch.py',
    targetDb: 'cattle_usa.db',
    estimatedDuration: '1-2min',
    group: 'climate',
    disabled: false,
    badges: [],
    order: 13.5
  },
  {
    key: 'ers_feed_grains',
    displayName: '🌽 ERS 饲料谷物年鉴',
    scriptName: 'ers_feed_grains/fetch.py',
    targetDb: 'cattle_usa.db',
    estimatedDuration: '1-3min',
    group: 'import',
    disabled: false,
    badges: ['极低频'],
    order: 17
  },
  {
    key: 'ers_livestock_outlook',
    displayName: '🐄 ERS 畜牧业展望',
    scriptName: 'ers_livestock_outlook/fetch.py',
    targetDb: 'cattle_usa.db',
    estimatedDuration: '2-5min',
    group: 'import',
    disabled: false,
    badges: ['极低频'],
    order: 18
  },
  {
    key: 'nass_cattle_inventory',
    displayName: '🐂 NASS 牛存栏',
    scriptName: 'nass_cattle_inventory/fetch.py',
    targetDb: 'cattle_usa.db',
    estimatedDuration: '2-5min',
    group: 'import',
    disabled: false,
    badges: ['需API Key', '极低频'],
    order: 19
  },
  {
    key: 'oecd',
    displayName: '🥩 OECD 牛肉人均消费',
    scriptName: 'oecd/fetch.py',
    targetDb: 'cattle_global.db',
    estimatedDuration: '1-2min',
    group: 'import',
    disabled: false,
    badges: ['OECD API'],
    order: 20
  },
  // GEE NDVI 卫星植被指数（牧区 Tab）
  {
    key: 'gee_ndvi',
    displayName: '🛰️ GEE NDVI 卫星植被指数',
    scriptName: 'gee_ndvi/fetch.py',
    targetDb: 'cattle_climate.db',
    estimatedDuration: '5-15min',
    group: 'climate',
    disabled: false,
    badges: ['GEE API'],
    order: 21
  },
  // GRACE 地下水储量异常（牧区 Tab）
  {
    key: 'grace',
    displayName: '💧 GRACE 地下水储量异常',
    scriptName: 'grace/fetch.py',
    targetDb: 'cattle_climate.db',
    estimatedDuration: '5-15min',
    group: 'climate',
    disabled: false,
    badges: ['GRACE API'],
    order: 22
  },
  // WASDE 月度供需报告（气候 Tab 谷物期货）
  {
    key: 'wasde',
    displayName: '📊 WASDE 月度供需报告',
    scriptName: 'wasde/fetch.py',
    targetDb: 'cattle_climate.db',
    estimatedDuration: '2-5min',
    group: 'import',
    disabled: false,
    badges: ['USDA API'],
    order: 23
  },
  // 新增 9 个 Cattle Global 数据源卡片
  {
    key: 'uk',
    displayName: '🇬🇧 英国',
    scriptName: 'uk/fetch.py',
    targetDb: 'cattle_global.db',
    estimatedDuration: '2-5min',
    group: 'core',
    disabled: false,
    badges: [],
    order: 24
  },
  {
    key: 'cftc_cot',
    displayName: '📈 CFTC 持仓报告',
    scriptName: 'cftc_cot/fetch.py',
    targetDb: 'cattle_usa.db',
    estimatedDuration: '2-5min',
    group: 'core',
    disabled: false,
    badges: ['CFTC API'],
    order: 25
  },
  {
    key: 'grain_futures',
    displayName: '🌾 谷物期货价格',
    scriptName: 'grain_futures/fetch.py',
    targetDb: 'cattle_climate.db',
    estimatedDuration: '1-3min',
    group: 'climate',
    disabled: false,
    badges: [],
    order: 26
  },
  {
    key: 'nass_pasture_crop',
    displayName: '🌱 NASS 牧草种植进度',
    scriptName: 'nass_pasture_crop/fetch.py',
    targetDb: 'cattle_usa.db',
    estimatedDuration: '1-3min',
    group: 'climate',
    disabled: false,
    badges: ['需API Key'],
    order: 27
  },
  {
    key: 'pasture_weather',
    displayName: '🌤️ 牧区天气 (16点)',
    scriptName: 'pasture_weather/fetch.py',
    targetDb: 'cattle_climate.db',
    estimatedDuration: '5-15min',
    group: 'climate',
    disabled: false,
    badges: ['Open-Meteo'],
    order: 28
  },
  {
    key: 'pasture_weather_125',
    displayName: '🌤️ 牧区天气 (125点)',
    scriptName: 'pasture_weather_125/fetch.py',
    targetDb: 'cattle_climate.db',
    estimatedDuration: '10-30min',
    group: 'climate',
    disabled: false,
    badges: ['Open-Meteo', '可能限流'],
    order: 29
  },
  {
    key: 'pasture_ndvi',
    displayName: '🛰️ 牧区 NDVI 植被指数',
    scriptName: 'pasture_ndvi/fetch.py',
    targetDb: 'cattle_climate.db',
    estimatedDuration: '5-15min',
    group: 'climate',
    disabled: false,
    badges: ['NASA POWER'],
    order: 30
  },
  {
    key: 'pasture_pdsi',
    displayName: '🏜️ 牧区 PDSI 干旱指数',
    scriptName: 'pasture_pdsi/fetch.py',
    targetDb: 'cattle_climate.db',
    estimatedDuration: '5-15min',
    group: 'climate',
    disabled: false,
    badges: ['Open-Meteo'],
    order: 31
  },
  {
    key: 'pasture_spei',
    displayName: '💧 牧区 SPEI 标准化降水蒸散指数',
    scriptName: 'pasture_spei/fetch.py',
    targetDb: 'cattle_climate.db',
    estimatedDuration: '5-30min',
    group: 'climate',
    disabled: false,
    badges: ['需netCDF4'],
    order: 32
  },
  // 海运运价数据源（group: 'shipping'）
  {
    key: 'scfi',
    displayName: '🚢 SCFI 上海出口集装箱运价',
    scriptName: 'scfi.py',
    targetDb: 'shipping_freight.db',
    estimatedDuration: '1-3min',
    group: 'shipping',
    disabled: false,
    badges: [],
    order: 33
  },
  {
    key: 'ccfi',
    displayName: '📦 CCFI 中国出口集装箱运价',
    scriptName: 'ccfi.py',
    targetDb: 'shipping_freight.db',
    estimatedDuration: '1-3min',
    group: 'shipping',
    disabled: false,
    badges: [],
    order: 34
  },
  {
    key: 'cicfi',
    displayName: '📥 CICFI 中国进口集装箱运价',
    scriptName: 'cicfi.py',
    targetDb: 'shipping_freight.db',
    estimatedDuration: '1-2min',
    group: 'shipping',
    disabled: false,
    badges: [],
    order: 35
  },
  {
    key: 'xsi_c',
    displayName: '📊 XSI-C Xeneta集装箱指数',
    scriptName: 'xsic.py',
    targetDb: 'shipping_freight.db',
    estimatedDuration: '2-5min',
    group: 'shipping',
    disabled: false,
    badges: ['可能JS渲染'],
    order: 36
  },
  {
    key: 'fbx',
    displayName: '💹 FBX 波罗的海货运指数',
    scriptName: 'fbx.py',
    targetDb: 'shipping_freight.db',
    estimatedDuration: '2-5min',
    group: 'shipping',
    disabled: false,
    badges: ['可能需登录'],
    order: 37
  },
  {
    key: 'signal_ocean',
    displayName: '🛳️ Signal Ocean 运价',
    scriptName: 'signal_ocean.py',
    targetDb: 'shipping_freight.db',
    estimatedDuration: '2-5min',
    group: 'shipping',
    disabled: false,
    badges: [],
    order: 38
  },
  {
    key: 'compass_maritime',
    displayName: '🧭 Compass Maritime 运价',
    scriptName: 'compass_maritime.py',
    targetDb: 'shipping_freight.db',
    estimatedDuration: '3-8min',
    group: 'shipping',
    disabled: false,
    badges: ['PDF解析'],
    order: 39
  },
  {
    key: 'new_contex',
    displayName: '📋 New ConTex 集装箱租船',
    scriptName: 'new_contex.py',
    targetDb: 'shipping_freight.db',
    estimatedDuration: '1-3min',
    group: 'shipping',
    disabled: false,
    badges: [],
    order: 40
  },
  {
    key: 'harpex',
    displayName: '⚓ HARPEX 集装箱租船',
    scriptName: 'harpex.py',
    targetDb: 'shipping_freight.db',
    estimatedDuration: '1-3min',
    group: 'shipping',
    disabled: false,
    badges: [],
    order: 41
  },
  {
    key: 'bdi',
    displayName: '🏗️ BDI 波罗的海干散货',
    scriptName: 'bdi.py',
    targetDb: 'shipping_freight.db',
    estimatedDuration: '1-3min',
    group: 'shipping',
    disabled: false,
    badges: [],
    order: 42
  },
  {
    key: 'bdti',
    displayName: '🛢️ BDTI 波罗的海原油运价',
    scriptName: 'bdti.py',
    targetDb: 'shipping_freight.db',
    estimatedDuration: '1-2min',
    group: 'shipping',
    disabled: false,
    badges: [],
    order: 43
  },
  {
    key: 'brazil',
    displayName: '🇧🇷 巴西',
    scriptName: 'brazil_collector.py',
    targetDb: 'cattle_brazil.db',
    estimatedDuration: '3-8min',
    group: 'core',
    disabled: false,
    badges: [],
    order: 44
  },
  {
    key: 'uruguay',
    displayName: '🇺🇾 乌拉圭',
    scriptName: 'uruguay_collector.py',
    targetDb: 'cattle_uruguay.db',
    estimatedDuration: '2-5min',
    group: 'core',
    disabled: false,
    badges: [],
    order: 45
  },
  // Agridata 欧盟价格采集（P0）
  {
    key: 'agridata',
    displayName: '🇪🇺 Agridata 欧盟价格',
    scriptName: 'agridata_collector.py',
    targetDb: 'cattle_europe.db',
    estimatedDuration: '3-8min',
    group: 'core',
    disabled: false,
    badges: ['EU API', '限流429'],
    order: 46
  },
  // ── 新增 Adapter 卡片 (2026-07-22) ──
  // 核心数据更新 — 新增国家/数据源
  {
    key: 'usa',
    displayName: '🇺🇸 美国 (USA Collector)',
    scriptName: 'usa_collector.py',
    targetDb: 'cattle_usa.db',
    estimatedDuration: '5-15min',
    group: 'core',
    disabled: false,
    badges: ['需API Key'],
    order: 47
  },
  {
    key: 'brazil',
    displayName: '🇧🇷 巴西 (Brazil Collector)',
    scriptName: 'brazil_collector.py',
    targetDb: 'cattle_brazil.db',
    estimatedDuration: '3-8min',
    group: 'core',
    disabled: false,
    badges: [],
    order: 48
  },
  {
    key: 'uruguay',
    displayName: '🇺🇾 乌拉圭 (Uruguay Collector)',
    scriptName: 'uruguay_collector.py',
    targetDb: 'cattle_uruguay.db',
    estimatedDuration: '2-5min',
    group: 'core',
    disabled: false,
    badges: [],
    order: 49
  },
  {
    key: 'mexico',
    displayName: '🇲🇽 墨西哥 (Comtrade)',
    scriptName: 'mexico_senasica.py',
    targetDb: 'cattle_global.db',
    estimatedDuration: '2-5min',
    group: 'core',
    disabled: false,
    badges: ['UN Comtrade'],
    order: 50
  },
  {
    key: 'paraguay',
    displayName: '🇵🇾 巴拉圭 (Comtrade)',
    scriptName: 'paraguay_senacsa.py',
    targetDb: 'cattle_global.db',
    estimatedDuration: '2-5min',
    group: 'core',
    disabled: false,
    badges: ['UN Comtrade'],
    order: 51
  },
  {
    key: 'india',
    displayName: '🇮🇳 印度 (Comtrade)',
    scriptName: 'india_apeda.py',
    targetDb: 'cattle_global.db',
    estimatedDuration: '2-5min',
    group: 'core',
    disabled: false,
    badges: ['UN Comtrade'],
    order: 52
  },
  {
    key: 'japan',
    displayName: '🇯🇵 日本 (Comtrade)',
    scriptName: 'japan_maff.py',
    targetDb: 'cattle_global.db',
    estimatedDuration: '2-5min',
    group: 'core',
    disabled: false,
    badges: ['UN Comtrade'],
    order: 53
  },
  {
    key: 'korea',
    displayName: '🇰🇷 韩国 (Comtrade)',
    scriptName: 'korea_krei.py',
    targetDb: 'cattle_global.db',
    estimatedDuration: '2-5min',
    group: 'core',
    disabled: false,
    badges: ['UN Comtrade'],
    order: 54
  },
  {
    key: 'south_africa',
    displayName: '🇿🇦 南非 (Comtrade)',
    scriptName: 'south_africa_daff.py',
    targetDb: 'cattle_global.db',
    estimatedDuration: '2-5min',
    group: 'core',
    disabled: false,
    badges: ['UN Comtrade'],
    order: 55
  },
  // 全球数据 — 新增宏观经济/贸易数据源
  {
    key: 'ams_lmr',
    displayName: '🥩 USDA AMS 活牛市场报告',
    scriptName: 'usda_ams_lmr.py',
    targetDb: 'cattle_usa.db',
    estimatedDuration: '1-3min',
    group: 'core',
    disabled: false,
    badges: ['需VPN:127.0.0.1:17891'],
    order: 56
  },
  {
    key: 'wb_pink_sheet',
    displayName: '🏦 World Bank 商品价格',
    scriptName: 'wb_pink_sheet.py',
    targetDb: 'cattle_global.db',
    estimatedDuration: '1-2min',
    group: 'core',
    disabled: false,
    badges: ['XLSX解析'],
    order: 57
  },
  {
    key: 'imf_weo',
    displayName: '🌐 IMF WEO 宏观经济',
    scriptName: 'imf_weo.py',
    targetDb: 'cattle_global.db',
    estimatedDuration: '1-3min',
    group: 'core',
    disabled: false,
    badges: ['IMF API'],
    order: 58
  },
  {
    key: 'fas_gats',
    displayName: '📊 USDA FAS GATS 牛肉贸易',
    scriptName: 'fas_gats.py',
    targetDb: 'cattle_global.db',
    estimatedDuration: '3-8min',
    group: 'core',
    disabled: false,
    badges: ['UN Comtrade', '需API Key(FAS)'],
    order: 59
  },
  {
    key: 'fas_psd',
    displayName: '🌍 USDA FAS PSD 供需',
    scriptName: 'fas_psd.py',
    targetDb: 'cattle_global.db',
    estimatedDuration: '2-5min',
    group: 'core',
    disabled: false,
    badges: ['USDA API'],
    order: 60
  },
  {
    key: 'mla',
    displayName: '🐂 MLA 澳大利亚活牛指标',
    scriptName: 'mla_collector.py',
    targetDb: 'cattle_australia.db',
    estimatedDuration: '2-5min',
    group: 'core',
    disabled: false,
    badges: ['MLA API'],
    order: 61
  },
  {
    key: 'nass_pasture_condition',
    displayName: '🌿 NASS 牧场状况',
    scriptName: 'nass_pasture_condition.py',
    targetDb: 'cattle_usa.db',
    estimatedDuration: '1-3min',
    group: 'climate',
    disabled: false,
    badges: ['需API Key'],
    order: 62
  },
]

/** 不可达数据源（仅前端展示，无后端接口） */
export interface CattleGlobalUnreachableSource {
  key: string
  displayName: string
  reason: string
}

export const CATTLE_GLOBAL_UNREACHABLE: CattleGlobalUnreachableSource[] = []

// ═══════════════════════════════════════════════════════════════
// Cattle Global DDD API（DDD 重构后的新接口）
// 路由前缀: /api/v1/cattle-global
// Feature Flag: VITE_CATTLE_GLOBAL_USE_DDD_MODE
// ═══════════════════════════════════════════════════════════════
