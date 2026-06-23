import { computed, ref, watch } from 'vue'
import { defineStore } from 'pinia'

export type MarketSktimeRow = { timestamp: string; value: number }
export type MarketSktimeExogenousRow = {
  timestamp: string
  [key: string]: string | number | null | undefined
}
export type MarketSktimeProjectFieldOption = {
  label: string
  value: string
  description?: string
}
export type MarketSktimeProjectSourceKey =
  | 'market-data:roujiaosuo'
  | 'market-data:beefo'
  | 'market-data:mooket'
  | 'market-data:import-data'
  | 'quant:akshare'
  | 'quant:xtquant'
  | 'quant:csv'

export interface MarketSktimeProjectSourceMeta {
  value: MarketSktimeProjectSourceKey
  label: string
  defaultFrequency: 'D' | 'M'
  description: string
  timestampFieldLabel: string
  valueRule: string
  timeRule: string
  minRows: number
  supported: boolean
  requiresExplicitConnectionTest?: boolean
}

export interface MarketSktimeProjectFieldProfile extends MarketSktimeProjectFieldOption {
  role?: 'target' | 'exogenous' | 'both'
}

export interface MarketSktimeProjectSeriesBundle {
  target: MarketSktimeRow[]
  exogenousRows: MarketSktimeExogenousRow[]
  exogenousColumns: string[]
}

export interface MarketSktimeProjectValidationResult {
  valid: boolean
  message: string
  rowCount: number
  warnings: string[]
}

export const PROJECT_SOURCE_META_MAP: Record<
  MarketSktimeProjectSourceKey,
  MarketSktimeProjectSourceMeta
> = {
  'market-data:roujiaosuo': {
    value: 'market-data:roujiaosuo',
    label: '市场分析 / 数据 / 肉交所',
    defaultFrequency: 'D',
    description: '读取业务价格类数据，适合做日频价格序列分析。',
    timestampFieldLabel: 'date',
    valueRule: '需选择数值型价格/指数/成交量字段，不能带单位文本。',
    timeRule: '时间字段需能转换为 YYYY-MM-DD，且应按日频连续排序。',
    minRows: 6,
    supported: false
  },
  'market-data:beefo': {
    value: 'market-data:beefo',
    label: '市场分析 / 数据 / 必孚',
    defaultFrequency: 'D',
    description: '读取价格表中的更新时间与价格字段，可做日频价格趋势分析。',
    timestampFieldLabel: '更新时间',
    valueRule: '仅支持数值型字段，如价格；分类字段不能直接送入 sktime 主序列。',
    timeRule: '更新时间需能转换为合法日期，重复日期会自动聚合。',
    minRows: 6,
    supported: true
  },
  'market-data:mooket': {
    value: 'market-data:mooket',
    label: '市场分析 / 数据 / 牧集',
    defaultFrequency: 'D',
    description: '读取牧集价格/宏观数值字段，适合做日频或近似日频时间序列。',
    timestampFieldLabel: 'date',
    valueRule: '仅支持数值型字段，如 spot_price / metric_value / change_value。',
    timeRule: 'date 需能转换为 YYYY-MM-DD，重复日期会自动聚合。',
    minRows: 6,
    supported: true
  },
  'market-data:import-data': {
    value: 'market-data:import-data',
    label: '市场分析 / 数据 / 牛肉进口',
    defaultFrequency: 'M',
    description: '读取月度透视结果，天然适合月频 sktime 分析。',
    timestampFieldLabel: 'month',
    valueRule: '仅支持总进口量、国别进口量、到港数量等数值字段。',
    timeRule: 'month 需为 YYYY-MM，导入后统一归一到每月 1 日。',
    minRows: 6,
    supported: true
  },
  'quant:akshare': {
    value: 'quant:akshare',
    label: '量化交易 / akshare',
    defaultFrequency: 'D',
    description: '读取 OHLCV 数值字段，适合标准行情预测。',
    timestampFieldLabel: 'timestamp',
    valueRule: '仅支持 open/high/low/close/volume 等数值字段。',
    timeRule: 'timestamp 需为交易日日期，导入后保持日频。',
    minRows: 6,
    supported: true,
    requiresExplicitConnectionTest: true
  },
  'quant:xtquant': {
    value: 'quant:xtquant',
    label: '量化交易 / xtquant',
    defaultFrequency: 'D',
    description: '读取 OHLCV 数值字段，适合标准行情预测。',
    timestampFieldLabel: 'timestamp',
    valueRule: '仅支持 open/high/low/close/volume 等数值字段。',
    timeRule: 'timestamp 需为交易日日期，导入后保持日频。',
    minRows: 6,
    supported: true
  },
  'quant:csv': {
    value: 'quant:csv',
    label: '量化交易 / CSV',
    defaultFrequency: 'D',
    description: '读取本地 CSV 的标准 value 序列，按严格 sktime 导入规则执行预检查。',
    timestampFieldLabel: 'timestamp',
    valueRule: 'value 必须是纯数字，不允许单位文本、千分位或额外列。',
    timeRule: 'timestamp 需可解析为日期，且时间间隔应保持等频连续。',
    minRows: 6,
    supported: true,
    requiresExplicitConnectionTest: true
  }
}

