<template>
  <div class="dash-strategy-list">
    <h3 class="dash-section-title"> <i class="ri-list-check-2"></i> 策略列表 </h3>
    <el-table :data="strategies" size="small" stripe>
      <el-table-column label="策略名称" min-width="140">
        <template #default="{ row }">
          <span class="dash-strategy-name">{{ row.name }}</span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="80">
        <template #default="{ row }">
          <el-tag :type="statusType(row.status)" size="small">{{ statusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="类型" width="70">
        <template #default="{ row }">{{ row.asset_type || '-' }}</template>
      </el-table-column>
      <el-table-column label="收益" width="80" align="right">
        <template #default="{ row }">
          <span :class="row.total_return && row.total_return > 0 ? 'dash-up' : 'dash-down'">
            {{ row.total_return != null ? (row.total_return * 100).toFixed(2) + '%' : '-' }}
          </span>
        </template>
      </el-table-column>
      <el-table-column label="夏普" width="70" align="right">
        <template #default="{ row }">{{ row.sharpe_ratio?.toFixed(2) || '-' }}</template>
      </el-table-column>
      <el-table-column label="最大回撤" width="90" align="right">
        <template #default="{ row }">
          {{ row.max_drawdown != null ? (row.max_drawdown * 100).toFixed(2) + '%' : '-' }}
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
  import type { StrategySummary } from '../types'

  defineProps<{
    strategies: StrategySummary[]
  }>()

  function statusType(s: string): 'success' | 'warning' | 'info' | 'danger' {
    switch (s) {
      case 'active':
        return 'success'
      case 'paused':
        return 'warning'
      case 'error':
        return 'danger'
      default:
        return 'info'
    }
  }

  function statusLabel(s: string): string {
    const map: Record<string, string> = {
      active: '运行中',
      paused: '暂停',
      draft: '草稿',
      error: '异常'
    }
    return map[s] || s
  }
</script>

<style lang="scss" scoped>
  .dash-section-title {
    display: flex;
    gap: 6px;
    align-items: center;
    margin: 0 0 12px;
    font-size: 14px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .dash-strategy-name {
    font-weight: 500;
  }

  .dash-up {
    color: var(--art-error);
  }
  .dash-down {
    color: var(--art-success);
  }
</style>
