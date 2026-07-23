<!--
  AmsLmrSection — AMS LMR 活牛与盒装牛肉价格 Section

  通过 el-tabs 切换"活牛价格"和"盒装牛肉"两个视图。
  数据从父组件通过 usaExtended.amsLmrCattlePrices / amsLmrBoxedBeef 传入，
  由父 Composite 负责拉取 API 和提取数据。
-->
<template>
  <div class="ams-lmr-section glass-card">
    <!-- 加载态 -->
    <div v-if="loading" class="section-loading">
      <el-skeleton :rows="6" animated />
    </div>

    <!-- 错误态 -->
    <div v-else-if="error" class="section-error">
      <el-alert :title="error" type="error" show-icon :closable="false" />
    </div>

    <!-- 空态 -->
    <div v-else-if="!hasCattlePrices && !hasBoxedBeef" class="section-empty">
      <span class="empty-text">暂无 AMS LMR 数据</span>
    </div>

    <!-- 数据态 -->
    <template v-else>
      <div class="section-header">
        <span class="section-title">AMS LMR 市场报告</span>
        <span class="section-source">USDA AMS Livestock Mandatory Reporting</span>
      </div>

      <el-tabs v-model="activeTab" class="ams-tabs">
        <!-- 活牛价格 Tab -->
        <el-tab-pane label="活牛价格" name="cattle">
          <div v-if="!hasCattlePrices" class="tab-empty">
            <span class="empty-text">暂无活牛价格数据</span>
          </div>
          <div v-else class="tab-table-wrapper">
            <el-table
              :data="paginatedCattlePrices"
              stripe
              size="small"
              max-height="400"
              class="ams-table"
            >
              <el-table-column prop="date" label="日期" width="110" sortable />
              <el-table-column prop="quality_grade" label="质量等级" width="100" />
              <el-table-column prop="weight_range" label="体重范围" min-width="120" />
              <el-table-column prop="trade_type" label="交易类型" width="110" />
              <el-table-column prop="price_type" label="价格类型" width="110" />
              <el-table-column prop="avg_price_cwt" label="均价($/cwt)" width="120" sortable>
                <template #default="{ row }">
                  <span class="price-cell">${{ row.avg_price_cwt.toFixed(2) }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="avg_dress_pct" label="屠宰率(%)" width="100" sortable>
                <template #default="{ row }"> {{ row.avg_dress_pct.toFixed(1) }}% </template>
              </el-table-column>
              <el-table-column prop="head_count" label="头数" width="100" sortable>
                <template #default="{ row }">
                  {{ row.head_count.toLocaleString() }}
                </template>
              </el-table-column>
              <el-table-column prop="region" label="地区" width="100" />
            </el-table>
            <div class="tab-summary"> 共 {{ cattlePrices.length }} 条记录 </div>
          </div>
        </el-tab-pane>

        <!-- 盒装牛肉 Tab -->
        <el-tab-pane label="盒装牛肉" name="boxed">
          <div v-if="!hasBoxedBeef" class="tab-empty">
            <span class="empty-text">暂无盒装牛肉数据</span>
          </div>
          <div v-else class="tab-table-wrapper">
            <el-table
              :data="paginatedBoxedBeef"
              stripe
              size="small"
              max-height="400"
              class="ams-table"
            >
              <el-table-column prop="date" label="日期" width="110" sortable />
              <el-table-column prop="quality_grade" label="质量等级" width="100" />
              <el-table-column prop="cut_type" label="切割类型" min-width="140" />
              <el-table-column prop="load_count" label="装运量" width="100" sortable>
                <template #default="{ row }">
                  {{ row.load_count.toLocaleString() }}
                </template>
              </el-table-column>
              <el-table-column prop="avg_price_cwt" label="均价($/cwt)" width="120" sortable>
                <template #default="{ row }">
                  <span class="price-cell">${{ row.avg_price_cwt.toFixed(2) }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="change_prev_week" label="周环比" width="100" sortable>
                <template #default="{ row }">
                  <span :class="changeClass(row.change_prev_week)">
                    {{ formatChange(row.change_prev_week) }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column prop="change_prev_year" label="同比" width="100" sortable>
                <template #default="{ row }">
                  <span :class="changeClass(row.change_prev_year)">
                    {{ formatChange(row.change_prev_year) }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column prop="region" label="地区" width="100" />
            </el-table>
            <div class="tab-summary"> 共 {{ boxedBeef.length }} 条记录 </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { computed, ref } from 'vue'
  import type { AmsLmrCattlePricePoint, AmsLmrBoxedBeefPoint } from '@/types/cattle-global'

  defineOptions({ name: 'AmsLmrSection' })

  const props = defineProps<{
    cattlePrices?: AmsLmrCattlePricePoint[] | null
    boxedBeef?: AmsLmrBoxedBeefPoint[] | null
    loading?: boolean
    error?: string | null
  }>()

  const activeTab = ref('cattle')

  const hasCattlePrices = computed(() => {
    return props.cattlePrices && props.cattlePrices.length > 0
  })

  const hasBoxedBeef = computed(() => {
    return props.boxedBeef && props.boxedBeef.length > 0
  })

  /** 活牛价格数据（按日期降序） */
  const cattlePrices = computed(() => {
    if (!props.cattlePrices) return []
    return [...props.cattlePrices].sort((a, b) => b.date.localeCompare(a.date))
  })

  /** 盒装牛肉数据（按日期降序） */
  const boxedBeef = computed(() => {
    if (!props.boxedBeef) return []
    return [...props.boxedBeef].sort((a, b) => b.date.localeCompare(a.date))
  })

  /** 前端分页：活牛价格（最多展示 200 条，避免表格卡顿） */
  const paginatedCattlePrices = computed(() => {
    return cattlePrices.value.slice(0, 200)
  })

  /** 前端分页：盒装牛肉（最多展示 200 条） */
  const paginatedBoxedBeef = computed(() => {
    return boxedBeef.value.slice(0, 200)
  })

  /** 格式化环比/同比变化值 */
  function formatChange(value: number): string {
    if (value == null || isNaN(value)) return '-'
    const sign = value > 0 ? '+' : ''
    return `${sign}${value.toFixed(2)}`
  }

  /** 根据变化值返回 CSS class */
  function changeClass(value: number): string {
    if (value == null || isNaN(value)) return 'change-neutral'
    if (value > 0) return 'change-up'
    if (value < 0) return 'change-down'
    return 'change-neutral'
  }
</script>

<style scoped lang="scss">
  .ams-lmr-section {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 16px;
  }

  .section-loading,
  .section-error,
  .section-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 200px;
    padding: 24px;
  }

  .section-error {
    flex-direction: column;
    gap: 12px;
  }

  .section-header {
    display: flex;
    gap: 12px;
    align-items: baseline;
  }

  .section-title {
    font-size: 15px;
    font-weight: 600;
    color: var(--text-primary, #323251);
  }

  .section-source {
    font-size: 12px;
    color: var(--text-secondary, #7987a1);
  }

  .empty-text {
    font-size: 14px;
    color: var(--text-muted, #999);
  }

  .ams-tabs {
    :deep(.el-tabs__header) {
      margin-bottom: 8px;
    }

    :deep(.el-tabs__item) {
      font-size: 13px;
    }
  }

  .tab-empty {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 120px;
    padding: 24px;
  }

  .tab-table-wrapper {
    overflow-x: auto;
  }

  .ams-table {
    font-size: 12px;

    :deep(.el-table__header th) {
      font-weight: 600;
      color: var(--text-primary, #323251);
      background-color: var(--art-bg-secondary, #f5f7fa);
    }

    :deep(.el-table__body td) {
      color: var(--text-primary, #323251);
    }
  }

  .tab-summary {
    margin-top: 8px;
    font-size: 12px;
    color: var(--text-secondary, #7987a1);
    text-align: right;
  }

  .price-cell {
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }

  .change-up {
    font-weight: 600;
    color: #f56c6c;
  }

  .change-down {
    font-weight: 600;
    color: #67c23a;
  }

  .change-neutral {
    color: var(--text-secondary, #7987a1);
  }
</style>
