/**
 * 前向填充 (Forward Fill) 工具函数
 *
 * 将原始记录按日期分组并计算每个维度的日均值，
 * 然后对缺失日期的数据进行前向填充（使用最近一次已知值）。
 *
 * 被 usePartSpreadArbitrage 和 useSameFactoryPart 共用。
 */

export interface ForwardFillInput {
  date: string
  dimension: string // 维度值（如厂号、部位名称）
  price: number
}

export interface ForwardFillOutput {
  date: string
  [dimensionValue: string]: number | string // price or date
}

/**
 * 对原始记录执行前向填充
 *
 * @param records - 原始记录数组，每条记录包含 date、dimension、price
 * @param activeDimensions - 用于接收提取出的所有维度值的 ref 数组
 * @returns 前向填充后的数据，每行是一个日期 + 各维度价格
 */
export function applyForwardFill<T extends ForwardFillOutput>(
  records: ForwardFillInput[],
  activeDimensions: { value: string[] }
): T[] {
  if (!records.length) {
    activeDimensions.value = []
    return []
  }

  // 1. 收集所有出现的日期和维度
  const dateSet = new Set<string>()
  const dimSet = new Set<string>()

  // 临时存储：{ date: { dimension: [price1, price2] } }
  const tempMap = new Map<string, Map<string, number[]>>()

  for (const r of records) {
    dateSet.add(r.date)
    dimSet.add(r.dimension)

    if (!tempMap.has(r.date)) tempMap.set(r.date, new Map())
    const dateMap = tempMap.get(r.date)!

    if (!dateMap.has(r.dimension)) dateMap.set(r.dimension, [])
    dateMap.get(r.dimension)!.push(r.price)
  }

  const sortedDates = Array.from(dateSet).sort()
  const dimensions = Array.from(dimSet).sort()
  activeDimensions.value = dimensions

  // 2. 计算每天每个维度的均值
  const dailyAverages = new Map<string, Map<string, number>>()
  for (const [date, dateMap] of tempMap.entries()) {
    const avgMap = new Map<string, number>()
    for (const [dim, prices] of dateMap.entries()) {
      const sum = prices.reduce((a, b) => a + b, 0)
      avgMap.set(dim, Number((sum / prices.length / 1000).toFixed(2))) // 转换为元/公斤
    }
    dailyAverages.set(date, avgMap)
  }

  // 3. 组装结果并进行前向填充 (Forward Fill)
  const result: T[] = []
  const lastSeenPrices = new Map<string, number>()

  for (const date of sortedDates) {
    const item: Record<string, unknown> = { date }
    const avgMap = dailyAverages.get(date)

    for (const dim of dimensions) {
      if (avgMap && avgMap.has(dim)) {
        const price = avgMap.get(dim)!
        item[dim] = price
        lastSeenPrices.set(dim, price)
      } else if (lastSeenPrices.has(dim)) {
        // 前向填充
        item[dim] = lastSeenPrices.get(dim)!
      }
    }
    result.push(item as unknown as T)
  }

  return result
}
