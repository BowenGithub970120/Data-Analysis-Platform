<!--
  GlobalSupplyDemandSection — 全球供需平衡总表（已废弃）
  
  旧版 7 国矩阵已移除。各国数据请使用 country-* 段查看单国 deep dive 视图。
  此 section 保留用于兼容现有 section 配置，显示迁移指引。
-->
<template>
  <ChainSection
    chain="balance"
    title="全球供需平衡表（已迁移）"
    :open="open"
    @update:open="(v) => $emit('update:open', v)"
  >
    <EmptyState
      title="全球供需平衡表已迁移"
      description="旧版 7 国矩阵已废弃。请使用下方各国 deep dive 视图查看单国供需平衡表数据（含预测年份 E 标记）。"
    />
  </ChainSection>
</template>

<script setup lang="ts">
  /**
   * GlobalSupplyDemandSection — 占位组件
   * 旧版 /global/balance 端点已移除,各国数据通过 /balance-sheet/{code} 获取。
   */
  defineOptions({ name: 'GlobalSupplyDemandSection' })

  import ChainSection from '../charts/ChainSection.vue'
  import EmptyState from '@views/market-analysis/_shared/EmptyState.vue'

  defineProps<{
    data: any
    open: boolean
  }>()

  defineEmits<{ 'update:open': [v: boolean] }>()
</script>
