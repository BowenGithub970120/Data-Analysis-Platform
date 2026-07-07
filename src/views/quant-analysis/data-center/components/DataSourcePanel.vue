<template>
  <div class="dc-source-panel">
    <div class="dc-source-panel__header">
      <h3 class="dc-source-panel__title">
        <i class="ri-database-2-line"></i>
        数据源配置
      </h3>
      <el-button size="small" text @click="$emit('refresh')" :loading="loading">
        <i class="ri-refresh-line"></i>
        刷新
      </el-button>
    </div>

    <div v-if="loading && sources.length === 0" class="dc-source-panel__loading">
      <el-icon class="is-loading"><i class="ri-loader-4-line"></i></el-icon>
      <span>加载数据源…</span>
    </div>

    <div v-else-if="!loading && sources.length === 0" class="dc-source-panel__empty">
      <i class="ri-inbox-line"></i>
      <span>暂无数据源</span>
    </div>

    <div v-else class="dc-source-panel__list">
      <div
        v-for="source in sources"
        :key="source.id"
        class="dc-source-card glass-card"
        :class="{ 'is-selected': selectedSourceId === source.id }"
        @click="$emit('select', source.id)"
      >
        <div class="dc-source-card__top">
          <span class="dc-source-card__name">{{ source.name }}</span>
          <span class="dc-source-card__type-tag">
            {{ sourceTypeLabel(source.type) }}
          </span>
        </div>

        <p class="dc-source-card__desc">{{ source.description }}</p>

        <div class="dc-source-card__meta">
          <span class="dc-source-card__status" :class="`is-${source.status}`">
            <span class="dc-source-card__status-dot"></span>
            {{ statusLabel(source.status) }}
          </span>
          <span class="dc-source-card__tables">
            <i class="ri-table-line"></i>
            {{ source.tableCount }} 张表
          </span>
        </div>

        <div v-if="source.lastSyncAt" class="dc-source-card__sync-time">
          上次同步：{{ formatSyncTime(source.lastSyncAt) }}
        </div>

        <div class="dc-source-card__actions">
          <el-button
            size="small"
            text
            type="primary"
            :loading="syncingId === source.id"
            @click.stop="$emit('sync', source.id)"
          >
            <i class="ri-refresh-line"></i>
            同步
          </el-button>
          <el-button
            size="small"
            text
            @click.stop="$emit('view-tables', source.id)"
          >
            <i class="ri-eye-line"></i>
            查看表
          </el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type { DataSourceSummary } from '../types'

  defineProps<{
    sources: DataSourceSummary[]
    loading: boolean
    selectedSourceId: string | null
    syncingId: string | null
  }>()

  defineEmits<{
    refresh: []
    select: [sourceId: string]
    sync: [sourceId: string]
    'view-tables': [sourceId: string]
  }>()

  /** 数据源类型中文标签 */
  function sourceTypeLabel(type: DataSourceSummary['type']): string {
    const map: Record<string, string> = {
      xtquant: 'XTQuant',
      akshare: 'AKShare',
      tushare: 'TuShare',
      csv: 'CSV',
      mysql: 'MySQL',
      api: 'API',
    }
    return map[type] || type
  }

  /** 状态中文标签 */
  function statusLabel(status: DataSourceSummary['status']): string {
    const map: Record<string, string> = {
      connected: '已连接',
      disconnected: '未连接',
      error: '异常',
      syncing: '同步中',
    }
    return map[status] || status
  }

  /** 格式化同步时间 */
  function formatSyncTime(iso: string): string {
    try {
      const date = new Date(iso)
      const pad = (n: number) => String(n).padStart(2, '0')
      return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
    } catch {
      return iso
    }
  }
</script>

<style lang="scss" scoped>
  .dc-source-panel {
    display: flex;
    flex-direction: column;
    gap: 12px;
    height: 100%;
  }

  .dc-source-panel__header {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .dc-source-panel__title {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 0;
    font-size: 16px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .dc-source-panel__loading,
  .dc-source-panel__empty {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 8px;
    padding: 40px 20px;
    color: var(--text-secondary);
    font-size: 14px;
  }

  .dc-source-panel__list {
    display: flex;
    flex-direction: column;
    gap: 10px;
    overflow-y: auto;
    flex: 1;
  }

  .dc-source-card {
    padding: 14px 16px;
    cursor: pointer;
    transition: all 150ms ease;

    &.is-selected {
      border-color: var(--art-primary);
      background: oklch(0.70 0.23 260 / 0.06);
    }

    &:hover {
      transform: translateY(-1px);
      box-shadow: var(--shadow-md);
    }
  }

  .dc-source-card__top {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 6px;
  }

  .dc-source-card__name {
    font-size: 15px;
    font-weight: 600;
    color: var(--text-primary);
  }

  .dc-source-card__type-tag {
    display: inline-flex;
    align-items: center;
    height: 22px;
    padding: 0 8px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 500;
    background: oklch(0.70 0.23 260 / 0.12);
    color: var(--art-primary);
  }

  .dc-source-card__desc {
    margin: 0 0 10px;
    font-size: 13px;
    color: var(--text-secondary);
    line-height: 1.5;
  }

  .dc-source-card__meta {
    display: flex;
    align-items: center;
    gap: 16px;
    margin-bottom: 8px;
  }

  .dc-source-card__status {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 13px;
    font-weight: 500;

    &.is-connected {
      color: var(--art-success);
    }

    &.is-disconnected {
      color: var(--art-gray-500);
    }

    &.is-error {
      color: var(--art-error);
    }

    &.is-syncing {
      color: var(--art-primary);
    }
  }

  .dc-source-card__status-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    display: inline-block;

    .is-connected & {
      background: var(--art-success);
    }

    .is-disconnected & {
      background: var(--art-gray-400);
    }

    .is-error & {
      background: var(--art-error);
    }

    .is-syncing & {
      background: var(--art-primary);
      animation: pulse 1.2s ease-in-out infinite;
    }
  }

  @keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.4; }
  }

  .dc-source-card__tables {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 13px;
    color: var(--text-secondary);
  }

  .dc-source-card__sync-time {
    font-size: 12px;
    color: var(--text-muted);
    margin-bottom: 8px;
  }

  .dc-source-card__actions {
    display: flex;
    gap: 4px;
  }
</style>
