<!-- 服务器监控页面 -->
<template>
  <div class="server-monitor">
    <!-- 操作栏 -->
    <div class="action-bar">
      <ElButton :loading="loading" type="primary" @click="handleRefresh">
        <ElIcon><Refresh /></ElIcon> 刷新
      </ElButton>
      <ElTag type="info">最后更新: {{ lastUpdateTime }}</ElTag>
    </div>

    <!-- 两列网格 -->
    <div class="monitor-grid">
      <!-- 左列：系统资源 -->
      <div class="monitor-column">
        <div class="column-title">系统资源</div>

        <!-- CPU 仪表盘 -->
        <ElCard class="metric-card" shadow="never">
          <template #header>
            <div class="card-header">
              <ElIcon class="header-icon"><Cpu /></ElIcon>
              <span>CPU 使用率</span>
            </div>
          </template>
          <div class="metric-content">
            <div class="metric-chart">
              <div ref="cpuChartRef" class="chart"></div>
            </div>
            <div class="metric-info">
              <div class="info-item">
                <span class="label">当前使用率</span>
                <span class="value">{{ cpuData?.usage || 0 }}%</span>
              </div>
              <div class="info-item">
                <span class="label">核心数</span>
                <span class="value">{{ cpuData?.count || 0 }}</span>
              </div>
              <div class="info-item">
                <span class="label">频率</span>
                <span class="value">{{ cpuData?.frequency?.current || 0 }} MHz</span>
              </div>
            </div>
          </div>
        </ElCard>

        <!-- 内存仪表盘 -->
        <ElCard class="metric-card" shadow="never">
          <template #header>
            <div class="card-header">
              <ElIcon class="header-icon"><Memo /></ElIcon>
              <span>内存使用率</span>
            </div>
          </template>
          <div class="metric-content">
            <div class="metric-chart">
              <div ref="memoryChartRef" class="chart"></div>
            </div>
            <div class="metric-info">
              <div class="info-item">
                <span class="label">使用率</span>
                <span class="value">{{ memoryData?.percent || 0 }}%</span>
              </div>
              <div class="info-item">
                <span class="label">已使用</span>
                <span class="value">{{ formatBytes(memoryData?.used || 0) }}</span>
              </div>
              <div class="info-item">
                <span class="label">总容量</span>
                <span class="value">{{ formatBytes(memoryData?.total || 0) }}</span>
              </div>
            </div>
          </div>
        </ElCard>

        <!-- 磁盘使用情况 -->
        <ElCard class="metric-card disk-card" shadow="never">
          <template #header>
            <div class="card-header">
              <ElIcon class="header-icon"><FolderOpened /></ElIcon>
              <span>磁盘使用情况</span>
            </div>
          </template>
          <div class="disk-list">
            <div v-for="disk in diskData" :key="disk.mountpoint" class="disk-item">
              <div class="disk-header">
                <span class="disk-name">{{ disk.mountpoint }}</span>
                <span class="disk-percent" :class="getDiskPercentClass(disk.percent)">
                  {{ disk.percent }}%
                </span>
              </div>
              <ElProgress
                :percentage="disk.percent"
                :color="getDiskColor(disk.percent)"
                :show-text="false"
              />
              <div class="disk-info">
                <span>{{ formatBytes(disk.used) }} / {{ formatBytes(disk.total) }}</span>
                <span>剩余 {{ formatBytes(disk.free) }}</span>
              </div>
            </div>
          </div>
        </ElCard>
      </div>

      <!-- 右列：应用监控 -->
      <div class="monitor-column">
        <div class="column-title">应用性能</div>

        <!-- HTTP 延迟热力图 -->
        <ElCard class="dashboard-card" shadow="hover">
          <template #header>
            <span class="card-title">
              <ArtSvgIcon icon="ri:time-line" />
              HTTP 请求延迟热力图
            </span>
          </template>
          <div ref="latencyChartRef" class="chart-container"></div>
        </ElCard>

        <!-- 慢请求 Top 10 -->
        <ElCard class="dashboard-card" shadow="hover">
          <template #header>
            <span class="card-title">
              <ArtSvgIcon icon="ri:list-ordered" />
              慢请求 Top 10
            </span>
          </template>
          <div ref="slowRequestChartRef" class="chart-container"></div>
        </ElCard>

        <!-- 缓存命中率 -->
        <ElCard class="dashboard-card" shadow="hover">
          <template #header>
            <span class="card-title">
              <ArtSvgIcon icon="ri:database-2-line" />
              缓存命中率
            </span>
          </template>
          <div ref="cacheHitRateChartRef" class="chart-container"></div>
        </ElCard>

        <!-- 数据库查询耗时分布 -->
        <ElCard class="dashboard-card" shadow="hover">
          <template #header>
            <span class="card-title">
              <ArtSvgIcon icon="ri:bar-chart-box-line" />
              数据库查询耗时分布
            </span>
          </template>
          <div ref="dbQueryChartRef" class="chart-container"></div>
        </ElCard>

        <!-- CircuitBreaker 状态 -->
        <ElCard class="dashboard-card" shadow="hover">
          <template #header>
            <span class="card-title">
              <ArtSvgIcon icon="ri:toggle-line" />
              CircuitBreaker 状态
            </span>
          </template>
          <div ref="circuitBreakerChartRef" class="chart-container"></div>
        </ElCard>
      </div>
    </div>
  </div>
