/**
 * Schema 分析器（纯函数）
 * ======================
 * 输入数据表的列定义，输出结构化的 Schema 分析结果。
 * 不依赖 Vue 响应式，所有函数均为纯函数。
 *
 * 用途：驱动图表渲染决策（X 轴选择、Y 轴选择、图表类型推荐等）
 */

// ── 类型定义 ────────────────────────────────────────────────────────────────────

/** 数据表列定义（来自 API 返回的 TableMeta.columns） */
export interface ColumnDef {
  name: string
  type: string // 如 "TEXT", "REAL", "INTEGER", "FLOAT", "NUMERIC", "DOUBLE"
  dtype?: string // 可选，更细粒度的类型
}

/** Schema 分析结果 */
export interface SchemaAnalysis {
  /** 识别到的时间列名，null 表示未识别到 */
  timeColumn: string | null
  /** 时间格式类型 */
  timeFormat: 'date' | 'period' | 'year' | 'year_month' | 'unknown'
  /** 时间粒度 */
  timeGranularity: 'daily' | 'weekly' | 'monthly' | 'yearly' | 'unknown'
  /** 数值列名列表 */
  numericColumns: string[]
  /** 文本列名列表 */
  textColumns: string[]
  /** 是否可渲染图表（有 X 轴 + 至少一个 Y 轴） */
  isVisualizable: boolean
}

// ── 常量 ────────────────────────────────────────────────────────────────────────

/** 时间列精确匹配列表（优先级从高到低，大小写不敏感） */
const TIME_COLUMN_EXACT_MATCHES: string[] = [
  'date',
  'period',
  'refdate',
  'data',
  'time',
  'timestamp'
]

/** 时间列包含匹配列表（大小写不敏感） */
const TIME_COLUMN_CONTAINS: string[] = ['_date', '_time', '_period', 'month', 'year']

/** 排除列表：这些列名即使类型匹配也不应被识别为时间列或数值列 */
const EXCLUDED_COLUMNS: Set<string> = new Set([
  'id',
  'index',
  'rowid',
  '_id',
  'code',
  'name',
  'entity',
  'country'
])

/** 数值类型列表（大小写不敏感） */
const NUMERIC_TYPES: Set<string> = new Set([
  'real',
  'integer',
  'float',
  'numeric',
  'double',
  'int',
  'bigint',
  'smallint',
  'decimal',
  'number'
])

// ── 辅助函数 ────────────────────────────────────────────────────────────────────

/**
 * 判断列名是否在排除列表中（大小写不敏感）
 */
function isExcluded(columnName: string): boolean {
  return EXCLUDED_COLUMNS.has(columnName.toLowerCase())
}

/**
 * 判断类型字符串是否表示数值类型
 */
function isNumericType(type: string): boolean {
  return NUMERIC_TYPES.has(type.toLowerCase().trim())
}

/**
 * 判断类型字符串是否表示文本类型
 */
function isTextType(type: string): boolean {
  const t = type.toLowerCase().trim()
  return t === 'text' || t === 'varchar' || t === 'char' || t === 'nvarchar' || t === 'clob'
}

/**
 * 时间列精确匹配检查（优先级最高）
 */
function matchExactTimeColumn(name: string): boolean {
  const lower = name.toLowerCase().trim()
  return TIME_COLUMN_EXACT_MATCHES.includes(lower)
}

/**
 * 时间列包含匹配检查
 */
function matchContainsTimeColumn(name: string): boolean {
  const lower = name.toLowerCase().trim()
  return TIME_COLUMN_CONTAINS.some((pattern) => lower.includes(pattern))
}

/**
 * 推断时间粒度
 */
