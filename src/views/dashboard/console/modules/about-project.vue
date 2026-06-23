<template>
  <div class="art-card p-5 flex-b mb-5 max-sm:mb-4">
    <div class="flex-1">
      <h2 class="text-2xl font-medium">{{ systemName }}</h2>
      <p class="text-g-700 mt-1"> 集量化分析、市场数据、库存管理、系统监控于一体的数据平台 </p>
      <p class="text-g-700 mt-1"> 支持策略回测、因子分析、实时行情、爬虫数据采集与告警管理 </p>

      <div class="flex flex-wrap gap-3.5 mt-9">
        <div
          v-for="link in linkList"
          :key="link.label"
          class="w-60 flex-cb h-12.5 px-3.5 border border-g-300 c-p rounded-lg text-sm bg-g-100 duration-300 hover:-translate-y-1 max-sm:w-full"
          @click="goPage(link.route)"
        >
          <span class="text-g-700">{{ link.label }}</span>
          <ArtSvgIcon icon="ri:arrow-right-s-line" class="text-lg text-g-600" />
        </div>
      </div>
    </div>
    <img class="w-75 max-md:!hidden" src="@imgs/draw/draw1.png" alt="dashboard illustration" />
  </div>
</template>

<script setup lang="ts">
  import AppConfig from '@/config'
  import { useRouter } from 'vue-router'

  const router = useRouter()
  const systemName = AppConfig.systemInfo.name

  /** 快捷入口 - 链接到项目核心功能页面 */
  const linkList = [
    { label: '量化分析', route: '/quant-analysis' },
    { label: '行情分析', route: '/market-analysis' },
    { label: '库存分析', route: '/inventory-analysis' },
    { label: '监控管理', route: '/monitor' }
  ]

  const goPage = (route: string): void => {
    router.push(route)
  }
</script>
