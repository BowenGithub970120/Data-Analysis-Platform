/**
 * usePaperTrade — 模拟交易核心逻辑
 * 管理账户 CRUD、订单提交/撤销、持仓查询、数据分析
 */
import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  paperTradeApi,
  type PaperAccount,
  type PaperOrder,
  type Position,
  type AccountSnapshot,
  type PaperAccountAnalysis
} from '@/api/quant/paper-trade'
import { easyxtApi } from '@/api/quant/quant-analysis'
import { useQuantStrategyStore } from '@/store/modules/quant-strategy'
import { useQuantSharedStore } from '@/store/modules/quant-shared'
import { formatPercentValue, emptySnapshot } from './paperTradeHelpers'
import { validatePaperTradeOrder } from '@/utils/quant/risk-validator'

export interface NewAccountForm {
  name: string
  initial_cash: number
  strategy_id?: string
  strategy_name?: string
  strategy_code?: string
  strategy_params?: Record<string, unknown>
}

export interface OrderForm {
  symbol: string
  side: 'buy' | 'sell'
  order_type: 'market' | 'limit' | 'stop'
  quantity: number
  price: number | undefined
  current_price: number | undefined
}

export function usePaperTrade() {
  const strategyStore = useQuantStrategyStore()
  const sharedStore = useQuantSharedStore()

  // ── 数据 ────────────────────────────────────────────────────────
  const accounts = ref<PaperAccount[]>([])
  const activeAccountId = ref<string>('')
  const orders = ref<PaperOrder[]>([])
  const positions = ref<Position[]>([])
  const loading = ref(false)
  const submittingOrder = ref(false)
  const creatingAccount = ref(false)
  const deletingIds = ref<Set<string>>(new Set())
  const accountDialogVisible = ref(false)
  const accountAnalysis = ref<PaperAccountAnalysis | null>(null)
  const monthlyReturns = ref<Array<{ year: number; month: number; return: number; pnl: number }>>(
    []
  )

  const newAccount = ref<NewAccountForm>({
    name: '',
    initial_cash: 100000,
    strategy_id: strategyStore.selectedResearchStrategy?.id,
    strategy_name: strategyStore.selectedResearchStrategy?.name,
    strategy_code: strategyStore.selectedResearchStrategy?.code,
    strategy_params: Object.fromEntries(
      (strategyStore.selectedResearchStrategy?.params || []).map((param) => [
        param.key,
        param.defaultValue
      ])
    )
  })

  const orderForm = ref<OrderForm>({
    symbol: '',
    side: 'buy',
    order_type: 'market',
    quantity: 100,
    price: undefined,
    current_price: undefined
  })

  // ── 实时行情自动填充 ──────────────────────────────────────────────
  const quoteLoading = ref(false)
  let quoteDebounceTimer: ReturnType<typeof setTimeout> | null = null

  /** symbol 变化时防抖获取实时行情 */
  watch(
    () => orderForm.value.symbol,
    (newSymbol) => {
      if (quoteDebounceTimer) clearTimeout(quoteDebounceTimer)
      if (!newSymbol.trim()) return
      quoteDebounceTimer = setTimeout(async () => {
        try {
          quoteLoading.value = true
          const quote = (await easyxtApi.getQuote(newSymbol.trim())) as Record<string, unknown>
          const price = quote?.current_price ?? quote?.close ?? quote?.price
          if (typeof price === 'number' && price > 0) {
            orderForm.value.current_price = price
          }
        } catch {
          // 行情获取失败不阻塞，用户可手动输入
        } finally {
          quoteLoading.value = false
        }
      }, 600)
    }
  )

  // ── 计算属性 ───────────────────────────────────────────────────
  const currentAccount = computed(
    () => accounts.value.find((a) => a.id === activeAccountId.value) || null
  )

  const snapshot = computed<AccountSnapshot>(() => {
    if (currentAccount.value?.snapshot) {
      return currentAccount.value.snapshot
    }
    return emptySnapshot(currentAccount.value, activeAccountId.value)
  })

  const totalReturn = computed(() => {
    if (!currentAccount.value || !snapshot.value.total_equity) return 0
    return (
      ((snapshot.value.total_equity - currentAccount.value.initial_cash) /
        currentAccount.value.initial_cash) *
      100
    )
  })

  const selectedStrategy = computed(() => strategyStore.selectedResearchStrategy)
  const latestBacktestResult = computed(() => sharedStore.lastBacktestResult)

  const latestBacktestReturn = computed<number | null>(() => {
    const raw = latestBacktestResult.value?.totalReturn
    if (raw == null) return null
    const num = Number(raw)
    return Number.isFinite(num) ? num : null
  })

  const latestBacktestSharpe = computed<number | null>(() => {
    const raw = latestBacktestResult.value?.sharpeRatio
    if (raw == null) return null
    const num = Number(raw)
    return Number.isFinite(num) ? num : null
  })

  const latestBacktestReturnDisplayClass = computed(() => {
    if (latestBacktestReturn.value == null) return ''
    return latestBacktestReturn.value >= 0 ? 'text-profit' : 'text-loss'
  })

  const strategyParamSnapshot = computed<Record<string, unknown>>(() => {
    const fields = selectedStrategy.value?.params || []
    return Object.fromEntries(fields.map((param) => [param.key, param.defaultValue]))
  })

  const strategyBindingText = computed(() => {
    const strategyName = currentAccount.value?.strategy_name || selectedStrategy.value?.name
    if (!strategyName) return '未关联当前研究策略'
    const source = currentAccount.value?.strategy_name ? '账户已绑定' : '将绑定当前研究策略'
    return `${strategyName} · ${source}`
  })

  const latestBacktestSummary = computed(() => {
    const result = latestBacktestResult.value
    if (!result) return ''
    const sharpe = Number(result.sharpeRatio)
    return `${result.stockCode} · 总收益${formatPercentValue(result.totalReturn)} · 夏普 ${Number.isFinite(sharpe) ? sharpe.toFixed(2) : '—'}`
  })

  const hasBacktestMetrics = computed(() => {
    return latestBacktestReturn.value != null || latestBacktestSharpe.value != null
  })

  const canSubmitOrder = computed(() => {
    if (!activeAccountId.value) return false
    if (!orderForm.value.symbol.trim()) return false
    if (orderForm.value.quantity <= 0) return false
    if (orderForm.value.current_price == null || orderForm.value.current_price <= 0) return false
    if (
      orderForm.value.order_type === 'limit' &&
      (orderForm.value.price == null || orderForm.value.price <= 0)
    )
      return false
    return true
  })

  // ── 内部工具 ───────────────────────────────────────────────────
  function syncActiveAccount() {
    if (!accounts.value.length) {
      activeAccountId.value = ''
      orders.value = []
      positions.value = []
      return
    }
    const exists = accounts.value.some((account) => account.id === activeAccountId.value)
    if (!exists) {
      activeAccountId.value = accounts.value[0].id
    }
  }

  function buildNewAccountDefaults() {
    return {
      name: latestBacktestResult.value?.strategyName
        ? `${latestBacktestResult.value.strategyName} 模拟账户`
        : '',
      initial_cash: Number(sharedStore.sharedBacktestParams.initialCapital || 100000),
      strategy_id: strategyStore.selectedResearchStrategy?.id,
      strategy_name: strategyStore.selectedResearchStrategy?.name,
      strategy_code: strategyStore.selectedResearchStrategy?.code,
      strategy_params: {
        ...strategyParamSnapshot.value,
        ...(latestBacktestResult.value?.meta?.params_snapshot || {})
      }
    }
  }

  // ── 数据加载 ───────────────────────────────────────────────────
  const loadAllAccounts = async () => {
    loading.value = true
    try {
      accounts.value = await paperTradeApi.listAccounts()
      syncActiveAccount()
      if (activeAccountId.value) {
        await Promise.all([loadAccountDetail(), loadOrders()])
      }
    } catch (err: unknown) {
      const message = String((err as { message?: string })?.message || '')
      if (
        message.includes('401') ||
        message.includes('Unauthorized') ||
        message.includes('未认证')
      ) {
        accounts.value = []
        activeAccountId.value = ''
        orders.value = []
        positions.value = []
        return
      }
      ElMessage.error(message || '加载账户失败')
    } finally {
      loading.value = false
    }
  }

  async function loadAccountDetail() {
    if (!activeAccountId.value) return
    try {
      const [acc, analysisResponse, monthlyResponse] = await Promise.all([
        paperTradeApi.getAccount(activeAccountId.value),
        paperTradeApi.getAccountAnalysis(activeAccountId.value).catch((err: unknown) => {
          ElMessage.warning((err as { message?: string })?.message || '账户分析数据加载失败')
          return null
        }),
        paperTradeApi.getMonthlyReturns(activeAccountId.value).catch((err: unknown) => {
          ElMessage.warning((err as { message?: string })?.message || '月度收益数据加载失败')
          return null
        })
      ])
      const idx = accounts.value.findIndex((a) => a.id === activeAccountId.value)
      if (idx >= 0) accounts.value[idx] = acc
      positions.value = acc.snapshot?.positions || []
      accountAnalysis.value = analysisResponse
      monthlyReturns.value = monthlyResponse?.items || []
    } catch (err: unknown) {
      ElMessage.error((err as { message?: string })?.message || '账户详情加载失败')
    }
  }

  async function loadOrders() {
    if (!activeAccountId.value) return
    try {
      orders.value = await paperTradeApi.listOrders(activeAccountId.value)
    } catch (err: unknown) {
      ElMessage.error((err as { message?: string })?.message || '订单记录加载失败')
    }
  }

  async function switchAccount(accountId: string) {
    if (accountId === activeAccountId.value) return
    activeAccountId.value = accountId
    await Promise.all([loadAccountDetail(), loadOrders()])
  }

  // ── 账户操作 ───────────────────────────────────────────────────
  function openCreateAccountDialog() {
    newAccount.value = buildNewAccountDefaults()
    accountDialogVisible.value = true
  }

  function carryBacktestIntoAccountDraft() {
    if (!latestBacktestResult.value) {
      ElMessage.warning('当前没有最近回测结果可带入')
      return
    }
    const result = latestBacktestResult.value
    newAccount.value = {
      name: `${result.strategyName || '策略'} 模拟账户`,
      initial_cash: Number(sharedStore.sharedBacktestParams.initialCapital || 100000),
      strategy_id: result.strategyId || selectedStrategy.value?.id,
      strategy_name: result.strategyName || selectedStrategy.value?.name,
      strategy_code: selectedStrategy.value?.code,
      strategy_params: {
        ...strategyParamSnapshot.value,
        ...(result.meta?.params_snapshot || {})
      }
    }
    accountDialogVisible.value = true
    ElMessage.success('已带入最近回测的策略与资金参数，可直接创建模拟账户')
  }

  async function createAccount() {
    if (!newAccount.value.name.trim()) {
      ElMessage.warning('请输入账户名')
      return
    }
    creatingAccount.value = true
    try {
      const acc = await paperTradeApi.createAccount({
        name: newAccount.value.name,
        initial_cash: newAccount.value.initial_cash,
        strategy_id: newAccount.value.strategy_id,
        strategy_name: newAccount.value.strategy_name,
        strategy_code: newAccount.value.strategy_code,
        strategy_params: newAccount.value.strategy_params as Record<string, unknown>
      })
      accounts.value.unshift(acc)
      activeAccountId.value = acc.id
      accountDialogVisible.value = false
      ElMessage.success(`账户「${acc.name}」已创建`)
      await Promise.all([loadAccountDetail(), loadOrders()])
    } catch (err: unknown) {
      const message = String((err as { message?: string })?.message || '')
      if (
        message.includes('401') ||
        message.includes('Unauthorized') ||
        message.includes('未认证')
      ) {
        ElMessage.warning('请先登录后再创建模拟账户')
        return
      }
      ElMessage.error(message || '创建账户失败')
    } finally {
      creatingAccount.value = false
    }
  }

  async function deleteAccount(accountId: string) {
    const targetAccount = accounts.value.find((account) => account.id === accountId)
    if (!targetAccount || deletingIds.value.has(accountId)) return

    deletingIds.value = new Set([...deletingIds.value, accountId])
    try {
      const accountName = targetAccount.name || '模拟账户'
      const nextAccounts = accounts.value.filter((account) => account.id !== accountId)
      const nextActiveAccountId =
        activeAccountId.value === accountId ? nextAccounts[0]?.id || '' : activeAccountId.value

      await paperTradeApi.deleteAccount(accountId)
      accounts.value = nextAccounts
      activeAccountId.value = nextActiveAccountId
      accountAnalysis.value = null
      monthlyReturns.value = []

      if (activeAccountId.value) {
        await Promise.all([loadAccountDetail(), loadOrders()])
      } else {
        orders.value = []
        positions.value = []
      }

      ElMessage.success(`账户「${accountName}」已删除`)
    } catch (err: unknown) {
      ElMessage.error((err as { message?: string })?.message || '删除账户失败')
    } finally {
      const next = new Set(deletingIds.value)
      next.delete(accountId)
      deletingIds.value = next
    }
  }

  // ── 下单操作 ───────────────────────────────────────────────────

  /** 批量删除所有无订单的空账户 */
  async function deleteEmptyAccounts() {
    const emptyAccounts = accounts.value.filter((acc) => !acc.snapshot?.positions?.length)
    if (emptyAccounts.length === 0) {
      ElMessage.info('没有可清理的空账户')
      return
    }
    const ids = emptyAccounts.map((a) => a.id)
    // 标记全部为删除中
    deletingIds.value = new Set([...deletingIds.value, ...ids])

    let successCount = 0
    let failCount = 0

    // 并发限制：同时最多 3 个请求
    const concurrency = 3
    for (let i = 0; i < ids.length; i += concurrency) {
      const batch = ids.slice(i, i + concurrency)
      const results = await Promise.allSettled(batch.map((id) => paperTradeApi.deleteAccount(id)))
      for (const r of results) {
        if (r.status === 'fulfilled') successCount++
        else failCount++
      }
    }

    // 清理本地状态
    const deletedSet = new Set(ids)
    accounts.value = accounts.value.filter((a) => !deletedSet.has(a.id))
    syncActiveAccount()
    if (activeAccountId.value) {
      await Promise.all([loadAccountDetail(), loadOrders()])
    } else {
      orders.value = []
      positions.value = []
    }

    // 清除删除中标记
    const next = new Set(deletingIds.value)
    for (const id of ids) next.delete(id)
    deletingIds.value = next

    if (failCount > 0) {
      ElMessage.warning(`已删除 ${successCount} 个账户，${failCount} 个失败`)
    } else {
      ElMessage.success(`已清理 ${successCount} 个空账户`)
    }
  }

  async function submitOrder() {
    if (!canSubmitOrder.value || !activeAccountId.value) return
    // P3-3: 下单前本地风控校验
    const riskCheck = validatePaperTradeOrder({
      symbol: orderForm.value.symbol,
      side: orderForm.value.side,
      quantity: orderForm.value.quantity,
      price: orderForm.value.price || 0,
      currentPrice: orderForm.value.current_price,
      totalEquity: snapshot.value.total_equity,
      currentCash: snapshot.value.cash,
      dailyPnl: 0, // paper-trade 日亏损由后端计算，前端不做累计
      symbolPositionValue:
        positions.value.find((p) => p.symbol === orderForm.value.symbol)?.market_value || 0
    })
    if (!riskCheck.passed) {
      ElMessage.warning(riskCheck.reason || '风控校验未通过')
      return
    }
    submittingOrder.value = true
    try {
      const order = await paperTradeApi.submitOrder({
        account_id: activeAccountId.value,
        symbol: orderForm.value.symbol.trim().toUpperCase(),
        side: orderForm.value.side,
        order_type: orderForm.value.order_type,
        quantity: orderForm.value.quantity,
        price: orderForm.value.price,
        current_price: orderForm.value.current_price
      })
      orders.value.unshift(order)
      ElMessage.success(`${orderForm.value.side === 'buy' ? '买入' : '卖出'}委托已提交`)
      orderForm.value.symbol = ''
      orderForm.value.quantity = 100
      orderForm.value.price = undefined
      orderForm.value.current_price = undefined
      await loadAccountDetail()
    } catch (err: unknown) {
      ElMessage.error((err as { message?: string })?.message || '下单失败')
    } finally {
      submittingOrder.value = false
    }
  }

  async function cancelOrder(order: PaperOrder) {
    if (!activeAccountId.value) return
    try {
      await paperTradeApi.cancelOrder(order.id, activeAccountId.value)
      order.status = 'cancelled'
      ElMessage.success('已撤单')
    } catch {
      ElMessage.error('撤单失败')
    }
  }

  // 策略变化时同步新账户表单
  watch(
    () => [strategyStore.selectedResearchStrategy?.id, sharedStore.lastBacktestResult?.id],
    () => {
      if (!accountDialogVisible.value) return
      newAccount.value = {
        name: newAccount.value.name,
        initial_cash: newAccount.value.initial_cash,
        strategy_id: strategyStore.selectedResearchStrategy?.id,
        strategy_name: strategyStore.selectedResearchStrategy?.name,
        strategy_code: strategyStore.selectedResearchStrategy?.code,
        strategy_params: strategyParamSnapshot.value
      }
    }
  )

  return {
    // state
    accounts,
    activeAccountId,
    orders,
    positions,
    loading,
    submittingOrder,
    creatingAccount,
    deletingIds,
    accountDialogVisible,
    accountAnalysis,
    monthlyReturns,
    newAccount,
    orderForm,
    quoteLoading,
    // computed
    currentAccount,
    snapshot,
    totalReturn,
    selectedStrategy,
    latestBacktestResult,
    latestBacktestReturn,
    latestBacktestSharpe,
    latestBacktestReturnDisplayClass,
    strategyBindingText,
    latestBacktestSummary,
    hasBacktestMetrics,
    canSubmitOrder,
    // actions
    loadAllAccounts,
    loadAccountDetail,
    loadOrders,
    switchAccount,
    openCreateAccountDialog,
    carryBacktestIntoAccountDraft,
    createAccount,
    deleteAccount,
    deleteEmptyAccounts,
    submitOrder,
    cancelOrder,
    // internal
    syncActiveAccount
  }
}
