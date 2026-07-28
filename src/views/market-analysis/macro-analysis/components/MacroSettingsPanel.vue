<template>
  <ElDrawer
    v-model="localVisible"
    title="参数配置"
    size="520px"
    direction="rtl"
    :before-close="handleClose"
  >
    <div class="macro-settings-body">
      <ElCollapse v-model="activeCollapse">
        <ElCollapseItem name="source">
          <template #title>
            <span class="settings-section__header">
              <span class="settings-section__title">数据源</span>
              <span v-if="store.uploadedFilename" class="settings-section__badge">已上传</span>
              <!-- 展开/折叠图标由 ElCollapseItem 自动生成在右侧 -->
            </span>
          </template>
          <ElRadioGroup v-model="store.dataSourceMode" class="mb-3">
            <ElRadio value="upload">上传 Excel</ElRadio>
            <ElRadio value="database" disabled>数据库（待开放）</ElRadio>
          </ElRadioGroup>

          <div class="macro-source-actions">
            <ElUpload
              v-if="store.dataSourceMode === 'upload'"
              v-auth="'market-analysis:macro-analysis:upload'"
              :auto-upload="false"
              :limit="1"
              accept=".xlsx,.xls"
              :on-change="handleFileChange"
              :file-list="fileList"
            >
              <ElButton type="primary" size="small">
                <i class="ri:upload-line" style="margin-right: 4px" />选择 Excel 文件
              </ElButton>
            </ElUpload>

            <ElButton
              v-auth="'market-analysis:macro-analysis:download'"
              size="small"
              @click="handleDownloadTemplate"
            >
              <i class="ri:download-line" style="margin-right: 4px" />下载模板
            </ElButton>
          </div>

          <template v-if="store.dataSourceMode === 'upload'">
            <div class="el-upload__tip" style="margin-top: 8px">
              支持 .xlsx / .xls 格式，请按模板格式填写数据后上传，第一列为日期索引
            </div>
          </template>

          <div v-if="store.uploadedFilename" class="macro-source-info">
            <ElTag type="success">已加载: {{ store.uploadedFilename }}</ElTag>
          </div>
        </ElCollapseItem>

        <ElCollapseItem title="操作模式" name="mode">
          <ElRadioGroup v-model="store.mode" class="mb-3">
            <ElRadio value="auto">自动优化（推荐）</ElRadio>
            <ElRadio value="manual">手动配置</ElRadio>
          </ElRadioGroup>
          <div v-if="store.mode === 'auto'" class="macro-hint">
            自动遍历 24 组外生变量组合，通过滚动窗口回测选出最优模型
          </div>
          <!-- 预测逻辑切换：长期 vs 短期 -->
          <div class="macro-param-group" style="margin-top: 16px">
            <h5 style="margin-bottom: 4px; border-left-color: var(--el-color-warning)">预测逻辑</h5>
            <ElRadioGroup v-model="store.forecastType" class="mb-3">
              <ElRadio value="long">长期预测</ElRadio>
              <ElRadio value="short">短期预测</ElRadio>
            </ElRadioGroup>
            <div class="macro-hint" style="background: var(--el-color-warning-light-9)">
              <template v-if="store.forecastType === 'long'">
                长期预测使用 SARIMAX 多步前瞻，适合年度 CPI 同比预测和趋势判断。d=1, D=0
                参数确保远期收敛。
              </template>
              <template v-else>
                短期预测使用 SARIMAX 滚动单步预测，适合月度 CPI 拐点判断。d=0, D=0
                参数保持短期敏感性。
              </template>
            </div>
          </div>

          <!-- 食品子项建模方式 -->
          <div class="macro-param-group" style="margin-top: 16px">
            <h5 style="margin-bottom: 4px; border-left-color: var(--el-color-warning)"
              >食品子项建模方式</h5
            >
            <ElRadioGroup v-model="store.foodSubMode" size="small" class="mb-3">
              <ElRadio value="sub_synthesis">方案A：子项加权合成</ElRadio>
              <ElRadio value="sub_exog">方案B：子项作为外生变量</ElRadio>
            </ElRadioGroup>
            <div class="macro-hint" style="background: var(--el-color-warning-light-9)">
              <template v-if="store.foodSubMode === 'sub_synthesis'">
                方案A：食品CPI由子项（猪肉、蔬菜、鸡蛋等）按权重加权合成，各子项分别用SARIMAX建模预测后汇总，适合子项数据完整且权重稳定的场景。
              </template>
              <template v-else>
                方案B：将子项月度环比预测值作为食品模型的外生变量，替代市场价格变量（如veg_l3、pork_l3），模型能更直接地捕捉食品价格的微观驱动因素。
              </template>
            </div>
          </div>
        </ElCollapseItem>

        <ElCollapseItem v-if="store.mode === 'manual'" title="SARIMAX 模型参数" name="params">
          <div class="macro-param-group">
            <h5>长期 — 食品CPI</h5>
            <div class="macro-order-row">
              <span class="macro-order-label">order (p,d,q):</span>
              <ElInputNumber v-model="store.longFoodOrder.p" :min="0" :max="5" size="small" />
              <ElInputNumber v-model="store.longFoodOrder.d" :min="0" :max="2" size="small" />
              <ElInputNumber v-model="store.longFoodOrder.q" :min="0" :max="5" size="small" />
            </div>
            <div class="macro-order-row">
              <span class="macro-order-label">seasonal (P,D,Q,s):</span>
              <ElInputNumber v-model="store.longFoodSeasonal.P" :min="0" :max="2" size="small" />
              <ElInputNumber v-model="store.longFoodSeasonal.D" :min="0" :max="2" size="small" />
              <ElInputNumber v-model="store.longFoodSeasonal.Q" :min="0" :max="2" size="small" />
              <ElInputNumber v-model="store.longFoodSeasonal.s" :min="1" :max="52" size="small" />
            </div>
          </div>
          <div class="macro-param-group">
            <h5>长期 — 非食品CPI</h5>
            <div class="macro-order-row">
              <span class="macro-order-label">order (p,d,q):</span>
              <ElInputNumber v-model="store.longNonfoodOrder.p" :min="0" :max="5" size="small" />
              <ElInputNumber v-model="store.longNonfoodOrder.d" :min="0" :max="2" size="small" />
              <ElInputNumber v-model="store.longNonfoodOrder.q" :min="0" :max="5" size="small" />
            </div>
            <div class="macro-order-row">
              <span class="macro-order-label">seasonal (P,D,Q,s):</span>
              <ElInputNumber v-model="store.longNonfoodSeasonal.P" :min="0" :max="2" size="small" />
              <ElInputNumber v-model="store.longNonfoodSeasonal.D" :min="0" :max="2" size="small" />
              <ElInputNumber v-model="store.longNonfoodSeasonal.Q" :min="0" :max="2" size="small" />
              <ElInputNumber
                v-model="store.longNonfoodSeasonal.s"
                :min="1"
                :max="52"
                size="small"
              />
            </div>
          </div>

          <div class="macro-param-group">
            <h5>长期 — 食品外生变量</h5>
            <ElCheckboxGroup v-model="store.longFoodExog">
              <ElCheckbox
                v-for="opt in FOOD_OPTIONS"
                :key="opt.value"
                :value="opt.value"
                :label="opt.label"
              />
            </ElCheckboxGroup>
          </div>
          <div class="macro-param-group">
            <h5>长期 — 非食品外生变量</h5>
            <ElCheckboxGroup v-model="store.longNonfoodExog">
              <ElCheckbox
                v-for="opt in NONFOOD_OPTIONS"
                :key="opt.value"
                :value="opt.value"
                :label="opt.label"
              />
            </ElCheckboxGroup>
          </div>
        </ElCollapseItem>

        <ElCollapseItem title="预测参数" name="forecast">
          <div class="macro-form-grid">
            <div class="macro-form-item">
              <label>预测步长（月）</label>
              <ElInputNumber v-model="store.forecastSteps" :min="1" :max="36" size="small" />
            </div>
            <div class="macro-form-item">
              <label>ADF 显著性水平</label>
              <ElInputNumber
                v-model="store.adfAlpha"
                :min="0.01"
                :max="0.1"
                :step="0.01"
                :precision="2"
                size="small"
              />
            </div>
            <div class="macro-form-item">
              <label>格兰杰最大滞后</label>
              <ElInputNumber v-model="store.grangerMaxlag" :min="1" :max="24" size="small" />
            </div>
            <div class="macro-form-item">
              <label>格兰杰显著性水平</label>
              <ElInputNumber
                v-model="store.grangerAlpha"
                :min="0.05"
                :max="0.2"
                :step="0.01"
                :precision="2"
                size="small"
              />
            </div>
            <div class="macro-form-item">
              <label>食品权重 (%)</label>
              <ElInputNumber
                v-model="store.foodWeight"
                :min="0"
                :max="100"
                :precision="1"
                size="small"
              />
              <span class="macro-form-hint"
                >也可在 Excel 的 food_weight 列上传时变权重，此处为默认值</span
              >
            </div>
            <div class="macro-form-item">
              <label>训练集窗口</label>
              <ElSelect v-model="trainWindowValue" size="small" class="macro-select">
                <ElOption label="全部历史数据" :value="0" />
                <ElOption label="近 10 年（120 个月）" :value="120" />
                <ElOption label="近 5 年（60 个月）" :value="60" />
                <ElOption label="近 3 年（36 个月）" :value="36" />
                <ElOption label="近 1 年（12 个月）" :value="12" />
              </ElSelect>
            </div>
          </div>
        </ElCollapseItem>
      </ElCollapse>
    </div>

    <template #footer>
      <div class="macro-settings-footer">
        <ElButton @click="handleClose">取消</ElButton>
        <ElButton
          v-auth="'market-analysis:macro-analysis:train'"
          type="primary"
          :loading="store.savingConfig || store.loading"
          @click="handleTrain"
        >
          训练模型并预测
        </ElButton>
      </div>
    </template>
  </ElDrawer>
