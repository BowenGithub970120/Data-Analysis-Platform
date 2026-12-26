<template>
  <div>
    <h4 class="cc-settings__section-title">翻译服务</h4>
    <div class="cc-settings__grid">
      <div class="cc-settings__row">
        <div class="min-w-0">
          <div class="cc-settings__label">翻译引擎</div>
          <div class="cc-settings__desc">用于将外文资讯自动翻译为中文</div>
        </div>
        <ElRadioGroup
          v-model="localTranslate.engine"
          size="small"
          @change="emit('save-draft', draftCopy())"
        >
          <ElRadioButton value="baidu">百度</ElRadioButton>
          <ElRadioButton value="tencent">腾讯</ElRadioButton>
        </ElRadioGroup>
      </div>

      <template v-if="localTranslate.engine === 'baidu'">
        <div class="cc-settings__row">
          <label class="cc-settings__label" for="cc-translate-baidu-id">百度 APP ID</label>
          <ElInput
            id="cc-translate-baidu-id"
            v-model="localTranslate.baidu_app_id"
            placeholder="从 https://fanyi-api.baidu.com/ 获取"
            size="small"
            clearable
            class="cc-translate__input"
            @change="emit('save-draft', draftCopy())"
          />
        </div>
        <div class="cc-settings__row">
          <label class="cc-settings__label" for="cc-translate-baidu-key">百度 Secret Key</label>
          <ElInput
            id="cc-translate-baidu-key"
            v-model="localTranslate.baidu_secret"
            type="password"
            show-password
            size="small"
            clearable
            class="cc-translate__input"
            @change="emit('save-draft', draftCopy())"
          />
        </div>
        <div class="cc-settings__desc cc-translate__note">
          每月免费 5 万字符，QPS=1，注册地址：
          <a href="https://fanyi-api.baidu.com/" target="_blank" class="cc-translate__link"
            >fanyi-api.baidu.com</a
          >
        </div>
      </template>

      <template v-else>
        <div class="cc-settings__row">
          <label class="cc-settings__label" for="cc-translate-tx-id">腾讯 Secret ID</label>
          <ElInput
            id="cc-translate-tx-id"
            v-model="localTranslate.tencent_secret_id"
            placeholder="从腾讯云控制台获取"
            size="small"
            clearable
            class="cc-translate__input"
            @change="emit('save-draft', draftCopy())"
          />
        </div>
        <div class="cc-settings__row">
          <label class="cc-settings__label" for="cc-translate-tx-key">腾讯 Secret Key</label>
          <ElInput
            id="cc-translate-tx-key"
            v-model="localTranslate.tencent_secret_key"
            type="password"
            show-password
            size="small"
            clearable
            class="cc-translate__input"
            @change="emit('save-draft', draftCopy())"
          />
        </div>
        <div class="cc-settings__desc cc-translate__note">
          每月免费 500 万字符，注册地址：
          <a href="https://cloud.tencent.com/product/tmt" target="_blank" class="cc-translate__link"
            >cloud.tencent.com/product/tmt</a
          >
        </div>
      </template>

      <div class="cc-settings__row">
        <span class="cc-translate__status" :class="`cc-translate__status--${translateStatus}`">
          {{ translateStatusLabel }}
        </span>
        <ElButton size="small" type="primary" @click="emit('save-draft', draftCopy())">
          保存翻译密钥
        </ElButton>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleSettingsTranslate — 翻译服务子表单（语义自 CrawlerPanelSettings.vue 迁移）
   *
   * 编辑仅写草稿（drafts['article-schedule'].translateConfig，由父域随保存统一落盘）；
   * 状态徽标为只读呈现。文案与现网逐字一致。
   */
  import { computed, reactive, watch } from 'vue'
  import { useCrawlerTranslate, type TranslateConfigData } from './composables/useCrawlerTranslate'

  const emit = defineEmits<{ (e: 'save-draft', config: TranslateConfigData): void }>()

  const { translateStatus, translateConfig, checkTranslateStatus, fetchTranslateConfig } =
    useCrawlerTranslate()

  // 本地副本，避免直接 mutate composable reactive 对象
  const localTranslate = reactive<TranslateConfigData>({ ...translateConfig.value })
  watch(
    () => translateConfig.value,
    (v) => Object.assign(localTranslate, v),
    { deep: true }
  )

  const translateStatusLabel = computed(() => {
    if (translateStatus.value === 'loading') return '检测中'
    if (translateStatus.value === 'configured') return '已配置'
    return '未配置'
  })

  function draftCopy(): TranslateConfigData {
    return { ...localTranslate }
  }

  async function loadDomain(): Promise<void> {
    await Promise.all([checkTranslateStatus(), fetchTranslateConfig()])
  }

  defineExpose({ loadDomain })
</script>

<style scoped lang="scss" src="./styles/console-settings.scss"></style>

<style scoped lang="scss">
  .cc-translate__input {
    width: 200px;
  }

  .cc-translate__note {
    padding: 4px 4px 8px;
  }

  .cc-translate__link {
    color: var(--el-color-primary);
    text-decoration: underline;
  }

  .cc-translate__status {
    padding: 2px 8px;
    font-size: 12px;
    color: var(--cc-ink-3);
    border-radius: var(--radius-sm);

    &--configured {
      color: var(--state-success);
    }

    &--not_configured {
      color: var(--state-warning);
    }
  }

  :focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  @media (prefers-reduced-motion: reduce) {
    .cc-translate__input,
    .cc-translate__status {
      transition-duration: 0.01ms;
      animation-duration: 0.01ms;
    }
  }
</style>
