<!-- 服务器监控页面 -->
<template>
  <div class="server-monitor">
    <ElTabs v-model="activeTab" class="monitor-tabs">
      <!-- Tab 1: 系统资源 -->
      <ElTabPane label="系统资源" name="system">
        <!-- 健康状态卡片 -->
        <ElCard class="health-card" shadow="never">
          <div class="health-status">
            <div class="status-icon" :class="healthStatusClass">
              <ElIcon :size="48">
                <component :is="healthStatusIcon" />
              </ElIcon>
            </div>
            <div class="status-info">
              <h2>{{ healthStatusText }}</h2>
              <p class="timestamp">{{ formatTime(healthData?.timestamp) }}</p>
              <div v-if="healthData?.issues && healthData.issues.length > 0" class="issues">
                <ElTag
                  v-for="(issue, index) in healthData.issues"
                  :key="index"
                  :type="getIssueType(issue.level)"
                  class="issue-tag"
                >
                  {{ issue.message }}
                </ElTag>
              </div>
            </div>
            <div class="refresh-btn">
              <ElButton :loading="loadingSystem" type="primary" circle @click="handleRefresh">
                <ElIcon><Refresh /></ElIcon>
              </ElButton>
            </div>
          </div>
        </ElCard>

        <!-- 性能指标卡片 -->
        <div class="metrics-grid">
          <!-- CPU 监控 -->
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

          <!-- 内存监控 -->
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

          <!-- 磁盘监控 -->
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

          <!-- 网络监控 -->
          <ElCard class="metric-card" shadow="never">
            <template #header>
              <div class="card-header">
                <ElIcon class="header-icon"><Connection /></ElIcon>
                <span>网络流量</span>
              </div>
            </template>
            <div class="network-content">
              <div class="network-item">
                <div class="network-icon upload">
                  <ElIcon><Upload /></ElIcon>
                </div>
                <div class="network-info">
                  <div class="network-label">上传</div>
                  <div class="network-value">{{ formatBytes(networkData?.bytes_sent || 0) }}</div>
                </div>
              </div>
              <div class="network-item">
                <div class="network-icon download">
                  <ElIcon><Download /></ElIcon>
                </div>
                <div class="network-info">
                  <div class="network-label">下载</div>
                  <div class="network-value">{{ formatBytes(networkData?.bytes_recv || 0) }}</div>
                </div>
              </div>
            </div>
          </ElCard>

          <!-- 进程信息 -->
          <ElCard class="metric-card" shadow="never">
            <template #header>
              <div class="card-header">
                <ElIcon class="header-icon"><List /></ElIcon>
                <span>进程信息</span>
              </div>
            </template>
            <div class="process-content">
              <div class="process-item">
                <span class="label">总进程数</span>
                <span class="value">{{ processData?.total || 0 }}</span>
              </div>
              <div class="process-item">
                <span class="label">当前进程</span>
                <span class="value">{{ processData?.current?.name || '-' }}</span>
              </div>
              <div class="process-item">
                <span class="label">PID</span>
                <span class="value">{{ processData?.current?.pid || '-' }}</span>
              </div>
              <div class="process-item">
                <span class="label">线程数</span>
                <span class="value">{{ processData?.current?.num_threads || 0 }}</span>
              </div>
            </div>
          </ElCard>

          <!-- 系统信息 -->
          <ElCard class="metric-card system-card" shadow="never">
            <template #header>
              <div class="card-header">
                <ElIcon class="header-icon"><Monitor /></ElIcon>
                <span>系统信息</span>
              </div>
            </template>
            <div class="system-content">
              <div class="system-item">
                <span class="label">操作系统</span>
                <span class="value"
                  >{{ systemData?.platform || '-' }} {{ systemData?.platform_release || '' }}</span
                >
              </div>
              <div class="system-item">
                <span class="label">主机名</span>
                <span class="value">{{ systemData?.hostname || '-' }}</span>
              </div>
              <div class="system-item">
                <span class="label">架构</span>
                <span class="value">{{ systemData?.architecture || '-' }}</span>
              </div>
              <div class="system-item">
                <span class="label">运行时间</span>
                <span class="value">{{ formatUptime(systemData?.uptime_seconds || 0) }}</span>
              </div>
              <div class="system-item">
                <span class="label">Python 版本</span>
                <span class="value">{{ systemData?.python_version || '-' }}</span>
              </div>
            </div>
          </ElCard>
        </div>
      </ElTabPane>

      <!-- Tab 2: 应用监控 -->
      <ElTabPane label="应用监控" name="app">
        <div class="action-bar mb-4">
          <ElButton type="primary" :loading="loadingApp" @click="handleRefreshApp">
            <ArtSvgIcon icon="ri:refresh-line" />
            刷新数据
          </ElButton>
          <ElTag type="info">最后更新: {{ appLastUpdateTime }}</ElTag>
        </div>

        <div class="dashboard-grid">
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

          <!-- 熔断器状态 -->
          <ElCard class="dashboard-card" shadow="hover">
            <template #header>
              <span class="card-title">
                <ArtSvgIcon icon="ri:toggle-line" />
                CircuitBreaker 状态
              </span>
            </template>
            <div ref="circuitBreakerChartRef" class="chart-container"></div>
          </ElCard>

          <!-- 系统资源仪表盘 -->
          <ElCard class="dashboard-card" shadow="hover">
            <template #header>
              <span class="card-title">
                <ArtSvgIcon icon="ri:computer-line" />
                系统资源（Prometheus）
              </span>
            </template>
            <div ref="systemResourceChartRef" class="chart-container"></div>
          </ElCard>
        </div>
      </ElTabPane>
    </ElTabs>
  </div>
