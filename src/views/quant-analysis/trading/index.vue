<template>
  <div class="trading-page quant-page art-full-height animate-slide-up">
    <PageHeader
      v-model="activeTab"
      eyebrow="Trading Management"
      title="交易管理"
      title-icon="ri-exchange-dollar-line"
      description="模拟交易、实盘执行与风险控制的统一管理界面"
      :tabs="tabs"
    />

    <div class="trading-content">
      <!-- 模拟交易 Tab -->
      <div v-if="activeTab === 'paper'" class="trading-tab glass-card">
        <div class="trading-tab__header">
          <h3><i class="ri-computer-line"></i> 模拟交易账户</h3>
          <AuthButton
            size="small"
            type="primary"
            action="add"
            @click="$router.push('/quant-analysis/paper-trade')"
          >
            <i class="ri-add-line"></i> 创建模拟账户
          </AuthButton>
        </div>

        <QuantEmptyState
          type="no-data"
          title="模拟交易概览"
          description="在「回测验证」中完成回测后，可一键创建模拟账户进行纸面交易"
          icon="ri-computer-line"
          :primary-action="'进入回测'"
          @primary-action="$router.push('/quant-analysis/backtest-hub')"
        />
      </div>

      <!-- 实盘交易 Tab -->
      <div v-if="activeTab === 'live'" class="trading-tab glass-card">
        <div class="trading-tab__header">
          <h3><i class="ri-rocket-line"></i> 实盘执行</h3>
          <el-button
            size="small"
            type="warning"
            @click="$router.push('/quant-analysis/live-trading')"
          >
            <i class="ri-rocket-line"></i> 进入实盘
          </el-button>
        </div>

        <QuantEmptyState
          type="no-data"
          title="实盘交易监控"
          description="模拟交易验证通过后，可部署策略到实盘环境"
          icon="ri-rocket-line"
        />
      </div>

      <!-- 风控管理 Tab -->
      <div v-if="activeTab === 'risk'" class="trading-tab glass-card">
        <div class="trading-tab__header">
          <h3><i class="ri-shield-check-line"></i> 风控管理</h3>
          <div class="trading-tab__header-actions">
            <span class="risk-stats">
              <el-tag size="small" type="success" effect="plain">
                {{ overview?.active_rules ?? 0 }} 条生效
              </el-tag>
              <el-tag
                v-if="(overview?.triggered_rules ?? 0) > 0"
                size="small"
                type="danger"
                effect="plain"
              >
                {{ overview?.triggered_rules ?? 0 }} 条已触发
              </el-tag>
            </span>
          </div>
        </div>

        <!-- 风控规则列表 -->
        <div v-if="rules.length" class="risk-rules-grid">
          <div
            v-for="rule in rules"
            :key="rule.id"
            class="risk-rule-card"
            :class="{
              'is-triggered': rule.status === 'triggered',
              'is-disabled': rule.status === 'disabled',
              'is-paused': rule.status === 'paused'
            }"
          >
            <div class="risk-rule-card__head">
              <div class="risk-rule-card__icon">
                <i :class="typeIcon(rule.rule_type)"></i>
              </div>
              <div class="risk-rule-card__info">
                <strong>{{ rule.name }}</strong>
                <span class="risk-rule-card__type">{{ typeLabel(rule.rule_type) }}</span>
              </div>
              <el-tag :type="statusTagType(rule.status)" size="small" effect="dark">
                {{ statusLabel(rule.status) }}
              </el-tag>
            </div>

            <div class="risk-rule-card__body">
              <p class="risk-rule-card__desc">{{ rule.description }}</p>
              <div class="risk-rule-card__params">
                <div class="risk-param">
                  <span class="risk-param__label">阈值</span>
                  <span class="risk-param__value">{{ formatThreshold(rule) }}</span>
                </div>
                <div class="risk-param">
                  <span class="risk-param__label">处理级别</span>
                  <span class="risk-param__value" :class="'risk-param__value--' + rule.severity">
                    {{ severityLabel(rule.severity) }}
                  </span>
                </div>
                <div class="risk-param">
                  <span class="risk-param__label">冷却时间</span>
                  <span class="risk-param__value">{{ formatCooldown(rule.cooldown_seconds) }}</span>
                </div>
                <div v-if="rule.trigger_count > 0" class="risk-param">
                  <span class="risk-param__label">触发次数</span>
                  <span class="risk-param__value risk-param__value--triggered">
                    {{ rule.trigger_count }}
                  </span>
                </div>
              </div>
            </div>

            <div class="risk-rule-card__foot">
              <span class="risk-rule-card__scope">
                <i class="ri-global-line"></i> {{ rule.scope === 'global' ? '全局' : rule.scope }}
              </span>
              <div class="risk-rule-card__actions">
                <el-button
                  v-if="rule.status === 'triggered'"
                  size="small"
                  type="warning"
                  plain
                  @click="handleReset(rule.id)"
                >
                  重置
                </el-button>
                <el-button
                  v-if="rule.status === 'active'"
                  size="small"
                  plain
                  @click="handleToggle(rule.id, 'paused')"
                >
                  暂停
                </el-button>
                <el-button
                  v-if="rule.status === 'paused'"
                  size="small"
                  type="success"
                  plain
                  @click="handleToggle(rule.id, 'active')"
                >
                  启用
                </el-button>
              </div>
            </div>
          </div>
        </div>

        <QuantEmptyState
          v-else-if="!loading"
          type="no-data"
          title="暂无风控规则"
          description="风控规则将在首次加载时自动初始化默认规则"
          icon="ri-shield-check-line"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, onMounted } from 'vue'
  import PageHeader from '../components/PageHeader.vue'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import {
    riskManagerApi,
    type RiskRule,
    type RiskRuleType,
    type RiskRuleStatus,
    type RiskRuleSeverity,
    type RiskOverview,
    RISK_RULE_TYPE_LABELS,
    RISK_RULE_TYPE_ICONS,
    RISK_SEVERITY_LABELS,
    RISK_STATUS_LABELS
  } from '@/api/quant/risk-manager'

  defineOptions({ name: 'QuantTrading' })

  const tabs = [
    { key: 'paper', label: '模拟交易', icon: 'ri-computer-line' },
    { key: 'live', label: '实盘执行', icon: 'ri-rocket-line' },
    { key: 'risk', label: '风控管理', icon: 'ri-shield-check-line' }
  ]

  const activeTab = ref('paper')
  const loading = ref(false)
  const overview = ref<RiskOverview | null>(null)
  const rules = ref<RiskRule[]>([])

  // ── 数据加载 ──────────────────────────────────────────────────────────────────

  async function fetchRules() {
    loading.value = true
    try {
      overview.value = await riskManagerApi.getOverview()
      rules.value = overview.value.rules
    } catch (err) {
      console.error('[RiskManager] 加载风控规则失败:', err)
    } finally {
      loading.value = false
    }
  }

  // ── 操作 ──────────────────────────────────────────────────────────────────────

  async function handleReset(ruleId: string) {
    try {
      await riskManagerApi.resetRule(ruleId)
      await fetchRules()
    } catch (err) {
      console.error('[RiskManager] 重置规则失败:', err)
    }
  }

  async function handleToggle(ruleId: string, targetStatus: RiskRuleStatus) {
    try {
      await riskManagerApi.updateRule(ruleId, { status: targetStatus })
      await fetchRules()
    } catch (err) {
      console.error('[RiskManager] 切换规则状态失败:', err)
    }
  }

  // ── 格式化辅助 ────────────────────────────────────────────────────────────────

  function typeLabel(type: RiskRuleType): string {
    return RISK_RULE_TYPE_LABELS[type] ?? type
  }

  function typeIcon(type: RiskRuleType): string {
    return RISK_RULE_TYPE_ICONS[type] ?? 'ri-settings-line'
  }

  function severityLabel(severity: RiskRuleSeverity): string {
    return RISK_SEVERITY_LABELS[severity] ?? severity
  }

  function statusLabel(status: RiskRuleStatus): string {
    return RISK_STATUS_LABELS[status] ?? status
  }

  function statusTagType(status: RiskRuleStatus): 'success' | 'warning' | 'danger' | 'info' {
    const map: Record<RiskRuleStatus, 'success' | 'warning' | 'danger' | 'info'> = {
      active: 'success',
      paused: 'warning',
      triggered: 'danger',
      disabled: 'info'
    }
    return map[status] ?? 'info'
  }

  function formatThreshold(rule: RiskRule): string {
    const unit = (rule.metadata as Record<string, string>)?.unit
    if (unit === 'percent') return `${rule.threshold_value}%`
    if (unit === 'count') return `${rule.threshold_value} 次`
    return String(rule.threshold_value)
  }

  function formatCooldown(seconds: number): string {
    if (seconds <= 0) return '无'
    if (seconds < 60) return `${seconds} 秒`
    if (seconds < 3600) return `${Math.round(seconds / 60)} 分钟`
    return `${Math.round(seconds / 3600)} 小时`
  }

  // ── 生命周期 ──────────────────────────────────────────────────────────────────

  onMounted(() => {
    fetchRules()
  })
