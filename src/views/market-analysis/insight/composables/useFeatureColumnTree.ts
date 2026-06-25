/**
 * useFeatureColumnTree — 共享特征列树构建器
 *
 * 完全照抄后端 history_table.py 的 ordered_fields_map，
 * 供 FeatureColumnTreeSelect.vue（设置面板）和
 * useInsightComputed.ts（因子分析 / 季节分解）共同使用。
 */
import type { MarketInsightAvailableColumn } from '@/api/market/market-insight'

// ── 树节点类型 ────────────────────────────────────────────────────────
export interface FeatureTreeNode {
  value: string
  label: string
  children?: FeatureTreeNode[]
  isDataSource?: boolean
  isGroup?: boolean
  disabled?: boolean
}

// ── 共享常量（完全照抄后端 ordered_fields_map）────────────────────────
export const ORDERED_FIELDS_MAP: Record<string, string[]> = {
  mofcom: ['product_category', 'metric_name', 'caliber'],
  huiyi: ['metric_name', 'region_scope'],
  customs: ['metric_name', 'product_category']
}

export const REGION_SCOPE_LABELS: Record<string, string> = {
  country: '按产地',
  province: '按省份'
}

export const SOURCE_KEY_MAP: Record<string, string> = {
  商务部: 'mofcom',
  海关总署: 'customs',
  汇易网: 'huiyi'
}

export const SOURCE_LABELS: Record<string, string> = {
  商务部: '商务部',
  海关总署: '海关总署',
  汇易网: '汇易网'
}

export const SOURCE_ORDER = ['商务部', '海关总署', '汇易网']

// ── 工具函数 ───────────────────────────────────────────────────────────
function groupBy<T>(arr: T[], keyFn: (item: T) => string): Map<string, T[]> {
  const map = new Map<string, T[]>()
  for (const item of arr) {
    const key = keyFn(item)
    const bucket = map.get(key) || []
    bucket.push(item)
    map.set(key, bucket)
  }
  return map
}

function mapEntries<T>(
  map: Map<string, T[]>,
  fn: (key: string, vals: T[], idx: number) => FeatureTreeNode
): FeatureTreeNode[] {
  const result: FeatureTreeNode[] = []
  let idx = 0
  for (const [key, vals] of map) {
    result.push(fn(key, vals, idx++))
  }
  return result
}

function getFieldValue(col: MarketInsightAvailableColumn, field: string): string {
  switch (field) {
    case 'product_category':
      return col.product_category || '（无分类）'
    case 'metric_name':
      return col.metric_name || '（无指标）'
    case 'caliber':
      return col.caliber || '（无口径）'
    case 'region_scope':
      return col.region_scope || 'all'
    default:
      return '（未知）'
  }
}

function getFieldLabel(field: string, value: string): string {
  if (field === 'region_scope') {
    if (value === 'country') return '按产地'
    if (value === 'province') return '按省份'
    if (value === 'all') return '合计'
    return value
  }
  return value
}

/** 标准化标签：去掉括号内容（如 冻整头及半头牛肉（02021000）→ 冻整头及半头牛肉），用于近似去重 */
function _normalizeLabel(s: string): string {
  return s.replace(/[（(][^）)]*[）)]/g, '').trim()
}

/** 汇总/占位 region_name（合计、待确定、待确定xxx），不作为独立地区显示，但需要用原名而非口径名 */
function _isSummaryRegion(rn: string | undefined | null): boolean {
  if (!rn) return false
  if (rn === '合计' || rn === '待确定') return true
  if (rn.startsWith('待确定')) return true
  return false
}

/** 构建叶子节点：优先显示地区名，汇总行（合计/待确定）用原名，回退到 col_label。过滤与父节点近似重复的叶子 */
function buildLeaves(
  cols: MarketInsightAvailableColumn[],
  parentLabel?: string
): FeatureTreeNode[] {
  const pNorm = parentLabel ? _normalizeLabel(parentLabel) : ''

  return cols
    .map((col) => {
      const rn = col.region_name
      const rNorm = rn ? _normalizeLabel(rn) : ''
      // 标准化后与父节点相同 → 近似重复（如 冻整头及半头牛肉(02021000) vs 冻整头及半头牛肉）
      const isParentDup = !!pNorm && !!rNorm && rNorm === pNorm

      const useRegion = rn && !_isSummaryRegion(rn) && !isParentDup
      const useSummary = rn && _isSummaryRegion(rn)
      const label = useRegion ? rn : useSummary ? rn : col.col_label
      return { value: col.col_key, label, _dup: isParentDup }
    })
    .filter((c) => !c._dup)
}

