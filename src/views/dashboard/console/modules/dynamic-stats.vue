<template>
  <div class="art-card h-128 p-5 mb-5 max-sm:mb-4">
    <!-- 骨架屏 -->
    <el-skeleton v-if="loading" animated>
      <template #template>
        <div class="art-card-header mb-3">
          <el-skeleton-item variant="text" style="width: 30%; height: 18px" />
        </div>
        <div class="mt-2 h-9/10 overflow-auto">
          <div v-for="n in 3" :key="n" class="flex-cb py-2 border-b border-g-200">
            <el-skeleton-item variant="text" style="width: 40%; height: 14px" />
            <div class="flex items-center gap-2">
              <el-skeleton-item variant="text" style="width: 40px; height: 14px" />
              <el-skeleton-item variant="text" style="width: 50px; height: 14px" />
            </div>
          </div>
          <div class="mt-4 pt-4 border-t border-g-200">
            <el-skeleton-item variant="text" style="width: 30%; height: 14px; margin-bottom: 8px" />
            <div v-for="n in 3" :key="n" class="flex-cb text-xs text-g-600 py-1">
              <el-skeleton-item variant="text" style="width: 40%; height: 12px" />
              <el-skeleton-item variant="text" style="width: 50%; height: 12px" />
            </div>
          </div>
        </div>
      </template>
    </el-skeleton>

    <template v-else>
      <div class="art-card-header">
        <div class="title">
          <h4>服务状态</h4>
          <p class="text-xs text-g-500">熔断器与网关健康</p>
        </div>
      </div>

      <div class="mt-2 h-9/10 overflow-auto">
        <ElScrollbar>
          <!-- 熔断器状态 -->
          <div v-if="breakers.length > 0" class="mb-4">
            <p class="text-xs text-g-500 mb-2">熔断器</p>
            <div
              v-for="item in breakers"
              :key="item.name"
              class="flex-cb py-2 border-b border-g-200 last:border-b-0 text-sm"
            >
              <span class="text-g-800">{{ item.name }}</span>
              <div class="flex items-center gap-2">
                <span class="text-xs" :class="breakerStateColor(item.state)">
                  {{ breakerStateLabel(item.state) }}
                </span>
                <span class="text-xs text-g-500">
                  {{ item.success_count }}/{{ item.total_requests }}
                </span>
              </div>
            </div>
          </div>

          <!-- 空状态 -->
          <div v-if="breakers.length === 0" class="flex-cc flex-col h-40 text-g-500 text-sm">
            <ArtSvgIcon icon="ri:shield-check-line" class="text-3xl mb-2" />
            <p>暂无服务状态数据</p>
          </div>

          <!-- 系统信息 -->
          <div class="mt-4 pt-4 border-t border-g-200">
            <p class="text-xs text-g-500 mb-2">版本信息</p>
            <div class="flex-cb text-xs text-g-600 py-1">
              <span>系统版本</span>
              <span>{{ appVersion }}</span>
            </div>
            <div class="flex-cb text-xs text-g-600 py-1">
              <span>前端技术栈</span>
              <span>Vue 3 + Element Plus</span>
            </div>
            <div class="flex-cb text-xs text-g-600 py-1">
              <span>后端技术栈</span>
              <span>FastAPI + Supabase</span>
            </div>
          </div>
        </ElScrollbar>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  // 审计#9: 类型错误已修复
  import { ref, onMounted } from 'vue'
  import { fetchDashboardData } from '@/api/dashboard'

  const loading = ref(true)

  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const breakers = ref<any[]>([])
  const appVersion = ref('--')

  function breakerStateLabel(state: string): string {
    const map: Record<string, string> = {
      closed: '关闭',
      open: '打开',
      half_open: '半开'
    }
    return map[state] || state
  }

  function breakerStateColor(state: string): string {
    const map: Record<string, string> = {
      closed: 'text-success',
      open: 'text-danger',
      half_open: 'text-warning'
    }
    return map[state] || ''
  }

  async function loadData() {
    try {
      const data = await fetchDashboardData()
      breakers.value = data.circuitBreakers || []
      appVersion.value = data.systemResources?.version || '--'
    } catch (error: unknown) {
      console.error('[dynamic-stats] error:', error)
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    loadData()
  })
</script>