</script>

<style lang="scss" scoped>
  @use '../quant-common' as *;

  .trading-page {
    padding: 18px;
  }

  .trading-content {
    margin-top: 16px;
  }

  .trading-tab {
    padding: 16px;
    border-radius: var(--radius-lg);

    &__header {
      display: flex;
      gap: 12px;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 16px;

      h3 {
        display: flex;
        gap: 6px;
        align-items: center;
        margin: 0;
        font-size: 15px;
        font-weight: 600;
      }

      &-actions {
        display: flex;
        gap: 8px;
        align-items: center;
      }
    }
  }

  // ── 风控规则网格 ───────────────────────────────────────────────────────────────

  .risk-stats {
    display: flex;
    gap: 6px;
  }

  .risk-rules-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
    gap: 12px;
  }

  .risk-rule-card {
    padding: 14px;
    background: var(--art-bg-card);
    border-radius: var(--radius-md);
    border: 1px solid var(--art-border-card);
    transition:
      border-color 0.2s,
      box-shadow 0.2s;

    &:hover {
      box-shadow: var(--shadow-sm);
    }

    &.is-triggered {
      border-color: var(--art-error);
      background: rgba(var(--art-error-rgb, 229, 83, 83), 0.04);
    }

    &.is-disabled {
      opacity: 0.55;
    }

    &.is-paused {
      border-color: var(--art-warning, #e6a23c);
    }

    &__head {
      display: flex;
      gap: 10px;
      align-items: flex-start;
      margin-bottom: 10px;
    }

    &__icon {
      display: flex;
      align-items: center;
      justify-content: center;
      width: 36px;
      height: 36px;
      flex-shrink: 0;
      border-radius: var(--radius-sm);
      background: var(--art-fill-light);
      color: var(--text-secondary);
      font-size: 18px;
    }

    &__info {
      flex: 1;
      min-width: 0;

      strong {
        display: block;
        font-size: 14px;
        font-weight: 600;
        color: var(--text-primary);
      }
    }

    &__type {
      font-size: 12px;
      color: var(--text-muted);
    }

    &__body {
      margin-bottom: 10px;
    }

    &__desc {
      margin: 0 0 10px;
      font-size: 13px;
      color: var(--text-secondary);
      line-height: 1.5;
    }

    &__params {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 6px;
    }

    &__foot {
      display: flex;
      gap: 8px;
      align-items: center;
      justify-content: space-between;
      padding-top: 10px;
      border-top: 1px solid var(--art-border-card);
    }

    &__scope {
      display: flex;
      gap: 4px;
      align-items: center;
      font-size: 12px;
      color: var(--text-muted);
    }

    &__actions {
      display: flex;
      gap: 6px;
    }
  }

  .risk-param {
    display: flex;
    flex-direction: column;
    gap: 2px;
    padding: 6px 8px;
    background: var(--art-fill-light);
    border-radius: var(--radius-xs);

    &__label {
      font-size: 11px;
      color: var(--text-muted);
    }

    &__value {
      font-size: 13px;
      font-weight: 600;
      color: var(--text-primary);

      &--warn {
        color: var(--art-warning, #e6a23c);
      }

      &--block,
      &--liquidate {
        color: var(--art-error);
      }

      &--triggered {
        color: var(--art-error);
      }
    }
  }
</style>
