<template>
  <!-- eslint-disable vue/no-mutating-props -- config 切片由 ConsoleSettingsPrice 单一持有；就地编辑是现网 CrawlerConfig 语义的保真迁移，变更经 @dirty 上报 -->
  <div class="cc-settings__grid">
    <div class="cc-settings__row">
      <span class="cc-settings__label">启用价格爬虫</span>
      <ElSwitch
        v-model="mooket.enabled"
        v-auth="'system:crawler-console:config'"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row cc-settings__row--stack">
      <span class="cc-settings__label">价格爬虫定时任务（每天执行时间）</span>
      <ConsoleTagListInput
        :model-value="mooket.schedule"
        placeholder="09:00"
        add-label="新增时间"
        time-pattern
        @update:model-value="mooket.schedule = $event"
        @dirty="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row">
      <span class="cc-settings__label">启用代理</span>
      <ElSwitch v-model="mooket.proxy.enabled" @change="emit('dirty')" />
    </div>
    <div v-if="mooket.proxy.enabled" class="cc-settings__row">
      <label class="cc-settings__label" for="cc-price-mooket-proxy">代理地址</label>
      <ElInput
        id="cc-price-mooket-proxy"
        v-model="mooket.proxy.address"
        placeholder="http://user:pass@host:port"
        size="small"
        class="cc-price__wide"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row">
      <div class="min-w-0">
        <div class="cc-settings__label">并发数（1-10）</div>
        <div class="cc-settings__desc">当前仅预留（牧集为单浏览器操作）</div>
      </div>
      <ElInputNumber
        v-model="mooket.concurrency"
        :min="1"
        :max="10"
        class="cc-price__num"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row">
      <div class="min-w-0">
        <div class="cc-settings__label">操作超时（秒）</div>
        <div class="cc-settings__desc">控制 Playwright 页面操作的最大等待时间</div>
      </div>
      <ElInputNumber
        v-model="mooket.timeout"
        :min="5"
        :max="120"
        class="cc-price__num"
        @change="emit('dirty')"
      />
    </div>

    <!-- 宏观数据同步（mooket_macro 归属牧集子组，与牧集配置一并保存） -->
    <div class="cc-settings__row">
      <span class="cc-settings__label">启用宏观数据定时同步</span>
      <ElSwitch
        v-model="macro.enabled"
        v-auth="'system:crawler-console:config'"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row cc-settings__row--stack">
      <span class="cc-settings__label">宏观数据同步时间（每天执行时间）</span>
      <ConsoleTagListInput
        :model-value="macro.schedule"
        placeholder="09:30"
        add-label="新增时间"
        time-pattern
        tag-type="warning"
        @update:model-value="macro.schedule = $event"
        @dirty="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row">
      <label class="cc-settings__label" for="cc-price-macro-keyword">关键词</label>
      <ElInput
        id="cc-price-macro-keyword"
        v-model="macro.keyword"
        placeholder="留空=全部"
        size="small"
        class="cc-price__wide"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row">
      <div class="min-w-0">
        <div class="cc-settings__label">指标数量（0=全部）</div>
      </div>
      <ElInputNumber
        v-model="macro.limit"
        :min="0"
        :max="200"
        class="cc-price__num"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row">
      <div class="min-w-0">
        <div class="cc-settings__label">单指标记录数</div>
      </div>
      <ElInputNumber
        v-model="macro.page_size"
        :min="1"
        class="cc-price__num"
        @change="emit('dirty')"
      />
    </div>
    <ElAlert type="info" :closable="false" show-icon class="cc-price__alert">
      <template #title> 牧集站点当前为当日行情，不提供"爬取页数上限"和"日期范围限制"。 </template>
    </ElAlert>
  </div>
</template>

<script setup lang="ts">
  /** ConsolePriceFormMooket — 牧集 + 宏观子源表单（语义自 CrawlerConfig.vue mooket 分支迁移） */
  import { computed } from 'vue'
  import type { CrawlerConfig } from '@/api/system/crawler-core'
  import ConsoleTagListInput from './ConsoleTagListInput.vue'

  const props = defineProps<{ config: CrawlerConfig }>()
  const emit = defineEmits<{ (e: 'dirty'): void }>()

  const mooket = computed(() => props.config.mooket)
  const macro = computed(() => props.config.mooket_macro)
</script>

<style scoped lang="scss" src="./styles/console-settings.scss"></style>

<style scoped lang="scss">
  .cc-price__num {
    width: 132px;
  }

  .cc-price__wide {
    width: 220px;
  }

  .cc-price__alert {
    margin-bottom: 12px;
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
