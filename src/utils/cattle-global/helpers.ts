/**
 * 通用辅助函数
 * ===================
 * 从 country-aggregator.ts 拆分而来。
 * 提供 tbl / num / sortByDate / normDate / detectFrequency / formatDateLabel / yoy / rowsToRecords 等纯函数。
 */

/** 安全取表数据，不存在时返回空数组 */
export function tbl(
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  tables: Record<string, any[]>,
  name: string,
  /**
   * 可选过滤条件（如 `{ column: 'indicador', value: 'Boi Gordo CEPEA/ESALQ' }`）。
   * 用途：某 indicator 行集中在表后段时，**避免 4 页分页漏数据**。
   * 实际上 fetchAllPages 已经会按 column 走 SQL WHERE；
   * 本参数只是冗余防御，便于在已经 in-memory 的 records 上做更细过滤。
   */
  filter?: { column: string; value: string }
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
): any[] {
  const rows = tables[name] ?? []
  if (!filter) return rows
  return rows.filter((r) => r?.[filter.column] === filter.value)
}

/** 安全转数字 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
export function num(v: any): number {
  if (v == null) return 0
  const n = Number(v)
  return isNaN(n) ? 0 : n
}

/** 按日期升序排序 */
export function sortByDate<T extends { date: string }>(arr: T[]): T[] {
  return arr.sort((a, b) => a.date.localeCompare(b.date))
}

/** 归一化日期：YYYY-MM-DD / YYYY-MM / YYYY-QN / YYYY → YYYY-MM-DD */
export function normDate(d: string): string {
  if (!d) return ''
  const s = String(d).slice(0, 10)
  // YYYY-MM-DD 透传
  if (/^\d{4}-\d{2}-\d{2}/.test(s)) return s.slice(0, 10)
  // YYYY-MM → 加 -01（暂用日；由 chart formatter 按需截断）
  if (/^\d{4}-\d{2}$/.test(s)) return s + '-01'
  // YYYY-QN → 季度末月（Q1→03, Q2→06, Q3→09, Q4→12）
  const qm = s.match(/^(\d{4})-Q([1-4])$/)
  if (qm) {
    const month = parseInt(qm[2]) * 3
    return `${qm[1]}-${String(month).padStart(2, '0')}-01`
  }
  // YYYY 仅年份 → YYYY-01-01
  if (/^\d{4}$/.test(s)) return s + '-01-01'
  return s
}

/**
 * 检测数据频率：返回 'day' | 'month' | 'quarter' | 'year'
 * 规则：以样本中 80% 以上日期字符串的形态为准
 *   - 含 -DD（YYYY-MM-DD 形式完整日）→ day
 *   - 含 -MM 但缺 DD（YYYY-MM）→ month
 *   - 含 -QN（YYYY-QN）→ quarter
 *   - 仅 YYYY（YYYY）→ year
 */
export type DateFrequency = 'day' | 'month' | 'quarter' | 'year'
export function detectFrequency(dates: string[]): DateFrequency {
  if (!dates.length) return 'day'
  let day = 0,
    month = 0,
    quarter = 0,
    year = 0
  // 收集月份集合：用于区分"全是季度末月（03/06/09/12）"vs"月度多样"
  const monthSet = new Set<string>()
  // 年份集合：用于"年度数据但 normDate 写成 YYYY-01-01"识别
  const yearSet = new Set<string>()
  for (const d of dates) {
    if (!d) continue
    const s = String(d).slice(0, 10)
    const m = s.match(/^(\d{4})-(\d{2})-(\d{2})/)
    if (m) {
      monthSet.add(m[2])
      yearSet.add(m[1])
      if (m[3] === '01') {
        if (['03', '06', '09', '12'].includes(m[2])) quarter++
        else month++
      } else {
        day++
      }
    } else if (/^\d{4}-Q[1-4]$/.test(s)) quarter++
    else if (/^\d{4}-\d{2}$/.test(s)) {
      month++
      monthSet.add(s.slice(5, 7))
    } else if (/^\d{4}$/.test(s)) {
      year++
      yearSet.add(s)
    }
  }
  // 关键修复 1：年度数据被 normDate 写成 YYYY-01-01（如 comtrade 贸易流、FAO 价格）
  //   特征：monthSet.size === 1 && monthSet.has('01') && yearSet.size >= 2
  //   → 应识别为 year 而非 quarter/month
  //   注意：当 quarter 改用末月后，01 不再属于季度月份集合，
  //   所以 YYYY-01-01 会被归入 month 计数器。需要在此处纠正。
  //   threshold 从 5 降到 2：部分国家/品类只有 3-4 年数据（如阿根廷饲料价格），
  //   此时 yearSet.size=3，5 的阈值导致漏判为 quarter
  if (
    monthSet.size === 1 &&
    monthSet.has('01') &&
    yearSet.size >= 2 &&
    day === 0 &&
    quarter === 0
  ) {
    return 'year'
  }
  // 关键修复 2：当日期落在 YYYY-{03,06,09,12}-01 但实际是月度数据（月份集合 > 4 种）时，
  //   应识别为月度而非季度。例：['2024-01-01','2024-02-01','2024-03-01','2024-05-01']
  //   上面循环把每个都判为 quarter，但 monthSet.size > 4 → 真实是月度
  const allMonthsAreQuarterly =
    monthSet.size > 0 && [...monthSet].every((mm) => ['03', '06', '09', '12'].includes(mm))
  const total = day + month + quarter + year || 1
  // 如果 monthSet 有非季度月份，把之前误判的 quarter 重新归类为 month
  if (!allMonthsAreQuarterly && monthSet.size > 0) {
    const monthCount = monthSet.size
    if (monthCount > 4) {
      // 全部是月度（> 4 个不同月份）
      const trueMonth = month + quarter
      const trueQuarter = 0
      return chooseFrequency(day, trueMonth, trueQuarter, year)
    }
  }

  // 关键修复 3：当 day 数量显著（≥20%）时，说明是日度/周度数据，
  //   不应被误判为 quarter。例：NZ 周度屠宰数据中 10月/1月/4月/7月的周数据
  //   因为 day=01 落在季度月份而被误判为 quarter，但实际 day 数量占优。
  //   修复：当 day 占比 ≥ 20% 且 quarter 占比 < 50% 时，优先识别为 day。
  if (day > 0 && day / total >= 0.2 && quarter / total < 0.5) {
    return 'day'
  }

  return chooseFrequency(day, month, quarter, year)
}

