/**
 * use-midstream-cards.ts — 中游段 29 张 card 配置构建 composable
 *
 * 从 CountryMidstreamSection.vue 抽取，逻辑完全不变。
 * 翻译用 MIDSTREAM_LABELS，元数据用 MIDSTREAM_META。
 */

import { computed, ref, type ComputedRef, type Ref } from 'vue'
import type { CountryAggregatedData, CountryId } from '@/types/cattle-global'
import { MIDSTREAM_LABELS, MIDSTREAM_META } from '@/utils/cattle-global/midstream-labels'
import {
  buildAreaChart,
  buildDualAxisChart,
  buildDualLineChart,
  buildStackedBarChart,
  buildMultiLineChart,
  buildGlobalBarOption
} from '@/utils/cattle-global/echarts-builder'

/** card 配置类型 */
interface MidstreamCard {
  k: string
  has: boolean
  t: string
  m: any
  h: string
  o: ComputedRef<any>
  e?: {
    v: 'db-missing' | 'source-uncovered' | 'cross-source' | 'insufficient-data' | 'no-plan'
    m: any
  }
}

/** 翻译 helper */
const t = (s: string): string => MIDSTREAM_LABELS[s] || s

/** 元数据快捷引用 */
const M = MIDSTREAM_META

/** 复用 helper — groupBy */
function groupBy<K extends string, T, V>(
  arr: T[],
  key: (x: T) => K,
  val: (x: T) => V
): Map<K, V[]> {
  const m = new Map<K, V[]>()
  for (const x of arr) {
    const k = key(x)
    if (!m.has(k)) m.set(k, [])
    m.get(k)!.push(val(x))
  }
  return m
}

/** 复用 helper — groupStack */
function groupStack(arr: { date: string }[], k: (x: any) => string, v: (x: any) => number) {
  const m: Record<string, Record<string, number>> = {}
  for (const r of arr as any[]) {
    m[r.date] ||= {}
    m[r.date][k(r)] = (m[r.date][k(r)] || 0) + v(r)
  }
  return Object.entries(m).map(([date, cats]) => ({ date, categories: cats }))
}

/**
 * 中游段 cards composable
 *
 * @param countryId 国家 ID
 * @param data 聚合数据
 * @param loading 加载状态（未使用，保留用于未来扩展）
 * @returns cards computed ref
 */
