<template>
  <div class="dash-page quant-page art-full-height animate-slide-up">
    <PageHeader
      eyebrow="Quant Dashboard"
      title="量化总览"
      title-icon="ri-dashboard-3-line"
      description="全局视角监控策略运行状态、回测绩效、模拟交易收益与系统健康"
    >
      <template #actions>
        <el-button size="small" :loading="loading" @click="fetchOverview">
          <i class="ri-refresh-line"></i> 刷新
        </el-button>
      </template>
    </PageHeader>

    <!-- 加载 / 错误 -->
    <QuantEmptyState v-if="loading && !overview" type="loading" />
    <QuantEmptyState
      v-else-if="error"
      type="error"
      :title="error"
      icon="ri-error-warning-line"
      :primary-action="'重试'"
      @primary-action="fetchOverview"
    />

    <template v-else-if="overview">
      <!-- 第一行：4 个核心统计卡片 -->
      <div class="dash-stats-grid">
        <!--
          Q-P0.8：分区不可用（available=false）时显示"—"而不是 0。
          0 会被读成"测得 0"，"—"才表示"没有测量值"。
        -->
        <StatCard
          icon="ri-flashlight-line"
          label="策略总数"
          :value="
            overview.strategies?.available === false
              ? UNAVAILABLE
              : (overview.strategies?.total ?? UNAVAILABLE)
          "
          :sub="
            overview.strategies?.available === false
              ? UNAVAILABLE
              : `${overview.strategies?.active ?? 0} 运行中`
          "
          tone="default"
        />
        <StatCard
          icon="ri-exchange-dollar-line"
          label="模拟账户"
          :value="
            overview.paper_trading?.available === false
              ? UNAVAILABLE
              : (overview.paper_trading?.account_count ?? UNAVAILABLE)
          "
          :sub="
            overview.paper_trading?.available === false
              ? UNAVAILABLE
              : `${overview.paper_trading?.active_accounts ?? 0} 活跃`
          "
          tone="success"
          :trend="
            overview.paper_trading?.available === false
              ? undefined
              : (overview.paper_trading?.total_pnl_percent ?? 0) * 100
          "
        />
        <StatCard
          icon="ri-bar-chart-grouped-line"
          label="回测总数"
          :value="
            overview.backtest?.available === false
              ? UNAVAILABLE
              : (overview.backtest?.total_runs ?? UNAVAILABLE)
          "
          :sub="
            overview.backtest?.available === false
              ? UNAVAILABLE
              : `夏普均值 ${overview.backtest?.avg_sharpe?.toFixed(2) || UNAVAILABLE}`
          "
          tone="default"
        />
        <StatCard
          icon="ri-alarm-warning-line"
          label="告警规则"
          :value="
            overview.alerts?.available === false
              ? UNAVAILABLE
              : `${overview.alerts?.enabled_rules ?? 0}/${overview.alerts?.total_rules ?? 0}`
          "
          :sub="
            overview.alerts?.available === false
              ? UNAVAILABLE
              : `今日 ${overview.alerts?.today_alerts ?? 0} 次`
          "
          :tone="
            overview.alerts?.available === false
              ? 'default'
              : (overview.alerts?.today_alerts ?? 0) > 0
                ? 'warning'
                : 'default'
          "
        />
      </div>

      <!-- 第二行：策略列表 + 最近告警 -->
      <div class="dash-content-row">
        <div class="dash-panel glass-card">
          <StrategyTable :strategies="overview.strategies.items" />
        </div>
        <div class="dash-panel glass-card">
          <AlertList :alerts="overview.recent_alerts" />
        </div>
      </div>

      <!-- 第三行：快捷操作栏 -->
      <div class="dash-actions-bar glass-card">
        <span class="dash-actions-bar__label"> <i class="ri-rocket-line"></i> 快捷操作 </span>
        <el-button size="small" @click="$router.push('/quant-analysis/strategy')">
          <i class="ri-flashlight-line"></i> 策略研究
        </el-button>
        <el-button size="small" @click="$router.push('/quant-analysis/backtest')">
          <i class="ri-bar-chart-grouped-line"></i> 回测验证
        </el-button>
        <el-button
          v-roles="QUANT_TRADING_ROLES"
          size="small"
          @click="$router.push('/quant-analysis/trading')"
        >
          <i class="ri-exchange-dollar-line"></i> 交易管理
        </el-button>
        <el-button
          v-roles="QUANT_TRADING_ROLES"
          size="small"
          @click="$router.push('/quant-analysis/monitor')"
        >
          <i class="ri-alarm-warning-line"></i> 告警中心
        </el-button>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  import PageHeader from '../components/PageHeader.vue'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import StatCard from './components/StatCard.vue'
  import StrategyTable from './components/StrategyTable.vue'
  import AlertList from './components/AlertList.vue'
  import { useDashboard } from './composables/useDashboard'
  import { QUANT_TRADING_ROLES } from '../quant-common'

  defineOptions({ name: 'QuantDashboard' })

  const { overview, loading, error, fetchOverview } = useDashboard()

  /** Q-P0.8：分区不可用时的占位符（与 0 区分：0=测得 0，—=没有测量值） */
  const UNAVAILABLE = '—'
</script>

<style lang="scss" scoped>
  @use '../quant-common' as *;

  .dash-page {
    padding: 18px;
  }

  .dash-stats-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 16px;
    margin-bottom: 16px;
  }

  .dash-content-row {
    display: grid;
    grid-template-columns: 2fr 1fr;
    gap: 16px;
    margin-bottom: 16px;
  }

  .dash-panel {
    padding: 16px;
    border-radius: var(--radius-lg);
  }

  .dash-actions-bar {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 12px 16px;
    border-radius: var(--radius-lg);

    &__label {
      display: flex;
      gap: 6px;
      align-items: center;
      margin-right: 8px;
      font-size: 13px;
      font-weight: 600;
      color: var(--text-secondary);
    }
  }

  @media (width <= 960px) {
    .dash-stats-grid {
      grid-template-columns: repeat(2, 1fr);
    }

    .dash-content-row {
      grid-template-columns: 1fr;
    }
  }
</style>
