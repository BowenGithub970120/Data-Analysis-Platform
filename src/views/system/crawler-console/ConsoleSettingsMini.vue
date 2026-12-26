<template>
  <div>
    <h4 class="cc-settings__section-title">小程序数据源</h4>
    <MiniProgramConfigForm ref="formRef" v-model="items" @dirty="emit('dirty')" />
  </div>
</template>

<script setup lang="ts">
  /**
   * ConsoleSettingsMini — mini-program 域（语义自 ConsoleSettingsBody mini 分支迁移）
   *
   * 表单能力保留在 MiniProgramConfigForm（与 ConsoleMiniPanel 共用）；
   * 草稿归属 drafts['mini-program'].items，保存经 form.save 落盘。
   */
  import { computed, ref } from 'vue'
  import MiniProgramConfigForm, {
    type MiniProgramConfigItem
  } from './components/MiniProgramConfigForm.vue'
  import { useConsoleSettingsDrafts } from './composables/useConsoleSettingsDraft'

  const emit = defineEmits<{ (e: 'dirty'): void }>()

  const drafts = useConsoleSettingsDrafts()
  const formRef = ref<InstanceType<typeof MiniProgramConfigForm> | null>(null)

  const items = computed<MiniProgramConfigItem[]>({
    get: () => ((drafts['mini-program']?.items ?? []) as MiniProgramConfigItem[]) ?? [],
    set: (value) => {
      drafts['mini-program'] = { ...(drafts['mini-program'] ?? {}), items: value }
    }
  })

  async function loadDomain(): Promise<void> {
    if (items.value.length > 0 || !formRef.value) return
    items.value = await formRef.value.load()
  }

  async function saveDomain(): Promise<void> {
    await formRef.value?.save(items.value)
  }

  defineExpose({ loadDomain, saveDomain })
</script>

<style scoped lang="scss" src="./styles/console-settings.scss"></style>

<style scoped lang="scss">
  :focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  @media (prefers-reduced-motion: reduce) {
    .cc-settings__section-title {
      transition-duration: 0.01ms;
      animation-duration: 0.01ms;
    }
  }
</style>
