import { ref, computed } from 'vue'
import { ElMessage } from '@/utils/element'
import {
  alertsApi,
  type AlertHistory,
  type SupportedMetric,
  type ChannelSettings
} from '@/api/other/alerts'
import { quantMonitorApi, type QuantMonitorSummary } from '@/api/quant/quant-monitor'

export function useMonitorData() {
  const history = ref<AlertHistory[]>([])
  const supportedMetrics = ref<SupportedMetric[]>([])
  const quantSummary = ref<QuantMonitorSummary | null>(null)
  const loadingHistory = ref(false)

  const FALLBACK_METRICS: SupportedMetric[] = [
    { key: 'total_return', label: '总收益率', unit: '%' },
    { key: 'max_drawdown', label: '最大回撤', unit: '%' },
    { key: 'sharpe_ratio', label: '夏普比率', unit: '' },
    { key: 'calmar_ratio', label: '卡玛比率', unit: '' },
    { key: 'volatility', label: '年化波动率', unit: '%' },
    { key: 'win_rate', label: '胜率', unit: '%' },
    { key: 'daily_return', label: '单日收益率', unit: '%' },
    { key: 'var_95', label: '95% VaR', unit: '%' },
    { key: 'cvar_95', label: '95% CVaR', unit: '%' },
    { key: 'alpha', label: 'Alpha', unit: '%' },
    { key: 'beta', label: 'Beta', unit: '' }
  ]

  const enabledCount = computed(() => {
    if (quantSummary.value) return quantSummary.value.alerts.enabled_rule_total
    return 0
  })

  const todayAlerts = computed(() => {
    if (quantSummary.value) return quantSummary.value.alerts.today_alert_total
    const today = new Date().toISOString().slice(0, 10)
    return history.value.filter((h) => h.triggered_at?.startsWith(today)).length
  })

  const gatewayHealthyCount = computed(() => quantSummary.value?.gateway.healthy ?? 0)

  // ── 通知渠道配置 ──
  const channelSettings = ref<ChannelSettings | null>(null)
  const loadingChannelSettings = ref(false)
  const savingChannel = ref(false)
  const testingChannel = ref<string | null>(null)

  const channelForm = ref({
    smtp_host: 'smtp.qq.com',
    smtp_port: 587,
    smtp_user: '',
    smtp_pass: '',
    smtp_from: '',
    wechat_webhook: '',
    sms_api_url: ''
  })

  async function loadHistory() {
    loadingHistory.value = true
    try {
      const data = await alertsApi.getHistory(200)
      history.value = Array.isArray(data) ? data : []
    } catch (error: unknown) {
      console.error('[useMonitorData->data] error:', error)
      ElMessage.error('加载告警历史失败')
    } finally {
      loadingHistory.value = false
    }
  }

  async function loadSupportedMetrics() {
    try {
      const data = await alertsApi.getSupportedMetrics()
      supportedMetrics.value = Array.isArray(data) && data.length > 0 ? data : FALLBACK_METRICS
    } catch (error: unknown) {
      console.error('[useMonitorData->data] error:', error)
      supportedMetrics.value = FALLBACK_METRICS
    }
  }

  async function loadQuantSummary() {
    try {
      quantSummary.value = await quantMonitorApi.summary()
    } catch (error: unknown) {
      console.error('[useMonitorData->loadQuantSummary] error:', error)
      quantSummary.value = null
    }
  }

  async function loadChannelSettings() {
    loadingChannelSettings.value = true
    try {
      const data = await alertsApi.getChannelSettings()
      channelSettings.value = data
      channelForm.value = {
        smtp_host: data?.smtp_host || 'smtp.qq.com',
        smtp_port: data?.smtp_port || 587,
        smtp_user: data?.smtp_user || '',
        smtp_pass: '',
        smtp_from: data?.smtp_from || '',
        wechat_webhook: data?.wechat_webhook || '',
        sms_api_url: data?.sms_api_url || ''
      }
    } catch (error: unknown) {
      console.error('[useMonitorData->data] error:', error)
      channelSettings.value = null
    } finally {
      loadingChannelSettings.value = false
    }
  }

  async function saveChannelSettings(channel: string) {
    savingChannel.value = true
    try {
      const body: Record<string, unknown> = {}
      if (channel === 'email') {
        body.smtp_host = channelForm.value.smtp_host
        body.smtp_port = channelForm.value.smtp_port
        body.smtp_user = channelForm.value.smtp_user
        body.smtp_from = channelForm.value.smtp_from
        if (channelForm.value.smtp_pass) body.smtp_pass = channelForm.value.smtp_pass
      } else if (channel === 'wechat') {
        body.wechat_webhook = channelForm.value.wechat_webhook
      } else if (channel === 'sms') {
        body.sms_api_url = channelForm.value.sms_api_url
      }
      const data = await alertsApi.updateChannelSettings(body as never)
      channelSettings.value = data
      channelForm.value.smtp_pass = ''
      ElMessage.success('配置已保存')
    } catch (error: unknown) {
      console.error('[useMonitorData->data] error:', error)
      ElMessage.error('保存配置失败')
    } finally {
      savingChannel.value = false
    }
  }

  async function testChannelSettings(channel: 'email' | 'wechat' | 'sms') {
    testingChannel.value = channel
    try {
      const result = await alertsApi.testChannel(channel)
      if (result?.ok) {
        ElMessage.success(
          `${channel === 'email' ? '邮件' : channel === 'wechat' ? '微信' : '短信'}渠道测试成功！`
        )
      } else {
        ElMessage.warning(`测试未通过：${JSON.stringify(result?.results || '未知错误')}`)
      }
    } catch (error: unknown) {
      console.error('[useMonitorData->result] error:', error)
      ElMessage.error('渠道测试失败，请检查配置')
    } finally {
      testingChannel.value = null
    }
  }

  // ── 格式化工具 ──
  function metricLabel(key: string) {
    return supportedMetrics.value.find((m) => m.key === key)?.label ?? key
  }

  function freqLabel(freq: string) {
    const m: Record<string, string> = { realtime: '实时', daily: '每日', weekly: '每周' }
    return m[freq] ?? freq
  }

  function channelLabel(ch: string) {
    const m: Record<string, string> = { email: '邮件', wechat: '微信', sms: 'SMS' }
    return m[ch] ?? ch
  }

  function channelIcon(ch: string) {
    const m: Record<string, string> = {
      email: 'ri-mail-line',
      wechat: 'ri-wechat-line',
      sms: 'ri-message-3-line'
    }
    return m[ch] ?? 'ri-notification-line'
  }

  function formatTime(ts: string | null | undefined) {
    if (!ts) return '—'
    try {
      return new Date(ts).toLocaleString('zh-CN', { hour12: false })
    } catch (error: unknown) {
      console.error('[useMonitorData->formatTime] error:', error)
      return ts
    }
  }

  return {
    history,
    supportedMetrics,
    quantSummary,
    loadingHistory,
    enabledCount,
    todayAlerts,
    gatewayHealthyCount,
    channelSettings,
    loadingChannelSettings,
    savingChannel,
    testingChannel,
    channelForm,
    loadHistory,
    loadSupportedMetrics,
    loadQuantSummary,
    loadChannelSettings,
    saveChannelSettings,
    testChannelSettings,
    metricLabel,
    freqLabel,
    channelLabel,
    channelIcon,
    formatTime
  }
}
