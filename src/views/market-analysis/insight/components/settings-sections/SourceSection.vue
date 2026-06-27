@ts-nocheck
<template>
  <SectionShell
    title="数据源配置"
    :badge="store.dataSourceMode === 'preset' ? '2 项' : '4 项'"
    :active="active"
    @toggle="$emit('toggle')"
  >
    <!-- 数据源类型切换 -->
    <div class="datasource-switch">
      <ElSegmented v-model="store.dataSourceMode" :options="dataSourceOptions" block />
    </div>

    <!-- 预置模式 -->
    <div v-if="store.dataSourceMode === 'preset'" class="preset-panel">
      <div class="drawer-guide"
        >使用内置牛肉进口 SQLite 数据，目标列与特征列从以下指标中选择。</div
      >
      <ElForm label-position="top" @submit.prevent>
        <ElFormItem label="目标列">
          <ElSelect v-model="store.targetCol" class="w-full" placeholder="请选择目标指标">
            <ElOption
              v-for="item in presetTargetOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
          <div class="drawer-help-text">
            数据来源：内置 SQLite（与「数据」菜单牛肉进口 Tab 一致）
          </div>
        </ElFormItem>
        <ElFormItem label="特征列">
          <FeatureColumnTreeSelect
            v-model="store.selectedFeatureColumns"
            mode="preset"
            :available-columns="
              store.trainingFeaturePlan?.columns || store.availableColumns
            "
            :schema-tree="store.trainingFeaturePlan?.feature_tree || []"
            :target-col="store.targetCol"
          />
          <div class="drawer-help-text">
            这里展示的是训练口径特征计划，不会改动 `data` 菜单牛肉进口 Tab 的筛选项。
          </div>
        </ElFormItem>
        <ElFormItem label="目标列">
          <ElInput
            v-model="store.targetLabel"
            placeholder="如：到港数量（当期合计）"
            class="w-full"
          />
          <div class="drawer-help-text">用于图表和报告展示</div>
        </ElFormItem>
      </ElForm>
      <div class="source-save-row">
        <ElButton
          type="primary"
          native-type="button"
          :loading="store.savingTargetConfig"
          @click="saveTargetConfig"
        >
          保存数据源配置
        </ElButton>
      </div>
    </div>

    <!-- 自定义模式 -->
    <div v-else class="custom-panel">
      <div class="drawer-guide"
        >上传 Excel
        后系统将<strong>自动识别第一列为目标列，其余列为特征列</strong>。如需调整可手动修改。</div
      >
      <ElForm label-position="top" @submit.prevent>
        <ElFormItem label="上传文件">
          <ElUpload
            :show-file-list="false"
            accept=".xlsx,.xls"
            :before-upload="handleBeforeUpload"
            class="w-full"
          >
            <ElButton :loading="uploadingSource" class="w-full">
              {{ uploadingSource ? '上传中…' : '选择 Excel 文件' }}
            </ElButton>
          </ElUpload>
          <div v-if="uploadedFilename" class="drawer-help-text">
            当前：{{ uploadedFilename }} · 已识别 {{ store.availableColumns.length }} 列
          </div>
        </ElFormItem>
        <ElFormItem label="目标列">
          <ElSelect
            v-model="store.targetCol"
            class="w-full"
            :disabled="store.availableColumns.length === 0"
            placeholder="请先上传 Excel"
            @change="onTargetColChange"
          >
            <ElOption
              v-for="col in store.availableColumns"
              :key="col.col_key"
              :label="col.col_label"
              :value="col.col_key"
            >
              <span>{{ col.col_label }}</span>
              <span v-if="col.sample_values?.length" class="col-sample">
                近期：{{ col.sample_values.join(' / ') }}
              </span>
            </ElOption>
          </ElSelect>
          <div v-if="store.availableColumns.length === 0" class="drawer-help-text">
            上传 Excel 后自动加载可选列（首列默认为目标）
          </div>
        </ElFormItem>
        <ElFormItem label="特征列">
          <FeatureColumnTreeSelect
            v-if="store.availableColumns.length > 0"
            v-model="store.selectedFeatureColumns"
            mode="custom"
            :available-columns="store.availableColumns"
            :schema-tree="store.featureColumnSchema?.feature_tree || []"
            :target-col="store.targetCol"
          />
          <div v-else class="drawer-help-text">上传 Excel 后自动识别所有特征列</div>
        </ElFormItem>
        <ElFormItem label="目标列">
          <ElInput v-model="store.targetLabel" placeholder="如：总进口量" class="w-full" />
          <div class="drawer-help-text">用于图表和报告展示，不影响计算逻辑</div>
        </ElFormItem>
      </ElForm>
      <div class="source-save-row">
        <ElButton
          type="primary"
          native-type="button"
          :loading="store.savingTargetConfig"
          @click="saveTargetConfig"
        >
          保存数据源配置
        </ElButton>
      </div>
    </div>
  </SectionShell>
