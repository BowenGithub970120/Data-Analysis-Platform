import { ref } from 'vue'
import { ElMessage } from '@/utils/element'
import { alertsApi, type AlertRule, type AlertChannelConfig } from '@/api/other/alerts'

export interface RuleForm {
  name: string
  metric: string
  operator: AlertRule['operator']
  threshold: number
  frequency: 'realtime' | 'daily' | 'weekly'
  channels: string[]
  channel_config: AlertChannelConfig
  enabled: boolean
  description: string
}

function makeDefaultRuleForm(): RuleForm {
  return {
    name: '',
    metric: 'max_drawdown',
    operator: '<',
    threshold: 0.2,
    frequency: 'realtime',
    channels: ['email'],
    channel_config: { email: '' },
    enabled: true,
    description: ''
  }
}

export function normalizeRule(rule: AlertRule): AlertRule {
  return {
    ...rule,
    channels: Array.isArray(rule?.channels) ? rule.channels : ['email'],
    channel_config: { email: '', wechat: '', sms: '', ...(rule?.channel_config || {}) },
    enabled: Boolean(rule?.enabled),
    trigger_count: Number(rule?.trigger_count || 0),
    last_triggered: rule?.last_triggered ?? null
  }
}

export function useMonitorRules() {
  const rules = ref<AlertRule[]>([])
  const loadingRules = ref(false)
  const ruleDialogVisible = ref(false)
  const savingRule = ref(false)
  const editingRule = ref<AlertRule | null>(null)
  const ruleForm = ref<RuleForm>(makeDefaultRuleForm())

  // ── 测试对话框 ──
  const testDialogVisible = ref(false)
  const testingRule = ref<AlertRule | null>(null)
  const testValue = ref(0)
  const testResult = ref<boolean | null>(null)
  const testingLoading = ref(false)

  async function loadRules() {
    loadingRules.value = true
    try {
      const data = await alertsApi.listRules()
      rules.value = Array.isArray(data)
        ? data.filter((item): item is AlertRule => Boolean(item && item.id)).map(normalizeRule)
        : []
    } catch (error: unknown) {
      console.error('[useMonitorRules->data] error:', error)
      rules.value = []
      ElMessage.error('加载告警规则失败')
    } finally {
      loadingRules.value = false
    }
  }

  async function toggleRule(rule: AlertRule) {
    try {
      const res = await alertsApi.toggleRule(rule.id)
      rule.enabled = res.enabled
      ElMessage.success(res.enabled ? '已启用' : '已禁用')
    } catch (error: unknown) {
      console.error('[useMonitorRules->res] error:', error)
      ElMessage.error('操作失败')
    }
  }

  async function deleteRule(id: string) {
    try {
      await alertsApi.deleteRule(id)
      rules.value = rules.value.filter((r) => r.id !== id)
      ElMessage.success('规则已删除')
    } catch (error: unknown) {
      console.error('[useMonitorRules->deleteRule] error:', error)
      ElMessage.error('删除失败')
    }
  }

  async function clearHistory() {
    try {
      await alertsApi.clearHistory()
      ElMessage.success('历史已清空')
    } catch (error: unknown) {
      console.error('[useMonitorRules->clearHistory] error:', error)
      ElMessage.error('清空失败')
    }
  }

  function openCreateDialog() {
    editingRule.value = null
    ruleForm.value = makeDefaultRuleForm()
    ruleDialogVisible.value = true
  }

  function openEditDialog(rule: AlertRule) {
    editingRule.value = rule
    ruleForm.value = {
      name: rule.name,
      metric: rule.metric,
      operator: rule.operator,
      threshold: rule.threshold,
      frequency: rule.frequency,
      channels: Array.isArray(rule.channels) ? [...rule.channels] : ['email'],
      channel_config: { email: '', wechat: '', sms: '', ...(rule.channel_config || {}) },
      enabled: Boolean(rule.enabled),
      description: rule.description || ''
    }
    ruleDialogVisible.value = true
  }

  function validateChannelConfig() {
    if (
      ruleForm.value.channels.includes('email') &&
      !String(ruleForm.value.channel_config.email || '').trim()
    ) {
      ElMessage.warning('请选择邮件通知时请填写邮件地址')
      return false
    }
    if (
      ruleForm.value.channels.includes('wechat') &&
      !String(ruleForm.value.channel_config.wechat || '').trim()
    ) {
      ElMessage.warning('请选择微信通知时请填写微信通知配置')
      return false
    }
    if (
      ruleForm.value.channels.includes('sms') &&
      !String(ruleForm.value.channel_config.sms || '').trim()
    ) {
      ElMessage.warning('请选择短信通知时请填写短信号码')
      return false
    }
    return true
  }

  async function saveRule() {
    if (!ruleForm.value.name.trim()) {
      ElMessage.warning('请填写规则名称')
      return
    }
    if (!validateChannelConfig()) return
    savingRule.value = true
    try {
      const body = {
        ...ruleForm.value,
        channels: Array.isArray(ruleForm.value.channels)
          ? ([...ruleForm.value.channels] as AlertRule['channels'])
          : (['email'] as AlertRule['channels']),
        channel_config: { ...ruleForm.value.channel_config }
      }
      if (editingRule.value?.id) {
        const updatedRule = await alertsApi.updateRule(editingRule.value.id, body)
        const idx = rules.value.findIndex((r) => r.id === editingRule.value!.id)
        if (idx >= 0 && updatedRule?.id) rules.value[idx] = normalizeRule(updatedRule)
        ElMessage.success('规则已更新')
      } else {
        const createdRule = await alertsApi.createRule(body as never)
        if (createdRule?.id) rules.value.unshift(normalizeRule(createdRule))
        ElMessage.success('规则已创建')
      }
      ruleDialogVisible.value = false
    } catch (error: unknown) {
      console.error('[useMonitorRules->createdRule] error:', error)
      ElMessage.error('保存失败')
    } finally {
      savingRule.value = false
    }
  }

  function openTestDialog(rule: AlertRule) {
    testingRule.value = rule
    testValue.value = rule.threshold
    testResult.value = null
    testDialogVisible.value = true
  }

  async function runTest() {
    if (!testingRule.value) return
    testingLoading.value = true
    try {
      const result = await alertsApi.testRule(testingRule.value.id, testValue.value)
      testResult.value = result.triggered
    } catch (error: unknown) {
      console.error('[useMonitorRules->result] error:', error)
      ElMessage.error('测试失败')
    } finally {
      testingLoading.value = false
    }
  }

  return {
    rules,
    loadingRules,
    ruleDialogVisible,
    savingRule,
    editingRule,
    ruleForm,
    testDialogVisible,
    testingRule,
    testValue,
    testResult,
    testingLoading,
    loadRules,
    toggleRule,
    deleteRule,
    clearHistory,
    openCreateDialog,
    openEditDialog,
    saveRule,
    openTestDialog,
    runTest
  }
}
