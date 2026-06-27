@ts-nocheck
<template>
  <ElDrawer v-model="visible" title="统一设置面板" size="540px">
    <div class="drawer-settings-body">
      <div class="drawer-settings-scroll">
        <SourceSection
          :active="activeGroups.includes('source')"
          @toggle="toggleGroup('source')"
          @saved="onSourceSaved"
        />
        <ForecastSection
          :active="activeGroups.includes('forecast')"
          @toggle="toggleGroup('forecast')"
        />
        <AdvancedSection
          :active="activeGroups.includes('advanced')"
          @toggle="toggleGroup('advanced')"
        />
        <ModelToggleSection
          :active="activeGroups.includes('toggles')"
          @toggle="toggleGroup('toggles')"
        />
        <DisplaySection
          :active="activeGroups.includes('display')"
          @toggle="toggleGroup('display')"
        />
        <MlFeatureSection
          :active="activeGroups.includes('ml')"
          @toggle="toggleGroup('ml')"
        />
        <SeasonalSection
          :active="activeGroups.includes('seasonal')"
          @toggle="toggleGroup('seasonal')"
        />
        <MapeSection
          :active="activeGroups.includes('mape')"
          @toggle="toggleGroup('mape')"
        />
        <CountrySection
          :active="activeGroups.includes('country')"
          @toggle="toggleGroup('country')"
        />
      </div>

      <!-- 底部操作栏 -->
      <div class="drawer-footer-actions">
        <ElButton @click="visible = false">关闭</ElButton>
        <ElButton type="primary" :loading="savingSettings" @click="saveSettingsOnly">
          保存设置
        </ElButton>
      </div>
    </div>
  </ElDrawer>
</template>

<script setup lang="ts">
  import { ref, onMounted, watch } from 'vue'
  import { useMarketInsightStore, useMarketInsightModelStore } from '@/store/modules/market-insight'
  import {
    saveMarketInsightRuntimeConfig,
    setMarketInsightTargetConfig,
    getMarketInsightSourceConfig,
    getMarketInsightAvailableColumns
  } from '@/api/market/market-insight'
  import { ElMessage } from '@/utils/element'
  import { buildRuntimePayload } from '../composables/useInsightActions'

  import SourceSection from './settings-sections/SourceSection.vue'
  import ForecastSection from './settings-sections/ForecastSection.vue'
  import AdvancedSection from './settings-sections/AdvancedSection.vue'
  import ModelToggleSection from './settings-sections/ModelToggleSection.vue'
  import DisplaySection from './settings-sections/DisplaySection.vue'
  import MlFeatureSection from './settings-sections/MlFeatureSection.vue'
  import SeasonalSection from './settings-sections/SeasonalSection.vue'
  import MapeSection from './settings-sections/MapeSection.vue'
  import CountrySection from './settings-sections/CountrySection.vue'

  const store = useMarketInsightStore()
  const modelStore = useMarketInsightModelStore()

  const visible = defineModel<boolean>('visible', { required: true })
  const emit = defineEmits<{ saved: [] }>()

  // ── 折叠组状态 ─────────────────────────────────
  const activeGroups = ref<string[]>(['source', 'forecast'])

  const toggleGroup = (name: string) => {
    const idx = activeGroups.value.indexOf(name)
    if (idx >= 0) {
      activeGroups.value.splice(idx, 1)
    } else {
      activeGroups.value.push(name)
    }
  }

  // ── 面板打开时加载模型列表 + 预置特征列 ─────────────────────
  watch(visible, (val) => {
    if (val) {
      if (store.dataSourceMode === 'preset') {
        store.loadTrainingFeaturePlan(true)
      }
      modelStore.loadModels()
    }
  })

  // ── SourceSection 保存后触发父组件刷新 ──────────────────────
  const onSourceSaved = () => {
    visible.value = false
    setTimeout(() => emit('saved'), 320)
  }

  // ── 保存设置（不触发训练）─────────────────────────────────────
  const savingSettings = ref(false)

  const saveSettingsOnly = async () => {
    savingSettings.value = true
    try {
      // 1. 保存运行时配置到后端
      const payload = buildRuntimePayload(true)
      const result = await saveMarketInsightRuntimeConfig(payload)
      if (result.error) throw new Error(result.error)
      store.runtimeConfig = payload

      // 2. 保存数据源/目标列配置
      if (store.targetCol) {
        await setMarketInsightTargetConfig(
          store.targetCol,
          store.targetLabel,
          store.dataSourceMode,
          store.selectedFeatureColumns
        )
      }

      // 3. 手动指定模型 → 从缓存切换展示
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
  }
</style>
