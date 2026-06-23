import { ref, reactive } from 'vue'
import { ElMessage } from '@/utils/element'
import { gatewayApi } from '@/api/system/gateway'

export interface GatewayTradingOptions {
  onError: (
    error: unknown,
    fallbackMessage: string,
    opts?: { silent?: boolean; resetData?: () => void }
  ) => void
  selectedGatewayKey: () => string
}

export function useGatewayTrading(opts: GatewayTradingOptions) {
  const positions = ref<unknown[]>([])
  const orders = ref<unknown[]>([])
  const conditionOrders = ref<unknown[]>([])
  const account = ref<Record<string, unknown>>({})
  const submittingOrder = ref(false)
  const deletingConditionId = ref<string | null>(null)
  const conditionSymbolFilter = ref('')

  const orderForm = reactive({ symbol: '', price: 0, volume: 100, side: 'buy' as 'buy' | 'sell' })
  const stopForm = reactive({ symbol: '', trigger_price: 0, volume: 100, remark: '' })

  function resolveConditionId(row: Record<string, unknown>) {
    const raw = (row as Record<string, unknown>)?.condition_id ?? row?.id ?? row?.order_id ?? ''
    return String(raw || '')
  }

  function resetGatewayRuntimeData() {
    orders.value = []
    positions.value = []
    conditionOrders.value = []
    account.value = {}
  }

  async function loadOrders(options?: { silent?: boolean }) {
    const key = opts.selectedGatewayKey()
    if (!key) return
    try {
      const data = await gatewayApi.getOrders(key)
      orders.value = Array.isArray(data) ? data : []
    } catch (error) {
      orders.value = []
      opts.onError(error, '委托列表加载失败', { silent: options?.silent })
    }
  }

  async function loadConditionOrders(options?: { silent?: boolean }) {
    const key = opts.selectedGatewayKey()
    if (!key) return
    const symbol = conditionSymbolFilter.value.trim() || undefined
    try {
      const data = await gatewayApi.getConditionOrders(key, symbol)
      conditionOrders.value = Array.isArray(data) ? data : []
    } catch (error) {
      conditionOrders.value = []
      opts.onError(error, '条件单列表加载失败', { silent: options?.silent })
    }
  }

  async function loadAccountAndPositions(options?: { silent?: boolean }) {
    const key = opts.selectedGatewayKey()
    if (!key) return
    const [accountResult, positionsResult] = await Promise.allSettled([
      gatewayApi.getAccount(key),
      gatewayApi.getPositions(key)
    ])

    if (accountResult.status === 'fulfilled') {
      account.value = (accountResult.value as Record<string, unknown>) || {}
    } else {
      account.value = {}
      opts.onError(accountResult.reason, '账户信息加载失败', { silent: options?.silent })
    }

    if (positionsResult.status === 'fulfilled') {
      positions.value = Array.isArray(positionsResult.value) ? positionsResult.value : []
    } else {
      positions.value = []
      opts.onError(positionsResult.reason, '持仓信息加载失败', { silent: options?.silent })
    }
  }

  async function submitOrder(onSuccess?: () => void) {
    const key = opts.selectedGatewayKey()
    if (!key || !orderForm.symbol) return
    submittingOrder.value = true
    try {
      const data = await gatewayApi.submitOrder(key, orderForm)
      ElMessage.success(data?.order_id ? `委托已提交：${data.order_id}` : '委托请求已发送')
      onSuccess?.()
    } catch (error) {
      opts.onError(error, '委托失败')
    } finally {
      submittingOrder.value = false
    }
  }

  async function cancelOrder(row: Record<string, unknown>, onSuccess?: () => void) {
    const key = opts.selectedGatewayKey()
    if (!key || !row?.order_id) return
    try {
      const data = await gatewayApi.cancelOrder(key, String(row.order_id))
      ElMessage.success(data?.cancelled ? '撤单成功' : '撤单请求已发送')
      onSuccess?.()
    } catch (error) {
      opts.onError(error, '撤单失败')
    }
  }

  async function cancelConditionOrder(row: Record<string, unknown>, onSuccess?: () => void) {
    const conditionId = resolveConditionId(row)
    const key = opts.selectedGatewayKey()
    if (!key || !conditionId) return
    deletingConditionId.value = conditionId
    try {
      const data = await gatewayApi.cancelConditionOrder(key, conditionId)
      ElMessage.success(data?.cancelled ? '条件单已取消' : '条件单取消请求已发送')
      onSuccess?.()
    } catch (error) {
      opts.onError(error, '条件单取消失败')
    } finally {
      deletingConditionId.value = null
    }
  }

  async function submitStopRequest(kind: 'stop-loss' | 'stop-profit', onSuccess?: () => void) {
    const key = opts.selectedGatewayKey()
    if (!key || !stopForm.symbol) return
    try {
      const data =
        kind === 'stop-loss'
          ? await gatewayApi.submitStopLoss(key, stopForm)
          : await gatewayApi.submitStopProfit(key, stopForm)
      ElMessage.success(
        data?.condition_id ? `条件单已创建：${data.condition_id}` : '条件单请求已发送'
      )
      onSuccess?.()
    } catch (error) {
      opts.onError(error, '条件单设置失败')
    }
  }

  function connectGatewayWebSocket(key: string) {
    let ws: WebSocket | null = null
    ws = new WebSocket(gatewayApi.getWebSocketUrl(key))
    ws.onmessage = (event) => {
      try {
        const payload = JSON.parse(event.data)
        if (payload.type === 'snapshot') {
          account.value = payload.account || {}
          positions.value = Array.isArray(payload.positions) ? payload.positions : []
          orders.value = Array.isArray(payload.orders) ? payload.orders : []
        }
      } catch (error: unknown) {
        console.error('[useGatewayTrading->payload] error:', error)
        // silent
      }
    }
    return ws
  }

  // ── 风控参数 (P0 新增) ──

  async function loadRiskParams(gatewayKey: string) {
    try {
      const res = await gatewayApi.getRiskParams(gatewayKey)
      return res
    } catch (error) {
      opts.onError(error, '风控参数加载失败')
      return null
    }
  }

  async function updateRiskParams(gatewayKey: string, params: Record<string, unknown>) {
    await gatewayApi.updateRiskParams(gatewayKey, params)
  }

  return {
    positions,
    orders,
    conditionOrders,
    account,
    submittingOrder,
    deletingConditionId,
    conditionSymbolFilter,
    orderForm,
    stopForm,
    resolveConditionId,
    resetGatewayRuntimeData,
    loadOrders,
    loadConditionOrders,
    loadAccountAndPositions,
    submitOrder,
    cancelOrder,
    cancelConditionOrder,
    submitStopLoss: (onSuccess?: () => void) => submitStopRequest('stop-loss', onSuccess),
    submitStopProfit: (onSuccess?: () => void) => submitStopRequest('stop-profit', onSuccess),
    connectGatewayWebSocket,
    // ── 风控参数 (P0 新增) ──
    loadRiskParams,
    updateRiskParams
  }
}