</template>

<script setup lang="ts">
  import { ref, computed } from 'vue'
  import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
  import { useMacroAnalysis } from '../composables/useMacroAnalysis'
  import { FOOD_EXOG_OPTIONS, NONFOOD_EXOG_OPTIONS } from '../composables/useMacroState'
  import { downloadMacroTemplate } from '@/api/market/macro-analysis'
  import { ElMessage } from '@/utils/element'
  import type { UploadFile } from '@/utils/element'

  defineOptions({ name: 'MacroSettingsPanel' })

  const props = defineProps<{ visible: boolean }>()
  const emit = defineEmits<{ 'update:visible': [value: boolean] }>()

  const store = useMacroAnalysisStore()
  const { handleUpload, handleTrainAndPredict } = useMacroAnalysis()

  const FOOD_OPTIONS = [...FOOD_EXOG_OPTIONS]
  const NONFOOD_OPTIONS = [...NONFOOD_EXOG_OPTIONS]

  const localVisible = computed({
    get: () => props.visible,
    set: (val: boolean) => emit('update:visible', val)
  })

  const activeCollapse = ref<string[]>(['source', 'mode', 'forecast'])
  const fileList = ref<UploadFile[]>([])

  // ElSelect 的 :value 需要桥接到 store.trainWindowMonths（ref<number|null>）
  // 0 = "全部历史数据"（ElOption 不接受 null value）
  const trainWindowValue = computed<number>({
    get: () => store.trainWindowMonths ?? 0,
    set: (v: number) => {
      store.trainWindowMonths = v === 0 ? null : v
    }
  })

  const handleFileChange = async (file: UploadFile) => {
    if (file.raw) {
      await handleUpload(file.raw)
    }
  }

  const handleDownloadTemplate = async () => {
    try {
      await downloadMacroTemplate()
      ElMessage.success('模板下载已开始')
    } catch (error: unknown) {
      console.error('[MacroSettingsPanel->handleDownloadTemplate] error:', error)
      ElMessage.error('模板下载失败')
    }
  }

  const handleTrain = () => {
    handleTrainAndPredict()
  }

  const handleClose = () => {
    emit('update:visible', false)
  }
