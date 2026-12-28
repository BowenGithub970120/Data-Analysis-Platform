<template>
  <div class="cc-col" data-console-source-key="article">
    <div class="cc-col__head">
      <div>
        <h3 class="cc-col__title">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            aria-hidden="true"
          >
            <path d="M4 5h16M4 10h16M4 15h10M4 20h7" />
          </svg>
          资讯采集
        </h3>
        <p class="cc-col__subtitle">资讯源、公众号与来源分布统一控制</p>
      </div>
      <button
        v-auth="'system:crawler-console:config'"
        type="button"
        class="cc-col__link"
        @click="emit('open-settings', 'filter-rules')"
      >
        调整过滤规则
      </button>
    </div>

    <div class="cc-col__stats">
      <div v-for="stat in statCards" :key="stat.label" class="cc-col__stat">
        <span class="cc-col__stat-num" :class="stat.tone">{{ stat.value }}</span>
        <span class="cc-col__stat-label">{{ stat.label }}</span>
      </div>
    </div>

    <!-- C1 裁定：分类是静态统计，不可点选（store categories/sources 无关联映射，无法做真筛选） -->
    <div class="cc-col__chips" aria-label="内容分类统计">
      <template v-if="categoryChips.length > 0">
        <span v-for="cat in categoryChips" :key="cat.name" class="cc-col__chip">
          {{ cat.name }} {{ cat.count }}
        </span>
      </template>
      <span v-else class="cc-col__chip cc-col__chip--muted">暂无分类统计</span>
    </div>

    <div class="cc-col__sources">
      <template v-if="sourceRows.length > 0">
        <div v-for="s in sourceRows" :key="s.name" class="cc-col__source-row">
          <span class="cc-col__source-name">{{ s.name }}</span>
          <span class="cc-col__source-count">{{ s.count }} 条</span>
        </div>
      </template>
      <span v-else class="cc-col__chip cc-col__chip--muted">暂无来源数据，请先触发爬取</span>
    </div>

    <div class="cc-col__dates">
      <div v-for="field in dateFields" :key="field.id" class="cc-col__date-field">
        <label class="cc-col__date-label" :for="field.id">{{ field.label }}</label>
        <input :id="field.id" v-model="field.model.value" type="date" class="cc-col__date-input" />
      </div>
      <span class="cc-col__date-hint">留空则爬取最新资讯</span>
    </div>

    <div class="cc-col__actions">
      <button
        v-if="store.crawlStatus.running"
        v-auth="'system:crawler-console:stop'"
        type="button"
        class="cc-col__btn cc-col__btn--stop"
        @click="handleStopCrawl()"
      >
        取消爬取
      </button>
      <button
        v-else
        v-auth="'system:crawler-console:start'"
        type="button"
        class="cc-col__btn cc-col__btn--start"
        @click="handleCrawl()"
      >
        立即爬取
      </button>
      <button
        v-auth="'system:crawler-console:refresh'"
        type="button"
        class="cc-col__btn"
        @click="refreshProgress"
      >
        刷新进度
      </button>
      <button
        v-auth="'system:crawler-console:config'"
        type="button"
        class="cc-col__btn"
        @click="emit('open-settings', 'article-schedule')"
      >
        采集设置
      </button>
    </div>

    <ConsoleSourceBlock
      v-if="store.crawlStatus.running"
      name="资讯爬虫"
      state="running"
      :percent="progressBarWidth"
      :summary="`${progressSummary} · 完成 ${completedSpiderCount} / 失败 ${failedSpiderCount} / 待执行 ${pendingSpiderCount} · ${estimatedRemainingText}`"
      :spiders="spiderItems"
      empty-hint="暂无逐 spider 明细"
    />

    <div v-if="store.crawlStatus.last_result" class="cc-col__result">
      <span class="cc-col__result-label">最近爬取结果</span>
      <span class="cc-col__result-value" :class="lastResultToneClass">{{
        lastResultStatusText
      }}</span>
      <span v-if="store.crawlStatus.last_result.total_new !== undefined" class="cc-col__result-new">
        新增 {{ store.crawlStatus.last_result.total_new }} 篇
      </span>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleCrawlerColumn — 工作区左栏资讯栏（源 CrawlerPanel.vue 962 行瘦身）
   * 分类 chips 按裁定 C2 为静态统计；真实过滤能力在 filter-rules 设置域（右上入口直达）。
   * 旧版失效的 :category-filter 透传已删除（store categories/sources 无关联映射）。
   * 运行切片在 useArticleCrawl.ts（行数上限拆分，语义不改）。
   */
  import { computed, onActivated, onDeactivated, onMounted, onUnmounted } from 'vue'
  import ConsoleSourceBlock from './ConsoleSourceBlock.vue'
  import { useArticleCrawl } from './useArticleCrawl'

  const emit = defineEmits<{ (e: 'open-settings', domainKey: string): void }>()

  const {
    store,
    dateStart,
    dateEnd,
    progressSummary,
    progressBarWidth,
    completedSpiderCount,
    failedSpiderCount,
    pendingSpiderCount,
    estimatedRemainingText,
    spiderItems,
    lastResultStatusText,
    lastResultToneClass,
    refreshProgress,
    handleCrawl,
    handleStopCrawl,
    init,
    release
  } = useArticleCrawl()

  const statCards = computed(() => [
    { label: '文章总数', value: store.stats.total.toLocaleString(), tone: '' },
    { label: '今日新增', value: `+${store.stats.today_new}`, tone: 'cc-col__stat-num--primary' },
    {
      label: '最近更新',
      value: store.stats.last_crawl_time?.slice(5, 16) || '—',
      tone: 'cc-col__stat-num--sm'
    }
  ])
  const dateFields = [
    { id: 'cc-col-date-start', label: '起', model: dateStart },
    { id: 'cc-col-date-end', label: '至', model: dateEnd }
  ]
  const categoryChips = computed(() => (store.stats.categories ?? []).filter((c) => c.count > 0))
  const sourceRows = computed(() => store.stats.sources ?? [])

  // B4：资讯业务进度复用页面唯一调度节拍，不自启 5s 轮询（tick 消费在 useArticleCrawl）

  onMounted(() => void init())
  onActivated(() => void refreshProgress())
  onDeactivated(() => release())
  onUnmounted(() => release())
</script>

<style scoped lang="scss" src="./styles/console-crawler-column.scss"></style>
<style scoped lang="scss" src="./styles/console-crawler-column-actions.scss"></style>
