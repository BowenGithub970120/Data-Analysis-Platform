/**
 * Web Worker 用于处理大数据计算
 * 避免阻塞主线程
 */

const getErrorMessage = (error: unknown): string => {
  if (error instanceof Error) return error.message
  return String(error)
}

// 数据处理函数
const processData = (
  data: Record<string, unknown>[],
  operation: string,
  params: Record<string, unknown>
) => {
  switch (operation) {
    case 'filter':
      return filterData(data, params as Record<string, unknown>)
    case 'sort':
      return sortData(data, params as { field: string; order: 'asc' | 'desc' })
    case 'aggregate':
      return aggregateData(data, params as unknown as AggregateParams)
    case 'transform':
      return transformData(data, params as unknown as TransformParams)
    default:
      return data
  }
}

// 过滤数据
const filterData = (data: Record<string, unknown>[], filters: Record<string, unknown>) => {
  return data.filter((item) => {
    return Object.entries(filters).every(([key, value]) => {
      if (value === null || value === undefined || value === '') return true

      const itemValue = item[key]

      // 数组包含判断
      if (Array.isArray(value)) {
        return value.includes(itemValue)
      }

      // 字符串模糊匹配
      if (typeof value === 'string' && typeof itemValue === 'string') {
        return itemValue.toLowerCase().includes(value.toLowerCase())
      }

      // 精确匹配
      return itemValue === value
    })
  })
}

// 排序数据
const sortData = (
  data: Record<string, unknown>[],
  { field, order }: { field: string; order: 'asc' | 'desc' }
) => {
  return [...data].sort((a, b) => {
    const aVal = a[field]
    const bVal = b[field]

    if (aVal === bVal) return 0

    const comparison = String(aVal) > String(bVal) ? 1 : -1
    return order === 'asc' ? comparison : -comparison
  })
}

// 聚合数据
interface AggregationDef {
  field: string
  type: 'count' | 'sum' | 'avg' | 'min' | 'max'
  alias: string
}

interface AggregateParams {
  groupBy: string[]
  aggregations: AggregationDef[]
}

const aggregateData = (
  data: Record<string, unknown>[],
  { groupBy, aggregations }: AggregateParams
) => {
  const groups = new Map<string, Record<string, unknown>>()

  // 分组
  data.forEach((item) => {
    const key = groupBy.map((field) => String(item[field])).join('|')

    if (!groups.has(key)) {
      const groupItem: Record<string, unknown> = {}
      groupBy.forEach((field) => {
        groupItem[field] = item[field]
      })
      groups.set(key, groupItem)
    }

    const group = groups.get(key)!

    // 聚合计算
    aggregations.forEach((agg) => {
      const { field, type, alias } = agg
      const value = item[field]

      if (!group[alias]) {
        group[alias] = type === 'count' ? 0 : type === 'sum' ? 0 : []
      }

      switch (type) {
        case 'count':
          group[alias] = (group[alias] as number) + 1
          break
        case 'sum':
          group[alias] = (group[alias] as number) + (Number(value) || 0)
          break
        case 'avg':
          ;(group[alias] as number[]).push(Number(value) || 0)
          break
        case 'min':
          group[alias] = Math.min((group[alias] as number) || Infinity, Number(value) || 0)
          break
        case 'max':
          group[alias] = Math.max((group[alias] as number) || -Infinity, Number(value) || 0)
          break
      }
    })
  })

  // 计算平均值
  const result = Array.from(groups.values())
  result.forEach((group) => {
    aggregations.forEach((agg) => {
      if (agg.type === 'avg' && Array.isArray(group[agg.alias])) {
        const values = group[agg.alias] as number[]
        group[agg.alias] = values.length > 0 ? values.reduce((a, b) => a + b, 0) / values.length : 0
      }
    })
  })

  return result
}

// 转换数据
// ── 安全的算术表达式求值器（静态 AST，不使用 eval/Function）────────────────
// 仅支持：数字字面量、+、-、*、/、(、) 及字段占位符 {fieldName}
// 不支持任何函数调用、属性访问或控制流——任何非法 token 均抛出异常。

type ASTNode = // eslint-disable-line @typescript-eslint/no-unused-vars -- AST 节点类型（联合类型定义，递归使用）
  | { type: 'number'; value: number }
  | { type: 'binary'; op: '+' | '-' | '*' | '/'; left: ASTNode; right: ASTNode }

