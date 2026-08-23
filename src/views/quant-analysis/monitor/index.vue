<template>
  <div class="monitor-page quant-page art-full-height animate-slide-up">
    <!-- 页头 -->
    <PageHeader
      v-model="activeTab"
      eyebrow="Alert & Notification Center"
      title="告警与通知"
      description="阈值告警规则、通知渠道与策略通知配置、触发历史与信号日志（Beta 功能，部分功能仍在开发中）"
      :stats="monitorStats"
      :tabs="tabs"
    >
      <template #description-extra>
        <el-tag type="warning" size="small" effect="dark" style="margin-top: 6px">Beta</el-tag>
      </template>
    </PageHeader>

    <!-- Tab: 告警规则 -->
    <MonitorRulesTab
      v-if="activeTab === 'rules'"
      :rules="rules"
      :loading-rules="loadingRules"
      :metric-label="metricLabel"
      :freq-label="freqLabel"
      :channel-label="channelLabel"
      :channel-icon="channelIcon"
      :format-quant-time="formatQuantTime"
      @open-create-dialog="openCreateDialog"
      @toggle-rule="toggleRule"
      @open-edit-dialog="openEditDialog"
      @open-test-dialog="openTestDialog"
      @delete-rule="deleteRule"
    />

    <!-- Tab: 告警历史 -->
    <MonitorHistoryTab
      v-if="activeTab === 'history'"
      :loading-history="loadingHistory"
      :history="history"
      :metric-label="metricLabel"
      :channel-icon="channelIcon"
      :format-quant-time="formatQuantTime"
      @load-history="loadHistory"
      @clear-history="clearHistory"
    />

    <!-- Tab: 通知中心 -->
    <MonitorNotificationsTab
      v-if="activeTab === 'notifications'"
      v-model:ntf-config-dialog-visible="ntfConfigDialogVisible"
      :loading-channel-settings="loadingChannelSettings"
      :channel-settings="channelSettings"
      :saving-channel="savingChannel"
      :testing-channel="testingChannel"
      :channel-form="channelForm"
      :loading-ntf-configs="loadingNtfConfigs"
      :saving-ntf="savingNtf"
      :testing-ntf="testingNtf"
      :ntf-config-list="ntfConfigList"
      :selected-ntf-config-id="selectedNtfConfigId"
      :editing-ntf-config="editingNtfConfig"
      :new-ntf-config-form="newNtfConfigForm"
      :ntf-channel-tag-type="ntfChannelTagType"
      :ntf-channel-label="ntfChannelLabel"
      @save-channel-settings="saveChannelSettings"
      @test-channel-settings="testChannelSettings"
      @select-ntf-config="selectNtfConfig"
      @open-ntf-config-dialog="openNtfConfigDialog"
      @submit-new-ntf-config="submitNewNtfConfig"
      @save-ntf-config="saveNtfConfig"
      @delete-ntf-config="deleteNtfConfig"
      @test-ntf-config="testNtfConfig"
    />

    <!-- Tab: 信号日志 -->
    <MonitorSignalsTab
      v-if="activeTab === 'signals'"
      :ntf-signal-list="ntfSignalList"
      :format-quant-time="formatQuantTime"
      @load-ntf-signals="loadNtfSignals"
    />

    <!-- Tab: 实时指标 -->
    <MonitorRealtimeTab v-if="activeTab === 'realtime'" />

    <!-- Tab: 熔断器状态 -->
    <MonitorBreakersTab v-if="activeTab === 'breakers'" />

    <!-- 新建/编辑规则对话框 -->
    <MonitorRuleDialog
      v-model:rule-dialog-visible="ruleDialogVisible"
      :editing-rule="editingRule"
      :rule-form="ruleForm"
      :saving-rule="savingRule"
      :supported-metrics="supportedMetrics"
      :operators="OPERATORS"
      @save="saveRule"
    />

    <!-- 测试规则对话框 -->
    <MonitorTestDialog
      v-model:test-dialog-visible="testDialogVisible"
      v-model:test-value="testValue"
      :testing-rule="testingRule"
      :test-result="testResult"
      :testing-loading="testingLoading"
      @run-test="runTest"
    />
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, onMounted, onUnmounted } from 'vue'
  import { useMonitorRules } from './composables/useMonitorRules'
  import { useMonitorData } from './composables/useMonitorData'
  import { useMonitorNotifications } from './composables/useMonitorNotifications'
  import { formatQuantTime } from '../quant-common'
  import PageHeader from '../components/PageHeader.vue'
  import MonitorRulesTab from './components/MonitorRulesTab.vue'
  import MonitorHistoryTab from './components/MonitorHistoryTab.vue'
  import MonitorNotificationsTab from './components/MonitorNotificationsTab.vue'
  import MonitorSignalsTab from './components/MonitorSignalsTab.vue'
  import MonitorRealtimeTab from './components/MonitorRealtimeTab.vue'
  import MonitorBreakersTab from './components/MonitorBreakersTab.vue'
  import MonitorRuleDialog from './components/MonitorRuleDialog.vue'
  import MonitorTestDialog from './components/MonitorTestDialog.vue'

  defineOptions({ name: 'QuantMonitorAlerts' })

  type TabKey = 'rules' | 'history' | 'notifications' | 'signals' | 'realtime' | 'breakers'
  const tabs = [
    { key: 'rules', label: '告警规则', icon: 'ri-alarm-warning-line' },
    { key: 'history', label: '告警历史', icon: 'ri-history-line' },
    { key: 'notifications', label: '通知中心', icon: 'ri-notification-3-line' },
    { key: 'signals', label: '信号日志', icon: 'ri-signal-tower-line' },
    { key: 'realtime', label: '实时指标', icon: 'ri-line-chart-line' },
    { key: 'breakers', label: '熔断器', icon: 'ri-shield-flash-line' }
  ]
  const activeTab = ref<TabKey>('rules')
  const OPERATORS = ['<', '<=', '>', '>=', '==', '!=']

  // ── Monitor composables ──
  const _rules = useMonitorRules()
  const {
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
    openCreateDialog,
    openEditDialog,
    openTestDialog,
    runTest
  } = _rules

  const {
    history,
    supportedMetrics,
    quantSummary,
    loadingHistory,
    enabledCount,
    todayAlerts,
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
    channelIcon
  } = useMonitorData()

  const {
    loadingNtfConfigs,
    savingNtf,
    testingNtf,
    ntfConfigList,
    ntfSignalList,
    selectedNtfConfigId,
    editingNtfConfig,
    ntfConfigDialogVisible,
    newNtfConfigForm,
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
  } = useMonitorNotifications()

  // ── PageHeader 统计 ──
  const monitorStats = computed(() => [
    { label: '规则总数', value: quantSummary.value?.alerts.rule_total ?? rules.value.length },
    { label: '已启用', value: enabledCount.value, tone: 'active' as const },
    { label: '今日触发', value: todayAlerts.value, tone: 'alert' as const },
    { label: '通知配置', value: ntfConfigList.value.length }
  ])

  // ── Wrapped actions ──
  async function saveRule(form: Record<string, unknown>) {
    await _rules.saveRule(form as never)
    await loadRules()
    await loadQuantSummary()
  }

  async function clearHistory() {
    await _rules.clearHistory()
    history.value = []
  }

  // ── Lifecycle ──
  onMounted(async () => {
    await Promise.all([
      loadRules(),
      loadSupportedMetrics(),
      loadQuantSummary(),
      loadChannelSettings(),
      loadNtfConfigs(),
      loadNtfSignals()
    ])
    await loadHistory()
  })

  onUnmounted(() => {
    // 实时指标和熔断器的清理由各自组件处理
  })
