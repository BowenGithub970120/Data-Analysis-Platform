<template>
  <div class="sktime-step-content">
    <!-- 顶部筛选 -->
    <div class="art-custom-card">
      <div class="sktime-card-header">
        <h3>🧠 模型目录</h3>
        <div class="step2-controls">
          <el-select v-model="sortKey" size="small" style="width: 110px">
            <el-option label="MAPE" value="mape" />
            <el-option label="RMSE" value="rmse" />
            <el-option label="MAE" value="mae" />
          </el-select>
          <el-button size="small" @click="showModelCatalog = true">
            <el-icon><Search /></el-icon>
            浏览全部
          </el-button>
        </div>
      </div>

      <!-- 推荐模型高亮（仅执行后有评分时显示） -->
      <div v-if="bestRow" class="model-recommend-banner">
        <div class="model-recommend-banner__label">⭐ 系统推荐</div>
        <div class="model-recommend-banner__name">{{ bestRow.model_label }}</div>
        <div class="model-recommend-banner__score">
          {{ formatMetric(bestRow.metrics?.[sortKey]) }}
          <small>{{ sortKey.toUpperCase() }}</small>
        </div>
        <div class="model-recommend-banner__actions">
          <el-button type="primary" size="small" @click="selectAndGo(bestRow.model_key)">
            选中并继续
          </el-button>
          <el-button size="small" plain @click="showModelCatalog = true">查看详情</el-button>
        </div>
      </div>
    </div>

    <!-- 模型网格 -->
    <div class="art-custom-card">
      <div class="sktime-card-header">
        <h3>所有模型（{{ displayModels.length }} 个）{{ hasMetrics ? '' : '· 浏览模式' }}</h3>
        <el-select v-if="hasMetrics" v-model="sortKey" size="small" style="width: 110px">
          <el-option label="MAPE" value="mape" />
          <el-option label="RMSE" value="rmse" />
          <el-option label="MAE" value="mae" />
        </el-select>
      </div>

      <!-- 有 leaderboard 评分数据：平铺排序展示 -->
      <div v-if="hasMetrics" class="model-grid">
        <div
          v-for="(row, idx) in displayModels"
          :key="row.model_key"
          class="model-grid__card"
          :class="{
            'is-selected': selectedModel === row.model_key,
            'is-best': idx === 0
          }"
          @click="selectModel(row.model_key)"
        >
          <div class="model-grid__card-header">
            <div
              class="model-grid__dot"
              :style="{ background: MODEL_COLORS[idx % MODEL_COLORS.length] }"
            />
            <span v-if="idx === 0" class="model-grid__rank">🥇</span>
            <span v-else-if="idx === 1" class="model-grid__rank">🥈</span>
            <span v-else-if="idx === 2" class="model-grid__rank">🥉</span>
            <span v-else class="model-grid__rank">#{{ idx + 1 }}</span>
          </div>

          <div class="model-grid__name">{{ row.model_label }}</div>
          <div class="model-grid__metrics">
            <div v-if="row.metrics?.mape" class="model-grid__metric">
              <span>MAPE</span>
              <strong>{{ formatMetric(row.metrics.mape) }}</strong>
            </div>
            <div v-if="row.metrics?.rmse" class="model-grid__metric">
              <span>RMSE</span>
              <strong>{{ formatMetric(row.metrics.rmse) }}</strong>
            </div>
          </div>

          <div v-if="idx === 0" class="model-grid__badge">最优</div>
        </div>
      </div>

      <!-- 无 leaderboard：按 category 分组展示 -->
      <div v-else-if="groupedModels.length" class="model-groups">
        <div v-for="group in groupedModels" :key="group.category" class="model-group">
          <div class="model-group__title">{{ group.category }}（{{ group.models.length }}）</div>
          <div class="model-grid">
            <div
              v-for="row in group.models"
              :key="row.model_key"
              class="model-grid__card"
              :class="{ 'is-selected': selectedModel === row.model_key }"
              @click="selectModel(row.model_key)"
            >
              <div class="model-grid__name">{{ row.model_label }}</div>
              <div class="model-grid__category-tag">{{ row.category }}</div>
              <div v-if="row.scenario_tags?.length" class="model-grid__tags">
                <span
                  v-for="tag in row.scenario_tags.slice(0, 2)"
                  :key="tag"
                  class="model-grid__tag"
                  >{{ tag }}</span
                >
              </div>
              <div v-if="row.supports_exogenous" class="model-grid__exogenous-badge"
                >支持外生变量</div
              >
            </div>
          </div>
        </div>
      </div>

      <div v-if="!displayModels.length" class="model-grid__empty">
        <p>暂无模型数据</p>
        <small>请先完成第1步数据导入，再执行分析</small>
      </div>
    </div>

    <!-- 步骤导航 -->
    <div class="step-nav">
      <el-button @click="emit('prev')">
        <el-icon><ArrowLeft /></el-icon>
        上一步
      </el-button>
      <el-button type="primary" :disabled="!selectedModel" @click="emit('next')">
        下一步：配置参数
        <el-icon><ArrowRight /></el-icon>
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, ref, onMounted } from 'vue'
  import { Search, ArrowLeft, ArrowRight } from '@element-plus/icons-vue'
  import {
    useMarketSktimeExecutionStore,
    useMarketSktimeModelStore
  } from '@/store/modules/market-sktime'
  import type { SktimeLeaderboardRow } from '@/api/market/market-sktime'

  const _props = defineProps<{ selectedModel: string }>()
  const emit = defineEmits<{
    'update:selectedModel': [key: string]
    prev: []
    next: []
  }>()

  const executionStore = useMarketSktimeExecutionStore()
  const modelStore = useMarketSktimeModelStore()
  const showModelCatalog = ref(false)

  const sortKey = computed({
    get: () => executionStore.leaderboardSortKey,
    set: (v) => {
      executionStore.leaderboardSortKey = v
    }
  })

  /** 合并模型列表：优先 leaderboard（有评分），其次 modelStore.models（无评分但可浏览） */
  const displayModels = computed<SktimeLeaderboardRow[]>(() => {
    if (executionStore.leaderboard.length > 0) {
      const metricKey = sortKey.value
      return [...executionStore.leaderboard].sort((a, b) => {
        const aVal = Number(a.metrics?.[metricKey] ?? Infinity)
        const bVal = Number(b.metrics?.[metricKey] ?? Infinity)
        return aVal - bVal
      })
    }
    // 无 leaderboard 时：从 modelStore.models 构建展示列表
    return modelStore.models.map((m) => ({
      model_key: m.key,
      model_label: m.label,
      metrics: undefined,
      category: m.category,
      scenario_tags: m.scenario_tags,
      supports_exogenous: m.supports_exogenous
    }))
  })

  /** 是否有 leaderboard 评分数据 */
  const hasMetrics = computed(() => executionStore.leaderboard.length > 0)

  /** 按 category 分组（仅无 leaderboard 时使用） */
  const groupedModels = computed(() => {
    if (hasMetrics.value) return []
    const groups = new Map<string, SktimeLeaderboardRow[]>()
    for (const model of displayModels.value) {
      const cat = model.category || '其他'
      const list = groups.get(cat) || []
      list.push(model)
      groups.set(cat, list)
    }
    return Array.from(groups.entries()).map(([category, models]) => ({ category, models }))
  })

  const bestRow = computed<SktimeLeaderboardRow | null>(() =>
    hasMetrics.value ? (displayModels.value[0] ?? null) : null
  )

  const selectModel = (key: string) => {
    emit('update:selectedModel', key)
    modelStore.selectedModel = key
  }

  const selectAndGo = (key: string) => {
    selectModel(key)
    emit('next')
  }

  const formatMetric = (val: number | string | null | undefined) => {
    if (val == null) return '—'
    const n = Number(val)
    if (isNaN(n)) return String(val)
    return n < 1 ? n.toFixed(4) : n.toFixed(2)
  }

  // 首次进入时确保 models 已加载
  onMounted(() => {
    if (modelStore.models.length === 0) {
      modelStore.loadOverview()
    }
  })

  const MODEL_COLORS = [
    'var(--art-primary)',
    'var(--art-warning)',
    '#43d9ad',
    'var(--art-error)',
    '#845ef7',
    '#20c997',
    'var(--art-error)',
    '#748ffc',
    '#fab005',
    '#1868ca',
    '#c7253e',
    '#47a1ad'
  ]
