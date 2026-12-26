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
      <span class="cc-settings__label">公众号来源（留空使用脚本内置 13 个公众号）</span>
      <ConsoleTagListInput
        :model-value="config.accounts"
        placeholder="公众号名称"
        add-label="新增公众号"
        dup-message="该公众号已存在"
        @update:model-value="config.accounts = $event"
        @dirty="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row cc-settings__row--stack">
      <span class="cc-settings__label">筛选关键词（留空使用默认 20 个关键词）</span>
      <ConsoleTagListInput
        :model-value="config.keywords"
        placeholder="关键词"
        add-label="新增关键词"
        dup-message="该关键词已存在"
        @update:model-value="config.keywords = $event"
        @dirty="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row">
      <div class="min-w-0">
        <div class="cc-settings__label">每账号最大文章数</div>
      </div>
      <ElInputNumber
        v-model="config.max_articles"
        :min="100"
        :max="10000"
        :step="500"
        class="cc-price__num"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row">
      <div class="min-w-0">
        <div class="cc-settings__label">仅爬取该日期之后的文章</div>
        <div class="cc-settings__desc">格式: YYYY-MM-DD，默认 2026-06-20</div>
      </div>
      <ElInput
        v-model="config.after_date"
        placeholder="2026-06-20"
        size="small"
        class="cc-price__wide"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row">
      <div class="min-w-0">
        <div class="cc-settings__label">输出目录（留空则输出到桌面）</div>
      </div>
      <ElInput
        v-model="config.output_dir"
        placeholder="C:/Users/Scarcity/Desktop/公众号报价爬虫"
        size="small"
        class="cc-price__wide"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row">
      <div class="min-w-0">
        <div class="cc-settings__label">增量模式</div>
        <div class="cc-settings__desc">
          启用后会跳过已爬取的文章（通过状态文件记录）。首次运行建议关闭，后续定时任务建议开启。
        </div>
      </div>
      <ElSwitch v-model="config.incremental" @change="emit('dirty')" />
    </div>
  </div>
</template>

<script setup lang="ts">
  /** ConsolePriceFormWechat — 公众号价格子源表单（语义自 CrawlerConfig.vue wechat_price 分支迁移） */
  import type { WechatPriceConfig } from '@/api/system/crawler-core'
  import ConsoleTagListInput from './ConsoleTagListInput.vue'

  const props = defineProps<{ config: WechatPriceConfig }>()
  const emit = defineEmits<{ (e: 'dirty'): void }>()
  void props
</script>

<style scoped lang="scss" src="./styles/console-settings.scss"></style>

<style scoped lang="scss">
  .cc-price__num {
    width: 132px;
  }

  .cc-price__wide {
    width: 220px;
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
