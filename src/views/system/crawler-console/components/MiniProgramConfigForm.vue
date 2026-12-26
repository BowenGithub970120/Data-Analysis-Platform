<template>
  <div class="miniapp-config-form space-y-3">
    <div v-for="(mp, idx) in modelValue" :key="mp.id" class="config-mp-card">
      <div class="flex items-center gap-2 mb-3">
        <ArtSvgIcon :icon="mp.icon" aria-hidden="true" />
        <span class="text-sm font-medium text-text-primary">{{ mp.name }}</span>
      </div>
      <div class="space-y-2">
        <div>
          <label class="mp-label mb-1">API URL</label>
          <input
            :value="mp.api_url"
            class="mp-input w-full px-2 py-1.5 text-xs"
            :placeholder="`https://admin.cokuai.com/api/xxx`"
            @input="updateAt(idx, { api_url: String(($event.target as HTMLInputElement).value) })"
          />
        </div>
        <div v-if="mp.id !== 'cokuai'" class="grid grid-cols-2 gap-2 mt-2">
          <div>
            <label class="mp-label mb-1">最大翻页数</label>
            <input
              :value="mp.max_pages"
              type="number"
              min="1"
              max="50"
              class="mp-input w-full px-2 py-1.5 text-xs"
              @input="
                updateAt(idx, {
                  max_pages: Math.min(
                    50,
                    Math.max(1, Number(($event.target as HTMLInputElement).value) || 1)
                  )
                })
              "
            />
          </div>
          <div class="flex items-center gap-2 pt-5">
            <label class="mp-label">增量爬取</label>
            <input
              :checked="mp.incremental"
              type="checkbox"
              class="accent-[var(--art-primary)]"
              @change="updateAt(idx, { incremental: ($event.target as HTMLInputElement).checked })"
            />
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { getCrawlerConfig } from '@/api/system/crawler-manage'
  import { updateCrawlerConfig } from '@/api/system/crawler-manage'

  export interface MiniProgramConfigItem {
    id: string
    name: string
    icon: string
    api_url: string
    tenant_id: string
    token: string
    max_pages: number
    incremental: boolean
  }

  const props = defineProps<{
    modelValue: MiniProgramConfigItem[]
  }>()

  const emit = defineEmits<{
    (e: 'update:modelValue', value: MiniProgramConfigItem[]): void
    (e: 'dirty'): void
  }>()

  function updateAt(index: number, patch: Partial<MiniProgramConfigItem>): void {
    emit(
      'update:modelValue',
      props.modelValue.map((item, i) => (i === index ? { ...item, ...patch } : item))
    )
    emit('dirty')
  }

  function defaultItems(): MiniProgramConfigItem[] {
    return [
      {
        id: 'cokuai',
        name: '酷快',
        icon: 'ri:smartphone-line',
        api_url: '',
        tenant_id: 'cokuai',
        token: '',
        max_pages: 5,
        incremental: true
      },
      {
        id: 'abagui',
        name: '阿巴圭',
        icon: 'ri:box-line',
        api_url: '',
        tenant_id: '',
        token: '',
        max_pages: 5,
        incremental: true
      }
    ]
  }

  /** 从后端配置加载草稿（不覆盖用户已修改的草稿） */
  async function load(): Promise<MiniProgramConfigItem[]> {
    const items = defaultItems()
    try {
      const cfg = await getCrawlerConfig()
      const miniapps = cfg.wechat_miniapp?.miniapps ?? {}
      return items.map((item) => {
        const saved = miniapps[item.id]
        if (!saved) return item
        return {
          ...item,
          api_url: saved.api_url || '',
          tenant_id: saved.auth_config?.tenant_id || item.tenant_id,
          token: saved.auth_config?.token || '',
          max_pages: saved.max_pages ?? item.max_pages,
          incremental: saved.incremental ?? true
        }
      })
    } catch {
      return items
    }
  }

  /** 合并回 fullConfig 后调用 updateCrawlerConfig */
  async function save(items: MiniProgramConfigItem[]): Promise<void> {
    const fullConfig = await getCrawlerConfig()
    const miniappCfg = fullConfig.wechat_miniapp ?? {
      enabled: true,
      schedule: [],
      miniapps: {}
    }
    const miniapps: Record<
      string,
      {
        enabled: boolean
        name: string
        api_url: string
        max_pages: number
        incremental: boolean
        auth_config: { tenant_id: string; token: string }
        headers: Record<string, string>
      }
    > = {}
    for (const item of items) {
      miniapps[item.id] = {
        enabled: true,
        name: item.name,
        api_url: item.api_url,
        max_pages: Math.min(50, Math.max(1, item.max_pages)),
        incremental: item.incremental,
        auth_config: { tenant_id: item.tenant_id, token: item.token },
        headers: {}
      }
    }
    fullConfig.wechat_miniapp = { ...miniappCfg, miniapps }
    await updateCrawlerConfig(fullConfig)
  }

  defineExpose({ load, save })
</script>

<style scoped lang="scss">
  .config-mp-card {
    padding: 12px;
    background: var(--art-bg-panel);
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-md);
  }

  /* 输入控件与 console-settings 对齐：12px label + 实底输入 + 主色焦点环 */
  .mp-label {
    display: block;
    font-size: 12px;
    color: var(--art-gray-500);
  }

  .mp-input {
    color: var(--art-gray-900);
    background: var(--default-box-color);
    border: 1px solid var(--default-border);
    border-radius: var(--radius-sm);
    transition: 160ms;
  }

  .mp-input:focus-visible {
    outline: 2px solid var(--el-color-primary);
    outline-offset: 2px;
  }

  @media (prefers-reduced-motion: reduce) {
    .miniapp-config-form * {
      transition-duration: 0.01ms;
      animation-duration: 0.01ms;
    }
  }
</style>