</script>

<style lang="scss">
  @use '../quant-common' as *;
  @use './styles/rules';
  @use './styles/history';
  @use './styles/test';
  @use './styles/channels';
  @use './styles/responsive';

  /* 通知中心区域样式 */
  .mon-notif-zone {
    &__header {
      display: flex;
      gap: 8px;
      align-items: center;
      margin-bottom: 16px;

      h3 {
        display: flex;
        gap: 6px;
        align-items: center;
        font-size: 15px;
        font-weight: 600;
      }
    }

    &__hint {
      flex: 1;
      font-size: 12px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }
  }

  .mon-ntf-main {
    display: grid;
    grid-template-columns: 320px 1fr;
    gap: 12px;
  }

  .mon-ntf-cards {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .mon-ntf-card {
    padding: 12px;
    cursor: pointer;
    background: var(--quant-surface-1);
    border: 1px solid var(--quant-border-soft);
    border-radius: var(--radius-lg);
    transition: all 0.2s;

    &:hover {
      border-color: var(--el-color-primary, var(--art-primary));
    }

    &.is-active {
      border-color: var(--el-color-primary, var(--art-primary));
      box-shadow: 0 0 0 2px rgba(var(--quant-accent-rgb), 0.2);
    }

    &__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 6px;
      font-size: 13px;
    }

    &__meta {
      font-size: 12px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }
  }

  .mon-ntf-detail {
    padding: 16px;

    &__title {
      display: flex;
      gap: 6px;
      align-items: center;
      margin-bottom: 16px;
      font-size: 14px;
      font-weight: 600;
    }

    &__empty {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      height: 200px;
      color: var(--quant-text-muted, var(--art-gray-700));

      i {
        margin-bottom: 8px;
        font-size: 32px;
        opacity: 0.4;
      }

      p {
        font-size: 13px;
      }
    }
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .mon-ntf-main {
      grid-template-columns: 1fr;
    }
  }
</style>