</script>

<style scoped lang="scss">
  @use '../Steps/shared' as *;

  .step2-controls {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  .model-recommend-banner {
    display: flex;
    gap: 16px;
    align-items: center;
    padding: 16px;
    margin-top: 8px;
    background: linear-gradient(
      135deg,
      color-mix(in srgb, var(--el-color-primary) 10%, transparent),
      color-mix(in srgb, var(--el-color-primary) 4%, transparent)
    );
    border: 1px solid color-mix(in srgb, var(--el-color-primary) 20%, var(--el-border-color));
    border-radius: var(--radius-lg);

    &__label {
      font-size: 11px;
      font-weight: 600;
      color: var(--el-color-warning);
      letter-spacing: 0.06em;
      white-space: nowrap;
    }

    &__name {
      flex: 1;
      font-size: 16px;
      font-weight: 700;
      color: var(--el-text-color-primary);
    }

    &__score {
      font-size: 22px;
      font-weight: 800;
      font-variant-numeric: tabular-nums;
      color: var(--el-color-primary);

      small {
        margin-left: 2px;
        font-size: 11px;
        color: var(--el-text-color-placeholder);
      }
    }

    &__actions {
      display: flex;
      flex-shrink: 0;
      gap: 6px;
    }
  }

  .model-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
    gap: 12px;

    &__card {
      position: relative;
      padding: 14px;
      cursor: pointer;
      background: var(--el-bg-color);
      border: 1px solid var(--el-border-color-light);
      border-radius: 12px;
      transition: all 0.15s ease;

      &:hover {
        background: var(--el-fill-color-light);
        border-color: var(--el-border-color);
      }

      &.is-selected {
        background: color-mix(in srgb, var(--el-color-primary) 6%, transparent);
        border-color: var(--el-color-primary);
      }

      &.is-best {
        background: color-mix(in srgb, var(--el-color-primary) 4%, var(--el-bg-color));
        border-color: color-mix(in srgb, var(--el-color-primary) 30%, var(--el-border-color-light));
      }
    }

    &__card-header {
      display: flex;
      gap: 6px;
      align-items: center;
      margin-bottom: 8px;
    }

    &__dot {
      flex-shrink: 0;
      width: 8px;
      height: 8px;
      border-radius: 50%;
    }

    &__rank {
      font-size: 11px;
      color: var(--el-text-color-placeholder);
    }

    &__name {
      margin-bottom: 6px;
      overflow: hidden;
      font-size: 13px;
      font-weight: 600;
      color: var(--el-text-color-primary);
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    &__metrics {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }

    &__metric {
      display: flex;
      flex-direction: column;
      gap: 1px;

      span {
        font-size: 10px;
        color: var(--el-text-color-placeholder);
      }

      strong {
        font-size: 12px;
        font-weight: 700;
        font-variant-numeric: tabular-nums;
        color: var(--el-text-color-primary);
      }
    }

    &__time {
      margin-top: 4px;
      font-size: 11px;
      color: var(--el-text-color-placeholder);
    }

    &__badge {
      position: absolute;
      top: 8px;
      right: 8px;
      padding: 2px 6px;
      font-size: 10px;
      font-weight: 600;
      color: white;
      background: var(--el-color-primary);
      border-radius: 6px;
    }

    &__empty {
      grid-column: 1 / -1;
      padding: 32px;
      color: var(--el-text-color-placeholder);
      text-align: center;

      p {
        margin: 0 0 4px;
      }

      small {
        font-size: 11px;
      }
    }
  }

  .step-nav {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .model-groups {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .model-group {
    &__title {
      margin-bottom: 8px;
      font-size: 12px;
      font-weight: 600;
      color: var(--el-text-color-secondary);
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
  }

  .model-grid__category-tag {
    margin-top: 4px;
    font-size: 11px;
    color: var(--el-text-color-placeholder);
  }

  .model-grid__tags {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    margin-top: 6px;
  }

  .model-grid__tag {
    padding: 1px 6px;
    font-size: 10px;
    color: var(--el-text-color-secondary);
    background: var(--el-fill-color);
    border-radius: 4px;
  }

  .model-grid__exogenous-badge {
    display: inline-block;
    padding: 2px 8px;
    margin-top: 6px;
    font-size: 10px;
    color: var(--el-color-primary);
    background: color-mix(in srgb, var(--el-color-primary) 8%, transparent);
    border-radius: 6px;
  }
</style>