</template>

<script setup lang="tsx">
  import { ref, onMounted, onUnmounted, computed, nextTick, watch } from 'vue'
  import {
    Refresh,
    Cpu,
    Memo,
    FolderOpened,
    Connection,
    Upload,
    Download,
    List,
    Monitor,
    SuccessFilled,
    WarningFilled,
    CircleCloseFilled
  } from '@element-plus/icons-vue'
  import ArtSvgIcon from '@/components/core/base/art-svg-icon/index.vue'
  import dayjs from 'dayjs'
  import { useServerMetrics } from './composables/useServerMetrics'
  import { useServerCharts } from './composables/useServerCharts'
  import { useAppMetrics } from './composables/useAppMetrics'

  defineOptions({ name: 'MonitorServerMonitor' })

  // ── Tab ──────────────────────────────────────────
  const activeTab = ref<'system' | 'app'>('system')

  // ── Composables ──────────────────────────────────
  const {
    loadingSystem,
    healthData,
    cpuData,
    memoryData,
    diskData,
    networkData,
    processData,
    systemData,
    fetchData,
    startAutoRefresh,
    stopAutoRefresh
  } = useServerMetrics()

  const { loadingApp, appLastUpdateTime, appData, fetchAppData } = useAppMetrics()

  // ── Chart DOM Refs ────────────────────────────────
  const cpuChartRef = ref<HTMLElement>()
  const memoryChartRef = ref<HTMLElement>()
  const latencyChartRef = ref<HTMLElement>()
  const slowRequestChartRef = ref<HTMLElement>()
  const cacheHitRateChartRef = ref<HTMLElement>()
  const dbQueryChartRef = ref<HTMLElement>()
  const circuitBreakerChartRef = ref<HTMLElement>()
  const systemResourceChartRef = ref<HTMLElement>()

  const charts = useServerCharts(
    cpuChartRef,
    memoryChartRef,
    latencyChartRef,
    slowRequestChartRef,
    cacheHitRateChartRef,
    dbQueryChartRef,
    circuitBreakerChartRef,
    systemResourceChartRef
  )

  // ── 健康状态计算 ──────────────────────────────────
  const healthStatusClass = computed(() => `status-${healthData.value?.status || 'error'}`)

  const healthStatusIcon = computed(() => {
    const iconMap: Record<string, any> = {
      ok: SuccessFilled,
      healthy: SuccessFilled,
      degraded: WarningFilled,
      warning: WarningFilled,
      critical: CircleCloseFilled,
      error: CircleCloseFilled
    }
    return iconMap[healthData.value?.status || 'error'] || CircleCloseFilled
  })

  const healthStatusText = computed(() => {
    const textMap: Record<string, string> = {
      ok: '系统运行正常',
      healthy: '系统运行正常',
      degraded: '系统存在警告',
      warning: '系统存在警告',
      critical: '系统状态严重',
      error: '系统检查失败'
    }
    return textMap[healthData.value?.status || 'error'] || '未知状态'
  })

  const getIssueType = (level: string) => {
    const map: Record<string, any> = { critical: 'danger', warning: 'warning', info: 'info' }
    return map[level] || 'info'
  }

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

  const formatTime = (time?: string) => (time ? dayjs(time).format('YYYY-MM-DD HH:mm:ss') : '-')

  const formatUptime = (seconds: number) => {
    const days = Math.floor(seconds / 86400)
    const hours = Math.floor((seconds % 86400) / 3600)
    const minutes = Math.floor((seconds % 3600) / 60)
    return `${days}天 ${hours}小时 ${minutes}分钟`
  }

  // ── 系统资源刷新 ─────────────────────────────────
  const handleRefresh = async () => {
    await fetchData()
    await nextTick()
    if (!charts.isSystemChartsInit()) {
      charts.initSystemCharts(cpuData.value, memoryData.value)
    } else {
      charts.updateCpuChart(cpuData.value)
      charts.updateMemoryChart(memoryData.value)
    }
  }

  // ── 应用监控刷新 ─────────────────────────────────
  const handleRefreshApp = async () => {
    await fetchAppData()
    charts.refreshAppCharts(appData.value)
  }

  // ── Tab 切换：延迟初始化应用监控图表 ─────────────
  watch(activeTab, async (val) => {
    if (val === 'app') {
      if (appData.value.httpLatency.length === 0) await fetchAppData()
      if (!charts.isAppChartsInit()) charts.initAppCharts(appData.value)
    }
  })

  // ── 生命周期 ──────────────────────────────────────
  onMounted(async () => {
    await fetchData()
    await nextTick()
    charts.initSystemCharts(cpuData.value, memoryData.value)
    startAutoRefresh(async () => {
      if (!charts.isSystemChartsInit()) {
        charts.initSystemCharts(cpuData.value, memoryData.value)
      } else {
        charts.updateCpuChart(cpuData.value)
        charts.updateMemoryChart(memoryData.value)
      }
    })
    window.addEventListener('resize', charts.handleResize)
    charts.setupResizeObserver(() => charts.initSystemCharts(cpuData.value, memoryData.value))
  })

  onUnmounted(() => {
    stopAutoRefresh()
    charts.disposeAll()
    window.removeEventListener('resize', charts.handleResize)
  })
