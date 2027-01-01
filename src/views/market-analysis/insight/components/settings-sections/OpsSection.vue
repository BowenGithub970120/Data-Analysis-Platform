<template>
  <SectionShell title="系统参数" badge="不影响预测" :active="active" @toggle="$emit('toggle')">
    <div class="drawer-guide">
      以下参数仅控制系统行为（列表条数 / 版本保留等），修改后无需重新训练。
    </div>
    <ElForm v-if="store.runtimeConfig" label-position="top" @submit.prevent>
      <div class="form-row--2">
        <ElFormItem label="版本保留">
          <ElInputNumber
            v-model="store.runtimeConfig.version_retention_limit"
            :min="1"
            :max="200"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="列表条数">
          <ElInputNumber
            v-model="store.runtimeConfig.version_list_limit"
            :min="1"
            :max="50"
            class="w-full"
          />
        </ElFormItem>
      </div>
      <div class="form-row--2">
        <ElFormItem label="预览条数">
          <ElInputNumber
            v-model="store.runtimeConfig.bias_preview_limit"
            :min="1"
            :max="20"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="默认回看">
          <ElInputNumber
            v-model="store.runtimeConfig.default_backcast_count"
            :min="1"
            :max="12"
            class="w-full"
          />
        </ElFormItem>
      </div>
    </ElForm>
    <div v-else class="drawer-guide">运行参数加载中…</div>
  </SectionShell>
</template>

<script setup lang="ts">
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import SectionShell from './SectionShell.vue'

  const store = useMarketInsightStore()
  defineProps<{ active: boolean }>()
  defineEmits<{ toggle: [] }>()
</script>

<style lang="scss" scoped>
  @use './shared';
</style>
