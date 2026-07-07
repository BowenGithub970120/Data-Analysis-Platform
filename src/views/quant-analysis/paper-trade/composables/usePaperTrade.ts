/**
 * 模拟交易 Composable — 封装所有 API 调用
 *
 * 后端路径（与 paper_trade_router.py 对齐）：
 *   GET    /api/v1/paper/accounts                     → list_accounts
 *   POST   /api/v1/paper/accounts                     → create_account
 *   DELETE /api/v1/paper/accounts/{account_id}        → delete_account
 *   GET    /api/v1/paper/accounts/{account_id}        → get_account
 *   GET    /api/v1/paper/orders?account_id=...        → list_orders
 *   POST   /api/v1/paper/orders                       → submit_order
 *   DELETE /api/v1/paper/orders/{order_id}?account_id=... → cancel_order
 *   GET    /api/v1/paper/positions?account_id=...     → get_positions
 */

import { ref } from 'vue'
import { ElMessage } from '@/utils/element'
import { API_PREFIX } from '@/config/app.config'
import type {
  PaperAccount,
  PaperOrder,
  PaperOrderRecord,
  PaperPosition,
  CreateAccountRequest
} from '../types'

const BASE = API_PREFIX.PAPER_TRADE

// ── State ──────────────────────────────────────────────────────────

/** 账户列表 */
export const accounts = ref<PaperAccount[]>([])
/** 账户加载状态 */
export const accountsLoading = ref(false)

/** 当前选中账户 ID */
export const selectedAccountId = ref<string>('')

/** 持仓列表 */
export const positions = ref<PaperPosition[]>([])
/** 持仓加载状态 */
export const positionsLoading = ref(false)

/** 订单列表 */
export const orders = ref<PaperOrderRecord[]>([])
/** 订单加载状态 */
export const ordersLoading = ref(false)

/** 下单提交状态 */
export const submittingOrder = ref(false)
/** 创建账户提交状态 */
export const creatingAccount = ref(false)

// ── Helpers ───────────────────────────────────────────────────────

/** 通用 GET 请求，自动解包 { data } */
async function apiGet<T>(path: string, params?: Record<string, string>): Promise<T> {
  const url = new URL(`${BASE}${path}`, window.location.origin)
  if (params) {
    Object.entries(params).forEach(([k, v]) => url.searchParams.set(k, v))
  }
  const resp = await fetch(url.toString(), { credentials: 'include' })
  if (!resp.ok) {
    const body = await resp.json().catch(() => ({}))
    throw new Error((body as { detail?: string }).detail || `HTTP ${resp.status}`)
  }
  const json = await resp.json()
  return (json.data ?? json) as T
}

/** 通用 POST 请求 */
async function apiPost<T>(path: string, body?: unknown): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: body ? JSON.stringify(body) : undefined
  })
  if (!resp.ok) {
    const errBody = await resp.json().catch(() => ({}))
    throw new Error((errBody as { detail?: string }).detail || `HTTP ${resp.status}`)
  }
  const json = await resp.json()
  return (json.data ?? json) as T
}

/** 通用 DELETE 请求 */
async function apiDelete<T>(path: string): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, {
    method: 'DELETE',
    credentials: 'include'
  })
  if (!resp.ok) {
    const errBody = await resp.json().catch(() => ({}))
    throw new Error((errBody as { detail?: string }).detail || `HTTP ${resp.status}`)
  }
  const json = await resp.json()
  return (json.data ?? json) as T
}

// ── API Methods ───────────────────────────────────────────────────

/** 获取账户列表 */
export async function fetchAccounts(): Promise<void> {
  accountsLoading.value = true
  try {
    accounts.value = await apiGet<PaperAccount[]>('/accounts')
  } catch (err: unknown) {
    ElMessage.error('获取账户列表失败: ' + ((err as Error).message || '未知错误'))
  } finally {
    accountsLoading.value = false
  }
}

/** 创建模拟账户 */
export async function createAccount(data: CreateAccountRequest): Promise<PaperAccount | null> {
  creatingAccount.value = true
  try {
    const result = await apiPost<PaperAccount>('/accounts', data)
    ElMessage.success('账户创建成功')
    await fetchAccounts()
    return result
  } catch (err: unknown) {
    ElMessage.error('创建账户失败: ' + ((err as Error).message || '未知错误'))
    return null
  } finally {
    creatingAccount.value = false
  }
}

/** 删除模拟账户 */
export async function deleteAccount(accountId: string): Promise<void> {
  try {
    await apiDelete(`/accounts/${accountId}`)
    ElMessage.success('账户已删除')
    if (selectedAccountId.value === accountId) {
      selectedAccountId.value = ''
    }
    await fetchAccounts()
  } catch (err: unknown) {
    ElMessage.error('删除账户失败: ' + ((err as Error).message || '未知错误'))
  }
}

/** 获取指定账户详情 */
export async function fetchAccountDetail(accountId: string): Promise<PaperAccount | null> {
  try {
    return await apiGet<PaperAccount>(`/accounts/${accountId}`)
  } catch (err: unknown) {
    ElMessage.error('获取账户详情失败: ' + ((err as Error).message || '未知错误'))
    return null
  }
}

/** 获取持仓 */
export async function fetchPositions(accountId: string): Promise<void> {
  if (!accountId) return
  positionsLoading.value = true
  try {
    positions.value = await apiGet<PaperPosition[]>('/positions', { account_id: accountId })
  } catch (err: unknown) {
    ElMessage.error('获取持仓失败: ' + ((err as Error).message || '未知错误'))
  } finally {
    positionsLoading.value = false
  }
}

/** 获取订单列表 */
export async function fetchOrders(accountId: string): Promise<void> {
  if (!accountId) return
  ordersLoading.value = true
  try {
    orders.value = await apiGet<PaperOrderRecord[]>('/orders', { account_id: accountId })
  } catch (err: unknown) {
    ElMessage.error('获取订单失败: ' + ((err as Error).message || '未知错误'))
  } finally {
    ordersLoading.value = false
  }
}

/** 提交订单 */
export async function submitOrder(data: PaperOrder): Promise<PaperOrderRecord | null> {
  submittingOrder.value = true
  try {
    const result = await apiPost<PaperOrderRecord>('/orders', data)
    ElMessage.success('订单已提交')
    if (data.account_id) {
      await fetchOrders(data.account_id)
      await fetchPositions(data.account_id)
    }
    return result
  } catch (err: unknown) {
    ElMessage.error('下单失败: ' + ((err as Error).message || '未知错误'))
    return null
  } finally {
    submittingOrder.value = false
  }
}

/** 撤销订单 */
export async function cancelOrder(orderId: string, accountId: string): Promise<void> {
  try {
    await apiDelete(`/orders/${orderId}?account_id=${encodeURIComponent(accountId)}`)
    ElMessage.success('订单已撤销')
    await fetchOrders(accountId)
  } catch (err: unknown) {
    ElMessage.error('撤销订单失败: ' + ((err as Error).message || '未知错误'))
  }
}

/** 选中账户并刷新数据 */
export async function selectAccount(accountId: string): Promise<void> {
  selectedAccountId.value = accountId
  if (accountId) {
    await Promise.all([fetchPositions(accountId), fetchOrders(accountId)])
  } else {
    positions.value = []
    orders.value = []
  }
}
