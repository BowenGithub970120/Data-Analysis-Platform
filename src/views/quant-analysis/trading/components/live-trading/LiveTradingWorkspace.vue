<template>
  <div class="live-trading-page quant-page art-full-height animate-slide-up">
    <!-- 页头 -->
    <PageHeader v-bind="header" v-model="activeTab" compact :stats="liveTradingStats">
      <template #actions>
        <AuthButton
          explain
          type="primary"
          action="add"
          page-auth-mark="quant-analysis:live-trading"
          @click="openAccountDialog"
        >
          <i class="ri-add-line"></i> 添加账户
        </AuthButton>
        <el-button @click="refreshAll"> <i class="ri-refresh-line"></i> 刷新 </el-button>
      </template>
    </PageHeader>

    <!-- Tab 1: 网关概览 -->
    <div v-if="mountedTabs.has('overview')" v-show="activeTab === 'overview'" class="qa-tab-pane">
      <OverviewPanel
        :ws-connected="wsConnected"
        :selected-gateway-key="selectedGatewayKey"
        :conn-loading="connLoading"
        :is-gateway-engine-unavailable="isGatewayEngineUnavailable"
        :gateway-error-message="gatewayErrorMessage"
        :gateways="gateways"
        :healthy-count="healthyCount"
        :disconnecting="disconnecting"
        :orders="orders as Record<string, unknown>[]"
        :primary-gateway="primaryGateway"
        @open-connect="showConnectDialog = true"
        @select-gateway="selectedGatewayKey = $event"
        @disconnect="handleDisconnect($event, () => fetchHealth())"
        @refresh-orders="trading.loadOrders()"
      />
    </div>

    <!-- Tab 2: 交易面板 -->
    <div v-if="mountedTabs.has('trading')" v-show="activeTab === 'trading'" class="qa-tab-pane">
      <TradingPanel
        :selected-gateway-key="selectedGatewayKey"
        :order-form="orderForm"
        :submitting-order="submittingOrder"
        :orders="orders as Record<string, unknown>[]"
        @confirm-buy="confirmAndSubmitOrder"
        @confirm-sell="confirmAndSubmitSellOrder"
        @refresh-orders="trading.loadOrders()"
        @cancel-order="(row) => cancelOrder(row, () => trading.loadOrders())"
      />
    </div>

    <!-- Tab 3: 账户资产 -->
    <div v-if="mountedTabs.has('account')" v-show="activeTab === 'account'" class="qa-tab-pane">
      <AccountPanel
        :selected-gateway-key="selectedGatewayKey"
        :exchange-loading="exchangeStore.loading"
        :exchange-accounts="
          exchangeStore.accounts as Array<{
            id: string
            exchange_id: string
            label: string
            status: string
            is_testnet: boolean
          }>
        "
        :positions="positions as Record<string, unknown>[]"
        :account-info="accountInfo"
        @refresh-account="trading.loadAccountAndPositions()"
        @open-account-dialog="openAccountDialog"
        @test-connection="exchangeStore.testConnection($event)"
        @remove-account="exchangeStore.removeAccount($event)"
      />
    </div>

    <!-- Tab 4: 条件单 -->
    <div
      v-if="mountedTabs.has('conditions')"
      v-show="activeTab === 'conditions'"
      class="qa-tab-pane"
    >
      <ConditionPanel
        :selected-gateway-key="selectedGatewayKey"
        :stop-form="stopForm"
        :condition-orders="conditionOrders as Record<string, unknown>[]"
        :condition-symbol-filter="conditionSymbolFilter"
        :deleting-condition-id="deletingConditionId"
        :resolve-condition-id="trading.resolveConditionId"
        @update:condition-symbol-filter="conditionSymbolFilter = $event"
        @submit-stop-loss="submitStopLoss(() => trading.loadConditionOrders())"
        @submit-stop-profit="submitStopProfit(() => trading.loadConditionOrders())"
        @refresh-conditions="trading.loadConditionOrders()"
        @cancel-condition="(row) => cancelConditionOrder(row, () => trading.loadConditionOrders())"
      />
    </div>

    <!-- Tab 5: 风控设置 -->
    <div v-if="mountedTabs.has('risk')" v-show="activeTab === 'risk'" class="qa-tab-pane">
      <RiskPanel
        :risk-form="riskForm"
        :risk-params-loaded="riskParamsLoaded"
        :risk-saving="riskSaving"
        :risk-daily-pnl="riskDailyPnl"
        :risk-daily-pnl-breached="riskDailyPnlBreached"
        @update:risk-form="riskForm = $event"
        @save="saveRiskParams"
        @reset="resetRiskForm"
      />
    </div>

    <!-- 对话框 -->
    <ConnectDialog
      v-model="showConnectDialog"
      :connect-form="connectForm"
      :connecting="connecting"
      @update:connect-form="connectForm = $event"
      @exchange-change="onExchangeChange"
      @connect="handleConnect(() => fetchHealth())"
    />

    <AccountDialog
      v-model="accountDialogVisible"
      :account-form="accountForm"
      :saving="savingAccount"
      @update:account-form="accountForm = $event"
      @submit="submitAccount"
    />

    <OrderConfirmDialog
      v-model="orderConfirmVisible"
      :order-form="orderForm"
      :submitting="submittingOrder"
      :is-live="true"
      :gateway-label="selectedGatewayKey"
      :account-label="selectedAccountLabel"
      :available="availableBalance"
      @confirm="doSubmitOrder"
    />
  </div>
