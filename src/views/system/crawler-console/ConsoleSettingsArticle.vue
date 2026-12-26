<template>
  <div class="cc-settings-article">
    <!-- 基础调度 -->
    <h4 class="cc-settings__section-title">基础调度</h4>
    <div class="cc-settings__grid">
      <div class="cc-settings__row">
        <div class="min-w-0">
          <div class="cc-settings__label">启用自动定时爬取</div>
          <div class="cc-settings__desc">开启后按设定间隔自动触发</div>
        </div>
        <ElSwitch v-model="localConfig.enabled" />
      </div>
      <div v-if="localConfig.enabled" class="cc-settings__row">
        <div class="min-w-0">
          <div class="cc-settings__label">爬取间隔（小时）</div>
          <div class="cc-settings__desc">每隔多少小时自动执行一次全量爬取</div>
        </div>
        <ElInputNumber
          v-model="localConfig.interval_hours"
          :min="1"
          :max="168"
          class="cc-settings__num"
          @change="emit('dirty')"
        />
      </div>
    </div>

    <!-- 条数限制 -->
    <h4 class="cc-settings__section-title">条数限制</h4>
    <div class="cc-settings__grid">
      <div class="cc-settings__row">
        <div class="min-w-0">
          <div class="cc-settings__label">全局单次爬取上限（条）</div>
          <div class="cc-settings__desc">将同步覆盖下方所有数据源的单独限制</div>
        </div>
        <ElInputNumber
          v-model="localConfig.global_limit"
          :min="10"
          :max="1000"
          :step="10"
          :controls="false"
          class="cc-settings__num"
          @change="emit('dirty')"
        />
      </div>
      <div class="cc-settings__row">
        <span class="cc-settings__label">展开各数据源单独设置</span>
        <ElSwitch v-model="localConfig.show_limit_settings" @change="emit('dirty')" />
      </div>
    </div>
    <div v-if="localConfig.show_limit_settings" class="cc-settings__grid">
      <div v-for="spider in spiderList" :key="spider.key" class="cc-settings__row">
        <span class="cc-settings__label truncate">{{ spider.name }}</span>
        <ElInputNumber
          :model-value="localConfig.per_spider_limits?.[spider.key]"
          :min="1"
          :max="1000"
          :placeholder="`${localConfig.global_limit}`"
          :controls="false"
          size="small"
          class="cc-settings__num"
          @change="(val: number | undefined) => setSpiderLimit(spider.key, val)"
        />
      </div>
    </div>

    <!-- 数据源定时计划 -->
    <h4 class="cc-settings__section-title">数据源定时计划</h4>
    <div class="cc-settings__row">
      <span class="cc-settings__label">展开各数据源定时配置</span>
      <ElSwitch v-model="localConfig.show_spider_schedules" @change="emit('dirty')" />
    </div>
    <template v-if="localConfig.show_spider_schedules">
      <ElEmpty v-if="spiderSchedules.length === 0" :image-size="48">
        <template #description>
          <span class="cc-settings__desc">暂无定时任务</span>
        </template>
      </ElEmpty>
      <div v-else>
        <div
          v-for="schedule in spiderSchedules"
          :key="schedule.spider_name"
          class="cc-settings__row"
        >
          <div class="flex flex-1 items-center gap-2 min-w-0">
            <ElSwitch
              :model-value="schedule.enabled"
              size="small"
              @change="
                (val: string | number | boolean) =>
                  updateSchedule(schedule, Boolean(val), schedule.interval_hours)
              "
            />
            <span class="cc-settings__label truncate">{{ schedule.spider_title }}</span>
          </div>
          <div class="flex shrink-0 items-center gap-1">
            <span class="cc-settings__desc">每</span>
            <ElInputNumber
              :model-value="schedule.interval_hours"
              :min="1"
              :max="168"
              :controls="false"
              size="small"
              class="cc-settings__num-sm"
              @change="
                (val: number | undefined) =>
                  updateSchedule(schedule, schedule.enabled, val ?? schedule.interval_hours)
              "
            />
            <span class="cc-settings__desc">小时</span>
          </div>
        </div>
        <div class="flex justify-end pt-1">
          <ElButton size="small" text type="primary" @click="handleInitSchedules">
            重置为默认配置
          </ElButton>
        </div>
      </div>
    </template>

    <!-- 翻译服务 -->
    <ConsoleSettingsTranslate ref="translateRef" @save-draft="handleTranslateDraft" />

    <!-- 微信公众号凭据 -->
    <h4 class="cc-settings__section-title">微信公众号凭据</h4>
    <WechatPanel embedded />
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleSettingsArticle — article-schedule 域（26 项，语义自 CrawlerPanelSettings.vue 迁移）。
   * localConfig 承接编辑；saveDomain 时写回 store 并 saveSchedulerConfig（修复现网 embedded
   * 模式 localConfig 不回写 store 导致编辑丢失的缺陷）；定时计划沿用「变更即落库 + 标脏」。
   */
  import { onMounted, reactive, ref, watch } from 'vue'
  import type { SchedulerConfig } from '@/store/modules/industry-news'
  import { useCrawlerStore } from '@/store/modules/industry-news'
  import { useCrawlerSchedules } from './composables/useCrawlerSchedules'
  import { useCrawlerTranslate, type TranslateConfigData } from './composables/useCrawlerTranslate'
  import { useConsoleSettingsDrafts } from './composables/useConsoleSettingsDraft'
  import ConsoleSettingsTranslate from './ConsoleSettingsTranslate.vue'
  import WechatPanel from './WechatPanel.vue'

  const emit = defineEmits<{ (e: 'dirty'): void }>()

  const drafts = useConsoleSettingsDrafts()
  const crawlerStore = useCrawlerStore()
  const {
    spiderSchedules,
    spiderList,
    loadSpiderSchedules,
    updateSpiderSchedule,
    initSpiderSchedules
  } = useCrawlerSchedules()
  const translateRef = ref<{ loadDomain: () => Promise<void> } | null>(null)
  let schedulesLoaded = false

  // 本地副本，避免直接 mutate store reactive 对象（现网语义）
  const localConfig = reactive<SchedulerConfig>({ ...crawlerStore.schedulerConfig })
  watch(
    () => crawlerStore.schedulerConfig,
    (v) => Object.assign(localConfig, v),
    { deep: true }
  )

  function setSpiderLimit(spiderKey: string, val: number | undefined): void {
    localConfig.per_spider_limits = { ...localConfig.per_spider_limits, [spiderKey]: val ?? 0 }
    emit('dirty')
  }

  function updateSchedule(
    schedule: { spider_name: string; enabled: boolean; interval_hours: number },
    enabled: boolean,
    intervalHours: number
  ): void {
    void updateSpiderSchedule({
      spider_name: schedule.spider_name,
      enabled,
      interval_hours: intervalHours
    })
    emit('dirty')
  }

  function handleInitSchedules(): void {
    void initSpiderSchedules()
    emit('dirty')
  }

  function handleTranslateDraft(config: TranslateConfigData): void {
    drafts['article-schedule'] = { ...(drafts['article-schedule'] ?? {}), translateConfig: config }
    emit('dirty')
  }

  async function loadDomain(): Promise<void> {
    if (!schedulesLoaded) {
      await loadSpiderSchedules()
      schedulesLoaded = true
    }
    await Promise.all([
      crawlerStore.fetchSchedulerConfig(),
      translateRef.value?.loadDomain() ?? Promise.resolve()
    ])
  }

  async function saveDomain(): Promise<void> {
    Object.assign(crawlerStore.schedulerConfig, localConfig)
    const res = await crawlerStore.saveSchedulerConfig()
    if (res.code !== 200) throw new Error(res.msg || '调度配置保存失败')
    const pending = drafts['article-schedule']?.translateConfig as TranslateConfigData | undefined
    if (pending) {
      const translated = await saveTranslateConfig(pending)
      if (!translated.success) throw new Error(translated.message)
    }
  }

  const { saveTranslateConfig } = useCrawlerTranslate()

  onMounted(() => {
    void loadDomain()
  })

  defineExpose({ loadDomain, saveDomain })
</script>

<style scoped lang="scss" src="./styles/console-settings.scss"></style>

<style scoped lang="scss">
  .cc-settings__num,
  .cc-settings__num-sm {
    width: 132px;
  }

  .cc-settings__num-sm {
    width: 80px;
  }

  :focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  @media (prefers-reduced-motion: reduce) {
    .cc-settings-article * {
      transition-duration: 0.01ms;
      animation-duration: 0.01ms;
    }
  }
</style>