</template>

<script setup lang="ts">
  import { ref, watch, onMounted } from 'vue'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import FeatureColumnTreeSelect from '../FeatureColumnTreeSelect.vue'
  import SectionShell from './SectionShell.vue'
  import {
    setMarketInsightTargetConfig,
    getMarketInsightAvailableColumns,
    getMarketInsightSourceConfig,
    uploadMarketInsightSource
  } from '@/api/market/market-insight'
  import { ElMessage } from '@/utils/element'

  const store = useMarketInsightStore()
  const props = defineProps<{ active: boolean }>()
  const emit = defineEmits<{ toggle: []; saved: [] }>()

  const dataSourceOptions: Array<{ label: string; value: string }> = [
    { label: '🥩 牛肉进口预置', value: 'preset' },
    { label: '📁 Excel 自定义', value: 'custom' }
  ]

  const presetTargetOptions = [
    { value: 'total_import', label: '总进口量（当月值）' },
    { value: 'arrive_actual', label: '到港数量（当期合计）' },
    { value: 'arrive_forecast_current', label: '到港数量（当月预报合计）' },
    { value: 'arrive_forecast_next', label: '到港数量（下月预报合计）' },
    { value: 'arrive_forecast_phase_next', label: '到港数量（下期预报合计）' },
    { value: 'import_yoy', label: '进口数量（当月同比）' },
    { value: 'frozen_import_total', label: '冻牛肉进口量（合计当月值）' },
    { value: 'frozen_import_amount', label: '冻牛肉进口金额（合计当月值）' },
    { value: 'frozen_import_price', label: '冻牛肉进口均价（当月值）' },
    { value: 'shipment_actual_total', label: '装船数量（当期合计）' },
    { value: 'shipment_forecast_current_total', label: '装船数量（当月预报合计）' },
    { value: 'shipment_forecast_next_total', label: '装船数量（下月预报合计）' }
  ]

  const uploadingSource = ref(false)
  const uploadedFilename = ref('')
  let _skipModeWatch = false

  const loadSourceConfig = async () => {
    const res = await getMarketInsightSourceConfig()
    if (res.data) {
      const presetKeys = new Set(presetTargetOptions.map((o) => o.value))
      const rawTargetCol = res.data.target_col
      if (rawTargetCol && res.data.data_source_mode === 'preset' && !presetKeys.has(rawTargetCol)) {
        store.targetCol = 'total_import'
        store.targetLabel = '总进口量（当月值）'
      } else if (rawTargetCol) {
        store.targetCol = rawTargetCol
      }
      if (res.data.target_label) store.targetLabel = res.data.target_label
      if (res.data.uploaded_filename) uploadedFilename.value = res.data.uploaded_filename
      if (res.data.data_source_mode) {
        _skipModeWatch = true
        store.dataSourceMode = res.data.data_source_mode as 'preset' | 'custom'
      }
      if (res.data.selected_feature_columns?.length)
        store.selectedFeatureColumns = res.data.selected_feature_columns
    }
  }

  const loadAvailableColumns = async () => {
    if (store.dataSourceMode === 'preset') {
      await store.loadTrainingFeaturePlan(true)
      const trainingColumns = store.trainingFeaturePlan?.columns || []
      store.availableColumns = trainingColumns
      const validKeys = new Set(trainingColumns.map((c) => c.col_key))
      store.selectedFeatureColumns = store.selectedFeatureColumns.filter(
        (key) => validKeys.has(key) && key !== store.targetCol
      )
      if (store.selectedFeatureColumns.length === 0) {
        store.selectedFeatureColumns = trainingColumns
          .map((c) => c.col_key)
          .filter((k) => k !== store.targetCol)
      }
      return
    }
    const res = await getMarketInsightAvailableColumns()
    if (!res.data || res.data.length === 0) {
      if (store.dataSourceMode === 'custom') {
        store.availableColumns = []
        store.selectedFeatureColumns = []
      }
      return
    }
    store.availableColumns = res.data
    const validKeys = new Set(res.data.map((c) => c.col_key))
    store.selectedFeatureColumns = store.selectedFeatureColumns.filter(
      (key) => validKeys.has(key) && key !== store.targetCol
    )
    store.selectedFeatureColumns = res.data
      .map((c) => c.col_key)
      .filter((k) => k !== store.targetCol)
    await store.loadFeatureColumnSchema(true)
  }

  onMounted(async () => {
    await Promise.all([
      loadSourceConfig(),
      loadAvailableColumns(),
      store.loadFeatureColumnSchema(true),
      store.loadTrainingFeaturePlan(true)
    ])
  })

  // 抽屉打开时重新同步
  const visibleWatcher = watch(
    () => props.active,
    async (isOpen) => {
      // active 只表示本组展开，不等于抽屉打开。用 visible model 替代。
      // 这里保留原逻辑：每次本组展开时刷新
    }
  )

  // 数据源模式切换
  watch(
    () => store.dataSourceMode,
    async (mode) => {
      if (_skipModeWatch) {
        _skipModeWatch = false
        return
      }
      if (mode === 'preset') {
        store.targetCol = 'total_import'
        store.targetLabel = '总进口量（当月值）'
        store.availableColumns = []
        store.featureColumnSchema = null
        store.selectedFeatureColumns = []
        store.trainingFeaturePlan = null
        await loadAvailableColumns()
        await store.loadFeatureColumnSchema(true)
      } else {
        store.availableColumns = []
        store.trainingFeaturePlan = null
        store.featureColumnSchema = null
        store.selectedFeatureColumns = []
        store.targetCol = ''
        store.targetLabel = ''
      }
    },
    { immediate: false }
  )

  const handleBeforeUpload = async (file: File) => {
    uploadingSource.value = true
    try {
      const res = await uploadMarketInsightSource(file)
      if (res.error) throw new Error(res.error)
      uploadedFilename.value = file.name
      ElMessage.success('Excel 上传成功，正在加载可选列…')
      await loadAvailableColumns()
      await store.loadFeatureColumnSchema(true)
    } catch (e) {
      ElMessage.error(e instanceof Error ? e.message : '上传失败')
    } finally {
      uploadingSource.value = false
    }
    return false
  }

  const onTargetColChange = (colKey: string) => {
    const found = store.availableColumns.find((c) => c.col_key === colKey)
    if (found) {
      store.targetLabel = found.col_label
    } else {
      const preset = presetTargetOptions.find((item) => item.value === colKey)
      if (preset) store.targetLabel = preset.label
    }
    store.selectedFeatureColumns = store.selectedFeatureColumns.filter((key) => key !== colKey)
  }

  const saveTargetConfig = async () => {
    store.savingTargetConfig = true
    try {
      const res = await setMarketInsightTargetConfig(
        store.targetCol,
        store.targetLabel,
        store.dataSourceMode,
        store.selectedFeatureColumns
      )
      if (res.error) throw new Error(res.error)
      ElMessage.success('数据源配置已保存，正在刷新分析结果…')
      emit('saved')
    } catch (e) {
      ElMessage.error(e instanceof Error ? e.message : '保存失败')
    } finally {
      store.savingTargetConfig = false
    }
  }
</script>

<style lang="scss" scoped>
  @use './shared.scss';
</style>
