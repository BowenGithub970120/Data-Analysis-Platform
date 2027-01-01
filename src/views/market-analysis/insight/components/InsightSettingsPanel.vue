<template>
  <ElDrawer v-model="visible" title="统一设置" size="560px">
    <div class="drawer-settings-body">
      <div class="drawer-settings-intro">
        保存后即时生效；涉及模型结构的改动需要重新训练才会反映到预测值。
      </div>
      <div class="drawer-settings-scroll">
        <DataSourceSection
          :active="activeGroups.includes('source')"
          @toggle="toggleGroup('source')"
        />
        <ForecastSection
          :active="activeGroups.includes('forecast')"
          @toggle="toggleGroup('forecast')"
        />
        <CountrySection
          :active="activeGroups.includes('country')"
          @toggle="toggleGroup('country')"
        />
        <MapeSection :active="activeGroups.includes('mape')" @toggle="toggleGroup('mape')" />
        <DisplaySection
          :active="activeGroups.includes('display')"
          @toggle="toggleGroup('display')"
        />
        <SeasonalSection
          :active="activeGroups.includes('seasonal')"
          @toggle="toggleGroup('seasonal')"
        />
        <OpsSection :active="activeGroups.includes('ops')" @toggle="toggleGroup('ops')" />
      </div>

      <!-- 底部操作栏 -->
      <div class="drawer-footer-actions">
        <ElButton
          class="drawer-footer-actions__reset"
          text
          :disabled="!hasSnapshot"
          @click="resetToSaved"
          >重置为上次保存值</ElButton
        >
        <ElButton @click="visible = false">取消</ElButton>
        <ElButton
          v-auth="'market-analysis:insight:save-settings'"
          type="primary"
          :loading="savingSettings"
          @click="saveSettingsOnly"
        >
          保存设置
        </ElButton>
      </div>
    </div>
  </ElDrawer>
</template>

<script setup lang="ts">
  import { ref, watch } from 'vue'
  import { ElButton, ElDrawer } from 'element-plus'
  import { useMarketInsightStore, useMarketInsightModelStore } from '@/store/modules/market-insight'
  import { saveMarketInsightRuntimeConfig } from '@/api/market/market-insight'
  import type { MarketInsightRuntimeConfig } from '@/api/market/market-insight'
  import { ElMessage } from '@/utils/element'
  import { buildRuntimePayload } from '../composables/useInsightActions'

  import DataSourceSection from './settings-sections/DataSourceSection.vue'
  import ForecastSection from './settings-sections/ForecastSection.vue'
  import CountrySection from './settings-sections/CountrySection.vue'
  import SeasonalSection from './settings-sections/SeasonalSection.vue'
  import MapeSection from './settings-sections/MapeSection.vue'
  import DisplaySection from './settings-sections/DisplaySection.vue'
  import OpsSection from './settings-sections/OpsSection.vue'

  const store = useMarketInsightStore()
  const modelStore = useMarketInsightModelStore()

  const visible = defineModel<boolean>('visible', { required: true })
  const emit = defineEmits<{ saved: [] }>()

  // ── 折叠组状态（系统参数默认折叠）─────────────────────
  const activeGroups = ref<string[]>(['source', 'forecast', 'country'])

  const toggleGroup = (name: string) => {
    const idx = activeGroups.value.indexOf(name)
    if (idx >= 0) {
      activeGroups.value.splice(idx, 1)
    } else {
      activeGroups.value.push(name)
    }
  }

  // ── 可重置字段 ─────────────────────────────────
  const EDITABLE_FIELDS = [
    'forecastHorizon',
    'historyWindow',
    'seasonalPeriod',
    'seasonalModel',
    'mapeDecayEnabled',
    'mapeDecayRate',
    'mapeSegmentWindows',
    'mapeShowTrendSignal',
    'residualCorrectionEnabled',
    'ensembleMaxModels',
    'chartFocus',
    'chartMetricMode',
    'chartShowFittedLines',
    'chartShowCountryShare',
    'bottomUpAggregation',
    'selectedBackcastTargets'
  ] as const

  let snapshot: {
    fields: Record<string, unknown>
    runtimeConfig: MarketInsightRuntimeConfig | null
  } | null = null
  const hasSnapshot = ref(false)

  const captureSnapshot = () => {
    const storeRecord = store as unknown as Record<string, unknown>
    const fields: Record<string, unknown> = {}
    for (const key of EDITABLE_FIELDS) {
      fields[key] = JSON.parse(JSON.stringify(storeRecord[key] ?? null))
    }
    snapshot = {
      fields,
      runtimeConfig: store.runtimeConfig
        ? (JSON.parse(JSON.stringify(store.runtimeConfig)) as MarketInsightRuntimeConfig)
        : null
    }
    hasSnapshot.value = true
  }

  /** 回到打开抽屉时的已保存值（不调用后端，保存动作仍需点击「保存设置」） */
  const resetToSaved = () => {
    if (!snapshot) return
    const storeRecord = store as unknown as Record<string, unknown>
    for (const key of EDITABLE_FIELDS) {
      storeRecord[key] = snapshot.fields[key]
    }
    if (snapshot.runtimeConfig) {
      store.runtimeConfig = JSON.parse(JSON.stringify(snapshot.runtimeConfig))
    }
    ElMessage.success('已回到上次保存的设置，点击「保存设置」才会写回后端')
  }

  // ── 面板打开时加载模型列表 ─────────────────────
  watch(visible, (val) => {
    if (val) {
      modelStore.loadModels()
      captureSnapshot()
    }
  })

  // ── 保存设置（不触发训练）─────────────────────────────────────
  const savingSettings = ref(false)

  const saveSettingsOnly = async () => {
    savingSettings.value = true
    try {
      const payload = buildRuntimePayload(true)
      const result = await saveMarketInsightRuntimeConfig(payload)
      if (result.error) throw new Error(result.error)
      store.runtimeConfig = payload

      const manualModel =
        store.modelMode && store.modelMode !== '自动优选' && store.modelMode !== '系统推荐'
          ? store.modelMode
          : null
      if (manualModel) {
        if (store.modelDetailMap[manualModel]) {
          store.switchDisplayedModel(manualModel)
        } else {
          ElMessage.warning('该模型暂无缓存结果，请先点击「训练模型」')
        }
      }

      ElMessage.success('设置已保存（下次打开页面仍生效）')
      visible.value = false
      emit('saved')
    } catch (error) {
      ElMessage.error(error instanceof Error ? error.message : '保存设置失败')
    } finally {
      savingSettings.value = false
    }
  }
</script>

<style lang="scss" scoped>
  .drawer-settings-body {
    display: flex;
    flex-direction: column;
    height: 100%;
  }

  .drawer-settings-intro {
    padding: 10px 16px;
    font-size: 12px;
    line-height: 1.6;
    color: var(--text-muted);
    background: var(--art-gray-100);
    border-bottom: 1px solid var(--art-card-border);
  }

  .drawer-settings-scroll {
    flex: 1;
    padding: 16px;
    overflow-y: auto;
  }

  .drawer-footer-actions {
    display: flex;
    gap: 8px;
    justify-content: flex-end;
    padding: 12px 16px;
    border-top: 1px solid var(--el-border-color-lighter);

    &__reset {
      margin-right: auto;
    }
  }
</style>
