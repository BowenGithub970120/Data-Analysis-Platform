<template>
  <div class="dual-chart-row">
    <!-- 左图：牛肉批发价格 -->
    <div class="dual-chart-cell">
      <ElCard shadow="never" class="chart-card">
        <ChartTableCard ref="leftChartRef" :option="leftOption" :height="280" />
      </ElCard>
    </div>

    <!-- 右图：Minerva指数 -->
    <div class="dual-chart-cell">
      <ElCard shadow="never" class="chart-card">
        <div class="dual-chart-card">
          <ChartTableCard ref="rightChartRef" :option="minervaOption ?? {}" :height="280" />
          <div class="dual-chart-card__actions">
            <ElButton
              v-auth="'market-analysis:macro-analysis:config'"
              size="small"
              text
              type="primary"
              @click="settingsVisible = true"
            >
              <ElIcon :size="14"><Setting /></ElIcon>
            </ElButton>
          </div>
        </div>
      </ElCard>
    </div>

    <!-- 设置弹窗 -->
    <ElDialog
      v-model="settingsVisible"
      title="Minerva数据源配置"
      width="500px"
      align-center
      top="8vh"
      :close-on-click-modal="false"
    >
      <div class="minerva-dialog-body">
        <div class="minerva-dialog-info">
          <span
            >数据版本: <strong>{{ minervaConfig.data_version }}</strong></span
          >
          <span
            >已入库: <strong>{{ minervaConfig.row_count }}</strong> 条</span
          >
        </div>
        <div class="minerva-dialog-field">
          <span class="minerva-dialog-label">Excel 路径</span>
          <ElInput
            v-model="localPath"
            placeholder="例: C:\Users\...\美丽华_南美牛肉现货价格指数_周度数据.xlsx"
            size="small"
            clearable
          />
        </div>
        <div class="minerva-dialog-field minerva-dialog-field--btn">
          <ElButton size="small" type="primary" :loading="saving" @click="onSave"
            >保存路径</ElButton
          >
          <span class="minerva-dialog-hint">保存后点击"刷新"从路径读取</span>
        </div>
        <ElDivider />
        <div class="minerva-dialog-actions">
          <ElButton size="small" type="success" :loading="refreshLoading" @click="onRefresh"
            >一键刷新数据</ElButton
          >
          <ElUpload
            v-auth="'market-analysis:macro-analysis:upload'"
            :auto-upload="false"
            :show-file-list="false"
            accept=".xlsx,.xls"
            :on-change="onFileChange"
          >
            <ElButton size="small" :loading="importLoading">上传Excel导入</ElButton>
          </ElUpload>
        </div>
        <div v-if="message" class="minerva-dialog-msg" :class="messageType">{{ message }}</div>

        <ElDivider />
        <div class="minerva-dialog-notes">
          <div class="minerva-dialog-notes__toggle" @click="notesExpanded = !notesExpanded">
            <span>附注</span>
            <ElIcon :size="14"><component :is="notesExpanded ? ArrowUp : ArrowDown" /></ElIcon>
          </div>
          <div v-show="notesExpanded" class="minerva-dialog-notes__body">
            <p class="notes-hint">以2026年第4周加权现货价格为基准（53.83元/千克）</p>
            <div class="notes-section">
              <div class="notes-title">一、指数定位</div>
              <div class="notes-text">本指数旨在客观反映中国市场南美进口牛肉的现货价格波动。</div>
            </div>
            <div class="notes-section">
              <div class="notes-title">二、指数样本</div>
              <div class="notes-text">
                样本选取基于每周最后一个工作日美利华现货市场的实际成交价，涵盖牛腱（Shank）、牛腩（Flank
                80VL）、牛前/后（RFQ/RHQ
                90VL）及牛霖（Knuckle）四个核心部位，原产地聚焦于巴西、阿根廷、乌拉圭及哥伦比亚。
              </div>
            </div>
            <div class="notes-section">
              <div class="notes-title">三、权重分配与调整</div>
              <div class="notes-text">
                部位权重：等权重（各占25%）；<br />
                产地权重：巴西59%、阿根廷26%、乌拉圭12%、哥伦比亚3%（基于2026年度预估进口量动态分配）。<br />
                若核心影响因子发生显著变动，可能调整编制口径或发布安排，届时按新权重重新计算历史数据，以保证连贯性与可追溯性。
              </div>
            </div>
            <div class="notes-section">
              <div class="notes-title">四、计算方法</div>
              <div class="notes-text">
                1.
                每周最后一个工作日，将不同产地、部位的现货价格按权重计算当周加权平均人民币现货价格；<br />
                2. 以2026年第4周加权现货价格（53.83元/千克）为基准，当周加权平均价格÷基准价格 =
                当周美利华现货指数。
              </div>
            </div>
          </div>
        </div>
      </div>
    </ElDialog>
  </div>
</template>

