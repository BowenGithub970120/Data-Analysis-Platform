import { ref, reactive, computed } from 'vue'
import { ElMessage } from '@/utils/element'
import { gatewayApi, type GatewayHealthInfo } from '@/api/system/gateway'

export function useGatewayConnection() {
  const loading = ref(false)
  const gateways = ref<GatewayHealthInfo[]>([])
  const gatewayUnavailable = ref(false)
  const gatewayErrorMessage = ref('')
  const showConnectDialog = ref(false)
  const connecting = ref(false)
  const disconnecting = ref<string | null>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const connectForm = reactive<{ exchange_type: string; credentials: Record<string, any> }>({
    exchange_type: '',
    credentials: {}
  })

  const healthyCount = computed(() => gateways.value.filter((g) => g.is_healthy).length)
  const isGatewayEngineUnavailable = computed(
    () => gatewayUnavailable.value && gateways.value.length === 0
  )

  function onExchangeChange() {
    connectForm.credentials = {}
  }

  function isEngineUnavailableMessage(message: string): boolean {
    return /服务端明确提示引擎不可用|engine.*unavailable|gateway.*unavailable|引擎.*不可用|服务.*不可用/i.test(
      message
    )
  }

  function handleGatewayRuntimeError(
    error: unknown,
    fallbackMessage: string,
    options?: { silent?: boolean; resetData?: () => void }
  ) {
    const message = error instanceof Error ? error.message : fallbackMessage
    gatewayErrorMessage.value = message || fallbackMessage
    gatewayUnavailable.value = isEngineUnavailableMessage(gatewayErrorMessage.value)
    if (options?.resetData) options.resetData()
    if (!options?.silent) {
      ElMessage[gatewayUnavailable.value ? 'warning' : 'error'](message || fallbackMessage)
    }
  }

  async function fetchHealth(options?: { silent?: boolean }) {
    loading.value = true
    try {
      const data = await gatewayApi.listHealth()
      gateways.value = Array.isArray(data.gateways) ? data.gateways : []
      gatewayUnavailable.value = false
      gatewayErrorMessage.value = ''
      if (!connectForm.exchange_type && gateways.value.length > 0) {
        // selectedGatewayKey is managed by the component
      }
    } catch (error) {
      gateways.value = []
      handleGatewayRuntimeError(error, 'Gateway 状态获取失败', {
        silent: options?.silent,
        resetData: undefined
      })
    } finally {
      loading.value = false
    }
  }

  async function handleConnect(onSuccess?: () => void) {
    if (!connectForm.exchange_type) return
    connecting.value = true
    try {
      const data = await gatewayApi.connect({
        exchange_type: connectForm.exchange_type,
        credentials: { ...connectForm.credentials }
      })
      ElMessage.success(data.message || '连接成功')
      showConnectDialog.value = false
      connectForm.exchange_type = ''
      connectForm.credentials = {}
      onSuccess?.()
    } catch (error) {
      handleGatewayRuntimeError(error, '连接失败')
    } finally {
      connecting.value = false
    }
  }

  async function handleDisconnect(gatewayKey: string, onSuccess?: () => void) {
    disconnecting.value = gatewayKey
    try {
      const data = await gatewayApi.disconnect(gatewayKey)
      ElMessage.success(data.message || '已断开')
      onSuccess?.()
    } catch (error) {
      handleGatewayRuntimeError(error, '断开失败')
    } finally {
      disconnecting.value = null
    }
  }

  function stateTagType(state: string) {
    switch (state) {
      case 'running':
        return 'success'
      case 'starting':
      case 'stopping':
        return 'warning'
      case 'error':
        return 'danger'
      default:
        return 'info'
    }
  }

  function connTagType(conn: string) {
    switch (conn) {
      case 'connected':
        return 'success'
      case 'connecting':
      case 'reconnecting':
        return 'warning'
      case 'error':
        return 'danger'
      default:
        return 'info'
    }
  }

  function formatUptime(sec: number): string {
    if (!sec || sec <= 0) return '-'
    const h = Math.floor(sec / 3600)
    const m = Math.floor((sec % 3600) / 60)
    const s = Math.floor(sec % 60)
    if (h > 0) return `${h}h ${m}m`
    if (m > 0) return `${m}m ${s}s`
    return `${s}s`
  }

  function formatMaybeNumber(value: unknown): string {
    const num = Number(value || 0)
    if (!Number.isFinite(num)) return '-'
    return num.toLocaleString('zh-CN', { maximumFractionDigits: 2 })
  }

  return {
    loading,
    gateways,
    gatewayUnavailable,
    gatewayErrorMessage,
    showConnectDialog,
    connecting,
    disconnecting,
    connectForm,
    healthyCount,
    isGatewayEngineUnavailable,
    onExchangeChange,
    handleGatewayRuntimeError,
    fetchHealth,
    handleConnect,
    handleDisconnect,
    stateTagType,
    connTagType,
    formatUptime,
    formatMaybeNumber
  }
}
