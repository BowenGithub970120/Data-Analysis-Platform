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
        <div class="cc-settings__label">爬取页数上限</div>
        <div class="cc-settings__desc">单次最多爬取的列表页数</div>
      </div>
      <ElInputNumber
        v-model="config.max_pages"
        :min="1"
        :max="5000"
        class="cc-price__num"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row cc-settings__row--stack">
      <label class="cc-settings__label" for="cc-price-rjs-catid"
        >爬取分类（可多选/输入搜索，留空则爬全部）</label
      >
      <ElSelect
        id="cc-price-rjs-catid"
        v-model="config.catid"
        placeholder="全部分类"
        clearable
        multiple
        filterable
        collapse-tags
        :max-collapse-tags="3"
        collapse-tags-tooltip
        size="small"
        class="w-full"
        @change="emit('dirty')"
      >
        <ElOption :value="1" label="猪产品" />
        <ElOption :value="4" label="牛产品" />
        <ElOption :value="5" label="羊产品" />
        <ElOption :value="6" label="鸡产品" />
        <ElOption :value="7" label="鸭产品" />
        <ElOption :value="8" label="水产品" />
        <ElOption :value="1805" label="其它肉类" />
        <ElOption :value="2707" label="加工调理" />
        <ElOption :value="2747" label="机械设备" />
      </ElSelect>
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
    <div class="cc-settings__row">
      <span class="cc-settings__label">启用代理</span>
      <ElSwitch v-model="config.proxy.enabled" @change="emit('dirty')" />
    </div>
    <div v-if="config.proxy.enabled" class="cc-settings__row">
      <label class="cc-settings__label" for="cc-price-rjs-proxy">代理地址</label>
      <ElInput
        id="cc-price-rjs-proxy"
        v-model="config.proxy.address"
        placeholder="http://user:pass@host:port"
        size="small"
        class="cc-price__wide"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row">
      <span class="cc-settings__label">多线程并发爬取</span>
      <ElSwitch v-model="config.concurrent" @change="emit('dirty')" />
    </div>
    <div v-if="config.concurrent" class="cc-settings__row">
      <div class="min-w-0">
        <div class="cc-settings__label">并发线程数（1-20）</div>
      </div>
      <ElInputNumber
        v-model="config.workers"
        :min="1"
        :max="20"
        class="cc-price__num"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row">
      <div class="min-w-0">
        <div class="cc-settings__label">请求超时（秒）</div>
        <div class="cc-settings__desc">单次HTTP请求超时时间，超时后自动重试</div>
      </div>
      <ElInputNumber
        v-model="config.timeout"
        :min="5"
        :max="120"
        class="cc-price__num"
        @change="emit('dirty')"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  /** ConsolePriceFormRjs — 肉交所子源表单（语义自 CrawlerConfig.vue roujiaosuo 分支迁移） */
  import type { RoujiaosuoConfig } from '@/api/system/crawler-core'
  import ConsoleTagListInput from './ConsoleTagListInput.vue'

  const props = defineProps<{ config: RoujiaosuoConfig }>()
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
