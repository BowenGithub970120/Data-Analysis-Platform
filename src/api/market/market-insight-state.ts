/**
 * Market Insight 用户状态持久化 API
 *
 * 替代 localStorage persist，将训练结果/配置存储到服务端。
 * 避免敏感分析数据泄露到客户端磁盘。
 */
import { authFetch } from '@/utils/http/auth-fetch'
import { API_PREFIX } from '@/config/app.config'

const BASE = `${API_PREFIX.MARKET_INSIGHT}/user-state`
const TRAINING_STATUS_BASE = `${API_PREFIX.MARKET_INSIGHT}/training-status`

export async function loadUserState(): Promise<Record<string, unknown>> {
  const res = await authFetch(BASE)
  const data = await res.json()
  return data?.data || {}
}

export async function saveUserState(state: Record<string, unknown>): Promise<void> {
  await authFetch(BASE, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ state })
  })
}

/** 训练状态结构（与后端 /training-status 对齐） */
export interface TrainingStatus {
  active: boolean
  stale: boolean
  started_at: number
  params: Record<string, unknown>
  elapsed_sec: number
  country_progress?: {
    finished: number
    total: number
    current: string
    countries: Record<string, unknown>
  } | null
}

/**
 * 查询当前用户是否有训练正在进行中。
 * 用于页面刷新后恢复训练状态：F5 后 onMounted 调此接口，
 * - active=true → 后端还在跑，前端展示「训练进行中」+ 轮询 /user-state 等待结果
 * - active=false → 没有训练，正常走 loadInsightCache → 空状态 / 缓存
 */
export async function getTrainingStatus(): Promise<TrainingStatus> {
  try {
    const res = await authFetch(TRAINING_STATUS_BASE)
    const data = await res.json()
    return (
      (data?.data as TrainingStatus) ?? {
        active: false,
        stale: false,
        started_at: 0,
        params: {},
        elapsed_sec: 0
      }
    )
  } catch {
    return { active: false, stale: false, started_at: 0, params: {}, elapsed_sec: 0 }
  }
}

/**
 * 主动清理训练锁（用于"上次训练卡死"等异常场景，前端兜底调用）。
 */
export async function clearTrainingStatus(): Promise<boolean> {
  try {
    const res = await authFetch(TRAINING_STATUS_BASE + '/clear', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({})
    })
    const data = await res.json()
    return Boolean(data?.data?.cleared)
  } catch {
    return false
  }
}
