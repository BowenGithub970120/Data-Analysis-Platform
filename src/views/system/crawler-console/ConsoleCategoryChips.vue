<template>
  <div class="console-category-chips">
    <div class="flex items-center gap-2 flex-wrap min-w-0">
      <span class="text-xs text-g-700 shrink-0">内容分类</span>
      <button
        v-for="cat in visibleCategories"
        :key="cat.name"
        type="button"
        class="console-category-chips__chip"
        :class="{ 'is-active': selected === cat.name }"
        :aria-pressed="selected === cat.name"
        @click="handleSelect(cat.name)"
      >
        <span>{{ cat.name }}</span>
        <span class="console-category-chips__count">{{ cat.count }}</span>
      </button>
      <span v-if="visibleCategories.length === 0" class="text-xs text-g-600">暂无分类统计</span>
    </div>

    <div v-if="selected" class="flex items-center gap-2 shrink-0">
      <span class="text-xs text-g-700">筛选中：{{ selected }}</span>
      <ElButton link size="small" @click="handleSelect('')">清除 ×</ElButton>
      <ElButton link type="primary" size="small" @click="emit('open-filter-rules')">
        调整过滤规则
      </ElButton>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { useCrawlerStore } from '@/store/modules/industry-news'

  defineProps<{
    selected?: string | null
  }>()

  const emit = defineEmits<{
    (e: 'update:selected', value: string | null): void
    (e: 'open-filter-rules'): void
  }>()

  const crawlerStore = useCrawlerStore()
  const visibleCategories = computed(() =>
    crawlerStore.stats.categories.filter((cat) => Number(cat.count) > 0)
  )

  /** 仅过滤左栏来源分布，严禁切 Tab */
  function handleSelect(name: string): void {
    emit('update:selected', name || null)
  }
</script>

<style scoped lang="scss">
  .console-category-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    justify-content: space-between;
    min-height: 32px;
  }

  .console-category-chips__chip {
    display: inline-flex;
    gap: 4px;
    align-items: center;
    padding: 4px 8px;
    font-size: 12px;
    color: var(--art-gray-700);
    cursor: pointer;
    background: var(--default-box-color);
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-md);
  }

  .console-category-chips__chip:hover {
    border-color: var(--el-color-primary);
  }

  .console-category-chips__chip.is-active {
    color: var(--el-color-primary);
    background: var(--art-active-color);
    border-color: var(--el-color-primary);
  }

  .console-category-chips__count {
    font-weight: 600;
    font-variant-numeric: tabular-nums;
  }
</style>
