// 审计#9批次8: 类型错误已修复
/**
 * 量化策略管理 API（前端客户端）
 * 对接后端 /api/v1/strategy/* 路由
 */

import { createApi } from '@/utils/http/api-base'
import { API_PREFIX } from '@/config/app.config'
import { normalizeAssetClass, denormalizeAssetClass } from '@/utils/quant/asset-class'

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
  status: 'draft' | 'testing' | 'ready' | 'archived'
  tags: string[]
  template_id?: string
  latest_backtest_id?: string
  latest_evaluation?: 'pass' | 'fail' | 'pending'
  score?: number
  created_at: string
  updated_at: string
}

export interface StrategyListParams {
  status?: string
  asset_class?: string
  limit?: number
  offset?: number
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
  status?: 'draft' | 'testing' | 'ready' | 'archived'
  latest_evaluation?: 'pass' | 'fail' | 'pending'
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
  promote(strategyId: string, targetStatus: string) {
    return req<QuantStrategy>(`/${encodeURIComponent(strategyId)}/promote`, {
      method: 'POST',
      body: { target_status: targetStatus }
    }).then(normalizeStrategy)
  }
}

export default strategyApi
