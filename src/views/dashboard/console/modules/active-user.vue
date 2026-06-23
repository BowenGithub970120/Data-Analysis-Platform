<template>
  <div class="art-card h-105 p-4 box-border mb-5 max-sm:mb-4">
    <!-- 骨架屏 -->
    <el-skeleton v-if="loading" animated>
      <template #template>
        <div class="mb-3">
          <el-skeleton-item variant="text" style="width: 30%; height: 16px; margin-bottom: 8px" />
          <el-skeleton-item variant="text" style="width: 100%; height: 12px; border-radius: 6px" />
        </div>
        <div class="mb-3">
          <el-skeleton-item variant="text" style="width: 30%; height: 16px; margin-bottom: 8px" />
          <el-skeleton-item variant="text" style="width: 100%; height: 12px; border-radius: 6px" />
        </div>
        <div class="mb-3">
          <el-skeleton-item variant="text" style="width: 30%; height: 16px; margin-bottom: 8px" />
          <el-skeleton-item variant="text" style="width: 100%; height: 12px; border-radius: 6px" />
        </div>
        <div class="mt-5 pt-4 border-t border-g-300">
          <el-skeleton-item variant="text" style="width: 40%; height: 20px; margin: 0 auto" />
        </div>
      </template>
    </el-skeleton>

    <template v-else>
      <div class="art-card-header mb-3">
        <div class="title">
          <h4>系统资源</h4>
          <p class="text-xs text-g-500">实时服务器资源监控</p>
        </div>
      </div>

      <!-- CPU -->
      <div class="mb-3">
        <div class="flex-cb mb-1">
          <span class="text-sm text-g-700">CPU</span>
          <span class="text-sm font-medium" :class="usageColor(resources.cpu)"
            >{{ resources.cpu }}%</span
          >
        </div>
        <ElProgress
          :percentage="resources.cpu"
          :color="progressColor(resources.cpu)"
          :stroke-width="6"
          :show-text="false"
        />
      </div>

      <!-- 内存 -->
      <div class="mb-3">
        <div class="flex-cb mb-1">
          <span class="text-sm text-g-700">内存</span>
          <span class="text-sm font-medium" :class="usageColor(resources.memory)"
            >{{ resources.memory }}%</span
          >
        </div>
        <ElProgress
          :percentage="resources.memory"
          :color="progressColor(resources.memory)"
          :stroke-width="6"
          :show-text="false"
        />
      </div>

      <!-- 磁盘 -->
      <div class="mb-3">
        <div class="flex-cb mb-1">
          <span class="text-sm text-g-700">磁盘</span>
          <span class="text-sm font-medium" :class="usageColor(resources.disk)"
            >{{ resources.disk }}%</span
          >
        </div>
        <ElProgress
          :percentage="resources.disk"
          :color="progressColor(resources.disk)"
          :stroke-width="6"
          :show-text="false"
        />
      </div>

      <!-- 网络 -->
      <div class="mt-5">
        <h5 class="text-sm text-g-600 mb-2">网络流量</h5>
        <div class="flex-cb mb-1">
          <span class="text-xs text-g-500">入站</span>
          <span class="text-xs text-g-700">{{ formatBytes(resources.networkIn) }}/s</span>
        </div>
        <div class="flex-cb">
          <span class="text-xs text-g-500">出站</span>
          <span class="text-xs text-g-700">{{ formatBytes(resources.networkOut) }}/s</span>
        </div>
      </div>

      <!-- 运行时间 -->
      <div class="flex-c mt-5 pt-4 border-t border-g-300">
        <div class="text-center flex-1">
          <p class="text-lg font-medium text-g-900">{{ resources.uptimeDisplay }}</p>
          <p class="text-xs text-g-500">运行时长</p>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { ref, onMounted } from 'vue'
  import { fetchDashboardData } from '@/api/dashboard'

  const loading = ref(true)

  const resources = ref({
    cpu: 0,
    memory: 0,
    disk: 0,
    networkIn: 0,
    networkOut: 0,
    uptimeDisplay: '--'
  })

  /** 使用率颜色 */
  function usageColor(value: number): string {
    if (value > 80) return 'text-danger'
    if (value > 60) return 'text-warning'
    return 'text-success'
  }

  /** 进度条颜色 */
  function progressColor(value: number): string {
    if (value > 80) return 'var(--art-error)'
    if (value > 60) return 'var(--art-warning)'
    return 'var(--art-success)'
  }

  /** 格式化字节数 */
  function formatBytes(bytes: number): string {
    if (bytes <= 0) return '0 B'
    if (bytes < 1024) return `${bytes.toFixed(1)} B`
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
    if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
    return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`
  }

  async function loadData() {
    try {
      const data = await fetchDashboardData()
      resources.value = {
        cpu: data.systemResources.cpu,
        memory: data.systemResources.memory,
        disk: data.systemResources.disk,
        networkIn: data.systemResources.network_in,
        networkOut: data.systemResources.network_out,
        uptimeDisplay: data.systemResources.uptimeDisplay
      }
    } catch (error: unknown) {
      console.error('[active-user] error:', error)
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    loadData()
  })
</script>
