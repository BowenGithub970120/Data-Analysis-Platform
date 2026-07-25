// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
import { ref } from 'vue'

/**
 * WebSocket 生命周期管理 composable
 * 提供自动重连（指数退避 + 抖动），暴露 wsConnected 状态
 *
 * @param connectGatewayWebSocket - 创建 WebSocket 连接的工厂函数
 * @param onReconnectDataRefresh - 重连成功后的数据刷新回调
 */
export function useLiveTradingWs(
  connectGatewayWebSocket: (gatewayKey: string) => WebSocket,
  onReconnectDataRefresh: () => void,
) {
  const wsConnected = ref(false)
  let wsInstance: WebSocket | null = null
  let wsReconnectAttempts = 0
  const WS_MAX_RECONNECT_ATTEMPTS = 10
  const WS_RECONNECT_BASE_DELAY = 2000
  let wsReconnectTimer: ReturnType<typeof setTimeout> | null = null

  function clearWsReconnectTimer() {
    if (wsReconnectTimer) {
      clearTimeout(wsReconnectTimer)
      wsReconnectTimer = null
    }
  }

  function getWsReconnectDelay(): number {
    const jitter = Math.random() * 1000
    const baseDelay = Math.min(
      WS_RECONNECT_BASE_DELAY * Math.pow(1.5, wsReconnectAttempts - 1),
      WS_RECONNECT_BASE_DELAY * 8,
    )
    return baseDelay + jitter
  }

  function startWsAutoReconnect(gatewayKey: string) {
    if (wsReconnectAttempts >= WS_MAX_RECONNECT_ATTEMPTS) {
      wsConnected.value = false
      console.error(
        `[LiveTrading] WebSocket 重连失败：已达最大重连次数 (${WS_MAX_RECONNECT_ATTEMPTS})，请手动刷新`,
      )
      return
    }

    clearWsReconnectTimer()
    wsReconnectAttempts++
    const delay = getWsReconnectDelay()
    console.warn(
      `[LiveTrading] WebSocket 将在 ${(delay / 1000).toFixed(1)}s 后重连 (${wsReconnectAttempts}/${WS_MAX_RECONNECT_ATTEMPTS})`,
    )

    wsReconnectTimer = setTimeout(() => {
      if (!gatewayKey) return
      try {
        if (wsInstance) {
          wsInstance.close()
          wsInstance = null
        }
        const ws = connectGatewayWebSocket(gatewayKey)
        wsInstance = ws

        ws.onopen = () => {
          wsConnected.value = true
          wsReconnectAttempts = 0
          onReconnectDataRefresh()
        }
        ws.onclose = () => {
          wsConnected.value = false
          startWsAutoReconnect(gatewayKey)
        }
        ws.onerror = () => {
          wsConnected.value = false
        }
      } catch (err) {
        console.error('[LiveTrading] WebSocket 重连异常:', err)
        wsConnected.value = false
        startWsAutoReconnect(gatewayKey)
      }
    }, delay)
  }

  function connectWebSocket(gatewayKey: string) {
    clearWsReconnectTimer()
    if (wsInstance) {
      wsInstance.close()
      wsInstance = null
    }
    wsConnected.value = false
    wsReconnectAttempts = 0

    if (!gatewayKey) return

    const ws = connectGatewayWebSocket(gatewayKey)
    wsInstance = ws
    wsConnected.value = true

    ws.onopen = () => {
      wsConnected.value = true
      wsReconnectAttempts = 0
    }
    ws.onclose = () => {
      wsConnected.value = false
      startWsAutoReconnect(gatewayKey)
    }
    ws.onerror = () => {
      wsConnected.value = false
    }
  }

  function cleanup() {
    clearWsReconnectTimer()
    if (wsInstance) {
      wsInstance.close()
      wsInstance = null
    }
    wsConnected.value = false
    wsReconnectAttempts = 0
  }

  return {
    wsConnected,
    connectWebSocket,
    cleanup,
  }
}
