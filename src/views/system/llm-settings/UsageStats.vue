<template>
  <div class="usage-stats">
    <!-- 统计卡片 -->
    <div class="stats-grid">
      <div class="stat-card glass-card">
        <div class="stat-icon blue"><i class="ri-send-plane-line" /></div>
        <div class="stat-info"
          ><div class="stat-label">今日请求</div
          ><div class="stat-value">{{ todayUsage.requests }}</div></div
        >
      </div>
      <div class="stat-card glass-card">
        <div class="stat-icon green"><i class="ri-arrow-up-line" /></div>
        <div class="stat-info"
          ><div class="stat-label">输入 Token</div
          ><div class="stat-value">{{ formatNumber(todayUsage.promptTokens) }}</div></div
        >
      </div>
      <div class="stat-card glass-card">
        <div class="stat-icon purple"><i class="ri-arrow-down-line" /></div>
        <div class="stat-info"
          ><div class="stat-label">输出 Token</div
          ><div class="stat-value">{{ formatNumber(todayUsage.completionTokens) }}</div></div
        >
      </div>
      <div class="stat-card glass-card">
        <div class="stat-icon orange"><i class="ri-time-line" /></div>
        <div class="stat-info"
          ><div class="stat-label">平均耗时</div
          ><div class="stat-value"
            >{{ todayUsage.avgLatency }}<span class="stat-unit">ms</span></div
          ></div
        >
      </div>
      <div class="stat-card glass-card accent">
        <div class="stat-icon gold"><i class="ri-money-cny-circle-line" /></div>
        <div class="stat-info"
          ><div class="stat-label">预估费用</div
          ><div class="stat-value"
            >¥{{ todayUsage.estimatedCost?.toFixed(4) || '0.0000' }}</div
          ></div
        >
      </div>
    </div>

    <!-- Provider / 模型统计表格 -->
    <div class="tables-grid">
      <div class="table-panel">
        <div class="subsection-title">按 Provider 统计（近 7 天）</div>
        <ElTable
          v-if="providerUsage.length"
          :data="providerUsage"
          class="usage-table"
          stripe
          size="small"
        >
          <ElTableColumn prop="name" label="Provider" min-width="100" />
          <ElTableColumn prop="requests" label="请求" width="70" align="center" />
          <ElTableColumn label="输入" width="90" align="right">
            <template #default="{ row }">{{ formatNumber(row.promptTokens) }}</template>
          </ElTableColumn>
          <ElTableColumn label="输出" width="90" align="right">
            <template #default="{ row }">{{ formatNumber(row.completionTokens) }}</template>
          </ElTableColumn>
          <ElTableColumn label="费用" width="90" align="right">
            <template #default="{ row }">¥{{ row.estimatedCost?.toFixed(4) || '0' }}</template>
          </ElTableColumn>
        </ElTable>
        <div v-else class="empty-table-state"><i class="ri-inbox-line" /><p>暂无使用记录</p></div>
      </div>

      <div class="table-panel">
        <div class="subsection-title">按模型统计（近 7 天）</div>
        <ElTable
          v-if="modelUsage.length"
          :data="modelUsage"
          class="usage-table"
          stripe
          size="small"
        >
          <ElTableColumn prop="model" label="模型" min-width="120" />
          <ElTableColumn prop="requests" label="请求" width="60" align="center" />
          <ElTableColumn label="输入" width="80" align="right">
            <template #default="{ row }">{{ formatNumber(row.promptTokens) }}</template>
          </ElTableColumn>
          <ElTableColumn label="输出" width="80" align="right">
            <template #default="{ row }">{{ formatNumber(row.completionTokens) }}</template>
          </ElTableColumn>
          <ElTableColumn label="费用" width="80" align="right">
            <template #default="{ row }">¥{{ row.estimatedCost?.toFixed(4) || '0' }}</template>
          </ElTableColumn>
        </ElTable>
        <div v-else class="empty-table-state"><i class="ri-inbox-line" /><p>暂无使用记录</p></div>
      </div>
    </div>

    <!-- 请求日志 -->
    <div class="table-section">
      <div class="subsection-title">请求日志</div>
      <div class="log-filters">
        <ElInput
          v-model="logFilter.provider"
          placeholder="筛选 Provider"
          clearable
          size="default"
          style="width: 180px"
          @change="$emit('load-logs')"
        >
          <template #prefix><i class="ri-filter-line" /></template>
        </ElInput>
        <ElInput
          v-model="logFilter.model"
          placeholder="筛选模型"
          clearable
          size="default"
          style="width: 180px"
          @change="$emit('load-logs')"
        >
          <template #prefix><i class="ri-filter-line" /></template>
        </ElInput>
        <ElButton size="default" @click="$emit('load-logs')"
          ><i class="ri-refresh-line mr-1" />刷新</ElButton
        >
      </div>

      <ElTable v-if="logs.length" :data="logs" class="usage-table" stripe>
        <ElTableColumn label="时间" width="170">
          <template #default="{ row }">{{
            row.createdAt?.slice(0, 19)?.replace('T', ' ')
          }}</template>
        </ElTableColumn>
        <ElTableColumn prop="providerName" label="Provider" width="120" />
        <ElTableColumn prop="model" label="模型" min-width="140" />
        <ElTableColumn prop="requestType" label="类型" width="90" />
        <ElTableColumn label="输入" width="90" align="right">
          <template #default="{ row }">{{ formatNumber(row.promptTokens) }}</template>
        </ElTableColumn>
        <ElTableColumn label="输出" width="90" align="right">
          <template #default="{ row }">{{ formatNumber(row.completionTokens) }}</template>
        </ElTableColumn>
        <ElTableColumn label="延迟" width="90" align="right">
          <template #default="{ row }">{{ row.latencyMs }}ms</template>
        </ElTableColumn>
        <ElTableColumn label="费用" width="100" align="right">
          <template #default="{ row }">¥{{ row.estimatedCost?.toFixed(6) || '0' }}</template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="90">
          <template #default="{ row }">
            <ElTag
              size="small"
              :type="row.status === 'success' ? 'success' : 'danger'"
              effect="light"
            >
              {{ row.status === 'success' ? '成功' : '失败' }}
            </ElTag>
          </template>
        </ElTableColumn>
      </ElTable>
      <div v-else class="empty-table-state"
        ><i class="ri-file-list-line" /><p>暂无请求日志，使用元澈后自动生成</p></div
      >

      <div v-if="logs.length" class="log-pagination">
        <span class="pagination-info">共 {{ logTotal }} 条</span>
        <ElPagination
          v-model:current-page="logPage"
          :page-size="20"
          :total="logTotal"
          layout="prev, pager, next"
          @change="$emit('load-logs')"
        />
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import type {
    UsageSummary,
    ProviderUsageItem,
    ModelUsageItem,
    UsageLogItem
  } from '@/api/system/llm-settings'
  import { ref, reactive } from 'vue'

  defineProps<{
    todayUsage: UsageSummary
    providerUsage: ProviderUsageItem[]
    modelUsage: ModelUsageItem[]
    logs: UsageLogItem[]
    logTotal: number
  }>()

  defineEmits<{ (e: 'load-logs'): void }>()

  const logPage = ref(1)
  const logFilter = reactive({ provider: '', model: '' })

  const formatNumber = (n: number) =>
    n >= 1000000
      ? (n / 1000000).toFixed(1) + 'M'
      : n >= 1000
        ? (n / 1000).toFixed(1) + 'K'
        : String(n)
