<template>
  <el-dialog
    v-model="visible"
    title="数据导入"
    width="620px"
    :close-on-click-modal="false"
    @close="emit('update:modelValue', false)"
  >
    <el-tabs v-model="activeTab">
      <!-- Tab 1: CSV 导入 -->
      <el-tab-pane label="CSV 导入" name="csv">
        <div class="import-tab-content">
          <el-upload
            ref="uploadRef"
            :auto-upload="false"
            :limit="1"
            accept=".csv,.txt"
            :on-change="onFileChange"
            :on-exceed="() => ElMessage.warning('仅支持上传单个文件')"
            drag
          >
            <el-icon style="font-size: 32px; color: var(--el-text-color-placeholder)"
              ><Upload
            /></el-icon>
            <div style="margin-top: 8px">拖拽 CSV 文件到此处，或 <em>点击上传</em></div>
            <template #tip>
              <div class="import-upload-tip">
                文件需包含 timestamp（日期）和 value（数值）两列，首行为表头
              </div>
            </template>
          </el-upload>

          <div v-if="previewRows.length" class="import-preview">
            <div class="import-preview__header">
              <span>解析预览（{{ csvRows.length }} 行）</span>
              <el-tag v-if="csvRows.length" size="small" type="success"
                >{{ csvRows.length }} 行数据</el-tag
              >
            </div>
            <div class="import-preview__table">
              <table>
                <thead>
                  <tr>
                    <th>时间戳</th>
                    <th>数值</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(row, i) in previewRows" :key="i">
                    <td>{{ row.timestamp }}</td>
                    <td>{{ row.value }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </el-tab-pane>

      <!-- Tab 2: 市场数据 -->
      <el-tab-pane label="市场数据" name="market">
        <div class="import-tab-content">
          <el-form label-position="top" size="default">
            <el-form-item label="数据源">
              <el-select v-model="dataStore.marketSource" placeholder="选择数据源">
                <el-option label="市场数据" value="market" />
                <el-option label="项目数据" value="project" />
              </el-select>
            </el-form-item>

            <template v-if="dataStore.marketSource === 'market'">
              <el-form-item label="代码/品种">
                <el-input v-model="dataStore.marketSymbol" placeholder="如 AU99.99" />
              </el-form-item>
              <div style="display: flex; gap: 12px">
                <el-form-item label="开始日期" style="flex: 1">
                  <el-date-picker
                    v-model="dataStore.marketStartDate"
                    type="date"
                    value-format="YYYY-MM-DD"
                    style="width: 100%"
                  />
                </el-form-item>
                <el-form-item label="结束日期" style="flex: 1">
                  <el-date-picker
                    v-model="dataStore.marketEndDate"
                    type="date"
                    value-format="YYYY-MM-DD"
                    style="width: 100%"
                  />
                </el-form-item>
              </div>
              <el-form-item label="频率">
                <el-select v-model="dataStore.marketFrequency">
                  <el-option label="日频 (D)" value="D" />
                  <el-option label="周频 (W)" value="W" />
                  <el-option label="月频 (M)" value="M" />
                </el-select>
              </el-form-item>
            </template>

            <template v-if="dataStore.marketSource === 'project'">
              <el-form-item label="项目数据源">
                <el-select v-model="dataStore.projectSource" placeholder="选择数据来源">
                  <el-option
                    v-for="opt in dataStore.projectSourceOptions"
                    :key="opt.value"
                    :label="opt.label"
                    :value="opt.value"
                    :disabled="!opt.supported"
                  />
                </el-select>
              </el-form-item>
              <el-form-item
                v-if="dataStore.projectSourceMeta.description"
                :label="dataStore.projectSourceMeta.timestampFieldLabel"
              >
                <div class="source-meta-hint">{{ dataStore.projectSourceMeta.description }}</div>
              </el-form-item>
              <el-form-item label="目标字段">
                <el-select v-model="dataStore.projectField" placeholder="选择字段">
                  <el-option
                    v-for="opt in dataStore.projectTargetFieldOptions"
                    :key="opt.value"
                    :label="opt.label"
                    :value="opt.value"
                  />
                </el-select>
              </el-form-item>
              <el-form-item
                v-if="dataStore.projectExogenousFieldOptions.length"
                label="外生变量字段"
              >
                <el-select v-model="dataStore.projectExogenousFields" multiple placeholder="可选">
                  <el-option
                    v-for="opt in dataStore.projectExogenousFieldOptions"
                    :key="opt.value"
                    :label="opt.label"
                    :value="opt.value"
                  />
                </el-select>
              </el-form-item>
              <el-form-item v-if="dataStore.projectSource.startsWith('quant:')" label="代码">
                <el-input v-model="dataStore.projectSymbol" placeholder="如 000001.SZ" />
              </el-form-item>
            </template>
          </el-form>
        </div>
      </el-tab-pane>

      <!-- Tab 3: 项目数据预览 -->
      <el-tab-pane label="项目数据" name="project">
        <div class="import-tab-content">
          <el-button type="primary" plain :loading="previewLoading" @click="loadProjectPreview">
            加载项目数据预览
          </el-button>

          <div
            v-if="executionStore.projectSeriesPreview"
            class="import-preview"
            style="margin-top: 16px"
          >
            <div class="import-preview__header">
              <span>项目数据（{{ projectPreviewRows.length }} 行）</span>
              <el-tag
                v-if="executionStore.projectSourceStatus?.connected"
                size="small"
                type="success"
                >已连接</el-tag
              >
              <el-tag v-else size="small" type="danger">未连接</el-tag>
            </div>
            <div class="import-preview__table">
              <table>
                <thead>
                  <tr>
                    <th>时间戳</th>
                    <th>数值</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(row, i) in projectPreviewRows" :key="i">
                    <td>{{ row.timestamp }}</td>
                    <td>{{ row.value }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <el-empty v-else description="点击上方按钮加载项目数据" />
        </div>
      </el-tab-pane>
    </el-tabs>

    <template #footer>
      <el-button @click="emit('update:modelValue', false)">取消</el-button>
      <el-button
        v-auth="'market-analysis:sktime:import'"
        type="primary"
        :disabled="!canConfirm"
        @click="onConfirm"
      >
        确认导入
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
  import { computed, ref, watch } from 'vue'
  import { Upload } from '@element-plus/icons-vue'
  import { ElMessage } from '@/utils/element'
  import type { UploadFile } from '@/utils/element'
  import {
    useMarketSktimeDataStore,
    useMarketSktimeExecutionStore,
    type MarketSktimeRow
  } from '@/store/modules/market-sktime'

  const props = defineProps<{ modelValue: boolean }>()
  const emit = defineEmits<{ 'update:modelValue': [val: boolean] }>()

  const dataStore = useMarketSktimeDataStore()
  const executionStore = useMarketSktimeExecutionStore()

  const visible = computed({
    get: () => props.modelValue,
    set: (v) => emit('update:modelValue', v)
  })

  const activeTab = ref<'csv' | 'market' | 'project'>('csv')

  // ── CSV 导入 ──────────────────────────────────────────────────
  const csvRows = ref<MarketSktimeRow[]>([])
  const uploadRef = ref()

  const onFileChange = (file: UploadFile) => {
    if (!file.raw) return
    const reader = new FileReader()
    reader.onload = (evt) => {
      const text = evt.target?.result
      if (typeof text !== 'string') return
      csvRows.value = parseCSV(text)
      if (csvRows.value.length === 0) {
        ElMessage.warning('CSV 解析结果为空，请检查文件格式')
      }
    }
    reader.readAsText(file.raw, 'utf-8')
  }

  /** 解析 CSV 文本为 { timestamp, value }[] */
  const parseCSV = (text: string): MarketSktimeRow[] => {
    const lines = text.split(/\r?\n/).filter((line) => line.trim())
    if (lines.length < 2) return []

    const header = lines[0].split(',').map((h) => h.trim().toLowerCase())
    const tsIdx = header.findIndex((h) => ['timestamp', 'date', '时间', '日期'].includes(h))
    const valIdx = header.findIndex((h) =>
      ['value', 'price', 'close', '数值', '值', '价格'].includes(h)
    )

    if (tsIdx === -1 || valIdx === -1) {
      // 尝试前两列
      return lines
        .slice(1)
        .map((line) => {
          const cols = line.split(',').map((c) => c.trim())
          return { timestamp: cols[0] || '', value: Number(cols[1]) || 0 }
        })
        .filter((r) => r.timestamp && !isNaN(r.value))
    }

    return lines
      .slice(1)
      .map((line) => {
        const cols = line.split(',').map((c) => c.trim())
        return { timestamp: cols[tsIdx] || '', value: Number(cols[valIdx]) || 0 }
      })
      .filter((r) => r.timestamp && !isNaN(r.value))
  }

  const previewRows = computed(() => csvRows.value.slice(0, 10))

  // ── 项目数据预览 ──────────────────────────────────────────────
  const previewLoading = ref(false)

  const loadProjectPreview = async () => {
    previewLoading.value = true
    try {
      const result = await executionStore.previewProjectInput()
      if (result.error) {
        ElMessage.error(String(result.error))
      } else if (!result.data) {
        ElMessage.info('当前数据源不支持项目数据预览')
      }
    } finally {
      previewLoading.value = false
    }
  }

  const projectPreviewRows = computed(() => {
    const preview = executionStore.projectSeriesPreview
    if (!preview) return []
    return (preview.points || []).slice(0, 20)
  })

  // ── 确认导入 ─────────────────────────────────────────────────
  const canConfirm = computed(() => {
    if (activeTab.value === 'csv') return csvRows.value.length > 0
    if (activeTab.value === 'market') return !!dataStore.marketSource
    if (activeTab.value === 'project') return projectPreviewRows.value.length > 0
    return false
  })

  const onConfirm = () => {
    if (activeTab.value === 'csv') {
      dataStore.importRows(csvRows.value)
      dataStore.marketSource = 'csv'
      ElMessage.success(`已导入 ${csvRows.value.length} 条 CSV 数据`)
    } else if (activeTab.value === 'market') {
      // 市场数据来源标记
      if (dataStore.marketSource === 'project') {
        // 项目数据走 previewProjectInput -> setProjectSeriesBundle 链路
        const bundle = dataStore.projectSeriesBundle
        if (bundle) {
          dataStore.importRows(bundle.target)
        }
      }
      ElMessage.success('市场数据配置已保存')
    } else if (activeTab.value === 'project') {
      const preview = executionStore.projectSeriesPreview
      if (preview) {
        const rows: MarketSktimeRow[] = (preview.points || [])
          .filter((p) => p.value != null)
          .map((p) => ({
            timestamp: String(p.timestamp),
            value: Number(p.value)
          }))
        dataStore.importRows(rows)
        dataStore.marketSource = 'project'
        ElMessage.success(`已导入 ${rows.length} 条项目数据`)
      }
    }
    visible.value = false
    // 重置状态
    csvRows.value = []
  }

  // 切换 Tab 时重置
  watch(activeTab, () => {
    csvRows.value = []
  })
</script>

<style scoped lang="scss">
  .import-tab-content {
    min-height: 200px;
  }

  .import-upload-tip {
    margin-top: 4px;
    font-size: 11px;
    color: var(--el-text-color-placeholder);
  }

  .import-preview {
    margin-top: 16px;

    &__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 8px;
      font-size: 12px;
      color: var(--el-text-color-secondary);
    }

    &__table {
      max-height: 220px;
      overflow: hidden;
      overflow-y: auto;
      border: 1px solid var(--el-border-color-light);
      border-radius: 8px;

      table {
        width: 100%;
        font-size: 12px;
        border-collapse: collapse;

        th {
          position: sticky;
          top: 0;
          padding: 6px 12px;
          font-weight: 600;
          color: var(--el-text-color-secondary);
          text-align: left;
          background: var(--el-fill-color-light);
          border-bottom: 1px solid var(--el-border-color-light);
        }

        td {
          padding: 5px 12px;
          font-variant-numeric: tabular-nums;
          color: var(--el-text-color-primary);
          border-bottom: 1px solid var(--el-fill-color-lighter);
        }

        tr:last-child td {
          border-bottom: none;
        }
      }
    }
  }

  .source-meta-hint {
    padding: 8px 12px;
    font-size: 12px;
    line-height: 1.5;
    color: var(--el-text-color-placeholder);
    background: var(--el-fill-color-light);
    border-radius: 8px;
  }
</style>