const PROJECT_FIELD_OPTIONS_MAP: Record<string, MarketSktimeProjectFieldProfile[]> = {
  'market-data:roujiaosuo': [
    { label: '价格', value: 'price', role: 'target' },
    { label: '均价', value: 'avg_price', role: 'exogenous' },
    { label: '指数', value: 'index_value', role: 'exogenous' },
    { label: '成交量', value: 'volume', role: 'exogenous' }
  ],
  'market-data:beefo': [{ label: '价格', value: 'price', role: 'target' }],
  'market-data:mooket': [
    { label: '现货价', value: 'spot_price', role: 'target' },
    { label: '指标值', value: 'metric_value', role: 'exogenous' },
    { label: '变动值', value: 'change_value', role: 'exogenous' },
    { label: '变动比例', value: 'change_ratio', role: 'exogenous' }
  ],
  'market-data:import-data': [
    {
      label: '总进口量',
      value: 'total_import',
      description: '商务部月度透视表中的总计列，适合作为单变量主序列。',
      role: 'target'
    },
    {
      label: '巴西进口量',
      value: 'brazil',
      description: '仅导入巴西对应列，不会混入其他国家字段。',
      role: 'both'
    },
    {
      label: '阿根廷进口量',
      value: 'argentina',
      description: '仅导入阿根廷对应列。',
      role: 'both'
    },
    { label: '乌拉圭进口量', value: 'uruguay', description: '仅导入乌拉圭对应列。', role: 'both' },
    { label: '美国进口量', value: 'usa', description: '仅导入美国对应列。', role: 'both' },
    {
      label: '澳大利亚进口量',
      value: 'australia',
      description: '仅导入澳大利亚对应列。',
      role: 'both'
    },
    {
      label: '新西兰进口量',
      value: 'new_zealand',
      description: '仅导入新西兰对应列。',
      role: 'both'
    },
    {
      label: '到港数量',
      value: 'arrive_actual',
      description: '仅导入到港数量列。',
      role: 'exogenous'
    }
  ],
  'quant:akshare': [
    { label: '收盘价', value: 'close', role: 'target' },
    { label: '开盘价', value: 'open', role: 'exogenous' },
    { label: '最高价', value: 'high', role: 'exogenous' },
    { label: '最低价', value: 'low', role: 'exogenous' },
    { label: '成交量', value: 'volume', role: 'exogenous' }
  ],
  'quant:xtquant': [
    { label: '收盘价', value: 'close', role: 'target' },
    { label: '开盘价', value: 'open', role: 'exogenous' },
    { label: '最高价', value: 'high', role: 'exogenous' },
    { label: '最低价', value: 'low', role: 'exogenous' },
    { label: '成交量', value: 'volume', role: 'exogenous' }
  ],
  'quant:csv': [{ label: 'value', value: 'value', role: 'target' }]
}

const normalizeTimestampByFrequency = (timestamp: string, frequency: string) => {
  const raw = String(timestamp || '').trim()
  if (!raw) return raw
  const upper = String(frequency || 'D').toUpperCase()
  if (upper === 'M') {
    const monthMatch = raw.match(/^(\d{4})-(\d{1,2})(?:-(\d{1,2}))?$/)
    if (monthMatch) {
      const year = monthMatch[1]
      const month = monthMatch[2].padStart(2, '0')
      return `${year}-${month}-01`
    }
  }
  if (upper === 'Q') {
    const quarterMatch = raw.match(/^(\d{4})-Q([1-4])$/i)
    if (quarterMatch) {
      const year = quarterMatch[1]
      const quarter = Number(quarterMatch[2])
      const month = String((quarter - 1) * 3 + 1).padStart(2, '0')
      return `${year}-${month}-01`
    }
  }
  if (upper === 'Y') {
    const yearMatch = raw.match(/^(\d{4})(?:-\d{1,2}-\d{1,2})?$/)
    if (yearMatch) return `${yearMatch[1]}-01-01`
  }
  return raw
}