</template>

<script setup lang="tsx">
  import { ref, onMounted, onUnmounted, nextTick } from 'vue'
  import { Refresh, Cpu, Memo, FolderOpened } from '@element-plus/icons-vue'
  import ArtSvgIcon from '@/components/core/base/art-svg-icon/index.vue'
  import { useMonitorMetrics } from './composables/useMonitorMetrics'
  import { useServerCharts } from './composables/useServerCharts'

  defineOptions({ name: 'MonitorServerMonitor' })

  // ── Composables ──────────────────────────────────
  const {
    loading,
    lastUpdateTime,
    cpuData,
    memoryData,
    diskData,
    appData,
    fetchAll,
    startAutoRefresh,
    stopAutoRefresh
  } = useMonitorMetrics()

  // ── Chart DOM Refs ────────────────────────────────
  const cpuChartRef = ref<HTMLElement>()
  const memoryChartRef = ref<HTMLElement>()
  const latencyChartRef = ref<HTMLElement>()
  const slowRequestChartRef = ref<HTMLElement>()
  const cacheHitRateChartRef = ref<HTMLElement>()
  const dbQueryChartRef = ref<HTMLElement>()
  const circuitBreakerChartRef = ref<HTMLElement>()

  const charts = useServerCharts(
    cpuChartRef,
    memoryChartRef,
    latencyChartRef,
    slowRequestChartRef,
    cacheHitRateChartRef,
    dbQueryChartRef,
    circuitBreakerChartRef
  )

  // ── 磁盘工具 ──────────────────────────────────────
  const getDiskPercentClass = (percent: number) => {
    if (percent >= 90) return 'danger'
    if (percent >= 80) return 'warning'
    return 'normal'
  }

  const getDiskColor = (percent: number) => {
    if (percent >= 90) return 'var(--art-error)'
    if (percent >= 80) return 'var(--art-warning)'
    return 'var(--art-success)'
  }

  // ── 格式化 ────────────────────────────────────────
  const formatBytes = (bytes: number) => {
    if (bytes === 0) return '0 B'
    const k = 1024
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
    const i = Math.floor(Math.log(bytes) / Math.log(k))
    return (bytes / Math.pow(k, i)).toFixed(2) + ' ' + sizes[i]
  }

  // ── 统一刷新 ─────────────────────────────────────
  const handleRefresh = async () => {
    await fetchAll()
    await nextTick()
    if (!charts.isAllChartsInit()) {
      charts.initAllCharts(cpuData.value, memoryData.value, appData.value)
    } else {
      charts.refreshAllCharts(cpuData.value, memoryData.value, appData.value)
    }
  }

  // ── 生命周期 ──────────────────────────────────────
  // resize 防抖：避免窗口拖动时高频重建 ECharts 实例
  let _resizeDebounce: number | null = null
  const debouncedResize = () => {
    if (_resizeDebounce) clearTimeout(_resizeDebounce)
    _resizeDebounce = window.setTimeout(() => charts.handleResize(), 200)
  }

  onMounted(async () => {
    await fetchAll()
    await nextTick()
    charts.initAllCharts(cpuData.value, memoryData.value, appData.value)
    startAutoRefresh(async () => {
      if (!charts.isAllChartsInit()) {
        charts.initAllCharts(cpuData.value, memoryData.value, appData.value)
      } else {
        charts.refreshAllCharts(cpuData.value, memoryData.value, appData.value)
      }
    })
    window.addEventListener('resize', debouncedResize)
    charts.setupResizeObserver(() =>
      charts.initAllCharts(cpuData.value, memoryData.value, appData.value)
    )
  })

  onUnmounted(() => {
    if (_resizeDebounce) clearTimeout(_resizeDebounce)
    stopAutoRefresh()
    charts.disposeAll()
    window.removeEventListener('resize', debouncedResize)
  })
