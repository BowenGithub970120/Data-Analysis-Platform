/**
 * 价格类抽取：价格趋势、多线价格、OHLC、日历热力图、分级价格。
 *
 * 从 extractors-core.ts 拆分而来（该文件 2195 行，超出 1000 行门禁上限）。
 * 依赖方向单向：本模块只依赖 `../helpers` 与类型定义，不再回头依赖聚合层。
 */

import type {
  CountryId,
  PricePoint,
  PriceSeries,
  OHLCPoint,
  CalendarHeatmapPoint,
  ChartMeta,
  GradePriceSeries
} from '@/types/cattle-global'

import { tblR, num, sortByDate, normDate } from '../helpers'

export function extractPriceTrend(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PricePoint[] {
  let raw: { date: string; value: number }[] = []

  switch (countryId) {
    case 'brazil': {
      const t = tblR(tables, 'cepea_precos')
      raw = t
        .filter((r) => r.brl_arroba != null)
        .map((r) => ({ date: normDate(r.data as string), value: num(r.brl_arroba) }))
      break
    }
    case 'argentina': {
      const t = tblR(tables, 'magyp_cattle_price')
      raw = t.map((r) => ({
        date: normDate(r.period as string),
        value: num(r['novillos / precio (kgvivo en pesos)'])
      }))
      break
    }
    case 'uruguay': {
      const t = tblR(tables, 'inac_precios').filter(
        (r) => r.categoria === 'Novillos gordos' && r.tipo_precio === 'En pie'
      )
      raw = t.map((r) => ({
        date: normDate(`${r.year as string}-${String(r.month).padStart(2, '0')}`),
        value: num(r.value)
      }))
      break
    }
    case 'usa': {
      const t = tblR(tables, 'usda_livestock_prices').filter(
        (r) => r.commodity_desc === 'Cattle' && (r.attribute_desc as string)?.includes('Steers')
      )
      raw = t.map((r) => ({
        date: normDate(`${r.year_id as string}-${String(r.month_id).padStart(2, '0')}`),
        value: num(r.amount)
      }))
      break
    }
    case 'australia': {
      const t = tblR(tables, 'aus_export_price_idx').filter(
        (r) => r.index === 'Meat and edible meat offal' && r.measure === 'Index Number'
      )
      raw = t.map((r) => ({ date: normDate(r.period as string), value: num(r.value) }))
      break
    }
    case 'canada': {
      // 加拿大 FAO 肉牛生产者价格指数（年度，2014-2016=100）
      // fao_prices 表存于 cattle_fao db，由 fetchCrossSourceData 通过 filter area='Canada' 拉过来
      // key 格式: cattle_fao__fao_prices
      const faoRaw = tblR(tables, 'cattle_fao__fao_prices')
      const t = faoRaw.filter(
        (r) =>
          r.item === 'Meat of cattle with the bone, fresh or chilled' &&
          r.element === 'Producer Price Index (2014-2016 = 100)'
      )
      raw = t
        .map((r) => ({ date: normDate(String(r.year) + '-01-01'), value: num(r.value) }))
        .filter((r) => r.value > 0)
      // 兜底：FAO 拿不到时退回 livestock_value_head（年，已合并旧 statcan_livestock_value_per_head）
      if (raw.length === 0) {
        const fallback = tblR(tables, 'livestock_value_head')
          .filter((r) => r.GEO === 'Canada' && (r.Livestock as string)?.includes('Total cattle'))
          .map((r) => ({ date: normDate(r.REF_DATE as string), value: num(r.value) }))
          .filter((r) => r.value > 0)
        raw = fallback
      }
      break
    }
    case 'new_zealand': {
      // 新西兰无价格数据源（无 nz_prices 表）→ 接受 EmptyState
      break
    }
    case 'europe': {
      // 欧盟无价格数据源（无 euro_prices 表）→ 接受 EmptyState
      break
    }
    // ── 4 国 + UK: 无价格数据，返回空 ──
    case 'mexico':
    case 'paraguay':
    case 'japan':
    case 'korea':
      break
    case 'uk': {
      // UK 胴体价格 (uk_deadweight_prices)，按 head_count 加权均价
      // weightedAvg = Σ(price_p_per_kg × head_count) / Σ(head_count)，按月聚合
      const t = tblR(tables, 'uk_deadweight_prices')
      const byDate: Record<string, { sumWeighted: number; sumHeads: number }> = {}
      for (const r of t) {
        const d = String((r.date as string) || '').slice(0, 7)
        if (!d) continue
        if (!byDate[d]) byDate[d] = { sumWeighted: 0, sumHeads: 0 }
        const price = num(r.price_p_per_kg)
        const heads = num(r.head_count)
        if (heads <= 0) continue
        byDate[d].sumWeighted += price * heads
        byDate[d].sumHeads += heads
      }
      raw = Object.entries(byDate).map(([date, vals]) => ({
        date: normDate(date),
        value: vals.sumHeads > 0 ? vals.sumWeighted / vals.sumHeads : 0
      }))
      break
    }
  }

  // 各国用独立数据源，不混用兜底：
  //   - brazil / argentina：本地 magyp / cepea 表
  //   - uruguay：本地 inac_precios 表
  //   - usa：本地 usda_livestock_prices 表
  //   - australia：本地 aus_export_price_idx 表
  //   - canada：本地 livestock_value_head 表（已合并旧 statcan_livestock_value_per_head）
  //   - new_zealand：暂无本地表 → EmptyState
  //   - europe：暂无本地表 → EmptyState
  return sortByDate(raw.map((r) => ({ date: r.date as string, value: num(r.value) })))
} // ── 3. extractSlaughterProduction ──

export function extractMultiLinePrices(
  countryId: CountryId,
  tables: Record<string, unknown[]>,
  meta: ChartMeta
): PriceSeries[] {
  const series: PriceSeries[] = []

  switch (countryId) {
    case 'brazil': {
      const t = tblR(tables, 'cepea_precos')
      const byIndicador = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        if (r.brl_arroba == null) continue
        const key = (r.indicador as string) || 'Unknown'
        if (!byIndicador.has(key)) byIndicador.set(key, [])
        byIndicador.get(key)!.push({ date: normDate(r.data as string), value: num(r.brl_arroba) })
      }
      for (const [name, data] of byIndicador) {
        if (data.length >= 1)
          series.push({
            name,
            data: sortByDate(data),
            unit: 'BRL/arroba',
            frequency: meta.frequency,
            source: meta.source
          })
      }
      break
    }
    case 'argentina': {
      const t = tblR(tables, 'magyp_cattle_price')
      const cols = [
        'ternero / precio (kgvivo en pesos)',
        'novillos / precio (kgvivo en pesos)',
        'novillos / precio (kg vivo en dolares)'
      ]
      for (const col of cols) {
        const data = t
          .map((r) => ({ date: normDate(r.period as string), value: num(r[col]) }))
          .filter((r) => r.value > 0)
        if (data.length >= 1)
          series.push({
            name: col.split('/')[0].trim(),
            data: sortByDate(data),
            unit: col.includes('dolares') ? 'USD/kg' : 'ARS/kg',
            frequency: meta.frequency,
            source: meta.source
          })
      }
      break
    }
    case 'uruguay': {
      const t = tblR(tables, 'inac_precios')
      const byCat = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const key = `${r.categoria as string} (${r.tipo_precio as string})`
        if (!byCat.has(key)) byCat.set(key, [])
        byCat.get(key)!.push({
          date: normDate(`${r.year as string}-${String(r.month).padStart(2, '0')}`),
          value: num(r.value)
        })
      }
      for (const [name, data] of byCat) {
        if (data.length >= 1)
          series.push({
            name,
            data: sortByDate(data),
            unit: 'USD/kg',
            frequency: meta.frequency,
            source: meta.source
          })
      }
      break
    }
    case 'usa': {
      const t = tblR(tables, 'usda_livestock_prices').filter((r) => r.commodity_desc === 'Cattle')
      const byAttr = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const key = (r.attribute_desc as string) || 'Unknown'
        if (!byAttr.has(key)) byAttr.set(key, [])
        byAttr.get(key)!.push({
          date: normDate(`${r.year_id as string}-${String(r.month_id).padStart(2, '0')}`),
          value: num(r.amount)
        })
      }
      for (const [name, data] of byAttr) {
        if (data.length >= 1)
          series.push({
            name,
            data: sortByDate(data),
            unit: 'USD/cwt',
            frequency: meta.frequency,
            source: meta.source
          })
      }
      break
    }
    case 'australia': {
      const t = tblR(tables, 'aus_export_price_idx')
      const byIdx = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        if (r.measure !== 'Index Number') continue
        const key = (r.index as string) || 'Unknown'
        if (!byIdx.has(key)) byIdx.set(key, [])
        byIdx.get(key)!.push({ date: normDate(r.period as string), value: num(r.value) })
      }
      for (const [name, data] of byIdx) {
        if (data.length >= 1)
          series.push({
            name,
            data: sortByDate(data),
            unit: '指数',
            frequency: meta.frequency,
            source: meta.source
          })
      }
      break
    }
    case 'canada': {
      // 加拿大 FAO 肉牛生产者价格多线（年度）
      // 4 条线：PPI(2014-2016=100) / USD/吨 / CAD/吨(LCU) / SLC/吨
      // 底层表：cattle_fao__fao_prices（由 fetchCrossSourceData 拉取）
      const faoRaw = tblR(tables, 'cattle_fao__fao_prices')
      const t = faoRaw.filter(
        (r) => r.item === 'Meat of cattle with the bone, fresh or chilled (biological)'
      )
      const byElement = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const elem = r.element as string
        if (!byElement.has(elem)) byElement.set(elem, [])
        byElement
          .get(elem)!
          .push({ date: normDate(String(r.year) + '-01-01'), value: num(r.value) })
      }
      const ELEM_MAP: Record<string, { name: string; unit: string }> = {
        'Producer Price Index (2014-2016 = 100)': {
          name: 'PPI 肉牛 (2014-2016=100)',
          unit: '指数'
        },
        'Producer Price (USD/tonne)': { name: 'PPI 肉牛 (USD/吨)', unit: 'USD/吨' },
        'Producer Price (LCU/tonne)': { name: 'PPI 肉牛 (CAD/吨)', unit: 'CAD/吨' },
        'Producer Price (SLC/tonne)': { name: 'PPI 肉牛 (SLC/吨)', unit: 'SLC/吨' }
      }
      for (const [elem, data] of byElement) {
        const cleaned = data.filter((d) => d.value > 0)
        if (cleaned.length === 0) continue
        const conf = ELEM_MAP[elem] || { name: elem, unit: '' }
        series.push({
          name: conf.name,
          data: sortByDate(cleaned),
          unit: conf.unit,
          frequency: meta.frequency,
          source: meta.source
        })
      }
      // 兜底：FAO 拿不到时退回 livestock_value_head（已合并旧 statcan_livestock_value_per_head）
      if (series.length === 0) {
        const t2 = tblR(tables, 'livestock_value_head').filter((r) => r.GEO === 'Canada')
        const byGroup = new Map<string, { date: string; value: number }[]>()
        for (const r of t2) {
          const name = (r.Livestock as string) || 'Unknown'
          if (!byGroup.has(name)) byGroup.set(name, [])
          byGroup.get(name)!.push({ date: normDate(r.REF_DATE as string), value: num(r.value) })
        }
        for (const [name, data] of byGroup) {
          if (data.length >= 1)
            series.push({
              name,
              data: sortByDate(data),
              unit: 'CAD/头',
              frequency: meta.frequency,
              source: meta.source
            })
        }
      }
      break
    }
    case 'europe': {
      // 欧盟无多线价格数据源（仅 euro_meat_prod 单位产量，不是价格）→ 接受 EmptyState
      break
    }
    case 'new_zealand': {
      // 新西兰无价格数据源（无 nz_prices 表）→ 接受 EmptyState
      break
    }
    case 'uk': {
      // UK 胴体价格按品种分组（uk_deadweight_prices）
      const t = tblR(tables, 'uk_deadweight_prices')
      const byBreed = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const breed = (r.breed as string) || 'All'
        if (!byBreed.has(breed)) byBreed.set(breed, [])
        const d = String((r.date as string) || '').slice(0, 7)
        if (!d) continue
        byBreed.get(breed)!.push({ date: normDate(d), value: num(r.price_p_per_kg) })
      }
      // 只取数据最多的前 6 个品种
      const sorted = Array.from(byBreed.entries()).sort((a, b) => b[1].length - a[1].length)
      for (const [name, data] of sorted.slice(0, 6)) {
        if (data.length >= 1) {
          // 按月取平均
          const byMonth = new Map<string, { sum: number; count: number }>()
          for (const d of data) {
            if (!byMonth.has(d.date)) byMonth.set(d.date, { sum: 0, count: 0 })
            const m = byMonth.get(d.date)!
            m.sum += d.value
            m.count += 1
          }
          const avgData = Array.from(byMonth.entries()).map(([date, vals]) => ({
            date,
            value: vals.count > 0 ? vals.sum / vals.count : 0
          }))
          series.push({
            name,
            data: sortByDate(avgData),
            unit: 'GBP/kg',
            frequency: meta.frequency,
            source: meta.source
          })
        }
      }
      break
    }
  }

  return series.slice(0, 8)
}

