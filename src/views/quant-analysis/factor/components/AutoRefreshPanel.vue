<template>
  <div class="fa-module">
    <div class="glass-card p-4 fa-section-card">
      <div class="fa-section-header">
        <div>
          <h3 class="fa-panel-title"> <i class="ri-refresh-line"></i> 定时刷新 </h3>
          <p class="fa-section-subtitle">自动重新运行因子分析，监控 IC 和评分变化</p>
        </div>
      </div>

      <!-- 控制面板 -->
      <div class="fa-ar-controls">
        <div class="fa-ar-status" :class="{ 'fa-ar-status--active': autoRefreshEnabled }">
          <div class="fa-ar-status-dot" :class="{ 'fa-ar-dot--on': autoRefreshEnabled }" />
          <span>{{ autoRefreshEnabled ? '运行中' : '已停止' }}</span>
          <span v-if="autoRefreshEnabled" class="fa-ar-countdown">
            下次刷新: {{ formatCountdown(autoRefreshCountdown) }}
          </span>
        </div>

        <div class="fa-ar-config">
          <label class="quant-label">间隔</label>
          <el-select
            v-model="intervalSelect"
            size="small"
            style="width: 120px"
            @change="onIntervalChange"
          >
            <el-option label="1 分钟" :value="60" />
            <el-option label="3 分钟" :value="180" />
            <el-option label="5 分钟" :value="300" />
            <el-option label="10 分钟" :value="600" />
            <el-option label="30 分钟" :value="1800" />
          </el-select>

          <el-button
            v-if="!autoRefreshEnabled"
            type="primary"
            size="small"
            @click="startAutoRefresh"
          >
            <i class="ri-play-line"></i> 启动
          </el-button>
          <el-button v-else type="danger" plain size="small" @click="stopAutoRefresh">
            <i class="ri-stop-line"></i> 停止
          </el-button>

          <el-button size="small" @click="manualRefresh">
            <i class="ri-refresh-line"></i> 立即刷新
          </el-button>
        </div>
      </div>

      <!-- 上次刷新时间 -->
      <div v-if="lastRefreshTime" class="fa-ar-last-time">
        上次刷新: {{ formatDateTime(lastRefreshTime) }}
      </div>

      <!-- 变化历史 -->
      <div v-if="refreshHistory.length > 0" class="fa-ar-history">
        <div class="fa-ar-history-title">刷新变化记录</div>
        <el-table :data="refreshHistory" stripe size="small" max-height="300">
          <el-table-column label="时间" width="140">
            <template #default="{ row }">
              {{ formatDateTime(row.time) }}
            </template>
          </el-table-column>
          <el-table-column label="IC 变化" width="120">
            <template #default="{ row }">
              <span
                v-if="row.icChange !== null"
                :style="{
                  color: row.icChange > 0 ? '#22c55e' : row.icChange < 0 ? '#ef4444' : '#94a3b8',
                  fontWeight: 700
                }"
              >
                {{ row.icChange > 0 ? '+' : '' }}{{ row.icChange.toFixed(4) }}
              </span>
              <span v-else>--</span>
            </template>
          </el-table-column>
          <el-table-column label="评分变化" width="120">
            <template #default="{ row }">
              <span
                v-if="row.scoreChange !== null"
                :style="{
                  color:
                    row.scoreChange > 0 ? '#22c55e' : row.scoreChange < 0 ? '#ef4444' : '#94a3b8',
                  fontWeight: 700
                }"
              >
                {{ row.scoreChange > 0 ? '+' : '' }}{{ row.scoreChange.toFixed(1) }}
              </span>
              <span v-else>--</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { ref, watch } from 'vue'
  import { useFactorAutoRefresh } from '../composables/infra/useFactorAutoRefresh'

  const {
    autoRefreshEnabled,
    autoRefreshInterval,
    autoRefreshCountdown,
    lastRefreshTime,
    refreshHistory,
    startAutoRefresh,
    stopAutoRefresh,
    setRefreshInterval,
    manualRefresh,
    formatCountdown
  } = useFactorAutoRefresh()

  const intervalSelect = ref(autoRefreshInterval.value)

  watch(autoRefreshInterval, (v) => {
    intervalSelect.value = v
  })

  function onIntervalChange(val: number) {
    setRefreshInterval(val)
  }

  function formatDateTime(d: Date): string {
    const pad = (n: number) => n.toString().padStart(2, '0')
    return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
  }

  defineOptions({ name: 'AutoRefreshPanel' })
</script>

<style lang="scss" scoped>
  @use '../factor-common';
  @use '../../quant-common' as *;

  .fa-ar-controls {
    display: flex;
    flex-wrap: wrap;
    gap: 16px;
    align-items: center;
    justify-content: space-between;
    margin: 12px 0;
  }

  .fa-ar-status {
    display: flex;
    gap: 8px;
    align-items: center;
    font-size: 13px;
    font-weight: 600;
    color: var(--qa-text-sub);
  }

  .fa-ar-status--active {
    color: var(--art-success);
  }

  .fa-ar-status-dot {
    width: 8px;
    height: 8px;
    background: #94a3b8;
    border-radius: 50%;

    &--on {
      background: var(--art-success);
      animation: pulse 2s infinite;
    }
  }

  @keyframes pulse {
    0%,
    100% {
      opacity: 1;
    }

    50% {
      opacity: 0.4;
    }
  }

  .fa-ar-countdown {
    padding: 2px 8px;
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    color: var(--qa-text-sub);
    background: rgb(148 163 184 / 10%);
    border-radius: 4px;
  }

  .fa-ar-config {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  .fa-ar-last-time {
    margin: 4px 0 12px;
    font-size: 11px;
    color: var(--qa-text-sub);
  }

  .fa-ar-history {
    margin-top: 12px;
  }

  .fa-ar-history-title {
    margin-bottom: 8px;
    font-size: 13px;
    font-weight: 700;
    color: var(--qa-text);
  }
</style>