function inferTimeGranularity(
  timeColName: string,
  allColumns: ColumnDef[]
): { granularity: SchemaAnalysis['timeGranularity']; format: SchemaAnalysis['timeFormat'] } {
  const lower = timeColName.toLowerCase().trim()

  // 检查是否存在 year + month 组合列
  const hasYear = lower.includes('year')
  const hasMonthCol = allColumns.some(
    (col) => col.name.toLowerCase().trim().includes('month') && col.name !== timeColName
  )

  if (hasYear && hasMonthCol) {
    return { granularity: 'yearly', format: 'year_month' }
  }

  if (lower.includes('year')) {
    return { granularity: 'yearly', format: 'year' }
  }

  if (lower.includes('month')) {
    return { granularity: 'monthly', format: 'period' }
  }

  if (lower.includes('week')) {
    return { granularity: 'weekly', format: 'period' }
  }

  if (lower.includes('date') || lower.includes('data')) {
    // 采样判断：如果列名含 date/data，默认按日粒度
    return { granularity: 'daily', format: 'date' }
  }

  if (lower.includes('period')) {
    return { granularity: 'monthly', format: 'period' }
  }

  if (lower.includes('time') || lower.includes('timestamp')) {
    return { granularity: 'daily', format: 'date' }
  }

  return { granularity: 'unknown', format: 'unknown' }
}

// ── 主函数 ──────────────────────────────────────────────────────────────────────

/**
 * 分析数据表的列定义，输出结构化的 Schema 分析结果。
 *
 * @param columns - 数据表的列定义数组（来自 API 返回的 TableMeta.columns）
 * @returns SchemaAnalysis 分析结果
 *
 * 时间列识别规则（优先级从高到低）：
 * 1. 列名精确匹配（大小写不敏感）: date, period, refdate, data, time, timestamp
 * 2. 列名包含（大小写不敏感）: _date, _time, _period, month, year
 *    （同时有 year+month 列时返回 year_month 格式）
 * 3. 类型为 TEXT 且列名不在排除列表中的第一列
 * 4. 排除: id, index, rowid, _id, code, name, entity, country
 *
 * 数值列识别规则：
 * - 类型为 REAL, INTEGER, FLOAT, NUMERIC, DOUBLE 等
 * - 排除已识别为时间列的列
 * - 排除: id, index, rowid, _id
 */
export function analyzeSchema(columns: ColumnDef[]): SchemaAnalysis {
  if (!columns || columns.length === 0) {
    return {
      timeColumn: null,
      timeFormat: 'unknown',
      timeGranularity: 'unknown',
      numericColumns: [],
      textColumns: [],
      isVisualizable: false
    }
  }

  let timeColumn: string | null = null

  // ── 步骤 1：精确匹配 ──
  for (const col of columns) {
    if (!isExcluded(col.name) && matchExactTimeColumn(col.name)) {
      timeColumn = col.name
      break
    }
  }

  // ── 步骤 2：包含匹配 ──
  if (!timeColumn) {
    for (const col of columns) {
      if (!isExcluded(col.name) && matchContainsTimeColumn(col.name)) {
        timeColumn = col.name
        break
      }
    }
  }

  // ── 步骤 3：TEXT 类型且不在排除列表中的第一列 ──
  if (!timeColumn) {
    const firstTextCol = columns.find(
      (col) => !isExcluded(col.name) && isTextType(col.type)
    )
    if (firstTextCol) {
      timeColumn = firstTextCol.name
    }
  }

  // ── 步骤 4：推断时间粒度/格式 ──
  const { granularity, format } = timeColumn
    ? inferTimeGranularity(timeColumn, columns)
    : { granularity: 'unknown' as const, format: 'unknown' as const }

  // ── 步骤 5：识别数值列 ──
  const numericColumns: string[] = []
  const textColumns: string[] = []

  for (const col of columns) {
    // 跳过时间列
    if (col.name === timeColumn) continue

    // 跳过排除列
    if (isExcluded(col.name)) continue

    if (isNumericType(col.type)) {
      numericColumns.push(col.name)
    } else if (isTextType(col.type)) {
      textColumns.push(col.name)
    }
    // 其他类型（如 BLOB）跳过
  }

  const isVisualizable = timeColumn !== null && numericColumns.length > 0

  return {
    timeColumn,
    timeFormat: format,
    timeGranularity: granularity,
    numericColumns,
    textColumns,
    isVisualizable
  }
}

/**
 * 获取列的索引（按列名查找）
 * 辅助函数，用于从 columns 数组中快速定位某列的索引位置。
 *
 * @param columns - 列定义数组
 * @param columnName - 目标列名
 * @returns 列索引，未找到返回 -1
 */
export function getColumnIndex(columns: ColumnDef[], columnName: string): number {
  return columns.findIndex((col) => col.name === columnName)
}
