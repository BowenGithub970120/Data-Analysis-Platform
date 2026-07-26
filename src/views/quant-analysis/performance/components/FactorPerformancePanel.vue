<template>
  <div class="pf-factor-panel">
    <!-- 工具栏 -->
    <div class="pf-factor-panel__toolbar">
      <el-select
        v-model="selectedPeriod"
        size="small"
        style="width: 140px"
        @change="handlePeriodChange"
      >
        <el-option label="近 1 年" value="1y" />
        <el-option label="近 3 年" value="3y" />
        <el-option label="近 5 年" value="5y" />
        <el-option label="全部" value="all" />
      </el-select>
      <button class="quant-btn-primary" :disabled="loading" @click="handleRefresh">
        <i class="ri-refresh-line"></i>
        <span>刷新</span>
      </button>
    </div>

    <!-- 因子表现表格 -->
    <div v-if="factors.length > 0" class="pf-factor-panel__table-wrap">
      <el-table
        :data="sortedFactors"
        stripe
        size="small"
        :border="false"
        class="pf-factor-table"
        :default-sort="{ prop: 'icir', order: 'descending' }"
        @sort-change="handleSortChange"
      >
        <el-table-column
          prop="factorName"
          label="因子名称"
          min-width="160"
          sortable="custom"
        />
        <el-table-column
          prop="icMean"
          label="IC 均值"
          min-width="100"
          align="right"
          sortable="custom"
        >
          <template #default="{ row }">
            <span :class="row.icMean >= 0 ? 'up' : 'down'">
              {{ row.icMean.toFixed(4) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column
          prop="icStd"
          label="IC 标准差"
          min-width="100"
          align="right"
          sortable="custom"
        >
          <template #default="{ row }">
            {{ row.icStd.toFixed(4) }}
          </template>
        </el-table-column>
        <el-table-column
          prop="icir"
          label="ICIR"
          min-width="90"
          align="right"
          sortable="custom"
        >
          <template #default="{ row }">
            <span :class="row.icir >= 0 ? 'up' : 'down'">
              {{ row.icir.toFixed(2) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column
          prop="rankIcMean"
          label="Rank IC"
          min-width="100"
          align="right"
          sortable="custom"
        >
          <template #default="{ row }">
            <span :class="row.rankIcMean >= 0 ? 'up' : 'down'">
              {{ row.rankIcMean.toFixed(4) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column
          prop="cumulativeReturn"
          label="累计收益"
          min-width="100"
          align="right"
          sortable="custom"
        >
          <template #default="{ row }">
            <span :class="row.cumulativeReturn >= 0 ? 'up' : 'down'">
              {{ formatPercent(row.cumulativeReturn) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column
          prop="period"
          label="周期"
          min-width="80"
          align="center"
        />
      </el-table>
    </div>

    <!-- 空状态 -->
    <div v-if="factors.length === 0 && !loading" class="pf-factor-panel__empty">
      <i class="ri-bar-chart-2-line"></i>
      <p>暂无因子表现数据，点击"刷新"加载</p>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import type { FactorPerformance } from '../types'

  defineOptions({ name: 'FactorPerformancePanel' })

  const props = defineProps<{
    factors: FactorPerformance[]
    loading: boolean
  }>()

  const emit = defineEmits<{
    refresh: [period: string]
  }>()

  /** 当前选中的周期 */
  const selectedPeriod = ref<string>('1y')

  /** 当前排序字段与方向 */
  const sortState = ref<{ prop: string; order: 'ascending' | 'descending' }>({
    prop: 'icir',
    order: 'descending',
  })

  /** 排序后的因子列表 */
  const sortedFactors = computed(() => {
    const list = [...props.factors]
    const { prop, order } = sortState.value
    if (!prop) return list

    return list.sort((a, b) => {
      const aVal = (a as unknown as Record<string, unknown>)[prop] as number
      const bVal = (b as unknown as Record<string, unknown>)[prop] as number
      if (typeof aVal !== 'number' || typeof bVal !== 'number') return 0
      return order === 'ascending' ? aVal - bVal : bVal - aVal
    })
  })

  /** 格式化百分比 */
  function formatPercent(value: number): string {
    return `${(value * 100).toFixed(2)}%`
  }

  /** 周期切换 */
  function handlePeriodChange(): void {
    emit('refresh', selectedPeriod.value)
  }

  /** 刷新 */
  function handleRefresh(): void {
    emit('refresh', selectedPeriod.value)
  }

  /** 排序变化 */
  function handleSortChange(sort: { prop: string | null; order: 'ascending' | 'descending' | null }): void {
    if (sort.prop && sort.order) {
      sortState.value = { prop: sort.prop, order: sort.order }
    }
  }
</script>

<style lang="scss" scoped>
  @use '../../quant-common';

  .pf-factor-panel {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  /* ── 工具栏 ── */
  .pf-factor-panel__toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
  }

  /* ── 表格容器 ── */
  .pf-factor-panel__table-wrap {
    overflow-x: auto;
  }

  .pf-factor-table {
    font-size: 13px;

    :deep(.el-table__header th) {
      font-size: 11px;
      font-weight: 600;
      color: var(--text-secondary);
      text-transform: uppercase;
      letter-spacing: 0.03em;
      background: transparent;
      border-bottom: 1px solid var(--art-card-border);
    }

    :deep(.el-table__body td) {
      font-family: 'JetBrains Mono', 'Fira Code', monospace;
      font-size: 13px;
      font-variant-numeric: tabular-nums;
      color: var(--text-primary);
      border-bottom: 1px solid var(--art-card-border);
    }

    :deep(.el-table__body tr:hover > td) {
      background: var(--art-hover-color);
    }
  }

  /* ── 空状态 ── */
  .pf-factor-panel__empty {
    display: flex;
    flex-direction: column;
    gap: 12px;
    align-items: center;
    justify-content: center;
    padding: 48px 20px;
    color: var(--text-muted);
    text-align: center;

    i {
      font-size: 48px;
      color: var(--art-gray-400);
    }

    p {
      margin: 0;
      font-size: 14px;
      line-height: 1.6;
    }
  }
</style>