</script>

<style lang="scss" scoped>
  .stats-grid {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 14px;
    margin-bottom: 20px;
  }
  @media (width <= 1200px) {
    .stats-grid {
      grid-template-columns: repeat(3, 1fr);
    }
    .tables-grid {
      grid-template-columns: 1fr;
    }
  }
  .tables-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px;
    margin-bottom: 24px;
  }
  .table-panel {
    min-width: 0;
  }
  .subsection-title {
    margin: 0 0 10px;
    font-size: 13px;
    font-weight: 600;
    color: var(--text-primary, #1d2129);
  }
  .stat-card {
    display: flex;
    gap: 14px;
    align-items: center;
    padding: 18px 16px;
    background: var(--default-box-color, #fff);
    border: 1px solid var(--art-card-border, #ebeef5);
    border-radius: var(--radius-md, 8px);
    transition: all 0.2s ease;
    &:hover {
      box-shadow: var(--shadow-sm);
    }
    &.accent {
      background: linear-gradient(135deg, rgb(64 158 255 / 4%), rgb(64 158 255 / 1%));
      border-color: rgb(64 158 255 / 20%);
    }
  }
  .stat-icon {
    display: flex;
    flex-shrink: 0;
    align-items: center;
    justify-content: center;
    width: 40px;
    height: 40px;
    font-size: 20px;
    border-radius: var(--radius-sm, 6px);
    &.blue {
      color: #409eff;
      background: rgb(64 158 255 / 10%);
    }
    &.green {
      color: var(--art-success);
      background: rgb(103 194 58 / 10%);
    }
    &.purple {
      color: #8063fb;
      background: rgb(128 99 251 / 10%);
    }
    &.orange {
      color: #faad14;
      background: rgb(250 173 20 / 10%);
    }
    &.gold {
      color: var(--art-error);
      background: rgb(245 108 108 / 10%);
    }
  }
  .stat-info {
    min-width: 0;
  }
  .stat-label {
    margin-bottom: 4px;
    font-size: 11px;
    color: var(--text-muted, #86909c);
    white-space: nowrap;
  }
  .stat-value {
    overflow: hidden;
    font-size: 20px;
    font-weight: 700;
    line-height: 1.2;
    color: var(--text-primary, #1d2129);
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .stat-unit {
    margin-left: 2px;
    font-size: 12px;
    font-weight: 400;
    color: var(--text-muted, #86909c);
  }
  .table-section {
    margin-top: 24px;
  }
  .usage-table {
    font-size: 13px;
    border-radius: var(--radius-md, 8px);
  }
  .log-filters {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    align-items: center;
    margin-bottom: 16px;
  }
  .log-pagination {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-top: 12px;
    margin-top: 16px;
  }
  .pagination-info {
    font-size: 12px;
    color: var(--text-muted, #86909c);
  }
  .empty-table-state {
    display: flex;
    flex-direction: column;
    gap: 8px;
    align-items: center;
    padding: 48px 24px;
    font-size: 13px;
    color: var(--text-muted, #86909c);
    i {
      font-size: 32px;
      opacity: 0.4;
    }
  }
</style>