// ── 核心：按 ordered_fields_map 递归构建子树（叶子用 col_key）─────────
function buildDynamicTree(
  sourceKey: string,
  cols: MarketInsightAvailableColumn[]
): FeatureTreeNode[] {
  const fields = ORDERED_FIELDS_MAP[sourceKey] || []

  function buildLevel(
    levelCols: MarketInsightAvailableColumn[],
    depth: number,
    parentLabel?: string
  ): FeatureTreeNode[] {
    if (depth >= fields.length) {
      return buildLeaves(levelCols, parentLabel)
    }

    const field = fields[depth]
    const groups = groupBy(levelCols, (c) => getFieldValue(c, field))

    return mapEntries(groups, (key, groupCols, idx) => {
      const label = getFieldLabel(field, key)
      // 当前分组标签作为下级叶子层的 parentLabel
      const children = buildLevel(groupCols, depth + 1, label)

      // 若到达叶子层后所有子节点均为近似重复 → 父节点自身成为叶子（如海关总署数据中产品分类即终点）
      if (depth + 1 >= fields.length && children.length === 0 && groupCols.length > 0) {
        return {
          value: groupCols[0].col_key,
          label
        }
      }

      return {
        value: `__dyn_${sourceKey}_${field}_${idx}`,
        label,
        isGroup: true,
        children
      }
    })
  }

  return buildLevel(cols, 0)
}

// ── 分解键 → 结构化字段映射（镜像后端 get_col_key_to_field_map）─────
export const DECOMP_KEY_FIELDS: Record<
  string,
  { source: string; metric_name: string; caliber: string; region_name: string }
> = {
  total_import: {
    source: 'mofcom',
    metric_name: '进口数量',
    caliber: '当月值',
    region_name: '合计'
  },
  import_yoy: {
    source: 'mofcom',
    metric_name: '进口数量',
    caliber: '去年同比',
    region_name: '合计'
  },
  frozen_import_total: {
    source: 'mofcom',
    metric_name: '冻牛肉进口量',
    caliber: '合计当月值',
    region_name: '合计'
  },
  frozen_import_amount: {
    source: 'mofcom',
    metric_name: '冻牛肉进口金额',
    caliber: '合计当月值',
    region_name: '合计'
  },
  frozen_import_price: {
    source: 'mofcom',
    metric_name: '冻牛肉进口均价',
    caliber: '当月值',
    region_name: '合计'
  },
  arrive_actual: {
    source: 'mofcom',
    metric_name: '到港数量',
    caliber: '当期合计',
    region_name: '合计'
  },
  arrive_forecast_current: {
    source: 'mofcom',
    metric_name: '到港数量',
    caliber: '当月预报合计',
    region_name: '合计'
  },
  arrive_forecast_next: {
    source: 'mofcom',
    metric_name: '到港数量',
    caliber: '下月预报合计',
    region_name: '合计'
  },
  arrive_forecast_phase_next: {
    source: 'mofcom',
    metric_name: '到港数量',
    caliber: '下期预报合计',
    region_name: '合计'
  },
  shipment_actual_total: {
    source: 'mofcom',
    metric_name: '装船数量',
    caliber: '当期合计',
    region_name: '合计'
  },
  shipment_forecast_current_total: {
    source: 'mofcom',
    metric_name: '装船数量',
    caliber: '当月预报合计',
    region_name: '合计'
  },
  shipment_forecast_next_total: {
    source: 'mofcom',
    metric_name: '装船数量',
    caliber: '下月预报合计',
    region_name: '合计'
  },
  argentina: {
    source: 'mofcom',
    metric_name: '进口数量',
    caliber: '当月值',
    region_name: '阿根廷'
  },
  brazil: { source: 'mofcom', metric_name: '进口数量', caliber: '当月值', region_name: '巴西' },
  uruguay: { source: 'mofcom', metric_name: '进口数量', caliber: '当月值', region_name: '乌拉圭' },
  usa: { source: 'mofcom', metric_name: '进口数量', caliber: '当月值', region_name: '美国' },
  australia: {
    source: 'mofcom',
    metric_name: '进口数量',
    caliber: '当月值',
    region_name: '澳大利亚'
  },
  new_zealand: {
    source: 'mofcom',
    metric_name: '进口数量',
    caliber: '当月值',
    region_name: '新西兰'
  },
  other_countries: {
    source: 'mofcom',
    metric_name: '进口数量',
    caliber: '当月值',
    region_name: '其他国家'
  }
}

// source 代码 → 中文显示名称
export const SOURCE_CODE_TO_LABEL: Record<string, string> = {
  mofcom: '商务部',
  customs: '海关总署',
  huiyi: '汇易网'
}

/** col_key → 分解键 反向映射：用于季节分解选中值转换
 *
 * v3: 多层匹配策略，按优先级逐一尝试，最大程度匹配 decompKey 到 col_key。
 * 支持动态 source_label/source_name 匹配 + 硬编码 DECOMP_KEY_FIELDS 兜底。
 */
