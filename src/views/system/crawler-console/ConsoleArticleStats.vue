<template>
  <section class="cc-art-src" aria-label="资讯数据源明细">
    <div class="cc-art-src__head">
      <h4 class="cc-art-src__title">资讯数据源明细</h4>
      <span class="cc-art-src__meta">{{ sourceRows.length }} 个数据源</span>
    </div>
    <div v-if="sourceRows.length > 0" class="cc-art-src__list">
      <div v-for="s in sourceRows" :key="s.name" class="cc-art-src__row">
        <span class="cc-art-src__name">{{ s.name }}</span>
        <span class="cc-art-src__count">{{ s.count }} 条</span>
      </div>
    </div>
    <p v-else class="cc-art-src__empty">暂无来源数据，请先触发爬取</p>
  </section>
</template>

<script setup lang="ts">
  /**
   * ConsoleArticleStats — 设置抽屉「资讯数据源明细」独立设置域。
   * 只读 store.stats.sources（由主页面 useArticleCrawl 统一加载），不另起轮询。
   * 明细列表自带上下滚动，随数据源增多不撑高抽屉、不挤压其它设置域。
   */
  import { computed } from 'vue'
  import { useCrawlerStore } from '@/store/modules/industry-news'

  const store = useCrawlerStore()
  const sourceRows = computed(() => store.stats.sources ?? [])

  async function loadDomain(): Promise<void> {
    await store.fetchStats()
  }

  async function saveDomain(): Promise<void> {
    // 只读统计域，无配置可保存
  }

  defineExpose({ loadDomain, saveDomain })
</script>

<style scoped lang="scss" src="./styles/console-article-stats.scss"></style>
