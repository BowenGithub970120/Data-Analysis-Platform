<template>
  <ElRow :gutter="20" class="flex">
    <!-- 骨架屏加载状态 -->
    <template v-if="loading">
      <ElCol v-for="n in 4" :key="n" :sm="12" :md="6" :lg="6">
        <div class="art-card relative flex flex-col justify-center h-35 px-5 mb-5 max-sm:mb-4">
          <el-skeleton animated>
            <template #template>
              <el-skeleton-item variant="text" style="width: 40%; height: 16px" />
              <el-skeleton-item variant="text" style="width: 60%; height: 28px; margin-top: 12px" />
              <el-skeleton-item variant="text" style="width: 70%; height: 12px; margin-top: 8px" />
            </template>
          </el-skeleton>
        </div>
      </ElCol>
    </template>

    <ElCol v-else v-for="card in cards" :key="card.label" :sm="12" :md="6" :lg="6">
      <div class="art-card relative flex flex-col justify-center h-35 px-5 mb-5 max-sm:mb-4">
        <span class="text-g-700 text-sm">{{ card.label }}</span>
        <ArtCountTo
          v-if="card.showNumber"
          class="text-[26px] font-medium mt-2"
          :target="card.value"
          :duration="1300"
        />
        <span v-else class="text-[26px] font-medium mt-2" :class="card.statusColor">
          {{ card.statusText }}
        </span>
        <p class="text-xs text-g-600 mt-1">{{ card.subtitle }}</p>
        <div
          class="absolute top-0 bottom-0 right-5 m-auto size-12.5 rounded-xl flex-cc bg-theme/10"
        >
          <ArtSvgIcon :icon="card.icon" class="text-xl text-theme" />
        </div>
      </div>
    </ElCol>
  </ElRow>
</template>

<script setup lang="ts">
  import { ref, onMounted } from 'vue'
  import { fetchDashboardData, type DashboardStatusCards } from '@/api/dashboard'

  interface StatusCard {
    label: string
    icon: string
    value: number
    showNumber: boolean
    statusText: string
    statusColor: string
    subtitle: string
  }

  const loading = ref(true)

  /** 默认数据：API 不可用时的降级展示 */
  const cards = ref<StatusCard[]>([
    {
      label: '系统健康',
      icon: 'ri:heart-pulse-line',
      value: 0,
      showNumber: false,
      statusText: '加载中...',
      statusColor: 'text-g-500',
      subtitle: '正在获取系统状态'
    },
    {
      label: 'CPU 使用率',
      icon: 'ri:cpu-line',
      value: 0,
      showNumber: true,
      statusText: '',
      statusColor: '',
      subtitle: '--'
    },
    {
      label: '内存使用率',
      icon: 'ri:database-2-line',
      value: 0,
      showNumber: true,
      statusText: '',
      statusColor: '',
      subtitle: '--'
    },
    {
      label: '磁盘使用率',
      icon: 'ri:hard-drive-2-line',
      value: 0,
      showNumber: true,
      statusText: '',
      statusColor: '',
      subtitle: '--'
    }
  ])

  /** 从 API 加载真实数据 */
  async function loadData() {
    loading.value = true
    try {
      const data = await fetchDashboardData()
      const s = data.statusCards

      cards.value = [
        {
          label: '系统健康',
          icon: 'ri:heart-pulse-line',
          value: 0,
          showNumber: false,
          statusText:
            s.healthStatus === 'ok' ? '正常' : s.healthStatus === 'degraded' ? '降级' : '异常',
          statusColor:
            s.healthStatus === 'ok'
              ? 'text-success'
              : s.healthStatus === 'degraded'
                ? 'text-warning'
                : 'text-danger',
          subtitle: s.healthStatus === 'ok' ? '所有服务正常运行' : '部分服务异常'
        },
        {
          label: 'CPU 使用率',
          icon: 'ri:cpu-line',
          value: s.cpuUsage,
          showNumber: true,
          statusText: '',
          statusColor: '',
          subtitle: `${data.systemResources.uptimeDisplay}运行中`
        },
        {
          label: '内存使用率',
          icon: 'ri:database-2-line',
          value: s.memoryUsage,
          showNumber: true,
          statusText: '',
          statusColor: '',
          subtitle:
            s.memoryUsage > 80 ? '内存使用偏高' : s.memoryUsage > 60 ? '正常范围' : '资源充裕'
        },
        {
          label: '磁盘使用率',
          icon: 'ri:hard-drive-2-line',
          value: s.diskUsage,
          showNumber: true,
          statusText: '',
          statusColor: '',
          subtitle: s.diskUsage > 80 ? '磁盘空间紧张' : s.diskUsage > 60 ? '正常范围' : '空间充裕'
        }
      ]
    } catch (error: unknown) {
      console.error('[card-list] error:', error)
      cards.value[0] = {
        label: '系统健康',
        icon: 'ri:heart-pulse-line',
        value: 0,
        showNumber: false,
        statusText: '无法连接',
        statusColor: 'text-danger',
        subtitle: '后端服务不可达'
      }
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    loadData()
  })
</script>