// ── 6. extractOhlc ──
// 期货 K 线：仅巴西 B3 有数据，其他国家返回空 + EmptyState 走 insufficient-data
export function extractOhlc(countryId: CountryId, tables: Record<string, unknown[]>): OHLCPoint[] {
  switch (countryId) {
    case 'brazil': {
      const t = tblR(tables, 'b3_bgi_futures')
      return sortByDate(
        t
          .filter((r) => r.open != null && r.close != null)
          .map((r) => ({
            date: normDate(r.refdate as string),
            open: num(r.open),
            high: num(r.high),
            low: num(r.low),
            close: num(r.close)
          }))
      )
    }
    // 其他 6 国：无期货交易所数据 → 返回空（EmptyState 显示"数据量不足"）
  }
  return []
}

// ── 7. extractCalendarHeatmap ──

export function extractCalendarHeatmap(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): CalendarHeatmapPoint[] {
  switch (countryId) {
    case 'brazil': {
      const t = tblR(tables, 'cepea_precos')
      return t
        .filter((r) => r.brl_arroba != null && r.data)
        .map((r) => ({ date: normDate(r.data as string), value: num(r.brl_arroba) }))
        .sort((a, b) => a.date.localeCompare(b.date))
    }
  }
  // 全部 6 国：把月度价格扩展为月度热力图（每月15日），不过滤条数
  const priceTrend = extractPriceTrend(countryId, tables)
  return priceTrend.map((r) => ({
    date: (r.date as string).replace(/-01$/, '-15'),
    value: num(r.value)
  }))
}

