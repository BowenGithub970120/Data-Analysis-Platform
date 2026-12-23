<template>
  <div class="regime-page quant-page art-full-height animate-slide-up">
    <!-- 页头 -->
    <PageHeader v-bind="header" />

    <!-- 控制面板 -->
    <div class="rg-controls glass-card">
      <el-form :inline="true" size="default">
        <el-form-item label="交易对">
          <el-autocomplete
            v-model="symbol"
            :fetch-suggestions="querySymbolSuggestions"
            placeholder="如 000001.SZ"
            style="width: 200px"
            clearable
            @select="onSymbolSelect"
          />
        </el-form-item>
        <el-form-item label="开始日期">
          <el-date-picker
            v-model="startDate"
            type="date"
            value-format="YYYY-MM-DD"
            style="width: 160px"
          />
        </el-form-item>
        <el-form-item label="结束日期">
          <el-date-picker
            v-model="endDate"
            type="date"
            value-format="YYYY-MM-DD"
            style="width: 160px"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="analyzing" @click="runAnalysis">
            <i class="ri-search-eye-line"></i> 分析
          </el-button>
          <el-button @click="detectCurrent"> <i class="ri-pulse-line"></i> 检测当前 </el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- 当前环境状态 -->
    <div class="rg-status glass-card">
      <h3 class="rg-section-title"><i class="ri-pulse-line"></i> 当前环境</h3>
      <div v-if="currentRegime" class="rg-status-grid">
        <div class="rg-regime-card" :class="regimeClass(currentRegime.regime as string)">
          <i :class="regimeIcon(currentRegime.regime as string)"></i>
          <strong>{{ regimeLabel(currentRegime.regime as string) }}</strong>
        </div>
        <div class="rg-detail-items">
          <div class="rg-detail-item">
            <span class="rg-detail-item__label">交易对</span>
            <strong>{{ currentRegime.symbol || symbol }}</strong>
          </div>
          <div class="rg-detail-item">
            <span class="rg-detail-item__label">波动率</span>
            <strong>{{ formatMetric(currentRegime.volatility as number) }}</strong>
          </div>
          <div class="rg-detail-item">
            <span class="rg-detail-item__label">趋势强度</span>
            <strong>{{ formatMetric(currentRegime.trend_strength as number) }}</strong>
          </div>
          <div class="rg-detail-item">
            <span class="rg-detail-item__label">检测时间</span>
            <strong>{{ formatTime(currentRegime.detected_at as string) }}</strong>
          </div>
        </div>
      </div>
      <QuantEmptyState
        v-else
        type="no-data"
        title="查看市场环境"
        description="点击「检测当前」或「分析」查看市场环境"
        icon="ri-pulse-line"
      />
    </div>

    <!-- 下一步引导：根据当前市场状态推荐相关页面 -->
    <div v-if="currentRegime && guideConfig" class="rg-guide glass-card">
      <el-alert :title="guideConfig.title" :type="guideConfig.type" :closable="false" show-icon>
        <template #default>
          <div class="rg-guide__content">
            <p class="rg-guide__msg">{{ guideConfig.msg }}</p>
            <el-button type="primary" size="small" @click="handleGuideClick">
              {{ guideConfig.btn }} <i class="ri-arrow-right-line"></i>
            </el-button>
          </div>
        </template>
      </el-alert>
    </div>

    <!-- 环境历史时间线 -->
    <div class="rg-history glass-card">
      <div class="rg-section-header">
        <h3><i class="ri-history-line"></i> 环境历史</h3>
      </div>
      <QuantEmptyState
        v-if="regimeHistory.length === 0"
        type="history"
        title="暂无环境历史数据"
        description="运行分析后查看历史环境变化"
      />
      <template v-else>
        <!-- 环境统计 -->
        <div v-if="regimeStats.length > 0" class="rg-stats-bar">
          <span
            v-for="stat in regimeStats"
            :key="stat.key"
            class="rg-stat-chip"
            :class="stat.class"
          >
            {{ stat.label }} {{ stat.count }}次
          </span>
        </div>
        <el-timeline class="rg-timeline">
          <el-timeline-item
            v-for="(item, idx) in regimeHistory"
            :key="idx"
            :timestamp="formatTime(item.detected_at as string)"
            placement="top"
            :type="regimeTimelineType(item.regime as string) as any"
          >
            <div class="rg-history-item">
              <el-tag :type="regimeTagType(item.regime as string) as any" size="small">
                {{ regimeLabel(item.regime as string) }}
              </el-tag>
              <span class="rg-history-item__detail">
                波动率: {{ formatMetric(item.volatility as number) }} | 趋势:
                {{ formatMetric(item.trend_strength as number) }}
              </span>
            </div>
          </el-timeline-item>
        </el-timeline>
      </template>
    </div>

    <!-- 评分雷达图 -->
    <div class="rg-radar glass-card">
      <div class="rg-section-header">
        <h3><i class="ri-radar-line"></i> 多维评分</h3>
      </div>
      <el-alert
        v-if="radarIsFallback"
        type="warning"
        :closable="false"
        show-icon
        style="margin-bottom: 12px"
      >
        <template #title>数据不足，部分指标使用默认值，请运行更长时间段的分析</template>
      </el-alert>
      <div v-if="radarData" ref="radarChartRef" class="rg-radar-chart"></div>
      <QuantEmptyState
        v-else
        type="no-data"
        title="运行分析后显示评分雷达图"
        icon="ri-radar-line"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  import { quantPageHeaderProps } from '@/views/quant-analysis/page-config'
  const header = quantPageHeaderProps('regime')
  import { watch, computed } from 'vue'
  import { useRouter } from 'vue-router'
  import { useQuantSharedStore } from '@/store/modules/quant-shared'
  import { formatQuantTime } from '../quant-common'
  import PageHeader from '../components/PageHeader.vue'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'
  import { useRegimeDetection } from './composables/useRegimeDetection'
  import { useRegimeStats } from './composables/useRegimeStats'

  defineOptions({ name: 'QuantRegime' })

  const quantSharedStore = useQuantSharedStore()
  const router = useRouter()

  const {
    symbol,
    startDate,
    endDate,
    analyzing,
    currentRegime,
    regimeHistory,
    radarChartRef,
    radarData,
    radarIsFallback,
    querySymbolSuggestions,
    onSymbolSelect,
    runAnalysis,
    detectCurrent
  } = useRegimeDetection()

  const {
    regimeStats,
    regimeLabel,
    regimeClass,
    regimeIcon,
    regimeTagType,
    regimeTimelineType,
    formatMetric
  } = useRegimeStats(regimeHistory)

  const formatTime = formatQuantTime

  /** 下一步引导：根据当前市场状态推荐相关页面 */
  interface GuideConfig {
    title: string
    msg: string
    btn: string
    path: string
    type: 'success' | 'warning' | 'info' | 'error'
  }

  const guideConfig = computed<GuideConfig | null>(() => {
    if (!currentRegime.value) return null
    const regime = String(currentRegime.value.regime || '').toLowerCase()
    const configs: Record<string, GuideConfig> = {
      bull: {
        title: '当前为上涨趋势',
        msg: '可查看策略研究中的趋势跟随策略，利用当前上涨行情',
        btn: '查看策略研究',
        path: '/quant-analysis/strategy',
        type: 'success'
      },
      bear: {
        title: '当前为下跌趋势',
        msg: '建议检查风控规则与告警设置，保护账户安全',
        btn: '查看风控设置',
        path: '/quant-analysis/trading',
        type: 'warning'
      },
      sideways: {
        title: '当前为震荡行情',
        msg: '可查看因子研究中的均值回归因子，震荡行情适合均值回归策略',
        btn: '查看因子研究',
        path: '/quant-analysis/factor',
        type: 'info'
      },
      high_vol: {
        title: '当前波动率较高',
        msg: '建议查看因子稳定性分析，评估策略在高波动下的表现',
        btn: '查看稳定性分析',
        path: '/quant-analysis/factor',
        type: 'warning'
      }
    }
    return configs[regime] || null
  })

  function handleGuideClick(): void {
    if (guideConfig.value) {
      router.push(guideConfig.value.path)
    }
  }

  // 将市场环境状态同步到共享 Store（P1-2 新增）
  watch(currentRegime, (regime) => {
    if (regime) {
      quantSharedStore.currentRegime = {
        regime: String(regime.regime || ''),
        label: regimeLabel(regime.regime as string),
        volatility: Number(regime.volatility || 0),
        trend_strength: Number(regime.trend_strength || 0),
        detected_at: String(regime.detected_at || ''),
        symbol: String(regime.symbol || '')
      }
    }
  })