</script>

<style scoped lang="scss">
  .macro-settings-body {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .macro-source-actions {
    display: flex;
    gap: 8px;
    align-items: center;
  }

  .macro-param-group {
    margin-bottom: 16px;

    h5 {
      padding-left: 4px;
      margin-bottom: 8px;
      font-size: 13px;
      font-weight: 600;
      color: var(--el-text-color-regular);
      border-left: 3px solid var(--el-color-primary);
    }
  }

  .macro-order-row {
    display: flex;
    gap: 8px;
    align-items: center;
    margin-bottom: 8px;

    .macro-order-label {
      min-width: 130px;
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }
  }

  .macro-form-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }

  .macro-form-item {
    display: flex;
    flex-direction: column;
    gap: 4px;

    label {
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }
  }

  .macro-form-hint {
    margin-top: 2px;
    font-size: 11px;
    color: var(--el-text-color-placeholder);
  }

  .macro-hint {
    padding: 8px 12px;
    margin-top: 8px;
    font-size: 12px;
    color: var(--el-text-color-secondary);
    background: var(--el-color-primary-light-9);
    border-radius: 4px;

    html.dark & {
      background: rgb(59 130 246 / 12%);
    }
  }

  .macro-source-info {
    margin-top: 8px;
  }

  .macro-settings-footer {
    display: flex;
    gap: 12px;
    justify-content: flex-end;
  }

  .mb-3 {
    margin-bottom: 12px;
  }

  .settings-section__header {
    display: flex;
    gap: 8px;
    align-items: center;
    width: 100%;
    padding-right: 8px; /* 给图标留空间 */

    i.el-icon {
      margin-left: auto; /* 将图标推到右侧 */
      transition: transform 0.3s;
    }

    i.el-icon.is-rotate {
      transform: rotate(180deg);
    }
  }

  .settings-section__title {
    font-size: 14px;
    font-weight: 600;
    color: var(--el-text-color-primary);
  }

  .settings-section__badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    padding: 2px 8px;
    font-size: 12px;
    font-weight: 500;
    line-height: 1.2;
    color: var(--el-color-primary);
    background: rgb(64 158 255 / 10%);
    border-radius: var(--radius-lg);
  }

  :deep(.el-collapse-item__header) {
    display: flex;
    align-items: center;

    .el-collapse-item__title {
      flex: 1;
    }
  }
</style>