// ── 8. extractStackedSlaughter ──

export function extractCountryPriceSeries(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): PriceSeries[] {
  const series: PriceSeries[] = []
  switch (countryId) {
    case 'japan': {
      // 优先使用 e-Stat 价格数据
      const estatPrice = tblR(tables, 'japan_estat_price')
      if (estatPrice.length) {
        const byCategory = new Map<string, { date: string; value: number }[]>()
        for (const r of estatPrice) {
          if (r.area !== '全国' && r.area) continue
          const cat = (r.category as string) || '和牛枝肉'
          if (!byCategory.has(cat)) byCategory.set(cat, [])
          const v = num(r.price_jpy_per_kg)
          if (v > 0) byCategory.get(cat)!.push({ date: normDate(r.date as string), value: v })
        }
        for (const [name, data] of byCategory) {
          data.sort((a, b) => a.date.localeCompare(b.date))
          series.push({ name, data, unit: 'JPY/kg', frequency: '月度', source: 'e-Stat/MAFF' })
        }
        break
      }
      // 降级：MAFF 数据
      const t = tblR(tables, 'japan_production')
      if (!t.length) return []
      // 按 category 分组（如 "Wagyu"），每条一个系列
      const byCategory = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const cat = (r.category as string) || '和牛'
        if (!byCategory.has(cat)) byCategory.set(cat, [])
        const v = num(r.price_jpy_per_kg)
        if (v > 0) byCategory.get(cat)!.push({ date: normDate(r.date as string), value: v })
      }
      for (const [name, data] of byCategory) {
        data.sort((a, b) => a.date.localeCompare(b.date))
        series.push({ name, data, unit: 'JPY/kg', frequency: '月度', source: 'MAFF' })
      }
      break
    }
    case 'korea': {
      const t = tblR(tables, 'korea_hanwoo')
      if (!t.length) return []
      const byCategory = new Map<string, { date: string; value: number }[]>()
      for (const r of t) {
        const cat = (r.category as string) || '韩牛'
        if (!byCategory.has(cat)) byCategory.set(cat, [])
        const v = num(r.price_krw_per_kg)
        if (v > 0) byCategory.get(cat)!.push({ date: normDate(r.date as string), value: v })
      }
      for (const [name, data] of byCategory) {
        data.sort((a, b) => a.date.localeCompare(b.date))
        series.push({ name, data, unit: 'KRW/kg', frequency: '月度', source: 'KREI' })
      }
      break
    }
  }
  return series
}