function chooseFrequency(day: number, month: number, quarter: number, year: number): DateFrequency {
  const total = day + month + quarter + year || 1
  if (day / total >= 0.8) return 'day'
  if (quarter / total >= 0.8) return 'quarter'
  if (month / total >= 0.8) return 'month'
  if (year / total >= 0.8) return 'year'
  if (Math.max(day, month, quarter, year) === day) return 'day'
  if (Math.max(day, month, quarter, year) === quarter) return 'quarter'
  if (Math.max(day, month, quarter, year) === month) return 'month'
  return 'year'
}

/**
 * 按频率截断日期字符串（用于 xAxis 显示）
 *   - day     → YYYY-MM-DD
 *   - month   → YYYY-MM
 *   - quarter → YYYY-MM（季度末月：Q1→03, Q2→06, Q3→09, Q4→12）
 *   - year    → YYYY
 */
export function formatDateLabel(d: string, freq: DateFrequency): string {
  if (!d) return ''
  const s = String(d).slice(0, 10)
  if (freq === 'year') {
    const m = s.match(/^(\d{4})/)
    return m ? m[1] : s
  }
  if (freq === 'quarter') {
    // 季度统一用 yyyy-mm（季度末月：Q1→03, Q2→06, Q3→09, Q4→12）
    const m = s.match(/^(\d{4})-(\d{2})/)
    if (m) return `${m[1]}-${m[2]}`
    const m2 = s.match(/^(\d{4})-Q?([1-4])$/)
    if (m2) {
      const quarterEndMonth = String(parseInt(m2[2]) * 3).padStart(2, '0')
      return `${m2[1]}-${quarterEndMonth}`
    }
    return s
  }
  if (freq === 'month') {
    const m = s.match(/^(\d{4})-(\d{2})/)
    return m ? `${m[1]}-${m[2]}` : s
  }
  return s
}

/** 计算同比变化率 */
export function yoy(
  curr: number,
  prev: number
): { yoy: number | null; trend: 'up' | 'down' | 'flat' } {
  if (!prev || !curr) return { yoy: null, trend: 'flat' }
  const pct = ((curr - prev) / prev) * 100
  return { yoy: Math.round(pct * 10) / 10, trend: pct > 0.5 ? 'up' : pct < -0.5 ? 'down' : 'flat' }
}

// ── 辅助：将 API 返回的二维数组 + 列名转为 Record<string, any>[] ──

export function rowsToRecords(
  columns: { name: string; type: string }[],
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  rows: any[][]
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
): Record<string, any>[] {
  return rows.map((row) => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const record: Record<string, any> = {}
    columns.forEach((col, idx) => {
      record[col.name] = row[idx] ?? null
    })
    return record
  })
}

// ── 抓取层类型化边界（替代 tbl 的 any[] 边界） ──
// 上游 20+ 个异构 DB 拼装成 Record<string, unknown[]>，行形状未知；
// 用 RawRow（= Record<string, unknown>）取代 any，让行级访问获得类型安全，
// 调用方通过 cell / numCell / strCell 收敛字段，避免 unknown 上直接调方法。

/** 抓取层原始行：字段形状未知，用 unknown 而非 any 保持边界诚实 */
export type RawRow = Record<string, unknown>

/** 安全取字段，返回 unknown（调用方按需用 numCell / strCell 收敛） */
export function cell(row: RawRow, key: string): unknown {
  return row[key]
}

/** 数值字段安全访问：等价于 num(cell(row, key)) */
export function numCell(row: RawRow, key: string): number {
  return num(row[key])
}

/** 字符串字段安全访问：等价于 String(cell(row, key))，避免 unknown 上调用方法 */
export function strCell(row: RawRow, key: string): string {
  const v = row[key]
  return v == null ? '' : String(v)
}

/**
 * 类型化表访问（tbl 的 unknown 友好版本）。
 * 接受上游拼装的 Record<string, unknown[]>，返回 RawRow[]，
 * 让消费方在行级获得类型安全（替代 tbl 的 any[] 边界）。
 */
export function tblR(
  tables: Record<string, unknown[]>,
  name: string,
  filter?: { column: string; value: string }
): RawRow[] {
  const rows = (tables[name] ?? []) as RawRow[]
  if (!filter) return rows
  return rows.filter((r) => r?.[filter.column] === filter.value)
}
