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
    <ElAlert type="info" :closable="false" show-icon class="cc-price__alert">
      <template #title>
        必孚账号密码已改为后端环境变量读取，当前面板不再支持填写登录凭据。请在项目运行环境中配置
        <code>BTC_USERNAME</code> 与 <code>BTC_PASSWORD</code> 后再启动爬虫。
      </template>
    </ElAlert>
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
        >仅爬取指定日期范围内发布的价格，留空则不限制（格式：YYYY-MM-DD）</div
      >
    </div>
    <div class="cc-settings__row">
      <span class="cc-settings__label">启用代理</span>
      <ElSwitch v-model="config.proxy.enabled" @change="emit('dirty')" />
    </div>
    <div v-if="config.proxy.enabled" class="cc-settings__row">
      <label class="cc-settings__label" for="cc-price-btc-proxy">代理地址</label>
      <ElInput
        id="cc-price-btc-proxy"
        v-model="config.proxy.address"
        placeholder="http://user:pass@host:port"
        size="small"
        class="cc-price__wide"
        @change="emit('dirty')"
      />
    </div>
    <div v-if="config.proxy.enabled" class="cc-settings__row">
      <span class="cc-settings__desc">爬取时使用代理（登录不用）</span>
      <ElSwitch v-model="config.use_proxy_for_crawling" size="small" @change="emit('dirty')" />
    </div>
    <div class="cc-settings__row">
      <div class="min-w-0">
        <div class="cc-settings__label">页面加载超时（秒）</div>
        <div class="cc-settings__desc">控制网页最大加载时间</div>
      </div>
      <ElInputNumber
        v-model="config.page_timeout"
        :min="10"
        :max="120"
        class="cc-price__num"
        @change="emit('dirty')"
      />
    </div>
    <div class="cc-settings__row">
      <div class="min-w-0">
        <div class="cc-settings__label">隐式等待（秒）</div>
        <div class="cc-settings__desc">控制元素查找的轮询间隔</div>
      </div>
      <ElInputNumber
        v-model="config.implicit_wait"
        :min="0"
        :max="60"
        class="cc-price__num"
        @change="emit('dirty')"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
  /** ConsolePriceFormBtc — 必孚子源表单（语义自 CrawlerConfig.vue beeftochina 分支迁移） */
  import type { BeeftochinaConfig } from '@/api/system/crawler-core'
  import ConsoleTagListInput from './ConsoleTagListInput.vue'

  const props = defineProps<{ config: BeeftochinaConfig }>()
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

  .cc-price__alert {
    margin-bottom: 12px;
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
