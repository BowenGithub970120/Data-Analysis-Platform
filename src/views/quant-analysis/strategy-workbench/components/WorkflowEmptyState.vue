<template>
  <div class="sw-empty">
    <QuantEmptyState
      type="no-data"
      title="暂无工作流"
      description="创建你的第一个工作流，开启量化策略研发"
      primary-action="新建工作流"
      show-default-action
      @primary-action="goCreate"
    />
  </div>
</template>

<script setup lang="ts">
  import { useRouter } from 'vue-router'
  import QuantEmptyState from '@/components/quant-analysis/QuantEmptyState.vue'

  const router = useRouter()

  // P1 阶段：跳到独立的新建页/打开创建弹窗（当前 workflow 模块无 /new 路由，先落到列表页）
  const goCreate = (): void => {
    router.push('/quant-analysis/workflow')
  }
</script>

<style lang="scss" scoped>
  .sw-empty {
    padding: var(--space-xl) 0;
  }
</style>