// ── 16. extractGradePrices —— KR 韩牛等级分解 ──

export function extractGradePrices(
  countryId: CountryId,
  tables: Record<string, unknown[]>
): GradePriceSeries[] {
  if (countryId !== 'korea') return []
  const t = tblR(tables, 'korea_hanwoo')
  if (!t.length) return []

  const byGrade = new Map<string, { date: string; value: number }[]>()
  for (const r of t) {
    const grade = r.grade as string
    if (!grade) continue // 跳过无等级行
    if (!byGrade.has(grade)) byGrade.set(grade, [])
    const v = num(r.price_krw_per_kg)
    if (v > 0) byGrade.get(grade)!.push({ date: normDate(r.date as string), value: v })
  }

  const result: GradePriceSeries[] = []
  // 韩牛等级排序：1++ > 1+ > 1 > 2 > 3
  const gradeOrder = ['1++', '1+', '1', '2', '3']
  for (const grade of gradeOrder) {
    const data = byGrade.get(grade)
    if (!data?.length) continue
    data.sort((a, b) => a.date.localeCompare(b.date))
    result.push({ grade, data, unit: 'KRW/kg' })
  }
  // 追加不在预设排序中的等级
  for (const [grade, data] of byGrade) {
    if (!gradeOrder.includes(grade) && data.length) {
      data.sort((a, b) => a.date.localeCompare(b.date))
      result.push({ grade, data, unit: 'KRW/kg' })
    }
  }
  return result
}

// ── 17. extractRegionalBreakdown —— MX/IN/ZA 按地区分解 ──
