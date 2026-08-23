/**
 * 日期过滤工具函数
 * ================
 * 供 country-aggregator.ts、brazil-aggregator.ts、argentina-data.ts 共用。
 *
 * 日期格式约定：
 *   - dateStart / dateEnd 为 YYYY-MM-DD 格式（来自顶部"数据周期"选择器）
 *   - 数据中的日期字段取前 10 位（YYYY-MM-DD）进行比较
 */

/**
 * 客户端日期过滤（兜底层）。
 * 后端 SQL 已做精确日期过滤，此处用 YYYY-MM 粗粒度二次过滤确保一致性。
 * 用于 aggregator 中对 API 返回数据做最终裁剪。
 *
 * @param items 时间序列数组，每个元素需包含指定的日期字段
 * @param dateStart YYYY-MM-DD 格式起始日期，null/undefined 表示不限制
 * @param dateEnd YYYY-MM-DD 格式结束日期，null/undefined 表示不限制
 * @param dateField 日期字段名，默认 'date'
 * @returns 过滤后的数组（新数组，不修改原数组）
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export function filterByDateRange<T extends Record<string, any>>(
  items: T[],
  dateStart?: string | null,
  dateEnd?: string | null,
  dateField: string = 'date'
): T[] {
  if (!dateStart && !dateEnd) return items
  return items.filter((item) => {
    const d = item[dateField]
    if (!d) return true
    const dateStr = String(d).substring(0, 10) // YYYY-MM-DD
    if (dateStart && dateStr < dateStart) return false
    if (dateEnd && dateStr > dateEnd) return false
    return true
  })
}

/**
 * 按日期范围过滤 Record<string, any>（rowsToRecord 返回值）
 *
 * rowsToRecord 返回格式：{ period/Periodo: string[], col1: number[], col2: number[], ... }
 * 其中 period/Periodo 数组的每个元素是日期字符串（如 "2023-01"），
 * 其他列的数组与之索引对应。
 *
 * 过滤逻辑：只保留 period 在 [dateStart, dateEnd] 范围内的索引位置的值。
 *
 * @param record rowsToRecord 返回值 { timeKey: string[], col: number[], ... }
 * @param dateStart YYYY-MM-DD 格式起始日期
 * @param dateEnd YYYY-MM-DD 格式结束日期
 * @param timeKey 时间列的 key 名，默认 'period'
 * @returns 过滤后的 Record（新对象，不修改原对象）
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export function filterRecordByDateRange<T extends Record<string, any>>(
  record: T,
  dateStart?: string | null,
  dateEnd?: string | null,
  timeKey: string = 'period'
): T {
  if (!dateStart && !dateEnd) return record
  const timeArr: string[] = record[timeKey] || []
  if (!timeArr.length) return record

  // 找出符合条件的索引
  const validIndices: number[] = []
  for (let i = 0; i < timeArr.length; i++) {
    const dateStr = String(timeArr[i] || '').substring(0, 10)
    if (!dateStr) {
      validIndices.push(i) // 无日期保留
      continue
    }
    if (dateStart && dateStr < dateStart) continue
    if (dateEnd && dateStr > dateEnd) continue
    validIndices.push(i)
  }

  // 如果所有索引都有效，直接返回原对象
  if (validIndices.length === timeArr.length) return record

  // 构建过滤后的对象
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const filtered = {} as Record<string, any>
  for (const [key, arr] of Object.entries(record)) {
    if (!Array.isArray(arr)) {
      filtered[key] = arr
      continue
    }
    filtered[key] = validIndices.map((i) => arr[i])
  }
  return filtered as T
}
