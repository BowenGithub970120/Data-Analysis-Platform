<template>
  <div class="dash-alert-list">
    <h3 class="dash-section-title"> <i class="ri-alarm-warning-line"></i> 最近告警 </h3>
    <div v-if="alerts.length === 0" class="dash-empty">
      <i class="ri-check-line"></i> 暂无告警
    </div>
    <div v-for="a in alerts" :key="a.id" class="dash-alert-item">
      <div class="dash-alert-item__header">
        <span class="dash-alert-item__rule">{{ a.rule_name }}</span>
        <el-tag size="small" type="warning">{{ a.channel }}</el-tag>
      </div>
      <p class="dash-alert-item__msg">{{ a.message }}</p>
      <span class="dash-alert-item__time">{{ a.triggered_at }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { RecentAlert } from '../types'

  defineProps<{
    alerts: RecentAlert[]
  }>()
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

  .dash-empty {
    display: flex;
    gap: 6px;
    align-items: center;
    justify-content: center;
    padding: 24px;
    font-size: 13px;
    color: var(--text-muted);
  }

  .dash-alert-item {
    padding: 10px 0;
    border-bottom: 1px solid var(--el-border-color-lighter);

    &:last-child {
      border-bottom: none;
    }

    &__header {
      display: flex;
      gap: 8px;
      align-items: center;
      margin-bottom: 4px;
    }

    &__rule {
      font-size: 13px;
      font-weight: 600;
    }

    &__msg {
      margin: 0 0 4px;
      font-size: 12px;
      color: var(--text-secondary);
    }

    &__time {
      font-size: 11px;
      color: var(--text-muted);
    }
  }
</style>
