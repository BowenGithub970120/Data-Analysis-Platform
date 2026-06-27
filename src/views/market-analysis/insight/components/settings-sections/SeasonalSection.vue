@ts-nocheck
<template>
  <SectionShell
    title="季节分解 & 运行参数"
    badge="13 项"
    :active="active"
    @toggle="$emit('toggle')"
  >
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
          <ElFormItem label="回测窗口">
            <ElInputNumber
              v-model="store.runtimeConfig.backtest_horizon"
              :min="3"
              :max="36"
              class="w-full"
            />
          </ElFormItem>
        </div>
        <div class="form-row--2">
          <ElFormItem label="均值窗口">
            <ElInputNumber
              v-model="store.runtimeConfig.rolling_mean_window"
              :min="2"
              :max="24"
              class="w-full"
            />
          </ElFormItem>
          <ElFormItem label="国别窗口">
            <ElInputNumber
              v-model="store.runtimeConfig.country_share_window"
              :min="3"
              :max="24"
              class="w-full"
            />
          </ElFormItem>
        </div>
      </div>

      <!-- 子组 C：情景参数 -->
      <div class="settings-subgroup">
        <div class="settings-subgroup__title">情景参数</div>
        <div class="drawer-guide">控制预测区间的乐观/悲观幅度</div>
        <div class="form-row--2">
          <ElFormItem label="区间比例">
            <ElInputNumber
              v-model="store.runtimeConfig.interval_min_ratio"
              :min="0.01"
              :max="0.5"
              :step="0.01"
              class="w-full"
            />
          </ElFormItem>
          <ElFormItem label="乐观变动">
            <ElInputNumber
              v-model="store.runtimeConfig.scenario_optimistic_pct"
              :min="0"
              :max="1"
              :step="0.01"
              class="w-full"
            />
          </ElFormItem>
        </div>
        <div class="form-row--2">
          <ElFormItem label="悲观变动">
            <ElInputNumber
              v-model="store.runtimeConfig.scenario_pessimistic_pct"
              :min="-1"
              :max="0"
              :step="0.01"
              class="w-full"
            />
          </ElFormItem>
        </div>
      </div>

      <!-- 子组 D：系统参数 -->
      <div class="settings-subgroup">
        <div class="settings-subgroup__title">系统参数</div>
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
  @use './shared.scss';
</style>