</script>

<style scoped lang="scss">
  .server-monitor {
    min-height: 100%;
    padding: 16px;
    background: var(--el-bg-color-page, var(--art-gray-200));
  }

  // ── 操作栏 ──────────────────────────────────────
  .action-bar {
    display: flex;
    gap: 12px;
    align-items: center;
    margin-bottom: 16px;
  }

  // ── 两列网格 ────────────────────────────────────
  .monitor-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;

    @media (width <= 1280px) {
      grid-template-columns: 1fr;
    }
  }

  .monitor-column {
    display: flex;
    flex-direction: column;
    gap: 16px;

    .column-title {
      padding: 8px 16px;
      font-size: 18px;
      font-weight: 600;
      color: var(--el-color-primary, var(--art-primary));
      background: var(--el-color-primary-light-9, var(--art-gray-100));
      border-radius: 8px;
    }
  }

  // ── 系统资源卡片 ────────────────────────────────
  .metric-card {
    .card-header {
      display: flex;
      gap: 8px;
      align-items: center;
      font-size: 16px;
      font-weight: 600;

      .header-icon {
        font-size: 20px;
        color: var(--el-color-primary, var(--art-primary));
      }
    }

    .metric-content {
      .metric-chart .chart {
        width: 100%;
        height: 280px;
      }

      .metric-info {
        display: flex;
        justify-content: space-around;
        margin-top: 20px;

        .info-item {
          display: flex;
          flex-direction: column;
          gap: 8px;
          align-items: center;

          .label {
            font-size: 14px;
            color: var(--el-text-color-secondary, var(--art-gray-600));
          }

          .value {
            font-size: 20px;
            font-weight: 600;
            color: var(--el-text-color-primary, var(--art-gray-900));
          }
        }
      }
    }

    &.disk-card .disk-list .disk-item {
      padding: 16px 0;

      &:not(:last-child) {
        border-bottom: 1px solid var(--art-gray-300);
      }

      .disk-header {
        display: flex;
        justify-content: space-between;
        margin-bottom: 8px;

        .disk-name {
          font-weight: 600;
          color: var(--el-text-color-primary, var(--art-gray-900));
        }

        .disk-percent {
          font-weight: 600;

          &.normal {
            color: var(--el-color-success, var(--art-success));
          }

          &.warning {
            color: var(--el-color-warning, var(--art-warning));
          }

          &.danger {
            color: var(--el-color-danger, var(--art-error));
          }
        }
      }

      .disk-info {
        display: flex;
        justify-content: space-between;
        margin-top: 8px;
        font-size: 13px;
        color: var(--el-text-color-secondary, var(--art-gray-600));
      }
    }
  }

  // ── 应用性能卡片 ────────────────────────────────
  .dashboard-card {
    :deep(.el-card__header) {
      padding: 12px 16px;
    }

    .card-title {
      display: flex;
      gap: 8px;
      align-items: center;
      font-size: 16px;
      font-weight: 500;
      color: var(--el-text-color-primary);
    }

    .chart-container {
      width: 100%;
      height: 280px;
    }
  }
</style>
