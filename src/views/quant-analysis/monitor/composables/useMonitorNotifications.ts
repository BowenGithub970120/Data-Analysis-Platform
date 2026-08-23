/**
 * useMonitorNotifications — 告警与通知页面的通知配置/信号日志逻辑
 * 从 monitor/index.vue 抽出，管理通知渠道 CRUD + 策略通知绑定 + 信号日志
 */
import { ref } from 'vue'
import { ElMessage } from '@/utils/element'
import * as ntfApi from '@/api/quant/notification'
import type { NotificationConfigPayload } from '@/api/quant/notification'

type ElTagType = '' | 'success' | 'warning' | 'danger' | 'info'

export function useMonitorNotifications() {
  // ── 通知配置 ──────────────────────────────────────────────
  const loadingNtfConfigs = ref(false)
  const savingNtf = ref(false)
  const testingNtf = ref(false)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const ntfConfigList = ref<Record<string, any>[]>([])
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const ntfSignalList = ref<Record<string, any>[]>([])
  const selectedNtfConfigId = ref<string | null>(null)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const editingNtfConfig = ref<Record<string, any> | null>(null)
  const ntfConfigDialogVisible = ref(false)
  const newNtfConfigForm = ref<NotificationConfigPayload>({
    name: '',
    channel: 'webhook',
    config: {}
  })

  async function loadNtfConfigs() {
    loadingNtfConfigs.value = true
    try {
      const result = await ntfApi.listConfigs()
      ntfConfigList.value = Array.isArray(result) ? result : []
    } catch (error: unknown) {
      console.error('[useMonitorNotifications->result] error:', error)
      ntfConfigList.value = []
    } finally {
      loadingNtfConfigs.value = false
    }
  }

  async function loadNtfSignals() {
    try {
      const result = await ntfApi.listSignals()
      ntfSignalList.value = Array.isArray(result) ? result : []
    } catch (error: unknown) {
      console.error('[useMonitorNotifications->result] error:', error)
      ntfSignalList.value = []
    }
  }

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  function selectNtfConfig(cfg: Record<string, any>) {
    selectedNtfConfigId.value = cfg.id as string
    editingNtfConfig.value = { ...cfg }
  }

  function openNtfConfigDialog() {
    newNtfConfigForm.value = { name: '', channel: 'webhook', config: {} }
    ntfConfigDialogVisible.value = true
  }

  async function submitNewNtfConfig(form: Record<string, unknown> = newNtfConfigForm.value) {
    savingNtf.value = true
    try {
      await ntfApi.createConfig(form as never)
      await loadNtfConfigs()
      ntfConfigDialogVisible.value = false
    } finally {
      savingNtf.value = false
    }
  }

  async function saveNtfConfig(form: Record<string, unknown> = editingNtfConfig.value ?? {}) {
    if (!form || !Object.keys(form).length) return
    savingNtf.value = true
    try {
      if (form.id) {
        await ntfApi.updateConfig(form.id as string, form as never)
      } else {
        await ntfApi.createConfig(form as never)
      }
      await loadNtfConfigs()
    } finally {
      savingNtf.value = false
    }
  }

  async function deleteNtfConfig(id: string) {
    await ntfApi.deleteConfig(id)
    editingNtfConfig.value = null
    selectedNtfConfigId.value = null
    await loadNtfConfigs()
  }

  async function testNtfConfig() {
    if (!editingNtfConfig.value?.id) return
    testingNtf.value = true
    try {
      await ntfApi.testNotification(editingNtfConfig.value.id as string)
      ElMessage.success('测试通知发送成功')
    } catch (e: unknown) {
      ElMessage.error(`测试失败：${e instanceof Error ? e.message : '未知错误'}`)
    } finally {
      testingNtf.value = false
    }
  }

  function ntfChannelTagType(channel: string): ElTagType {
    const map: Record<string, ElTagType> = { webhook: '', email: 'success', telegram: 'warning' }
    return map[channel] || 'info'
  }

  function ntfChannelLabel(channel: string) {
    const map: Record<string, string> = { webhook: 'Webhook', email: '邮件', telegram: 'Telegram' }
    return map[channel] || channel || '-'
  }

  return {
    // state
    loadingNtfConfigs,
    savingNtf,
    testingNtf,
    ntfConfigList,
    ntfSignalList,
    selectedNtfConfigId,
    editingNtfConfig,
    ntfConfigDialogVisible,
    newNtfConfigForm,
    // actions
    loadNtfConfigs,
    loadNtfSignals,
    selectNtfConfig,
    openNtfConfigDialog,
    submitNewNtfConfig,
    saveNtfConfig,
    deleteNtfConfig,
    testNtfConfig,
    ntfChannelTagType,
    ntfChannelLabel
  }
}
