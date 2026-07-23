<template>
  <div class="sktime-step-content">
    <!-- 数据源信息卡片 -->
    <div class="art-custom-card">
      <div class="sktime-card-header">
        <h3>📊 数据源选择</h3>
        <el-button
          v-auth="'market-analysis:sktime:import'"
          type="primary"
          plain
          size="small"
          @click="showDataInput = true"
        >
          <el-icon><Setting /></el-icon>
          配置数据
        </el-button>
      </div>

      <div class="step1-source-summary">
        <div class="source-pill">
          <span class="source-pill__label">数据源</span>
          <strong>{{ dataSourceLabel }}</strong>
        </div>
        <div class="source-pill">
          <span class="source-pill__label">频率</span>
          <strong>{{ dataStore.frequency || '—' }}</strong>
        </div>
        <div class="source-pill">
          <span class="source-pill__label">时间范围</span>
          <strong>{{ timeRange }}</strong>
        </div>
      </div>
    </div>

    <!-- 数据健康检查卡片 -->
    <div class="art-custom-card">
      <div class="sktime-card-header">
        <h3>🔍 数据健康检查</h3>
      </div>
      <div class="sktime-data-preview__stats">
        <div class="sktime-data-preview__stat" :class="sampleClass">
          <span>样本量</span>
          <strong>{{ dataStore.rawRows.length || 0 }}</strong>
        </div>
        <div class="sktime-data-preview__stat" :class="missingClass">
          <span>缺失值</span>
          <strong>{{ dataQuality.missing }}</strong>
        </div>
        <div class="sktime-data-preview__stat" :class="duplicateClass">
          <span>重复时间戳</span>
          <strong>{{ dataQuality.duplicates }}</strong>
        </div>
        <div class="sktime-data-preview__stat" :class="outlierClass">
          <span>异常值</span>
          <strong>{{ dataQuality.outliers }}</strong>
        </div>
      </div>

      <!-- 有数据时：数据预览表格 -->
      <div v-if="previewRows.length" class="sktime-data-preview">
        <div class="sktime-data-preview__label">数据预览（前 20 条）</div>
        <div class="sktime-data-preview__table">
          <table>
            <thead>
              <tr>
                <th>时间戳</th>
                <th>数值</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, i) in previewRows" :key="i">
                <td>{{ row.timestamp }}</td>
                <td>{{ row.value }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- 无数据时：引导性空状态 -->
      <div v-else class="step1-empty-state">
        <div class="step1-empty-state__illustration">
          <svg
            width="80"
            height="80"
            viewBox="0 0 80 80"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
          >
            <rect
              x="8"
              y="24"
              width="64"
              height="44"
              rx="6"
              stroke="currentColor"
              stroke-width="2"
              stroke-dasharray="4 3"
            />
            <path
              d="M8 36 L24 28 L36 40 L48 32 L60 42 L72 34"
              stroke="var(--el-color-primary)"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
            <circle cx="24" cy="28" r="3" fill="var(--el-color-primary)" />
            <circle cx="36" cy="40" r="3" fill="var(--el-color-primary)" />
            <circle cx="48" cy="32" r="3" fill="var(--el-color-primary)" />
            <circle cx="60" cy="42" r="3" fill="var(--el-color-primary)" />
            <circle cx="72" cy="34" r="3" fill="var(--el-color-primary)" />
            <path
              d="M56 14 L60 10 L64 14"
              stroke="currentColor"
              stroke-width="2"
              stroke-linecap="round"
              stroke-linejoin="round"
            />
            <path d="M60 10 L60 24" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
          </svg>
        </div>
        <h4 class="step1-empty-state__title">时间序列数据</h4>
        <p class="step1-empty-state__desc">导入 CSV 或拉取市场数据开始分析</p>

        <div class="step1-empty-state__actions">
          <button class="step-action-btn" @click="showDataInput = true">
            <el-icon><Upload /></el-icon>
            导入 CSV
          </button>
          <button class="step-action-btn" @click="showDataInput = true">
            <el-icon><Connection /></el-icon>
            拉取市场数据
          </button>
        </div>
      </div>
    </div>

    <!-- 步骤导航 -->
    <div class="step-nav">
      <button class="step-hero-btn" @click="onQuickDemo">
        <el-icon><Lightning /></el-icon>
        快速体验
      </button>
      <el-button type="primary" :disabled="!hasData" @click="emit('next')">
        下一步：选择模型
        <el-icon><ArrowRight /></el-icon>
      </el-button>
    </div>

    <!-- 数据导入弹窗 -->
    <DataInputDialog v-model="showDataInput" />
  </div>
</template>

<script setup lang="ts">
  import { computed, ref } from 'vue'
  import {
    Setting,
    Upload,
    Connection,
    DataAnalysis,
    ArrowRight,
    Lightning
  } from '@element-plus/icons-vue'
  import { ElMessage } from '@/utils/element'
  import {
    useMarketSktimeDataStore,
    useMarketSktimeExecutionStore
  } from '@/store/modules/market-sktime'
  import { DEMO_ROWS } from './demo'
  import DataInputDialog from './DataInputDialog.vue'

  const emit = defineEmits<{ next: []; 'quick-demo': [] }>()

  const dataStore = useMarketSktimeDataStore()
  const executionStore = useMarketSktimeExecutionStore()
  const showDataInput = ref(false)

  const hasData = computed(() => dataStore.rawRows.length > 0)

  const dataSourceLabel = computed(() => {
    const src = dataStore.marketSource
    const map: Record<string, string> = {
      demo: '演示数据',
      market: '市场数据',
      project: '项目数据',
      csv: 'CSV 导入'
    }
    return map[src] ?? src ?? '未设置'
  })

  const timeRange = computed(() => {
    if (!dataStore.rawRows.length) return '—'
    const first = dataStore.rawRows[0]?.timestamp
    const last = dataStore.rawRows[dataStore.rawRows.length - 1]?.timestamp
    return first && last ? `${first} ~ ${last}` : '—'
  })

  const previewRows = computed(() => dataStore.rawRows.slice(0, 20))

  const dataQuality = computed(() => {
    const rows = dataStore.rawRows
    const missing = rows.filter((r) => r.value == null).length
    const timestamps = rows.map((r) => r.timestamp)
    const unique = new Set(timestamps)
    const duplicates = timestamps.length - unique.size
    const values = rows.map((r) => r.value).filter((v) => v != null)
    let outliers = 0
    if (values.length > 3) {
      const mean = values.reduce((s, v) => s + v, 0) / values.length
      const std = Math.sqrt(values.reduce((s, v) => s + (v - mean) ** 2, 0) / values.length)
      if (std > 0) outliers = values.filter((v) => Math.abs(v - mean) > 3 * std).length
    }
    return { missing, duplicates, outliers }
  })

  const sampleClass = computed(() => {
    if (dataStore.rawRows.length >= 50) return 'is-good'
    if (dataStore.rawRows.length >= 20) return 'is-warn'
    return 'is-bad'
  })
  const missingClass = computed(() => {
    const r = dataQuality.value.missing / Math.max(dataStore.rawRows.length, 1)
    if (r < 0.01) return 'is-good'
    if (r < 0.1) return 'is-warn'
    return 'is-bad'
  })
  const duplicateClass = computed(() => (dataQuality.value.duplicates > 0 ? 'is-warn' : 'is-good'))
  const outlierClass = computed(() => (dataQuality.value.outliers > 0 ? 'is-bad' : 'is-good'))

  const loadDemo = () => {
    dataStore.clearProjectSeriesBundle()
    executionStore.exogenousText = ''
    executionStore.futureExogenousText = ''
    dataStore.importRows(DEMO_ROWS)
    ElMessage.success('演示数据已加载')
  }

  // 一键演示：加载数据 + 跳步到执行页
  const onQuickDemo = () => {
    loadDemo()
    emit('quick-demo')
  }
</script>

<style scoped lang="scss">
  @use '../Steps/shared' as *;

  // Hero CTA — 导航栏内紧凑版
  .step-hero-btn {
    display: inline-flex;
    gap: 6px;
    align-items: center;
    padding: 8px 18px;
    font-size: 13px;
    font-weight: 600;
    color: var(--el-color-primary);
    white-space: nowrap;
    cursor: pointer;
    background: color-mix(in srgb, var(--el-color-primary) 10%, transparent);
    border: 1.5px solid color-mix(in srgb, var(--el-color-primary) 40%, transparent);
    border-radius: 8px;
    transition: all 0.2s;

    &:hover {
      background: color-mix(in srgb, var(--el-color-primary) 18%, transparent);
      border-color: var(--el-color-primary);
      transform: translateY(-1px);
    }

    &:active {
      transform: translateY(0);
    }
  }

  .step1-source-summary {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 16px;
  }

  .source-pill {
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: 2px;
    min-width: 100px;
    padding: 8px 14px;
    background: var(--el-fill-color-light);
    border-radius: 8px;

    &__label {
      font-size: 10px;
      color: var(--el-text-color-placeholder);
      letter-spacing: 0.06em;
    }

    strong {
      font-size: 13px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }
  }

  // 引导性空状态
  .step1-empty-state {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 40px 24px;
    text-align: center;
    background: var(--el-fill-color-lighter);
    border: 1.5px dashed var(--el-border-color);
    border-radius: 16px;
    transition:
      border-color 0.2s,
      background 0.2s;

    &:hover {
      background: color-mix(in srgb, var(--el-color-primary) 3%, var(--el-fill-color-lighter));
      border-color: var(--el-color-primary-light-5);
    }

    &__illustration {
      margin-bottom: 16px;
      color: var(--el-text-color-placeholder);
      opacity: 0.7;
    }

    &__title {
      margin: 0 0 6px;
      font-size: 16px;
      font-weight: 600;
      color: var(--el-text-color-primary);
    }

    &__desc {
      margin: 0 0 12px;
      font-size: 13px;
      color: var(--el-text-color-secondary);
    }

    &__hint {
      margin-bottom: 16px;
      font-size: 11px;
      color: var(--el-text-color-placeholder);
    }

    &__actions {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      justify-content: center;
      width: 100%;
      max-width: 480px;
    }
  }

  .step-action-btn {
    display: flex;
    flex: 1;
    gap: 6px;
    align-items: center;
    justify-content: center;
    min-width: 120px;
    padding: 10px 16px;
    font-size: 13px;
    color: var(--el-text-color-secondary);
    cursor: pointer;
    background: var(--el-fill-color-light);
    border: 1px solid var(--el-border-color-light);
    border-radius: var(--radius-lg);
    transition: all 0.15s;

    &:hover {
      color: var(--el-color-primary);
      background: color-mix(in srgb, var(--el-color-primary) 6%, transparent);
      border-color: var(--el-color-primary-light-5);
    }

    &--accent {
      font-weight: 500;
      color: var(--el-color-primary);
      background: color-mix(in srgb, var(--el-color-primary) 8%, transparent);
      border-color: var(--el-color-primary-light-5);

      &:hover {
        background: color-mix(in srgb, var(--el-color-primary) 15%, transparent);
        box-shadow: 0 2px 8px color-mix(in srgb, var(--el-color-primary) 20%, transparent);
      }
    }
  }

  .step-nav {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 4px 0;
  }
</style>