</template>

<script setup lang="ts">
  import { quantPageHeaderProps } from '@/views/quant-analysis/page-config'
  const header = quantPageHeaderProps('liveWorkspace')
  import { ref, computed, onMounted, onBeforeUnmount, onActivated, onDeactivated, watch } from 'vue'
  import { useRoute } from 'vue-router'
  import { ElMessage } from '@/utils/element'
  import { useQuantExchangeStore } from '@/store/modules/quant-exchange'
  import { useGatewayConnection } from '../../../gateway/composables/useGatewayConnection'
  import { useGatewayTrading } from '../../../gateway/composables/useGatewayTrading'
  import PageHeader from '../../../components/PageHeader.vue'
  import type { GatewayHealthInfo } from '@/api/system/gateway'
  import OverviewPanel from './OverviewPanel.vue'
  import TradingPanel from './TradingPanel.vue'
  import AccountPanel from './AccountPanel.vue'
  import ConditionPanel from './ConditionPanel.vue'
  import RiskPanel from './RiskPanel.vue'
  import ConnectDialog from './ConnectDialog.vue'
  import AccountDialog from './AccountDialog.vue'
  import OrderConfirmDialog from './OrderConfirmDialog.vue'
  import { useLiveTradingWs } from './useLiveTradingWs'
  import type { RiskParamsForm } from './RiskPanel.vue'

  defineOptions({ name: 'QuantLiveTrading' })

  const exchangeStore = useQuantExchangeStore()

  // ── Tab ──
  type TabKey = 'overview' | 'trading' | 'account' | 'conditions' | 'risk'
  const activeTab = ref<TabKey>('overview')

  // ── Tab 状态保持：首次访问才挂载，之后用 v-show 保留表单输入/滚动位置/分页 ──
  const mountedTabs = ref(new Set<string>([activeTab.value]))
  watch(activeTab, (key) => {
    mountedTabs.value.add(key)
  })

  const liveTradingStats = computed(() => [
    {
      label: '已连接',
      value: connectedCount.value > 0 ? `${connectedCount.value} 个` : '无',
      tone: (connectedCount.value > 0 ? 'active' : 'alert') as 'active' | 'alert'
    },
    { label: '活跃策略', value: activeStrategies.value },
    { label: '测试网账户', value: testnetCount.value },
    {
      label: '网关',
      value: `${healthyCount.value} 在线`,
      tone: (healthyCount.value > 0 ? 'active' : 'alert') as 'active' | 'alert'
    }
  ])

  // ── Risk Control ──
  const riskParamsLoaded = ref(false)
  const riskSaving = ref(false)
  const riskDailyPnl = ref<number | null>(null)

  const defaultRiskForm = (): RiskParamsForm => ({
    max_single_order_value: 100000,
    max_daily_loss: 5000,
    max_position_pct: 0.3,
    allow_market_open: true,
    allow_trading_time_check: true,
    morning_start: '09:30',
    morning_end: '11:30',
    afternoon_start: '13:00',
    afternoon_end: '15:00'
  })

  const riskForm = ref<RiskParamsForm>(defaultRiskForm())
  const riskFormBackup = ref<RiskParamsForm>(defaultRiskForm())

  const riskDailyPnlBreached = computed(() => {
    if (riskDailyPnl.value === null) return false
    return riskDailyPnl.value < 0 && Math.abs(riskDailyPnl.value) >= riskForm.value.max_daily_loss
  })

  function resetRiskForm() {
    riskForm.value = { ...riskFormBackup.value }
  }

  async function saveRiskParams() {
    if (!selectedGatewayKey.value) return
    riskSaving.value = true
    try {
      await trading.updateRiskParams?.(selectedGatewayKey.value, {
        max_single_order_value: riskForm.value.max_single_order_value,
        max_daily_loss: riskForm.value.max_daily_loss,
        max_position_pct: riskForm.value.max_position_pct,
        allow_market_open: riskForm.value.allow_market_open,
        allow_trading_time_check: riskForm.value.allow_trading_time_check,
        morning_start: riskForm.value.morning_start,
        morning_end: riskForm.value.morning_end,
        afternoon_start: riskForm.value.afternoon_start,
        afternoon_end: riskForm.value.afternoon_end
      })
      riskFormBackup.value = { ...riskForm.value }
      ElMessage.success('风控参数已保存')
    } catch (err: unknown) {
      ElMessage.error('保存风控参数失败: ' + ((err as { message?: string })?.message || '未知错误'))
    } finally {
      riskSaving.value = false
    }
  }

  async function loadRiskParams() {
    if (!selectedGatewayKey.value) {
      riskParamsLoaded.value = false
      return
    }
    try {
      const params = await trading.loadRiskParams?.(selectedGatewayKey.value)
      if (params) {
        riskForm.value = {
          max_single_order_value: params.data.max_single_order_value ?? 100000,
          max_daily_loss: params.data.max_daily_loss ?? 5000,
          max_position_pct: params.data.max_position_pct ?? 0.3,
          allow_market_open: params.data.allow_market_open ?? true,
          allow_trading_time_check: params.data.allow_trading_time_check ?? true,
          morning_start:
            typeof params.data.morning_start === 'string' ? params.data.morning_start : '09:30',
          morning_end:
            typeof params.data.morning_end === 'string' ? params.data.morning_end : '11:30',
          afternoon_start:
            typeof params.data.afternoon_start === 'string' ? params.data.afternoon_start : '13:00',
          afternoon_end:
            typeof params.data.afternoon_end === 'string' ? params.data.afternoon_end : '15:00'
        }
        riskDailyPnl.value =
          typeof params.data.daily_pnl === 'number' ? params.data.daily_pnl : null
        riskFormBackup.value = { ...riskForm.value }
        riskParamsLoaded.value = true
      }
    } catch (error: unknown) {
      console.error('[index->params] error:', error)
      riskParamsLoaded.value = false
    }
  }

  // ── Exchange account ──
  const accountDialogVisible = ref(false)
  const savingAccount = ref(false)
  // 字段名与后端 wire format 一致（ADR-056）：exchange_id / secret / is_testnet
  const accountForm = ref({
    exchange_id: '',
    label: '',
    api_key: '',
    secret: '',
    passphrase: '',
    is_testnet: true,
    max_order_amount: 1000,
    max_daily_amount: 5000
  })

  const connectedCount = computed(
    () => exchangeStore.accounts.filter((a) => a.status === 'connected').length
  )
  const testnetCount = computed(() => exchangeStore.accounts.filter((a) => a.is_testnet).length)
  const activeStrategies = computed(() => {
    const ids = new Set(exchangeStore.accounts.map((a) => a.strategy_id).filter(Boolean))
    return ids.size
  })

  function openAccountDialog() {
    accountForm.value = {
      exchange_id: '',
      label: '',
      api_key: '',
      secret: '',
      passphrase: '',
      is_testnet: true,
      max_order_amount: 1000,
      max_daily_amount: 5000
    }
    accountDialogVisible.value = true
  }

  async function submitAccount() {
    savingAccount.value = true
    try {
      const form = accountForm.value
      // 实盘账户限额必填（ADR-056）：随账户配置一起下发，缺失则后端一律拒单
      const config_json = form.is_testnet
        ? '{}'
        : JSON.stringify({
            max_order_amount: Number(form.max_order_amount) || 0,
            max_daily_amount: Number(form.max_daily_amount) || 0
          })
      await exchangeStore.addAccount({
        exchange_id: form.exchange_id,
        api_key: form.api_key,
        secret: form.secret,
        passphrase: form.passphrase,
        label: form.label,
        is_testnet: form.is_testnet,
        config_json
      })
      accountDialogVisible.value = false
    } catch {
      // 错误提示已在 store 层给出，这里保持对话框打开以便修正后重试
    } finally {
      savingAccount.value = false
    }
  }

  // ── Gateway ──
  const selectedGatewayKey = ref('')

  const conn = useGatewayConnection()
  const {
    loading: connLoading,
    gateways,
    gatewayErrorMessage,
    showConnectDialog,
    connecting,
    disconnecting,
    connectForm,
    healthyCount,
    isGatewayEngineUnavailable,
    fetchHealth,
    handleConnect,
    handleDisconnect
  } = conn

  const trading = useGatewayTrading({
    selectedGatewayKey: () => selectedGatewayKey.value,
    onError: (error, fallbackMessage, opts) => {
      conn.handleGatewayRuntimeError(error, fallbackMessage, {
        silent: opts?.silent,
        resetData: opts?.resetData ? () => trading.resetGatewayRuntimeData() : undefined
      })
    }
  })

  const {
    positions,
    orders,
    conditionOrders,
    account,
    submittingOrder,
    deletingConditionId,
    conditionSymbolFilter,
    orderForm,
    stopForm,
    submitOrder,
    cancelOrder,
    cancelConditionOrder,
    submitStopLoss,
    submitStopProfit,
    connectGatewayWebSocket
  } = trading

  // ── Account info ──
  const accountInfo = computed(() => {
    const raw = account.value as Record<string, unknown>
    return {
      total_balance: raw.total_balance ?? raw.balance ?? 0,
      available: raw.available ?? raw.free ?? 0,
      frozen: raw.frozen ?? raw.locked ?? 0,
      unrealized_pnl: raw.unrealized_pnl ?? 0
    }
  })

  // ── 下单确认所需上下文（余额为空时不拦截，避免网关未返回时误禁用）──
  const availableBalance = computed<number | null>(() => {
    const raw = account.value as Record<string, unknown>
    if (!raw || (!('available' in raw) && !('free' in raw) && !('balance' in raw))) return null
    const value = Number(raw.available ?? raw.free ?? raw.balance ?? 0)
    return Number.isFinite(value) ? value : null
  })

  const selectedAccountLabel = computed(() =>
    String(exchangeStore.accounts.find((a) => a.status === 'connected')?.label ?? '')
  )

  // ── Primary gateway ──
  const primaryGateway = computed<GatewayHealthInfo | null>(() => {
    if (!selectedGatewayKey.value) return null
    return gateways.value.find((g) => g.gateway_key === selectedGatewayKey.value) ?? null
  })

  // ── Order confirmation ──
  const orderConfirmVisible = ref(false)

  function confirmAndSubmitOrder() {
    orderForm.side = 'buy'
    orderConfirmVisible.value = true
  }
  function confirmAndSubmitSellOrder() {
    orderForm.side = 'sell'
    orderConfirmVisible.value = true
  }

  async function doSubmitOrder() {
    await submitOrder(() => {
      trading.loadOrders()
      trading.loadConditionOrders()
    })
    orderConfirmVisible.value = false
  }

  // ── WebSocket lifecycle ──
  const {
    wsConnected,
    connectWebSocket,
    cleanup: cleanupWs
  } = useLiveTradingWs(connectGatewayWebSocket, () => {
    trading.loadOrders({ silent: true })
    trading.loadConditionOrders({ silent: true })
    trading.loadAccountAndPositions({ silent: true })
  })

  watch(selectedGatewayKey, async (newKey) => {
    connectWebSocket(newKey)
    if (!newKey) return
    await Promise.all([
      trading.loadOrders({ silent: true }),
      trading.loadConditionOrders({ silent: true }),
      trading.loadAccountAndPositions({ silent: true })
    ])
    loadRiskParams()
  })

  function onExchangeChange() {
    conn.onExchangeChange()
  }

  function refreshAll() {
    exchangeStore.fetchAccounts()
    fetchHealth()
    if (selectedGatewayKey.value) {
      trading.loadOrders({ silent: true })
      trading.loadConditionOrders({ silent: true })
      trading.loadAccountAndPositions({ silent: true })
      loadRiskParams()
    }
  }

  // ── Lifecycle ──
  const route = useRoute()
  let pollTimer: ReturnType<typeof setInterval> | null = null

  function startPolling() {
    if (pollTimer) return
    pollTimer = setInterval(() => {
      void fetchHealth({ silent: true })
    }, 10000)
  }

  onMounted(() => {
    exchangeStore.fetchAccounts()
    fetchHealth()
    startPolling()

    if (route.query.deploy === '1') {
      showConnectDialog.value = true
      if (route.query.strategy_id) {
        connectForm.credentials = {
          ...connectForm.credentials,
          strategy_id: String(route.query.strategy_id)
        }
      }
    }
  })

  // 路由 keepAlive：切到其它一级 Tab 时只暂停轮询，不断开 WebSocket；
  // 切回时补一次静默刷新，避免展示陈旧行情。
  onDeactivated(() => {
    if (pollTimer) {
      clearInterval(pollTimer)
      pollTimer = null
    }
  })

  onActivated(() => {
    startPolling()
    if (selectedGatewayKey.value) {
      void fetchHealth({ silent: true })
      void trading.loadOrders({ silent: true })
      void trading.loadAccountAndPositions({ silent: true })
    }
  })

  onBeforeUnmount(() => {
    if (pollTimer) {
      clearInterval(pollTimer)
      pollTimer = null
    }
    cleanupWs()
    trading.resetGatewayRuntimeData()
    selectedGatewayKey.value = ''
  })
</script>
