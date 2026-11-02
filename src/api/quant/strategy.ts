// 审计#9批次8: 类型错误已修复
/**
 * 量化策略管理 API（前端客户端）
 * 对接后端 /api/strategy/* 路由
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import { normalizeAssetClass, denormalizeAssetClass } from '@/utils/quant/asset-class'
import type { StrategyStatus } from '@/strategies/lifecycle'

const { req, get } = createApi(API_PREFIX.STRATEGY)

export interface BridgeLibraryStrategy {
  id: string
  name: string
  title?: string
  description: string
  category: string
  asset?: string
  indicators?: string[]
  params?: Array<{
    name: string
    label: string
    default: unknown
    type: string
    options?: string[]
  }>
  raw_params?: Record<string, unknown>
  code_snippet?: string
  readme?: string
  files?: string[]
  source?: string
  author?: string
  source_path?: string
  strategy_class?: string
}

export interface StrategyRegistryItem {
  id: string
  name: string
  category: string
  source: string
  description?: string
  tags?: string[]
  implemented?: boolean
}

const normalizeStrategy = (strategy: QuantStrategy): QuantStrategy => ({
  ...strategy,
  asset_class: normalizeAssetClass(strategy.asset_class) as QuantStrategy['asset_class']
})

// ── 策略主表 CRUD ────────────────────────────────────────────────────

export interface QuantStrategy {
  id: string
  user_id: string
  name: string
  description: string
  code: string
  params: Record<string, unknown>
  asset_class: 'stock' | 'futures' | 'options'
  /** 后端完整生命周期状态机：draft → backtesting → pass → paper → live_ready → active ↔ paused → archived ← fail */
  status:
    | 'draft'
    | 'backtesting'
    | 'pass'
    | 'fail'
    | 'paper'
    | 'live_ready'
    | 'active'
    | 'paused'
    | 'archived'
  tags: string[]
  template_id?: string
  latest_backtest_id?: string
  latest_evaluation?: 'pass' | 'fail' | 'pending' | 'warning'
  score?: number
  created_at: string
  updated_at: string
  /** owner_scope: system = 预置策略（全局只读）；user = 用户自建/派生（可编辑） */
  owner_scope?: 'system' | 'user'
  /** origin: library = 原磁盘目录导入 / builtin = 代码内注册表 / derived = 派生副本 / user = 用户新建 */
  origin?: 'library' | 'builtin' | 'derived' | 'user'
  /** source_ref: 溯源标识（library 目录名或内置注册键） */
  source_ref?: string | null
  /** read_only 前端显式信号：owner_scope='system' 时为 true，前端据此禁用编辑 */
  read_only?: boolean
  /** 从 library config.yaml / _STRATEGY_OVERRIDES 导入的分类 */
  category?: string
  /** asset_scope: stock / futures / bond / crypto / general */
  asset_scope?: string
  /** 回测所需行情列清单（JSON 数组文本） */
  required_columns?: string | string[]
  /** 运行时数据配置 */
  data_profile?: string
  /** 特殊数据策略标记 */
  requires_special_data?: boolean
  /** 运行时类型：standard / signal_adapter / demo_strategy / single_feed_multi_period */
  runtime_type?: 'standard' | 'signal_adapter' | 'demo_strategy' | 'single_feed_multi_period'
  /** 作者署名 */
  author?: string
  /** 预置策略的说明文档 */
  readme?: string
}

export interface StrategyListParams {
  /**
   * 策略状态过滤。
   *
   * 2026-11-02 修正：原先是 `status?: string`，宽泛到能塞进任何状态词 ——
   * 而后端状态机只有 9 态，非法词会被精确匹配成 0 条（看起来像"没有策略"）。
   * 现在收敛到 StrategyStatus，历史词由后端归一。
   */
  status?: StrategyStatus
  asset_class?: string
  limit?: number
  offset?: number
  /** scope: mine(仅我的，默认) / system(仅预置) / all(我的+预置) */
  scope?: 'mine' | 'system' | 'all'
}

export interface StrategyCreatePayload {
  name: string
  description?: string
  code?: string
  params?: Record<string, unknown>
  asset_class?: string
  tags?: string[]
  template_id?: string
}

export interface StrategyUpdatePayload extends Partial<StrategyCreatePayload> {
  /**
   * 生命周期状态。
   *
   * ⚠️ 2026-11-02：类型收敛为后端状态机词汇。
   * 原先这里是 `'draft' | 'testing' | 'ready' | 'archived'` —— 其中
   * `testing` / `ready` **不是后端状态机的状态**，写进去会产生非法 DB 状态
   * 并锁死策略的推进路径。状态推进现在统一由 `/promote` 端点裁决，
   * 保存路径不应再传 status。
   */
  status?: StrategyStatus
  latest_evaluation?: 'pass' | 'fail' | 'pending' | 'warning'
  score?: number
}

// ── 版本模型 ────────────────────────────────────────────────────────

export interface StrategyVersion {
  id: string
  strategy_id: string
  version_name: string
  code: string
  params: Record<string, unknown>
  summary: string
  is_default: boolean
  created_at: string
}

export interface StrategyVersionCompareResult {
  comparison_id: string
  from_version: { id: string; name: string }
  to_version: { id: string; name: string }
  code_diff: string
  params_diff: Array<{ key: string; from: unknown; to: unknown }>
  changed_lines: number
}