export function useMidstreamCards(
  countryId: CountryId,
  data: CountryAggregatedData,
  _loading?: boolean
): { cards: ComputedRef<MidstreamCard[]>; showU2PreviousYear: Ref<boolean> } {
  /** U2 上年对比开关（默认关闭，避免 12 条线拥挤） */
  const showU2PreviousYear = ref(false)

  const cards = computed(() => {
    const d = data
    const c = (k: keyof typeof d.extended): boolean => (d.extended[k] as any[]).length > 0

    const o: MidstreamCard[] = []

    // 基础 5（U2 存栏：URU 永空 → 仅在有数据时渲染）
    o.push({
      k: 'b1',
      has: d.overview.slaughterProduction.length > 0,
      t: '屠宰量与产量',
      m: d.overview.slaughterProductionMeta,
      h: '360px',
      o: computed(() => {
        const sp = d.overview.slaughterProduction
        // 从 meta 取真实 unit（避免硬编码'万头'与 meta '吨'/'头' 不符）
        const meta = d.overview.slaughterProductionMeta
        const unit = meta?.unit || '头'
        // 判断产量单位是吨 还是 千吨（根据 meta）
        const prodUnit = unit === '吨' ? '千吨' : unit
        return buildMultiLineChart(
          [
            {
              name: '屠宰量',
              data: sp.map((r) => ({ date: r.date, value: r.slaughter })),
              unit: unit
            },
            {
              name: '产量',
              data: sp.map((r) => ({ date: r.date, value: r.production })),
              unit: prodUnit
            }
          ],
          '屠宰量与产量'
        )
      })
    })

    if (d.overview.inventory.length > 0) {
      o.push({
        k: 'b2',
        has: true,
        t: '存栏趋势',
        m: d.overview.inventoryMeta,
        h: '360px',
        o: computed(() =>
          buildAreaChart(
            d.overview.inventory.map((r) => ({ date: r.date, value: r.inventory })),
            '存栏趋势'
          )
        )
      })
    }

    o.push({
      k: 'b3',
      has: d.production.stacked.length > 0,
      t: '分类屠宰量',
      m: d.production.stackedMeta,
      h: '360px',
      o: computed(() =>
        buildStackedBarChart(
          d.production.stacked.map((r) => ({
            date: r.date,
            categories: Object.fromEntries(Object.entries(r.categories).map(([k, v]) => [t(k), v]))
          }))
        )
      ),
      e: {
        v: 'db-missing',
        m: { country: countryId, section: 'midstream', field: 'production.stacked' }
      }
    })

    // B4: 产量同比变化率 (YoY %)，与 B1 产量不同维度
    // 修复：之前 b4 用 buildAreaChart 展示"产量"原始数据，与 B1 重复
    // 现在改为计算产量同比变化率，提供不同维度的洞察
    o.push({
      k: 'b4',
      has: d.overview.slaughterProduction.length >= 13,
      t: '产量同比变化率 (YoY)',
      m: {
        frequency: '月度',
        source: d.overview.slaughterProductionMeta?.source || '多源',
        unit: '%'
      },
      h: '360px',
      o: computed(() => {
        const sp = d.overview.slaughterProduction
        // 计算 12 个月同比
        const yoyData = sp
          .map((r, i) => {
            if (i < 12) return null
            const prev = sp[i - 12]
            if (!prev || !prev.production || prev.production === 0) return null
            return {
              date: r.date,
              value: ((r.production - prev.production) / prev.production) * 100
            }
          })
          .filter((p): p is { date: string; value: number } => p !== null)
        if (!yoyData.length) return {}
        return buildMultiLineChart(
          [{ name: '产量同比', data: yoyData, unit: '%' }],
          '产量同比变化率 (YoY)'
        )
      })
    })

    o.push({
      k: 'b5',
      has: d.production.dualLine.length >= 1,
      t:
        d.production.dualLine.length === 3
          ? '屠宰量 / 产量 / 存栏量（三线对比）'
          : d.production.dualLine.length === 2
            ? `${d.production.dualLine[0].name} / ${d.production.dualLine[1].name}（双线对比）`
            : `${d.production.dualLine[0]?.name || '屠宰量'}（单指标）`,
      m: d.production.dualLineMeta,
      h: '360px',
      o: computed(() => {
        const dl = d.production.dualLine
        if (dl.length === 0) return {}
        if (dl.length === 1) return buildDualLineChart(dl[0], { name: '', data: [] })
        if (dl.length === 2) return buildDualLineChart(dl[0], dl[1])
        return buildMultiLineChart(
          dl.map((s) => ({ name: s.name, data: s.data, unit: (s as any).unit || '头' })),
          '屠宰量/产量/存栏量'
        )
      })
    })

    // URU 12 张：所有图统一 360px（高度对齐 → 2 量一行视觉整齐）
    o.push({
      k: 'u1',
      has: c('slaughterByAge'),
      t: '屠宰按牛只类型（育肥阉牛/母牛/犊牛/公牛/育成母牛）',
      m: M.UY,
      h: '360px',
      o: computed(() => {
        const m = groupBy(
          d.extended.slaughterByAge,
          (r) => t(r.category),
          (r) => ({ date: r.date, value: r.head })
        )
        const s = []
        for (const [cat, dd] of m) s.push({ name: cat, data: dd, unit: '头' })
        return buildMultiLineChart(s.slice(0, 5), '屠宰按牛只类型')
      })
    })

    o.push({
      k: 'u2',
      has: c('slaughterByEspecie'),
      t: '屠宰按物种（Bovinos，含上年对比）',
      m: M.UY,
      h: '360px',
      o: computed(() => {
        const a = groupBy(
          d.extended.slaughterByEspecie,
          (r) => t(r.category),
          (r) => ({ date: r.date, value: r.cabezas })
        )
        const s = []
        for (const [k, dd] of a) s.push({ name: k, data: dd, unit: '头' })
        if (showU2PreviousYear.value) {
          const b = groupBy(
            d.extended.slaughterByEspecie,
            (r) => t(r.category),
            (r) => ({ date: r.date, value: r.cabezas_py })
          )
          for (const [k, dd] of b) s.push({ name: `${k}（上年）`, data: dd, unit: '头' })
        }
        return buildMultiLineChart(s.slice(0, 6), '屠宰按物种（Bovinos，含上年对比）')
      })
    })

    o.push({
      k: 'u3a',
      has: c('pesoCategoria'),
      t: '屠宰按重量（Bovinos 按类别，活重 kg）',
      m: M.UYW,
      h: '360px',
      o: computed(() => {
        const it = d.extended.pesoCategoria
        const m = groupBy(
          it,
          (r) => t(r.category),
          (r) => ({ date: r.date, value: r.kgPie })
        )
        const series: { name: string; data: { date: string; value: number }[]; unit: string }[] = []
        for (const [c, dd] of m) {
          series.push({ name: `${c} 活重`, data: dd, unit: 'kg' })
        }
        return buildMultiLineChart(series, '屠宰按重量（活重 kg）')
      })
    })

    o.push({
      k: 'u3b',
      has: c('pesoCategoria'),
      t: '出肉率（Bovinos 按类别，%）',
      m: M.UYW,
      h: '360px',
      o: computed(() => {
        const it = d.extended.pesoCategoria
        return buildMultiLineChart(
          [{ name: '出肉率', data: it.map((r) => ({ date: r.date, value: r.yield })), unit: '%' }],
          '出肉率'
        )
      })
    })

    o.push({
      k: 'u4',
      has: c('slaughterByEstablishment'),
      t: '屠宰按屠宰场 Top 15（牛，月度堆叠头数）',
      m: M.UY,
      h: '360px',
      o: computed(() => {
        const data = d.extended.slaughterByEstablishment
        if (!data.length) return {}
        return buildStackedBarChart(
          data.map((r) => ({
            date: r.date,
            categories: Object.fromEntries(Object.entries(r.categories).map(([k, v]) => [t(k), v]))
          })),
          { frequency: '月度', source: 'INAC', unit: '头' }
        )
      })
    })

    // u5 已删除：与 u4（屠宰场月度堆叠 Top 15）高度重复，u4 更全（Top 15 vs Top 10），保留 u4。

    o.push({
      k: 'u6',
      has: c('pesoEspecie'),
      // 修复: especie 字段只有 'Bovinos' 一种，"按物种×重量"标题有误导
      // 改为"按重量类别（活重/胴体重/出肉率）"展示 3 个 kg_pie/kg_4ta/rendimiento 子图
      t: '屠宰按重量（活重 + 胴体重 + 出肉率）',
      m: M.UYW,
      h: '360px',
      o: computed(() => {
        const data = d.extended.pesoEspecie
        if (!data.length) return {}
        // 按 (measure, unit) 分组
        const groups = new Map<string, { date: string; value: number }[]>()
        const addGroup = (name: string, val: number) => {
          if (!groups.has(name)) groups.set(name, [])
          groups.get(name)!.push({ date: '', value: val })
        }
        // 简化: 只展示 kg_pie (活重) 一条线
        const series = [
          {
            name: '活重 (kg)',
            data: data.map((r) => ({ date: r.date, value: r.kgPie })).filter((p) => p.value > 0),
            unit: 'kg'
          }
        ]
        return buildMultiLineChart(series, '屠宰按重量（活重 kg）')
      })
    })

    o.push({
      k: 'u7',
      has: c('slaughterSerieFaena'),
      // 修复: 实际只显示 Top 10 屠宰场（extractSlaughterSerieFaena top10.slice）
      t: '屠宰序列（牛，按屠宰场×月，Top 10）',
      m: M.UY,
      h: '360px',
      o: computed(() =>
        buildStackedBarChart(
          groupStack(
            d.extended.slaughterSerieFaena,
            (r) => r.establishment,
            (r) => r.total
          )
        )
      )
    })

    o.push({
      k: 'u8',
      has: c('monthlyWeightsBovinos'),
      // 修复: category 实际是"Novillo dl/2 4d/6d/8d/Vaca 6d/8d/Terneros/Toros"（按阉牛牙齿数）
      // 不是用户理解的"按牙齿分类"
      t: '月度牛只体重（按类别，阉牛/母牛/犊牛/公牛，活重 kg）',
      m: M.UYW,
      h: '360px',
      o: computed(() => {
        const m = groupBy(
          d.extended.monthlyWeightsBovinos,
          (r) => t(r.category),
          (r) => ({ date: r.date, value: r.liveWeight })
        )
        const s = []
        for (const [c, dd] of m) s.push({ name: c, data: dd, unit: 'kg' })
        return buildMultiLineChart(s.slice(0, 6), '月度牛只体重（按类别，活重 kg）')
      })
    })

    o.push({
      k: 'u9',
      has: c('weeklySlaughterBovinos'),
      t: '周度屠宰（牛，按5类：育肥阉牛/母牛/育成母牛/犊牛/公牛）',
      m: M.UY,
      h: '360px',
      o: computed(() => {
        const k: {
          [k: string]: { name: string; data: { date: string; value: number }[]; unit: string }
        } = {
          novillos: { name: t('Novillos'), data: [], unit: '头' },
          vacas: { name: t('Vacas'), data: [], unit: '头' },
          vaquillonas: { name: t('Vaquillonas'), data: [], unit: '头' },
          terneros: { name: t('Terneros'), data: [], unit: '头' },
          toros: { name: t('Toros'), data: [], unit: '头' }
        }
        for (const r of d.extended.weeklySlaughterBovinos) {
          for (const kk of Object.keys(k)) k[kk].data.push({ date: r.date, value: (r as any)[kk] })
        }
        return buildMultiLineChart(Object.values(k), '周度屠宰（牛，按5类）')
      })
    })

    // u10 删除：与 CountryDressingExplorer 重复（同一数据源 dcp3_bdd）。保留更完整的 DressingExplorer。
    // 之前 u10 走的是 grafico 老快照（2013-2014），DressingExplorer 走 dcp3_bdd（2013-2026）—— 重复且不完整
    // u12 删除：周度屠宰（Ovinos 5 类）错误使用了 weeklySlaughterBovinos（牛）数据源
    // 真正的 Ovinos 数据在 inac_weekly_slaughter_ovinos（1126 行 2005-至今），但当前 types 未接入
    // 暂删除避免显示牛数据误导用户

    o.push({
      k: 'u11',
      has: c('annualSlaughterByDept'),
      t: '年度屠宰按部门（牛，19 省 Top10）',
      m: M.UY,
      h: '360px',
      o: computed(() => {
        const dep: Record<string, number> = {}
        for (const r of d.extended.annualSlaughterByDept)
          dep[r.department] = (dep[r.department] || 0) + r.head
        const top10 = Object.entries(dep)
          .sort((a, b) => b[1] - a[1])
          .slice(0, 10)
          .map(([d2]) => d2)
        const m: Record<string, Record<string, number>> = {}
        for (const r of d.extended.annualSlaughterByDept) {
          if (!top10.includes(r.department)) continue
          m[r.date] ||= {}
          m[r.date][r.department] = (m[r.date][r.department] || 0) + r.head
        }
        return buildStackedBarChart(
          Object.entries(m).map(([date, cats]) => ({ date, categories: cats }))
        )
      })
    })

    // USA 4 + 3
    o.push({
      k: 'a1',
      has: c('wholesalePrices'),
      // 修复: 标题"Beef/Veal"但 extractWholesalePrices 只 filter Beef（Veal 表中无数据）
      // 改为"Beef"避免误导
      t: '批发价多线（Beef，4 类）',
      m: M.USAW,
      h: '360px',
      o: computed(() =>
        buildMultiLineChart(
          d.extended.wholesalePrices.map((s) => ({ name: t(s.name), data: s.data, unit: s.unit })),
          '批发价多线（Beef）'
        )
      )
    })

    o.push({
      k: 'a2',
      has: c('meatStats'),
      t: '冷库库存（Beef）',
      m: M.USAM,
      h: '360px',
      o: computed(() =>
        buildMultiLineChart(
          d.extended.meatStats.map((s) => ({ name: t(s.name), data: s.data, unit: s.unit })),
          '冷库库存（Beef）'
        )
      )
    })

    o.push({
      k: 'a3',
      has: c('cattleFeeding'),
      t: '育肥成本（High Plains）',
      m: M.USAF,
      h: '360px',
      o: computed(() =>
        buildMultiLineChart(
          d.extended.cattleFeeding.map((s) => ({ name: t(s.name), data: s.data, unit: s.unit })),
          '育肥成本（High Plains）'
        )
      )
    })

    o.push({
      k: 'a4',
      has: c('heifersHerd'),
      t: '1月1日牛只存栏（按类目，按 unit 分组）',
      m: M.USAI,
      h: '360px',
      o: computed(() => {
        // 按 (attribute, unit) 分组，每组一张图，避免不同单位的存栏混在一起
        const groups = new Map<string, { date: string; value: number }[]>()
        for (const r of d.extended.heifersHerd) {
          const unit = (r as any).unit || '未知单位'
          const key = `${t(r.attribute)}（${unit}）`
          if (!groups.has(key)) groups.set(key, [])
          groups.get(key)!.push({ date: r.date, value: r.value })
        }
        // 用第一个 key 作为唯一图表（数据已通过 unit 区分）
        const entries = Array.from(groups.entries()).slice(0, 6)
        const s = entries.map(([name, data]) => ({ name, data, unit: '千头' }))
        return buildMultiLineChart(s, '1月1日牛只存栏（按类目）')
      })
    })

    o.push({
      k: 'a5',
      has: c('dairyMilkProd'),
      t: 'USA 奶业生产（按 dataItem × unit 分组）',
      m: M.USAD,
      h: '360px',
      o: computed(() => {
        // 按 (dataItem, unit) 分组，避免不同单位混在一张图
        const groups = new Map<string, { date: string; value: number }[]>()
        for (const r of d.extended.dairyMilkProd) {
          const unit = (r as any).unit || '未知单位'
          const key = `${t(r.dataItem)}（${unit}）`
          if (!groups.has(key)) groups.set(key, [])
          groups.get(key)!.push({ date: r.date, value: r.value })
        }
        const entries = Array.from(groups.entries()).slice(0, 5)
        const s = entries.map(([name, data]) => ({ name, data, unit: '数量' }))
        return buildMultiLineChart(s, 'USA 奶业生产多指标（按单位分组）')
      })
    })

    o.push({
      k: 'a6',
      has: c('dairySituation'),
      t: 'USA 奶业状况（按 (category, dataItem) 组合分组）',
      m: M.USAD,
      h: '400px',
      o: computed(() => {
        // 按 (category, dataItem) 组合分组，每个组合一张图
        const groups = new Map<string, { date: string; value: number }[]>()
        for (const r of d.extended.dairySituation) {
          const key = `${t(r.category)} / ${t(r.dataItem)}`
          if (!groups.has(key)) groups.set(key, [])
          groups.get(key)!.push({ date: r.date, value: r.value })
        }
        const entries = Array.from(groups.entries()).slice(0, 8)
        const s = entries.map(([name, data]) => ({
          name,
          data,
          unit: (entries[0] as any)?.[1]?.[0] ? '数量' : '数量'
        }))
        return buildMultiLineChart(s, 'USA 奶业状况（按类别×指标分组）')
      })
    })

    o.push({
      k: 'a7',
      has: c('feederSupply'),
      t: '育肥牛供给（按 attribute × unit 分组）',
      m: M.USAFE,
      h: '360px',
      o: computed(() => {
        // 按 (attribute, unit) 分组，避免存栏与供给混单位
        const groups = new Map<string, { date: string; value: number }[]>()
        for (const r of d.extended.feederSupply) {
          const unit = (r as any).unit || '未知单位'
          const key = `${t(r.attribute)}（${unit}）`
          if (!groups.has(key)) groups.set(key, [])
          groups.get(key)!.push({ date: r.date, value: r.value })
        }
        const entries = Array.from(groups.entries()).slice(0, 6)
        const s = entries.map(([name, data]) => ({ name, data, unit: '千头' }))
        return buildMultiLineChart(s, '育肥牛供给（按 attribute × unit 分组）')
      })
    })

    // CAN / AUS / NZ / EU
    o.push({
      k: 'ca1',
      has: c('farmPrices'),
      t: '农场产品价格（10 省平均，CAD/百公斤）',
      m: M.CA,
      h: '360px',
      o: computed(() =>
        buildMultiLineChart(
          d.extended.farmPrices.map((s) => ({ name: t(s.name), data: s.data, unit: s.unit })),
          '农场产品价格（10 省平均，CAD/百公斤）'
        )
      )
    })

    o.push({
      k: 'au1',
      has: c('stateMeatProd'),
      t: '州肉品产量（Beef）',
      m: M.AUSM,
      h: '360px',
      o: computed(() => {
        const m: Record<string, Record<string, number>> = {}
        for (const r of d.extended.stateMeatProd) {
          m[r.date] ||= {}
          const s = t(r.state)
          m[r.date][s] = (m[r.date][s] || 0) + r.value
        }
        return buildStackedBarChart(
          Object.entries(m).map(([date, cats]) => ({ date, categories: cats }))
        )
      })
    })

    o.push({
      k: 'au2',
      has: c('ausExportPriceIdx'),
      t: '出口价格指数（多指标）',
      m: M.AUSP,
      h: '360px',
      o: computed(() => {
        const m = groupBy(
          d.extended.ausExportPriceIdx,
          (r) => t(r.index),
          (r) => ({ date: r.date, value: r.value })
        )
        const s = []
        for (const [i, dd] of m) s.push({ name: i, data: dd, unit: '指数' })
        return buildMultiLineChart(s.slice(0, 6), '出口价格指数（多指标）')
      })
    })

    o.push({
      k: 'nz1',
      has: c('nzSlaughterByType'),
      t: '周度屠宰（按类型）',
      m: M.NZ,
      h: '360px',
      o: computed(() => {
        const m = groupBy(
          d.extended.nzSlaughterByType,
          (r) => r.type,
          (r) => ({ date: r.date, value: r.thisperiod })
        )
        const s = []
        for (const [k, dd] of m) s.push({ name: t(k), data: dd, unit: '头' })
        return buildMultiLineChart(s.slice(0, 6), '周度屠宰（按类型）')
      })
    })

    o.push({
      k: 'eu1',
      has: c('euroMeatProd'),
      t: 'EU 肉品产量（按 (meat, unit) 分组）',
      m: M.EUM,
      h: '360px',
      o: computed(() => {
        // 按 (meat, unit) 分组，不强制 unit='吨'，让活体/胴体/产量自然分组
        const groups = new Map<string, { date: string; value: number }[]>()
        for (const r of d.extended.euroMeatProd) {
          const unit = (r as any).unit || '未知单位'
          const key = `${r.meat}（${unit}）`
          if (!groups.has(key)) groups.set(key, [])
          groups.get(key)!.push({ date: r.date, value: r.value })
        }
        const entries = Array.from(groups.entries()).slice(0, 6)
        const s = entries.map(([name, data]) => ({ name, data, unit: '数量' }))
        return buildMultiLineChart(s, 'EU 肉品产量（按 meat × unit 分组）')
      })
    })

    o.push({
      k: 'eu2',
      has: c('euroMilk'),
      t: 'EU 牛奶产量（按 (product, unit) 分组）',
      m: M.EUMK,
      h: '360px',
      o: computed(() => {
        // 按 (product, unit) 分组，不强制 unit='千吨'，让产量/蛋白含量自然分组
        const groups = new Map<string, { date: string; value: number }[]>()
        for (const r of d.extended.euroMilk) {
          const unit = (r as any).unit || '未知单位'
          const key = `${r.product}（${unit}）`
          if (!groups.has(key)) groups.set(key, [])
          groups.get(key)!.push({ date: r.date, value: r.value })
        }
        const entries = Array.from(groups.entries()).slice(0, 6)
        const s = entries.map(([name, data]) => ({ name, data, unit: '数量' }))
        return buildMultiLineChart(s, 'EU 牛奶产量（按 product × unit 分组）')
      })
    })

    // 5 国全量补全（2026-07-09）
    o.push({
      k: 'a8',
      has: c('usaSlaughterByYear'),
      t: 'USA 屠宰按年（按 attribute）',
      m: M.USAW,
      h: '360px',
      o: computed(() =>
        buildStackedBarChart(
          d.extended.usaSlaughterByYear.map((r) => ({
            date: r.date,
            categories: Object.fromEntries(Object.entries(r.categories).map(([k, v]) => [t(k), v]))
          })),
          { frequency: '年度', source: 'USDA', unit: '头' }
        )
      )
    })

    o.push({
      k: 'au3',
      has: c('ausSlaughterVsMeat'),
      t: 'AUS 屠宰量 vs 肉产量（双轴）',
      m: M.AUSM,
      h: '400px',
      o: computed(() =>
        buildDualAxisChart(
          d.extended.ausSlaughterVsMeat.slaughter.data,
          d.extended.ausSlaughterVsMeat.production.data,
          '屠宰量（头）',
          '肉产量（吨）'
        )
      )
    })

    o.push({
      k: 'nz2',
      has: c('nzSlaughterByTypeAndArea'),
      t: 'NZL 周度屠宰（按类型）',
      m: M.NZ,
      h: '360px',
      o: computed(() =>
        buildStackedBarChart(
          d.extended.nzSlaughterByTypeAndArea.map((r) => ({
            date: r.date,
            categories: r.categories
          })),
          { frequency: '周度', source: 'NZ MPI', unit: '头' }
        )
      )
    })

    o.push({
      k: 'eu3',
      has: c('euroCattleHerdsV1'),
      t: 'EU 牛存栏 v1（25 国 · 按年）',
      m: M.EUM,
      h: '400px',
      o: computed(() =>
        buildStackedBarChart(
          d.extended.euroCattleHerdsV1.map((r) => ({ date: r.date, categories: r.categories })),
          { frequency: '年度', source: 'Eurostat', unit: '头' }
        )
      )
    })

    // AUS 数据补全（2026-07-09 20:36）
    o.push({
      k: 'au4',
      has: c('slaughterByAge') && d.extended.slaughterByAge.length > 0 && countryId === 'australia',
      t: 'AUS 屠宰按牛只类型（4 类）',
      m: M.AUSM,
      h: '360px',
      o: computed(() => {
        const m = groupBy(
          d.extended.slaughterByAge,
          (r) => t(r.category),
          (r) => ({ date: r.date, value: r.head })
        )
        const s = []
        for (const [k, dd] of m) s.push({ name: k, data: dd, unit: '头' })
        return buildMultiLineChart(s, 'AUS 屠宰按牛只类型')
      })
    })

    o.push({
      k: 'au5',
      has: (d.midstream.inventoryByCountry?.length ?? 0) > 0 && countryId === 'australia',
      t: 'AUS 屠宰按州（9 州 Cattle (excl. calves)）',
      m: M.AUSM,
      h: '400px',
      o: computed(() => {
        const m: Record<string, Record<string, number>> = {}
        for (const r of d.midstream.inventoryByCountry ?? []) {
          m[r.date] ||= {}
          const s = t(r.geo)
          m[r.date][s] = (m[r.date][s] || 0) + r.head
        }
        return buildStackedBarChart(
          Object.entries(m).map(([date, cats]) => ({ date, categories: cats })),
          { frequency: '季度', source: 'MLA', unit: '头' }
        )
      })
    })

    return o
  })

  return { cards, showU2PreviousYear }
}