export const useMarketSktimeDataStore = defineStore(
  'marketSktimeData',
  () => {
    const datasetName = ref('市场行情序列')
    const seriesName = ref('进口量')
    const frequency = ref('M')
    const rawRows = ref<MarketSktimeRow[]>([])

    const marketSource = ref('demo')
    const marketSymbol = ref('AU99.99')
    const marketStartDate = ref('2024-01-01')
    const marketEndDate = ref('2024-12-31')
    const marketFrequency = ref('D')
    const projectSource = ref<MarketSktimeProjectSourceKey>('market-data:import-data')
    const projectField = ref('total_import')
    const projectExogenousFields = ref<string[]>([])
    const projectSymbol = ref('000001.SZ')
    const projectSeriesBundle = ref<MarketSktimeProjectSeriesBundle | null>(null)

    const projectSourceMeta = computed(
      () =>
        PROJECT_SOURCE_META_MAP[projectSource.value] ?? {
          value: projectSource.value as MarketSktimeProjectSourceKey,
          label: '未知来源',
          defaultFrequency: 'M' as const,
          description: '数据来源配置无效',
          timestampFieldLabel: '-',
          valueRule: '-',
          timeRule: '-',
          minRows: 6,
          supported: false,
          exogenousColumns: []
        }
    )
    const projectSourceOptions = computed(() => Object.values(PROJECT_SOURCE_META_MAP))
    const projectFieldOptions = computed(() => {
      return (
        PROJECT_FIELD_OPTIONS_MAP[projectSource.value] || [
          { label: 'value', value: 'value', role: 'target' }
        ]
      )
    })

    // When projectSource changes, auto-correct projectField and projectExogenousFields
    // so they stay valid for the new source. Using watch instead of mutating inside
    // computed to avoid "Maximum recursive updates exceeded".
    watch(
      projectSource,
      () => {
        const options = projectFieldOptions.value
        if (!options.some((item) => item.value === projectField.value)) {
          const firstTarget = options.find((item) => item.role !== 'exogenous')
          projectField.value = firstTarget?.value || options[0]?.value || 'value'
        }
        projectExogenousFields.value = projectExogenousFields.value.filter(
          (field) =>
            field !== projectField.value &&
            options.some((item) => item.value === field && item.role !== 'target')
        )
      },
      { immediate: true }
    )
    const projectTargetFieldOptions = computed(() =>
      projectFieldOptions.value.filter((item) => item.role !== 'exogenous')
    )
    const projectExogenousFieldOptions = computed(() =>
      projectFieldOptions.value.filter(
        (item) => item.value !== projectField.value && item.role !== 'target'
      )
    )

    const hasData = computed(() => rawRows.value.length > 2)
    const timestamps = computed(() => rawRows.value.map((item) => item.timestamp))
    const values = computed(() => rawRows.value.map((item) => item.value))

    const clearProjectSeriesBundle = () => {
      projectSeriesBundle.value = null
    }

    const setProjectSeriesBundle = (bundle: MarketSktimeProjectSeriesBundle | null) => {
      projectSeriesBundle.value = bundle
    }

    const importRows = (rows: MarketSktimeRow[]) => {
      rawRows.value = [...rows]
        .map((row) => ({
          ...row,
          timestamp: normalizeTimestampByFrequency(row.timestamp, frequency.value)
        }))
        .sort((a, b) => a.timestamp.localeCompare(b.timestamp))
    }

    const updateDatasetMeta = (payload: {
      datasetName?: string
      seriesName?: string
      frequency?: string
    }) => {
      if (payload.datasetName !== undefined) datasetName.value = payload.datasetName
      if (payload.seriesName !== undefined) seriesName.value = payload.seriesName
      if (payload.frequency !== undefined) frequency.value = payload.frequency
    }

    return {
      datasetName,
      seriesName,
      frequency,
      rawRows,
      marketSource,
      marketSymbol,
      marketStartDate,
      marketEndDate,
      marketFrequency,
      projectSource,
      projectField,
      projectExogenousFields,
      projectSymbol,
      projectSeriesBundle,
      projectFieldOptions,
      projectTargetFieldOptions,
      projectExogenousFieldOptions,
      projectSourceMeta,
      projectSourceOptions,
      hasData,
      timestamps,
      values,
      importRows,
      clearProjectSeriesBundle,
      setProjectSeriesBundle,
      updateDatasetMeta
    }
  },
  {
    persist: {
      pick: [
        'datasetName',
        'seriesName',
        'frequency',
        'marketSource',
        'marketSymbol',
        'marketStartDate',
        'marketEndDate',
        'marketFrequency',
        'projectSource',
        'projectField',
        'projectExogenousFields',
        'projectSymbol'
      ]
    }
  }
)
