<template>
  <div class="mon-section glass-card">
    <div class="mon-section__header">
      <h2><i class="ri-history-line"></i> 告警历史</h2>
      <el-button size="small" @click="$emit('load-history')">
        <i class="ri-refresh-line"></i> 刷新
      </el-button>
      <el-popconfirm title="确定清空全部历史记录？" @confirm="$emit('clear-history')">
        <template #reference>
          <el-button v-auth.explain="'quant:monitor:clear'" size="small" type="danger" plain>
            <i class="ri-delete-bin-2-line"></i> 清空
          </el-button>
        </template>
      </el-popconfirm>
    </div>

    <QuantEmptyState v-if="loadingHistory" type="loading" />
    <QuantEmptyState v-else-if="history.length === 0" type="history" title="暂无告警历史记录" />

    <el-timeline v-else class="mon-timeline">
      <el-timeline-item
        v-for="item in history"
        :key="item.id"
        :timestamp="formatQuantTime(item.triggered_at)"
        placement="top"
        type="danger"
        :icon="'ri-alarm-warning-line'"
      >
        <div class="mon-history-card glass-card">
          <div class="mon-history-card__header">
            <strong>{{ item.rule_name }}</strong>
            <div class="mon-channel-group">
              <span v-for="ch in item.channels" :key="ch" class="mon-channel-tag">
                <i :class="channelIcon(ch)"></i>
              </span>
            </div>
          </div>
          <p class="mon-history-card__message">{{ item.message }}</p>
          <div class="mon-history-card__meta">
            <span>指标: {{ metricLabel(item.metric) }}</span>
            <span
              >当前值：<strong>{{ item.current_value }}</strong></span
            >
            <span>阈值：{{ item.operator }} {{ item.threshold }}</span>
          </div>
        </div>
      </el-timeline-item>
    </el-timeline>
  </div>
</template>

<script setup lang="ts">
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'

  interface HistoryItem {
    id: string | number
    rule_name: string
    channels: string[]
    message: string
    metric: string
    current_value: unknown
    operator: string
    threshold: unknown
    triggered_at: string
  }

  interface Props {
    loadingHistory: boolean
    history: HistoryItem[]
    metricLabel: (metric: string) => string
    channelIcon: (ch: string) => string
    formatQuantTime: (time: string) => string
  }

  defineProps<Props>()

  defineEmits<{
    'load-history': []
    'clear-history': []
  }>()
</script>