export interface VersionSavePayload {
  version_name: string
  code: string
  params?: Record<string, unknown>
  summary?: string
  set_as_default?: boolean
}

// ── API 客户端 ───────────────────────────────────────────────────────

export const strategyApi = {
  /** 获取策略列表 */
  list(params?: StrategyListParams) {
    const qs = new URLSearchParams(
      Object.entries(params || {})
        .filter(([, v]) => v !== undefined && v !== null && v !== '')
        .map(([k, v]) => [k, String(v)])
    ).toString()
    return req<QuantStrategy[] | { data: QuantStrategy[]; total: number }>(
      qs ? `/list?${qs}` : '/list',
      { method: 'GET' }
    ).then((res) => {
      // parseResponse 已提取 result.data，res 可能是裸数组或 {data, total}
      const raw: QuantStrategy[] = Array.isArray(res) ? res : (res?.data as QuantStrategy[]) || []
      return { data: raw.map(normalizeStrategy), total: raw.length }
    })
  },

  /** 获取 backtrader_web 源策略迁移清单 */
  getBridgeLibraryStrategies(params?: { category?: string; keyword?: string }) {
    return req<BridgeLibraryStrategy[]>('/bridge/library', {
      method: 'GET',
      params: params as Record<string, string | number | boolean>
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    } as any).catch((err) => {
      // 后端端点可能尚未就绪，降级返回空数组避免阻塞 UI
      console.warn('[Strategy API] Bridge 库端点不可用，降级返回空列表:', err)
      return [] as BridgeLibraryStrategy[]
    })
  },

  /** 统一策略注册表（按分类/来源筛选） */
  getStrategyRegistry(params?: { category?: string; source?: string }) {
    return get<StrategyRegistryItem[]>('/registry', params as Record<string, unknown>)
  },

  /** 获取桥接策略库中单个策略详情 */
  getBridgeStrategyDetail(strategyId: string) {
    return get<BridgeLibraryStrategy>(`/bridge/library/${encodeURIComponent(strategyId)}`)
  },

  /** 获取单个策略 */
  get(id: string) {
    return req<QuantStrategy>(`/${id}`).then(normalizeStrategy)
  },

  /** 创建策略 */
  create(payload: StrategyCreatePayload) {
    const body = {
      ...payload,
      asset_class: denormalizeAssetClass(payload.asset_class)
    }
    return req<QuantStrategy>('', { method: 'POST', body }).then(normalizeStrategy)
  },

  /** 更新策略（部分更新） */
  update(id: string, payload: StrategyUpdatePayload) {
    const body = {
      ...payload,
      ...(payload.asset_class != null && {
        asset_class: denormalizeAssetClass(payload.asset_class)
      })
    }
    return req<QuantStrategy>(`/${id}`, { method: 'PUT', body }).then(normalizeStrategy)
  },

  /** 硬删除策略（不可恢复） */
  remove(id: string) {
    return req<{ deleted: boolean; id: string }>(`/${encodeURIComponent(id)}`, { method: 'DELETE' })
  },

  // ── 版本管理 ─────────────────────────────────────────────────────

  /** 获取版本历史 */
  listVersions(strategyId: string, limit = 20) {
    return req<StrategyVersion[]>(`/${encodeURIComponent(strategyId)}/versions?limit=${limit}`, {
      method: 'GET'
    })
  },

  /** 删除某个历史版本 */
  deleteVersion(strategyId: string, versionId: string) {
    return req<{ deleted: boolean; id: string }>(
      `/${encodeURIComponent(strategyId)}/versions/${encodeURIComponent(versionId)}`,
      {
        method: 'DELETE'
      }
    )
  },

  /** 对比两个版本 */
  compareVersions(strategyId: string, fromVersionId: string, toVersionId: string) {
    return req<StrategyVersionCompareResult>(
      `/${encodeURIComponent(strategyId)}/versions/compare`,
      {
        method: 'POST',
        body: {
          from_version_id: fromVersionId,
          to_version_id: toVersionId
        }
      }
    )
  },

  /** 保存当前版本快照 */
  saveVersion(strategyId: string, payload: VersionSavePayload) {
    return req<{ saved: boolean; version_name: string }>(
      `/${encodeURIComponent(strategyId)}/versions`,
      {
        method: 'POST',
        body: payload
      }
    )
  },

  /** 回滚到指定版本 */
  rollback(strategyId: string, versionId: string) {
    return req<{ rolled_back: boolean; version_name: string }>(
      `/${encodeURIComponent(strategyId)}/rollback`,
      {
        method: 'POST',
        body: { version_id: versionId }
      }
    )
  },

  /** 获取指定版本完整代码 */
  getVersionCode(strategyId: string, versionId: string) {
    return req<StrategyVersion>(
      `/${encodeURIComponent(strategyId)}/versions/${encodeURIComponent(versionId)}/code`
    )
  },

  /** 推进策略生命周期状态 */
  promote(strategyId: string, targetStatus: StrategyStatus) {
    return req<QuantStrategy>(`/${encodeURIComponent(strategyId)}/promote`, {
      method: 'POST',
      body: { target_status: targetStatus }
    }).then(normalizeStrategy)
  }
}

export default strategyApi