export function buildDecompKeyReverseMap(
  availableColumns: MarketInsightAvailableColumn[],
  decompositionKeys: Set<string>,
  decompositionMap?: Record<string, { source_name?: string; source_label?: string } | undefined>,
  decompKeyToLabel?: Record<string, string>
): Map<string, string> {
  const map = new Map<string, string>()

  // 优先使用动态匹配：用 seasonalDecompositionMap 中的 source_label / source_name 匹配
  if (decompositionMap) {
    for (const [decompKey, decompData] of Object.entries(decompositionMap)) {
      if (!decompositionKeys.has(decompKey) || !decompData) continue
      const sourceLabel = decompData.source_label
      const sourceName = decompData.source_name

      let matched: MarketInsightAvailableColumn | undefined

      // 策略1: source_label 精确匹配 region_name 或 col_label
      if (!matched && sourceLabel) {
        matched = availableColumns.find(
          (col) => col.region_name === sourceLabel || col.col_label === sourceLabel
        )
      }

      // 策略2: source_label 模糊匹配 col_label / region_name（包含关系）
      if (!matched && sourceLabel) {
        matched = availableColumns.find(
          (col) =>
            (col.col_label &&
              (col.col_label.includes(sourceLabel) || sourceLabel.includes(col.col_label))) ||
            (col.region_name &&
              (col.region_name.includes(sourceLabel) || sourceLabel.includes(col.region_name)))
        )
      }

      // 策略3: source_name 匹配 col_key（如 total_import → col_key 包含 "total_import"）
      if (!matched && sourceName) {
        matched = availableColumns.find(
          (col) => col.col_key === sourceName || col.col_key.includes(sourceName)
        )
      }

      // 策略4: target_col 特殊处理 — source_name 等于 target_col 时，
      // 匹配 region_name="合计"/"总计" 且 metric_name 包含"进口"的列
      if (!matched && sourceName) {
        matched = availableColumns.find(
          (col) =>
            (col.region_name === '合计' || col.region_name === '总计') &&
            (col.metric_name?.includes('进口') || col.metric_name?.includes('总量'))
        )
      }

      // 策略5: decompKey 本身直接匹配 col_key（后端可能用 col_key 作为 map 的 key）
      if (!matched) {
        matched = availableColumns.find((col) => col.col_key === decompKey)
      }

      // 策略6: decompKey 通过 label 映射匹配 region_name（如 brazil → "巴西"）
      if (!matched && decompKeyToLabel) {
        const label = decompKeyToLabel[decompKey]
        if (label) {
          matched = availableColumns.find(
            (col) => col.region_name === label || col.col_label === label
          )
        }
      }

      // 策略7: decompKey 的 label 模糊匹配 region_name / col_label
      if (!matched && decompKeyToLabel) {
        const label = decompKeyToLabel[decompKey]
        if (label) {
          matched = availableColumns.find(
            (col) =>
              (col.region_name &&
                (col.region_name.includes(label) || label.includes(col.region_name))) ||
              (col.col_label && (col.col_label.includes(label) || label.includes(col.col_label)))
          )
        }
      }

      if (matched) {
        map.set(matched.col_key, decompKey)
      }
    }
  }

  // 回退：用硬编码 DECOMP_KEY_FIELDS 匹配（兼容旧数据）
  for (const [decompKey, fields] of Object.entries(DECOMP_KEY_FIELDS)) {
    if (!decompositionKeys.has(decompKey)) continue
    // 如果动态匹配已经覆盖了该 decompKey，跳过
    const alreadyMapped = [...map.values()].includes(decompKey)
    if (alreadyMapped) continue
    const sourceLabel = SOURCE_CODE_TO_LABEL[fields.source] || fields.source
    const matched = availableColumns.find(
      (col) =>
        col.source === sourceLabel &&
        col.metric_name === fields.metric_name &&
        col.caliber === fields.caliber &&
        (col.region_name || '合计') === fields.region_name
    )
    if (matched) map.set(matched.col_key, decompKey)
  }

  return map
}

export function buildInsightFeatureColumnTree(
  cols: MarketInsightAvailableColumn[]
): FeatureTreeNode[] {
  if (!cols.length) return []

  const sourceMap = new Map<string, MarketInsightAvailableColumn[]>()
  for (const col of cols) {
    const src = col.source || '商务部'
    const bucket = sourceMap.get(src) || []
    bucket.push(col)
    sourceMap.set(src, bucket)
  }

  const sortedSources = [...sourceMap.keys()].sort(
    (a, b) => SOURCE_ORDER.indexOf(a) - SOURCE_ORDER.indexOf(b)
  )

  const tree: FeatureTreeNode[] = []
  for (const source of sortedSources) {
    const sourceCols = sourceMap.get(source) || []
    const dsValue = `__ds_${source}`
    const dsLabel = SOURCE_LABELS[source] || source
    const sourceKey = SOURCE_KEY_MAP[source] || source

    const children = buildDynamicTree(sourceKey, sourceCols)
    tree.push({
      value: dsValue,
      label: dsLabel,
      isDataSource: true,
      children
    })
  }
  return tree
}
