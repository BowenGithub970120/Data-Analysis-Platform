<template>
  <SectionShell title="季节分解与建模参数" badge="4 项" :active="active" @toggle="$emit('toggle')">
    <ElForm v-if="store.runtimeConfig" label-position="top" @submit.prevent>
      <!-- 子组 A：季节分解 -->
      <div class="settings-subgroup">
        <div class="settings-subgroup__title">季节分解</div>
        <div class="drawer-guide">影响结构 Tab 的分解视图</div>
        <div class="form-row--2">
          <ElFormItem label="季节周期">
            <ElInputNumber
              v-model="store.seasonalPeriod"
              :min="2"
              :max="24"
              controls-position="right"
              class="w-full"
            />
          </ElFormItem>
          <ElFormItem label="分解模型">
            <ElSelect v-model="store.seasonalModel" class="w-full">
              <ElOption
                v-for="item in store.availableSeasonalModels"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </ElSelect>
          </ElFormItem>
        </div>
      </div>

      <!-- 子组 B：建模参数 -->
      <div class="settings-subgroup">
        <div class="settings-subgroup__title">建模参数</div>
        <div class="form-row--2">
          <ElFormItem label="最小样本">
            <ElInputNumber
              v-model="store.runtimeConfig.min_train_size"
              :min="6"
              :max="120"
              class="w-full"
            />
          </ElFormItem>
          <ElFormItem label="均值窗口">
            <ElInputNumber
              v-model="store.runtimeConfig.rolling_mean_window"
              :min="2"
              :max="24"
              class="w-full"
            />
          </ElFormItem>
        </div>
      </div>
    </ElForm>
    <div v-else class="drawer-guide">运行参数加载中...</div>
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
