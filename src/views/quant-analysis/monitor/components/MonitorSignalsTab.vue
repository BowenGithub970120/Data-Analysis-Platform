<template>
  <div class="mon-section glass-card">
    <div class="mon-section__header">
      <h2><i class="ri-signal-tower-line"></i> 信号日志</h2>
      <el-button size="small" @click="$emit('load-ntf-signals')">
        <i class="ri-refresh-line"></i> 刷新
      </el-button>
    </div>

    <QuantEmptyState
      v-if="ntfSignalList.length === 0"
      type="no-data"
      title="暂无信号记录"
      icon="ri-signal-tower-line"
    />
    <el-table v-else :data="ntfSignalList" size="small" stripe>
      <el-table-column label="时间" min-width="140">
        <template #default="{ row }">{{ formatQuantTime(row.created_at as string) }}</template>
      </el-table-column>
      <el-table-column label="策略" min-width="100">
        <template #default="{ row }">{{ row.strategy_name || row.strategy_id || '-' }}</template>
      </el-table-column>
      <el-table-column label="信号" width="80">
        <template #default="{ row }">
          <el-tag :type="row.signal_type === 'buy' ? 'danger' : 'success'" size="small">
            {{ row.signal_type === 'buy' ? '买入' : '卖出' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column label="方向" width="70">
        <template #default="{ row }">{{ row.direction || '-' }}</template>
      </el-table-column>
      <el-table-column label="通知状态" width="90">
        <template #default="{ row }">
          <el-tag :type="row.notified ? 'success' : 'info'" size="small">
            {{ row.notified ? '已发送' : '未发送' }}
          </el-tag>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup lang="ts">
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'

  interface Props {
    ntfSignalList: Record<string, unknown>[]
    formatQuantTime: (time: string) => string
  }

  defineProps<Props>()

  defineEmits<{
    'load-ntf-signals': []
  }>()
</script>
