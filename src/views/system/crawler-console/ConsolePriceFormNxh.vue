<template>
  <!-- eslint-disable vue/no-mutating-props -- config 切片由 ConsoleSettingsPrice 单一持有；就地编辑是现网 CrawlerConfig 语义的保真迁移，变更经 @dirty 上报 -->
  <div class="cc-settings__grid">
    <div class="cc-settings__row">
      <span class="cc-settings__label">启用爬虫</span>
      <ElSwitch
        v-model="config.enabled"
        v-auth="'system:crawler-console:config'"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row">
      <div class="min-w-0">
        <div class="cc-settings__label">最大记录数（0 = 不限制）</div>
        <div class="cc-settings__desc">控制每次爬取最多保存多少条记录，设为 0 则爬取全量</div>
      </div>
      <ElInputNumber
        v-model="config.max_records"
        :min="0"
        class="cc-price__num"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row cc-settings__row--stack">
      <span class="cc-settings__label">定时任务（每天执行时间）</span>
      <ConsoleTagListInput
        :model-value="config.schedule"
        placeholder="09:00"
        add-label="新增时间"
        time-pattern
        @update:model-value="config.schedule = $event"
        @dirty="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row cc-settings__row--stack">
      <span class="cc-settings__label">日期范围限制</span>
      <div class="cc-price__dates">
        <ElDatePicker
          v-model="config.start_date"
          type="date"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          placeholder="开始日期"
          size="small"
          aria-label="开始日期"
          @change="emit('dirty')"
        />
        <ElDatePicker
          v-model="config.end_date"
          type="date"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          placeholder="结束日期"
          size="small"
          aria-label="结束日期"
          @change="emit('dirty')"
        />
      </div>
      <div class="cc-settings__desc"
        >仅爬取指定日期范围内发布的报盘，留空则不限制（格式：YYYY-MM-DD）</div
      >
    </div>
  </div>
</template>

<script setup lang="ts">
  /** ConsolePriceFormNxh — 牛小号子源表单（语义自 CrawlerConfig.vue niuxiaohao 分支迁移） */
  import type { NiuxiaohaoConfig } from '@/api/system/crawler-core'
  import ConsoleTagListInput from './ConsoleTagListInput.vue'

  const props = defineProps<{ config: NiuxiaohaoConfig }>()
  const emit = defineEmits<{ (e: 'dirty'): void }>()
  void props
</script>

<style scoped lang="scss" src="./styles/console-settings.scss"></style>

<style scoped lang="scss">
  .cc-price__num {
    width: 132px;
  }

  .cc-price__dates {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }

  :focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  @media (prefers-reduced-motion: reduce) {
    .cc-settings__grid * {
      transition-duration: 0.01ms;
      animation-duration: 0.01ms;
    }
  }
</style>
