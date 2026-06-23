<template>
  <div class="bh-topbar">
    <div class="bh-topbar__left">
      <div class="bh-topbar__title-wrap">
        <h2 class="bh-topbar__title">
          <i class="ri-flask-line"></i>
          回测工作台
        </h2>
        <span class="bh-engine-tag">
          <i class="ri-cpu-line"></i>
          Backtrader
        </span>
      </div>
    </div>

    <div class="bh-asset-switcher" role="tablist" aria-label="资产类型">
      <button
        v-for="asset in assetTypes"
        :key="asset.key"
        class="bh-asset-btn"
        :class="{ 'is-active': activeAsset === asset.key }"
        role="tab"
        :aria-selected="activeAsset === asset.key"
        @click="$emit('update:activeAsset', asset.key)"
      >
        <i :class="asset.icon"></i>
        {{ asset.label }}
        <span v-if="asset.tag" class="bh-asset-tag">{{ asset.tag }}</span>
      </button>
    </div>

    <div class="bh-topbar__right">
      <div v-if="latestTask" class="bh-topbar__task-indicator" :class="`is-${latestTask.status}`">
        <span class="bh-topbar__task-icon">
          <i
            v-if="latestTask.status === 'running' || latestTask.status === 'queued'"
            class="ri-loader-4-line"
          ></i>
          <i v-else-if="latestTask.status === 'success'" class="ri-checkbox-circle-line"></i>
          <i v-else class="ri-close-circle-line"></i>
        </span>
        <div class="bh-topbar__task-copy">
          <strong>{{ latestTask.strategyName }}</strong>
          <span>{{ latestTaskStatusText }}</span>
        </div>
        <span class="bh-topbar__task-progress">{{ latestTask.progress }}%</span>
      </div>
      <div class="bh-topbar__compact-meta">
        <DataSourceSelector
          :model-value="localDataSource"
          :data-sources="dataSources"
          :allow-csv-upload="false"
          :refreshing="syncingSources"
          @update:model-value="$emit('update:localDataSource', $event)"
          @sync-sources="$emit('sync-sources')"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import DataSourceSelector from '@/components/quant-analysis/DataSourceSelector.vue'
  import type { DataSource } from '@/types/quant-analysis'
  import type { DataSourceOption } from '@/components/quant-analysis/DataSourceSelector.vue'

  export interface BacktestTopBarProps {
    activeAsset: string
    localDataSource: DataSource
    latestTask: {
      strategyName: string
      status: string
      progress: number
    } | null
    latestTaskStatusText: string
    assetTypes: Array<{
      key: string
      label: string
      icon: string
      tag?: string
    }>
    dataSources: DataSourceOption[]
    syncingSources?: boolean
  }

  defineProps<BacktestTopBarProps>()

  defineEmits<{
    'update:activeAsset': [value: string]
    'update:localDataSource': [value: DataSource]
    'sync-sources': []
  }>()
</script>