/**
 * Tokenize + Parse + Eval 三步骤
 * 采用递归下降实现，语法：
 *   expr   = term { ('+' | '-') term }
 *   term   = factor { ('*' | '/') factor }
 *   factor = number | '(' expr ')'
 */
function parseAndEvalExpr(src: string): number {
  let pos = 0
  const s = src.trim()

  function skipSpaces() {
    while (pos < s.length && s[pos] === ' ') pos++
  }

  function parseNumber(): number {
    skipSpaces()
    const start = pos
    if (s[pos] === '-') pos++ // 处理负数
    while (pos < s.length && /[\d.]/.test(s[pos])) pos++
    if (pos === start) throw new Error(`非法表达式字符: "${s[pos]}" at ${pos}`)
    return parseFloat(s.slice(start, pos))
  }

  function parseFactor(): number {
    skipSpaces()
    if (pos >= s.length) throw new Error('表达式意外结束')
    if (s[pos] === '(') {
      pos++ // 消耗 '('
      const val = parseExpr()
      skipSpaces()
      if (s[pos] !== ')') throw new Error(`缺少右括号 at ${pos}`)
      pos++ // 消耗 ')'
      return val
    }
    return parseNumber()
  }

  function parseTerm(): number {
    let val = parseFactor()
    skipSpaces()
    while (pos < s.length && (s[pos] === '*' || s[pos] === '/')) {
      const op = s[pos++]
      const right = parseFactor()
      if (op === '*') val *= right
      else {
        if (right === 0) throw new Error('除数不能为零')
        val /= right
      }
      skipSpaces()
    }
    return val
  }

  function parseExpr(): number {
    let val = parseTerm()
    skipSpaces()
    while (pos < s.length && (s[pos] === '+' || s[pos] === '-')) {
      const op = s[pos++]
      const right = parseTerm()
      if (op === '+') val += right
      else val -= right
      skipSpaces()
    }
    return val
  }

  const result = parseExpr()
  skipSpaces()
  if (pos < s.length) throw new Error(`表达式存在多余字符: "${s.slice(pos)}"`)
  return result
}

const evaluateArithmeticExpression = (expression: string, data: Record<string, unknown>) => {
  // 1. 将 {field} 占位符替换为对应数值（只允许 \w+ 字段名）
  const replaced = expression.replace(/\{(\w+)\}/g, (_, key: string) =>
    String(Number(data[key]) || 0)
  )

  // 2. 最终字符串只允许数字、小数点、四则运算符、括号和空格
  if (!/^[\d\s+\-*/().]+$/.test(replaced)) {
    throw new Error('不支持的计算表达式')
  }

  // 3. 通过静态递归下降解析器求值，完全禁止 eval/Function
  return Number(parseAndEvalExpr(replaced))
}

interface TransformDef {
  field: string
  type: 'round' | 'format' | 'calculate'
  params?: { precision?: number; type?: string; expression?: string }
}

interface TransformParams {
  transforms: TransformDef[]
}

const transformData = (data: Record<string, unknown>[], { transforms }: TransformParams) => {
  return data.map((item) => {
    const newItem: Record<string, unknown> = { ...item }

    transforms.forEach((transform) => {
      const { field, type, params } = transform

      switch (type) {
        case 'round':
          newItem[field] =
            Math.round(Number(newItem[field]) * (params?.precision || 1)) / (params?.precision || 1)
          break
        case 'format':
          if (params?.type === 'number') {
            newItem[field] = Number(newItem[field]).toLocaleString()
          } else if (params?.type === 'date') {
            newItem[field] = new Date(newItem[field] as string | number | Date).toLocaleDateString()
          }
          break
        case 'calculate':
          newItem[field] = evaluateArithmeticExpression(params?.expression || '0', newItem)
          break
      }
    })

    return newItem
  })
}

// 监听主线程消息
self.onmessage = (e: MessageEvent) => {
  const { id, operation, data, params } = e.data

  try {
    const startTime = performance.now()
    const result = processData(data, operation, params)
    const duration = performance.now() - startTime

    // 发送结果回主线程
    self.postMessage({
      id,
      success: true,
      result,
      duration
    })
  } catch (error: unknown) {
    // 发送错误信息
    self.postMessage({
      id,
      success: false,
      error: getErrorMessage(error)
    })
  }
}

export {}