</script>

<style scoped lang="scss">
  .server-monitor {
    min-height: 100%;
    padding: 16px;
    background: var(--el-bg-color-page, var(--art-gray-200));
  }

  .monitor-tabs {
    :deep(.el-tabs__header) {
      margin-bottom: 16px;
    }
  }

  // ── 系统资源 Tab ────────────────────────────────
  .health-card {
    margin-bottom: 16px;

    .health-status {
      display: flex;
      gap: 24px;
      align-items: center;

      .status-icon {
        display: flex;
        align-items: center;
        justify-content: center;
        width: 80px;
        height: 80px;
        border-radius: 50%;

        &.status-ok,
        &.status-healthy {
          color: var(--el-color-success, var(--art-success));
          background: var(--el-color-success-light-9, var(--art-gray-100));
        }

        &.status-degraded,
        &.status-warning {
          color: var(--el-color-warning, var(--art-warning));
          background: var(--el-color-warning-light-9, #fef0e6);
        }

        &.status-critical,
        &.status-error {
          color: var(--el-color-danger, var(--art-error));
          background: var(--el-color-danger-light-9, var(--art-gray-100));
        }
      }

      .status-info {
        flex: 1;

        h2 {
          margin: 0 0 8px;
          font-size: 24px;
          font-weight: 600;
        }

        .timestamp {
          margin: 0 0 12px;
          font-size: 14px;
          color: var(--el-text-color-secondary, var(--art-gray-600));
        }

        .issues {
          display: flex;
          flex-wrap: wrap;
          gap: 8px;
        }
      }

      .refresh-btn {
        margin-left: auto;
      }
    }
  }

  .metrics-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
    gap: 16px;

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

      .network-content {
        display: flex;
        gap: 24px;
        padding: 16px 0;

        .network-item {
          display: flex;
          flex: 1;
          gap: 16px;
          align-items: center;
          padding: 16px;
          background: var(--el-fill-color-light, var(--art-gray-200));
          border-radius: 8px;

          .network-icon {
            display: flex;
            align-items: center;
            justify-content: center;
            width: 48px;
            height: 48px;
            font-size: 24px;
            border-radius: 50%;

            &.upload {
              color: var(--art-primary);
              background: var(--el-color-primary-light-9);
            }

            &.download {
              color: var(--art-success);
              background: var(--art-gray-100);
            }
          }

          .network-info {
            flex: 1;

            .network-label {
              margin-bottom: 4px;
              font-size: 13px;
              color: var(--el-text-color-secondary, var(--art-gray-600));
            }

            .network-value {
              font-size: 18px;
              font-weight: 600;
              color: var(--el-text-color-primary, var(--art-gray-900));
            }
          }
        }
      }

      .process-content,
      .system-content {
        .process-item,
        .system-item {
          display: flex;
          justify-content: space-between;
          padding: 12px 0;

          &:not(:last-child) {
            border-bottom: 1px solid var(--art-gray-300);
          }

          .label {
            font-size: 14px;
            color: var(--el-text-color-secondary, var(--art-gray-600));
          }

          .value {
            font-size: 14px;
            font-weight: 500;
            color: var(--el-text-color-primary, var(--art-gray-900));
          }
        }
      }
    }
  }

  // ── 应用监控 Tab ────────────────────────────────
  .action-bar {
    display: flex;
    gap: 12px;
    align-items: center;
  }

  .mb-4 {
    margin-bottom: 16px;
  }

  .dashboard-grid {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 16px;

    @media (width <= 1280px) {
      grid-template-columns: 1fr;
    }
  }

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

  @media (width <= 1280px) {
    .metrics-grid {
      grid-template-columns: repeat(auto-fit, minmax(350px, 1fr)) !important;
    }
  }
</style>