<script setup lang="ts">
  import { ref, watch } from 'vue'
  import { ArrowDown, ArrowUp, Setting } from '@element-plus/icons-vue'
  import type { UploadFile } from '@/utils/element'
  import type { EChartsCoreOption } from 'echarts'
  import type { MinervaConfig } from '@/api/market/minerva-price'
  import LazyChart from './LazyChart.vue'
  import ChartTableCard from './ChartTableCard.vue'

  const props = defineProps<{
    leftOption: EChartsCoreOption
    minervaOption: EChartsCoreOption | null
    minervaConfig: MinervaConfig
    refreshLoading: boolean
    importLoading: boolean
  }>()

  const leftChartRef = ref<InstanceType<typeof ChartTableCard> | null>(null)
  const rightChartRef = ref<InstanceType<typeof ChartTableCard> | null>(null)

  const emit = defineEmits<{
    (e: 'save-config', path: string): void
    (e: 'refresh'): void
    (e: 'import', file: File): void
  }>()

  const settingsVisible = ref(false)
  const localPath = ref(props.minervaConfig.source_path)
  const saving = ref(false)
  const message = ref('')
  const messageType = ref<'success' | 'error'>('success')
  const notesExpanded = ref(false)

  watch(
    () => props.minervaConfig.source_path,
    (v) => {
      localPath.value = v
    }
  )

  function onSave() {
    saving.value = true
    emit('save-config', localPath.value)
    setTimeout(() => {
      saving.value = false
    }, 300)
  }
  function onRefresh() {
    emit('refresh')
  }
  function onFileChange(file: UploadFile) {
    if (file.raw) emit('import', file.raw)
  }

  function showMessage(text: string, type: 'success' | 'error') {
    message.value = text
    messageType.value = type
    setTimeout(() => {
      message.value = ''
    }, 4000)
  }

  defineExpose({ showMessage, getDataURL, getBothDataURLs, getAllDataURLs })

  async function getDataURL(): Promise<string | null> {
    return leftChartRef.value?.getDataURL() ?? null
  }

  async function getBothDataURLs(): Promise<(string | null)[]> {
    const left = (await leftChartRef.value?.getDataURL()) ?? null
    const right = (await rightChartRef.value?.getDataURL()) ?? null
    return [left, right]
  }

  async function getAllDataURLs(): Promise<string[]> {
    const [left, right] = await getBothDataURLs()
    return [left, right].filter((u): u is string => u !== null)
  }
</script>

<style scoped lang="scss">
  .dual-chart-row {
    display: flex;
    gap: 12px;
    align-items: stretch;
  }

  .dual-chart-cell {
    flex: 1;
    min-width: 0;
  }

  // ── 外层卡片包裹（统一视觉） ──
  .chart-card {
    border-radius: 12px;

    :deep(.el-card__body) {
      padding: 12px;
    }
  }

  // ── 右图卡片（设置按钮层叠） ──
  .dual-chart-card {
    position: relative;

    &__actions {
      position: absolute;
      top: 6px;
      right: 8px;
      z-index: 10;
      display: flex;
      gap: 4px;
      align-items: center;
    }
  }

  // ── 弹窗内样式 ──
  .minerva-dialog-body {
    .minerva-dialog-info {
      display: flex;
      gap: 20px;
      margin-bottom: 14px;
      font-size: 13px;
      color: var(--el-text-color-secondary);

      strong {
        margin-left: 3px;
        color: var(--el-text-color-primary);
      }
    }

    .minerva-dialog-field {
      display: flex;
      gap: 10px;
      align-items: center;
      margin-bottom: 10px;

      &--btn {
        padding-left: 72px;
      }
    }

    .minerva-dialog-label {
      width: 72px;
      font-size: 13px;
      color: var(--el-text-color-regular);
      text-align: right;
      white-space: nowrap;
    }

    .minerva-dialog-hint {
      margin-left: 4px;
      font-size: 11px;
      color: var(--el-text-color-placeholder);
    }

    .minerva-dialog-actions {
      display: flex;
      gap: 10px;
    }

    .minerva-dialog-msg {
      padding: 5px 12px;
      margin-top: 10px;
      font-size: 12px;
      border-radius: 4px;

      &.success {
        color: var(--art-success);
        background: var(--el-color-success-light-9);

        html.dark & {
          background: rgb(34 197 94 / 15%);
        }
      }

      &.error {
        color: var(--art-error);
        background: var(--el-color-error-light-9);

        html.dark & {
          background: rgb(239 68 68 / 15%);
        }
      }
    }

    // 附注
    .minerva-dialog-notes {
      .minerva-dialog-notes__toggle {
        display: flex;
        gap: 4px;
        align-items: center;
        justify-content: flex-end;
        padding: 2px 0;
        font-size: 12px;
        color: var(--el-text-color-secondary);
        cursor: pointer;
        user-select: none;

        &:hover {
          color: var(--el-color-primary);
        }
      }

      &__body {
        padding: 8px 10px;
        margin-top: 6px;
        font-size: 11px;
        line-height: 1.8;
        color: var(--el-text-color-regular);
        background: var(--bg-panel);
        border: 1px solid var(--default-border);
        border-radius: 4px;
      }

      .notes-hint {
        padding-bottom: 4px;
        margin: 0 0 6px;
        font-size: 11px;
        font-style: italic;
        color: var(--el-color-primary);
        border-bottom: 1px dashed var(--el-color-primary-light-7);
      }

      .notes-section {
        margin-bottom: 6px;

        &:last-child {
          margin-bottom: 0;
        }
      }

      .notes-title {
        margin-bottom: 2px;
        font-weight: 600;
        color: var(--el-text-color-primary);
      }

      .notes-text {
        color: var(--el-text-color-regular);
      }
    }
  }
</style>
