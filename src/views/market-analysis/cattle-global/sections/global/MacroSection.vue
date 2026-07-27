<!--
  MacroSection — 宏观经济 Section (Global Dashboard)
  
  仅渲染 FAS 牛肉贸易流 (fas_gats_beef_trade) 表格。
  (世界银行大宗商品价格 & IMF GDP 图表已于 2026-07-27 移除)
  
  本组件自包含数据获取，不依赖父级传 data prop。
-->
<template>
  <div class="macro-section-content" style="display: contents">
    <!-- 加载态 -->
    <div v-if="loading" class="section-loading">
      <el-skeleton :rows="3" animated />
    </div>

    <!-- 错误态/空态：不渲染任何 DOM -->

    <!-- 数据态 -->
    <template v-else>
      <!-- FAS 牛肉贸易流 — 表格 -->
      <div v-if="fasGatsRows.length > 0" class="macro-table-card glass-card">
        <div class="macro-table-header">
          <span class="macro-table-title">FAS 牛肉贸易流向</span>
          <span class="macro-table-meta">年度 · FAS GATS · USD</span>
        </div>
        <el-table :data="fasGatsRows" size="small" max-height="360" stripe>
          <el-table-column prop="year" label="年份" width="80" sortable />
          <el-table-column prop="reporter_name" label="出口国" width="120" />
          <el-table-column prop="partner_name" label="进口国" width="120" />
          <el-table-column prop="hs_desc" label="HS 描述" width="140" />
          <el-table-column prop="value_usd" label="金额 (USD)" width="140" sortable>
            <template #default="{ row }">
              {{ formatUsd(row.value_usd) }}
            </template>
          </el-table-column>
          <el-table-column prop="quantity_kg" label="数量 (kg)" width="140" sortable>
            <template #default="{ row }">
              {{ formatKg(row.quantity_kg) }}
            </template>
          </el-table-column>
        </el-table>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { ref, computed, onMounted } from 'vue'
  import { getTableData } from '@/api/market/cattle-global'
  import { rowsToRecords } from '@/utils/cattle-global/helpers'
  import { extractFasGatsBeefTrade } from '@/utils/cattle-global/macro-aggregator'
  import type { MacroFasGatsItem } from '@/types/cattle-global/macro'

  defineOptions({ name: 'MacroSection' })

  // ── 数据加载 ──

  const loading = ref(false)
  const error = ref<string | null>(null)
  const fasGatsData = ref<MacroFasGatsItem[]>([])

  async function loadData() {
    loading.value = true
    error.value = null
    try {
      const fasRes = await getTableData('fas_gats', 'fas_gats_beef_trade', 1, 50000).catch(() => null)

      if (fasRes) {
        const records = rowsToRecords(fasRes.columns, fasRes.rows) as any[]
        fasGatsData.value = extractFasGatsBeefTrade(records)
      }

      if (!fasGatsData.value.length) {
        error.value = '暂无宏观经济数据'
      }
    } catch (e: any) {
      error.value = e?.message || String(e)
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    loadData()
  })

  const hasData = computed(
    () => fasGatsData.value.length > 0
  )

  // ── FAS 牛肉贸易流 — 表格数据 ──

  const fasGatsRows = computed(() => {
    return fasGatsData.value.slice(0, 100)
  })

  function formatUsd(v: number): string {
    if (!v) return '-'
    if (v >= 1e9) return `$${(v / 1e9).toFixed(2)}B`
    if (v >= 1e6) return `$${(v / 1e6).toFixed(1)}M`
    return `$${v.toLocaleString()}`
  }

  function formatKg(v: number): string {
    if (!v) return '-'
    if (v >= 1e9) return `${(v / 1e9).toFixed(1)}Mt`
    if (v >= 1e6) return `${(v / 1e6).toFixed(1)}Kt`
    return `${(v / 1000).toFixed(1)}t`
  }
</script>

<style scoped lang="scss">
  .macro-section-content {
    display: flex;
    flex-direction: column;
    gap: 16px;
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

  .error-text {
    font-size: 14px;
    color: var(--el-color-danger, #f56c6c);
  }

  .empty-text {
    font-size: 14px;
    color: var(--text-muted, #999);
  }

  // FAS 表格卡片
  .macro-table-card {
    padding: 16px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .macro-table-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
  }

  .macro-table-title {
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary, #323251);
  }

  .macro-table-meta {
    font-size: 12px;
    color: var(--text-muted, #999);
  }
</style>
