<template>
  <div class="art-card p-5 h-128 overflow-hidden mb-5 max-sm:mb-4">
    <!-- 骨架屏 -->
    <el-skeleton v-if="loading" animated>
      <template #template>
        <div class="art-card-header mb-3">
          <el-skeleton-item variant="text" style="width: 30%; height: 18px" />
        </div>
        <div v-for="n in 4" :key="n" class="flex-cb py-2">
          <el-skeleton-item variant="text" style="width: 20%; height: 14px" />
          <el-skeleton-item variant="text" style="width: 50%; height: 14px" />
          <el-skeleton-item variant="text" style="width: 15%; height: 14px" />
          <el-skeleton-item variant="text" style="width: 25%; height: 14px" />
        </div>
      </template>
    </el-skeleton>

    <template v-else>
      <div class="art-card-header">
        <div class="title">
          <h4>最近事件</h4>
          <p class="text-xs text-g-500">系统事件与活动</p>
        </div>
      </div>

      <ArtTable
        v-if="events.length > 0"
        class="w-full mt-3"
        :data="events"
        style="width: 100%"
        size="small"
        table-layout="auto"
        :border="false"
        :stripe="false"
        :header-cell-style="{ background: 'transparent' }"
      >
        <template #default>
          <ElTableColumn label="类型" prop="type" width="80">
            <template #default="scope">
              <ElTag :type="eventTagType(scope.row.type)" size="small" effect="plain">
                {{ eventTypeLabel(scope.row.type) }}
              </ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn label="事件" prop="message" min-width="160" show-overflow-tooltip />
          <ElTableColumn label="级别" prop="level" width="70">
            <template #default="scope">
              <span class="text-xs" :class="levelColor(scope.row.level)">
                {{ levelLabel(scope.row.level) }}
              </span>
            </template>
          </ElTableColumn>
          <ElTableColumn label="时间" prop="time" width="120">
            <template #default="scope">
              <span class="text-xs text-g-500">{{ formatTime(scope.row.time) }}</span>
            </template>
          </ElTableColumn>
        </template>
      </ArtTable>

      <div v-else class="flex-cc h-4/5 text-g-500 text-sm">
        <ArtSvgIcon icon="ri:inbox-line" class="text-3xl mb-2" />
        <p>暂无最近事件</p>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  // 审计#9: 类型错误已修复
  import { ref, onMounted } from 'vue'
  import { fetchDashboardData, type RecentEvent } from '@/api/dashboard'

  const loading = ref(true)

  const events = ref<RecentEvent[]>([])

  function eventTypeLabel(type: string): string {
    const map: Record<string, string> = {
      alert: '告警',
      update: '更新',
      user: '用户',
      system: '系统'
    }
    return map[type] || type
  }

  function eventTagType(type: string): 'info' | 'success' | 'primary' | 'warning' | 'danger' {
    const map: Record<string, string> = {
      alert: 'danger',
      update: 'warning',
      user: 'primary',
      system: 'info'
    }
    return (map[type] as 'info' | 'success' | 'primary' | 'warning' | 'danger') || 'info'
  }

  function levelColor(level: string): string {
    const map: Record<string, string> = {
      critical: 'text-danger',
      warning: 'text-warning',
      info: 'text-info',
      success: 'text-success'
    }
    return map[level] || ''
  }

  function levelLabel(level: string): string {
    const map: Record<string, string> = {
      critical: '严重',
      warning: '警告',
      info: '信息',
      success: '正常'
    }
    return map[level] || level
  }

  function formatTime(iso: string): string {
    if (!iso) return '--'
    const d = new Date(iso)
    return `${d.getMonth() + 1}/${d.getDate()} ${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`
  }

  async function loadData() {
    try {
      const data = await fetchDashboardData()
      events.value = data.recentEvents
    } catch (error: unknown) {
      console.error('[new-user] error:', error)
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    loadData()
  })
</script>
