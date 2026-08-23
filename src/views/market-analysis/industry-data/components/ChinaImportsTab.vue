<template>
  <div class="china-imports-tab">
    <!-- 错误状态 -->
    <ElAlert
      v-if="error"
      type="error"
      :title="error"
      show-icon
      closable
      class="mb-4"
      @close="error = undefined"
    />

    <!-- 内容区域 -->
    <div class="tab-content-grid">
      <!-- D1: 月度进口量价双Y轴折线图 -->
      <ChartTableCard
        title="海关月度进口量价走势"
        :option="chartOption"
        :loading="loading"
        :error="error"
        height="380px"
        @retry="fetchData"
      />

      <!-- D2: 来源国占比饼图 -->
      <ChartTableCard
        title="进口来源国占比"
        :option="pieOption"
        :loading="loading"
        :error="error"
        height="380px"
        @retry="fetchData"
      />
    </div>

    <!-- D3: 数据表格 -->
    <div class="table-section mt-5">
      <div class="table-section__header">
        <h3 class="table-section__title">月度进口明细</h3>
        <ElTag v-if="tableData.length" size="small" type="info">
          共 {{ tableData.length }} 条
        </ElTag>
      </div>
      <ElTable
        v-if="tableData.length"
        v-loading="loading"
        :data="tableData"
        stripe
        border
        size="small"
        max-height="420"
      >
        <ElTableColumn prop="date" label="日期" width="120" align="center" sortable />
        <ElTableColumn
          prop="import_volume"
          label="进口量(吨)"
          min-width="140"
          align="right"
          sortable
        >
          <template #default="{ row }">
            {{ formatNumber(row.import_volume) }}
          </template>
        </ElTableColumn>
        <ElTableColumn
          prop="import_value"
          label="进口额(万美元)"
          min-width="140"
          align="right"
          sortable
        >
          <template #default="{ row }">
            {{ formatNumber(row.import_value) }}
          </template>
        </ElTableColumn>
        <ElTableColumn
          prop="avg_price"
          label="均价(美元/吨)"
          min-width="130"
          align="right"
          sortable
        >
          <template #default="{ row }">
            {{ formatNumber(row.avg_price) }}
          </template>
        </ElTableColumn>
      </ElTable>
      <div v-else-if="!loading" class="empty-state">暂无数据</div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { onMounted } from 'vue'
  // PR-3 (A5): 直接 import _shared/ChartTableCard，跳过 compat 壳
  import ChartTableCard from '@/views/market-analysis/_shared/ChartTableCard.vue'
  import { useChinaImports } from '../composables/useChinaImports'

  defineOptions({ name: 'ChinaImportsTab' })

  const { loading, error, chartOption, pieOption, tableData, fetchData } = useChinaImports()

  /** 数字格式化 */
  function formatNumber(val: unknown): string {
    if (val === null || val === undefined) return '-'
    const num = Number(val)
    if (isNaN(num)) return '-'
    return num.toLocaleString('zh-CN', {
      minimumFractionDigits: num % 1 === 0 ? 0 : 2,
      maximumFractionDigits: 2
    })
  }

  onMounted(() => {
    fetchData()
  })
</script>

<style scoped lang="scss">
  .china-imports-tab {
    display: flex;
    flex-direction: column;
    flex: 1;
    min-height: 0;
    overflow-y: auto;
  }

  .tab-content-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;

    @media (max-width: 1023px) {
      grid-template-columns: 1fr;
    }
  }

  .table-section {
    display: flex;
    flex-direction: column;
    gap: 12px;
    flex-shrink: 0;

    &__header {
      display: flex;
      align-items: center;
      gap: 10px;
    }

    &__title {
      margin: 0;
      font-size: 15px;
      font-weight: 600;
      color: var(--text-primary);
    }
  }

  .empty-state {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 120px;
    font-size: 14px;
    color: var(--text-muted);
  }
</style>
