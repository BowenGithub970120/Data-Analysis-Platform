<template>
  <div class="art-card h-105 p-5 mb-5 max-sm:mb-4">
    <!-- 骨架屏 -->
    <el-skeleton v-if="loading" animated>
      <template #template>
        <div class="art-card-header mb-3">
          <el-skeleton-item variant="text" style="width: 40%; height: 18px" />
        </div>
        <div class="grid grid-cols-2 gap-3 mt-3">
          <el-skeleton-item
            v-for="n in 4"
            :key="n"
            variant="text"
            style="height: 60px; border-radius: 8px"
          />
        </div>
        <div class="mt-5 pt-4 border-t border-g-200">
          <el-skeleton-item variant="text" style="width: 30%; height: 14px; margin-bottom: 8px" />
          <div class="flex gap-2">
            <el-skeleton-item
              v-for="n in 4"
              :key="n"
              variant="text"
              style="width: 60px; height: 24px; border-radius: 4px"
            />
          </div>
        </div>
      </template>
    </el-skeleton>

    <template v-else>
      <div class="art-card-header">
        <div class="title">
          <h4>业务概览</h4>
          <p class="text-xs text-g-500">核心业务指标总览</p>
        </div>
      </div>

      <!-- 业务统计卡片 -->
      <div class="grid grid-cols-2 gap-3 mt-3">
        <div class="border border-g-300 rounded-lg p-3 text-center">
          <p
            class="text-2xl font-bold"
            :class="stats.strategyCount > 0 ? 'text-theme' : 'text-g-400'"
          >
            {{ stats.strategyCount }}
          </p>
          <p class="text-xs text-g-500 mt-1">策略总数</p>
        </div>
        <div class="border border-g-300 rounded-lg p-3 text-center">
          <p
            class="text-2xl font-bold"
            :class="stats.backtestCount > 0 ? 'text-theme' : 'text-g-400'"
          >
            {{ stats.backtestCount }}
          </p>
          <p class="text-xs text-g-500 mt-1">回测总数</p>
        </div>
        <div class="border border-g-300 rounded-lg p-3 text-center">
          <p
            class="text-2xl font-bold"
            :class="stats.factorCount > 0 ? 'text-theme' : 'text-g-400'"
          >
            {{ stats.factorCount }}
          </p>
          <p class="text-xs text-g-500 mt-1">因子总数</p>
        </div>
        <div class="border border-g-300 rounded-lg p-3 text-center">
          <p
            class="text-2xl font-bold"
            :class="stats.activeDataSources > 0 ? 'text-theme' : 'text-g-400'"
          >
            {{ stats.activeDataSources }}
          </p>
          <p class="text-xs text-g-500 mt-1">数据源</p>
        </div>
      </div>

      <!-- 快速跳转 -->
      <div class="mt-5 pt-4 border-t border-g-200">
        <p class="text-xs text-g-500 mb-2">快速操作</p>
        <div class="flex gap-2 flex-wrap">
          <ElButton size="small" text @click="$router.push('/quant-analysis/strategy')">
            策略管理
          </ElButton>
          <ElButton size="small" text @click="$router.push('/quant-analysis/backtest')">
            回测中心
          </ElButton>
          <ElButton size="small" text @click="$router.push('/quant-analysis/factor')">
            因子分析
          </ElButton>
          <ElButton size="small" text @click="$router.push('/data-center')"> 数据中心 </ElButton>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { ref, onMounted } from 'vue'
  import { fetchDashboardData, type CoreBusinessStats } from '@/api/dashboard'

  const loading = ref(true)

  const stats = ref<CoreBusinessStats>({
    strategyCount: 0,
    backtestCount: 0,
    factorCount: 0,
    activeDataSources: 0
  })

  async function loadData() {
    try {
      const data = await fetchDashboardData()
      stats.value = data.businessStats
    } catch (error: unknown) {
      console.error('[sales-overview] error:', error)
      // 保持默认值
    } finally {
      loading.value = false
    }
  }

  onMounted(() => {
    loadData()
  })
</script>