</script>

<style lang="scss" scoped>
  @use '../quant-common' as *;
  @use '../quant-common-responsive' as *;

  .rg-controls {
    padding: 16px;
  }

  .rg-status {
    padding: 16px;
  }

  .rg-guide {
    padding: 12px 16px;
  }

  .rg-guide__content {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
  }

  .rg-guide__msg {
    margin: 0;
    font-size: 14px;
    line-height: 1.5;
  }

  .rg-section-title {
    display: flex;
    gap: 6px;
    align-items: center;
    margin-bottom: 12px;
    font-size: 15px;
    font-weight: 600;
  }

  .rg-section-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 12px;

    h3 {
      display: flex;
      gap: 6px;
      align-items: center;
      font-size: 15px;
      font-weight: 600;
    }
  }

  .rg-status-grid {
    display: flex;
    flex-wrap: wrap;
    gap: 24px;
    align-items: flex-start;
  }

  .rg-regime-card {
    display: flex;
    flex-direction: column;
    gap: 8px;
    align-items: center;
    justify-content: center;
    width: 140px;
    height: 100px;
    font-size: 16px;
    border-radius: 16px;

    i {
      font-size: 28px;
    }

    &.is-up {
      color: var(--el-color-danger, var(--art-error));
      background: rgba(var(--quant-danger-rgb), 0.12);
      border: 1px solid rgba(var(--quant-danger-rgb), 0.3);
    }

    &.is-down {
      color: var(--el-color-success, var(--art-success));
      background: rgba(var(--quant-success-rgb), 0.12);
      border: 1px solid rgba(var(--quant-success-rgb), 0.3);
    }

    &.is-range {
      color: var(--el-color-warning, var(--art-warning));
      background: rgba(var(--quant-accent-rgb), 0.12);
      border: 1px solid rgb(230 162 60 / 30%);
    }

    &.is-volatile {
      color: var(--el-color-primary, var(--art-primary));
      background: rgba(var(--quant-accent-rgb), 0.12);
      border: 1px solid rgba(var(--quant-accent-rgb), 0.3);
    }
  }

  .rg-detail-items {
    display: grid;
    grid-template-columns: repeat(2, auto);
    gap: 8px 24px;
  }

  .rg-detail-item {
    &__label {
      display: block;
      font-size: 12px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }

    strong {
      font-size: 14px;
    }
  }

  .rg-history {
    padding: 16px;
  }

  .rg-history-item {
    display: flex;
    gap: 12px;
    align-items: center;

    &__detail {
      font-size: 12px;
      color: var(--quant-text-muted, var(--art-gray-700));
    }
  }

  .rg-radar {
    padding: 16px;
  }

  .rg-radar-chart {
    width: 100%;
    height: 320px;
  }

  .rg-timeline {
    max-height: 360px;
    overflow-y: auto;
  }

  .rg-stats-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 12px;
  }

  .rg-stat-chip {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 500;
    background: var(--quant-surface-1);
    border: 1px solid var(--quant-border-soft);
    border-radius: 12px;

    &.is-up {
      color: var(--el-color-danger, var(--art-error));
      border-color: rgba(var(--quant-danger-rgb), 0.3);
    }

    &.is-down {
      color: var(--el-color-success, var(--art-success));
      border-color: rgba(var(--quant-success-rgb), 0.3);
    }

    &.is-range {
      color: var(--el-color-warning, var(--art-warning));
      border-color: rgb(230 162 60 / 30%);
    }

    &.is-volatile {
      color: var(--el-color-primary, var(--art-primary));
      border-color: rgba(var(--quant-accent-rgb), 0.3);
    }
  }
</style>
