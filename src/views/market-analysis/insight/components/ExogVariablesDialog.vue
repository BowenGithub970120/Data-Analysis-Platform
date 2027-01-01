<template>
  <ElDialog
    v-model="visible"
    title="各国模型外部变量"
    width="800px"
    :close-on-click-modal="false"
    destroy-on-close
  >
    <div v-if="Object.keys(countryData).length === 0" class="exog-empty">
      <ElEmpty description="暂无训练结果，请先训练模型" />
    </div>

    <div v-else class="exog-table-wrap">
      <table class="exog-table">
        <thead>
          <tr>
            <th style="width: 120px">国家</th>
            <th style="width: 140px">最优模型</th>
            <th>外部变量</th>
            <th class="exog-num" style="width: 96px">缺失率</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in tableRows"
            :key="row.countryKey"
            :class="{ 'is-no-exog': row.isNoExog }"
          >
            <td>
              <strong>{{ row.countryLabel }}</strong>
            </td>
            <td>
              <span class="exog-model-tag">{{ row.modelName }}</span>
            </td>
            <td>
              <template v-if="row.exogColumns.length > 0">
                <div class="exog-tag-list">
                  <span
                    v-for="(col, idx) in row.exogColumns"
                    :key="idx"
                    class="exog-tag"
                    :class="getTagClass(col)"
                  >
                    {{ getExogLabel(col) }}
                  </span>
                </div>
              </template>
              <span v-else class="exog-none-hint">
                {{ row.noExogReason }}
              </span>
            </td>
            <td class="exog-num">{{ missingRateText(row.exogColumns) }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <template #footer>
      <span class="exog-footer-hint">
        仅 ARIMAX / SARIMAX 模型使用外部变量，SARIMA / XGBoost / FeatureRegression / SeasonalTrend
        不使用外部变量
      </span>
      <ElButton @click="visible = false">关闭</ElButton>
    </template>
  </ElDialog>
</template>

<script setup lang="ts">
  /**
   * ExogVariablesDialog — 查看各国外部变量弹窗
   *
   * 展示 Bottom-Up 预测中每个国家最优模型使用的外部变量（特征列），
   * 帮助用户理解模型输入来源。
   *
   * 数据来自 store.countryModelDetailMap[country_key].exog_columns
   */
  import { computed, ref, watch } from 'vue'
  import { getFactorDataQuality } from '@/api/market/market-insight'
  import { useMarketInsightStore } from '@/store/modules/market-insight/main'

  // ── 国家展示顺序（与后端 BOTTOM_UP_COUNTRIES 对齐） ────────────
  const COUNTRY_ORDER: string[] = [
    'brazil',
    'argentina',
    'uruguay',
    'australia',
    'new_zealand',
    'usa',
    'chile',
    'bolivia',
    'other_countries'
  ]

  const COUNTRY_LABELS: Record<string, string> = {
    brazil: '巴西',
    argentina: '阿根廷',
    uruguay: '乌拉圭',
    australia: '澳大利亚',
    new_zealand: '新西兰',
    usa: '美国',
    chile: '智利',
    bolivia: '玻利维亚',
    other_countries: '其他'
  }

  /** 不使用外部变量的模型列表 */
  const NO_EXOG_MODELS = new Set([
    'SARIMA',
    'XGBoost',
    'FeatureRegression',
    'SeasonalTrend',
    'Seasonal Naive',
    'Autoregression'
  ])

  /** 无外生变量的国家（total_import 和 other_countries 明确不使用） */
  const NO_EXOG_COUNTRIES = new Set(['total_import', 'other_countries'])

  // ── Store ──────────────────────────────────────────────────────
  const store = useMarketInsightStore()

  // ── v-model ────────────────────────────────────────────────────
  const visible = computed({
    get: () => store.exogDialogVisible,
    set: (val: boolean) => {
      store.exogDialogVisible = val
    }
  })

  // ── 数据 ────────────────────────────────────────────────────────
  const countryData = computed(() => store.countryModelDetailMap)

  interface TableRow {
    countryKey: string
    countryLabel: string
    modelName: string
    exogColumns: string[]
    isNoExog: boolean
    noExogReason: string
  }

  const tableRows = computed<TableRow[]>(() => {
    const map = countryData.value
    return COUNTRY_ORDER.filter((key) => key in map).map((key) => {
      const detail = map[key]
      const exogCols: string[] = detail.exog_columns ?? []
      const modelName = detail.model_name || '—'

      // 判断是否不使用外部变量
      let isNoExog = false
      let noExogReason = ''

      if (NO_EXOG_COUNTRIES.has(key)) {
        isNoExog = true
        noExogReason = '该目标不使用外部变量（纯时序预测）'
      } else if (NO_EXOG_MODELS.has(modelName)) {
        isNoExog = true
        noExogReason = `该模型（${modelName}）不使用外部变量`
      } else if (exogCols.length === 0 && modelName !== '—') {
        isNoExog = true
        noExogReason = '未匹配到外部变量列'
      }

      return {
        countryKey: key,
        countryLabel: COUNTRY_LABELS[key] || detail.country_label || key,
        modelName,
        exogColumns: exogCols,
        isNoExog,
        noExogReason
      }
    })
  })

  // ── 外部变量缺失率（复用因子分析的数据质量接口，只读展示）─────────
  const missingRates = ref<Record<string, number>>({})
  const loadingMissingRates = ref(false)

  const loadMissingRates = async () => {
    const columns = Array.from(new Set(tableRows.value.flatMap((row) => row.exogColumns)))
    if (!columns.length || loadingMissingRates.value) return
    loadingMissingRates.value = true
    try {
      const result = await getFactorDataQuality(columns, store.historyWindow || 36)
      const map: Record<string, number> = {}
      for (const item of result.data || []) {
        map[item.variable] = item.missing_pct
      }
      missingRates.value = map
    } finally {
      loadingMissingRates.value = false
    }
  }

  watch(
    () => visible.value,
    (open) => {
      if (open) loadMissingRates()
    }
  )

  const missingRateText = (columns: string[]): string => {
    const values = columns
      .map((column) => missingRates.value[column])
      .filter((value): value is number => typeof value === 'number')
    if (!values.length) return loadingMissingRates.value ? '统计中…' : '—'
    const average = values.reduce((sum, value) => sum + value, 0) / values.length
    return `${average.toFixed(1)}%`
  }

  // ── 列名 → 可读标签 ──────────────────────────────────────────────
  function getExogLabel(colKey: string): string {
    // 牧集宏观特征
    if (colKey.startsWith('mooket_')) {
      const rest = colKey.replace('mooket_', '')
      return `牧集｜${formatSnakeCase(rest)}`
    }
    // 供给端特征
    if (colKey.startsWith('cattle_')) {
      const rest = colKey.replace('cattle_', '')
      return `供给端｜${formatSnakeCase(rest)}`
    }
    // 汇易网国别列
    if (colKey.startsWith('huiyi_country_')) {
      const country = colKey.replace('huiyi_country_', '')
      return `汇易网｜${country}进口数量`
    }
    // 商务部到港
    if (colKey.startsWith('arrive_')) {
      const rest = colKey.replace('arrive_', '')
      return `商务部｜到港数量（${formatSnakeCase(rest)}）`
    }
    // 商务部装船
    if (colKey.startsWith('shipment_')) {
      const rest = colKey.replace('shipment_', '')
      return `商务部｜装船数量（${formatSnakeCase(rest)}）`
    }
    // 海关总署
    if (colKey.startsWith('customs_')) {
      const rest = colKey.replace('customs_', '')
      return `海关总署｜${formatSnakeCase(rest)}`
    }
    // 默认
    return colKey
  }

  /** 将 snake_case 转为可读文本 */
  function formatSnakeCase(s: string): string {
    return s.replace(/_/g, ' ')
  }

  /** 根据列名前缀返回 CSS class */
  function getTagClass(colKey: string): string {
    if (colKey.startsWith('mooket_')) return 'exog-tag--mooket'
    if (colKey.startsWith('cattle_')) return 'exog-tag--cattle'
    if (colKey.startsWith('huiyi_')) return 'exog-tag--huiyi'
    if (colKey.startsWith('arrive_') || colKey.startsWith('shipment_')) return 'exog-tag--mofcom'
    if (colKey.startsWith('customs_')) return 'exog-tag--customs'
    return ''
  }
</script>

<style lang="scss" scoped>
  .exog-empty {
    padding: 40px 0;
  }

  .exog-table-wrap {
    max-height: 60vh;
    overflow-y: auto;
  }

  .exog-table {
    width: 100%;
    font-size: 13px;
    border-collapse: collapse;

    th {
      position: sticky;
      top: 0;
      z-index: 1;
      padding: 10px 12px;
      font-weight: 600;
      text-align: left;
      background: var(--el-fill-color-light);
      border-bottom: 2px solid var(--el-border-color);
    }

    td {
      padding: 10px 12px;
      vertical-align: middle;
      border-bottom: 1px solid var(--el-border-color-lighter);
    }

    tbody tr:hover {
      background: var(--el-fill-color-lighter);
    }

    tbody tr.is-no-exog {
      opacity: 0.65;
    }
  }

  .exog-model-tag {
    display: inline-block;
    padding: 2px 8px;
    font-size: 12px;
    color: var(--el-color-primary);
    background: var(--el-color-primary-light-9);
    border-radius: 4px;
  }

  .exog-tag-list {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }

  .exog-tag {
    display: inline-block;
    padding: 2px 8px;
    font-size: 11px;
    line-height: 1.5;
    color: var(--el-text-color-regular);
    white-space: nowrap;
    background: var(--el-fill-color);
    border-radius: 3px;

    &--mooket {
      color: var(--el-color-success);
      background: color-mix(in srgb, var(--el-color-success) 12%, transparent);
    }

    &--cattle {
      color: var(--el-color-warning);
      background: color-mix(in srgb, var(--el-color-warning) 12%, transparent);
    }

    &--huiyi {
      color: var(--el-color-primary);
      background: color-mix(in srgb, var(--el-color-primary) 12%, transparent);
    }

    &--mofcom {
      color: var(--el-color-danger);
      background: color-mix(in srgb, var(--el-color-danger) 12%, transparent);
    }

    &--customs {
      color: var(--el-text-color-secondary);
      background: color-mix(in srgb, var(--el-text-color-secondary) 12%, transparent);
    }
  }

  .exog-num {
    font-variant-numeric: tabular-nums;
    text-align: right;
    white-space: nowrap;
  }

  .exog-none-hint {
    font-size: 12px;
    font-style: italic;
    color: var(--el-text-color-placeholder);
  }

  .exog-footer-hint {
    margin-right: auto;
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }
</style>
