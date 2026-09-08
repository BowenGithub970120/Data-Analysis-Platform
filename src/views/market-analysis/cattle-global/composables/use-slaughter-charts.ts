/**
 * use-slaughter-charts.ts — 屠宰相关图表卡片构建
 *
 * 从 use-midstream-cards.ts 拆分，包含屠宰量、周度屠宰、出肉率相关图表逻辑。
 */

import { computed, ref, type ComputedRef, type Ref } from 'vue'
import type { EChartsCoreOption } from 'echarts/core'
import type { CountryAggregatedData, CountryId } from '@/types/cattle-global'
import {
  buildDualAxisChart,
  buildMultiLineChart,
  buildStackedBarChart
} from '@/utils/cattle-global/echarts-builder'
import {
  cssVar,
  formatAxisValue,
  formatTooltipValue,
  injectEmphasis,
  PALETTE,
  buildTitle,
  ZOOM_GRID,
  createDataZoom
} from '@/utils/cattle-global/echarts/common'
import { formatXAxisDate, formatTooltipDate } from '@/utils/cattle-global/date-format'
import { type MidstreamCard, t, M, groupBy, groupStack } from './use-midstream-shared'

export function useSlaughterCards(
  countryId: CountryId,
  data: CountryAggregatedData
): { cards: ComputedRef<MidstreamCard[]>; showU2PreviousYear: Ref<boolean> } {
  /** U2 上年对比开关（默认关闭，避免 12 条线拥挤） */
  const showU2PreviousYear = ref(false)

  const cards = computed(() => {
    const d = data
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
    const c = (k: keyof typeof d.extended): boolean => (d.extended[k] as any[]).length > 0

    const o: MidstreamCard[] = []

    // b1: 屠宰量与产量（基础总量）
    o.push({
      k: 'b1',
      has: d.overview.slaughterProduction.length > 0,
      t: countryId === 'usa' ? '牛肉产量（商品产量）' : '屠宰量与产量',
      m: d.overview.slaughterProductionMeta,
      h: '360px',
      o: computed(() => {
        const sp = d.overview.slaughterProduction
        const meta = d.overview.slaughterProductionMeta
        const unit = meta?.unit || '头'
        const prodUnit = unit === '吨' ? '千吨' : unit
        const series = [
          {
            name: '产量',
            data: sp.map((r) => ({ date: r.date, value: r.production })),
            unit: prodUnit
          }
        ]
        if (countryId !== 'usa') {
          series.unshift({
            name: '屠宰量',
            data: sp.map((r) => ({ date: r.date, value: r.slaughter })),
            unit: unit
          })
        }
        return buildMultiLineChart(
          series,
          countryId === 'usa' ? '牛肉产量（商品产量）' : '屠宰量与产量'
        )
      })
    })

    // u1: 屠宰按牛只类型
    o.push({
      k: 'u1',
      has: c('slaughterByAge'),
      t: '屠宰按牛只类型',
      m:
        countryId === 'australia'
          ? {
              frequency: '季度',
              source: 'ABS',
              unit: '头',
              updateFrequency: '每季度（ABS 发布后）'
            }
          : M.UY,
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

    // u2: 屠宰按物种（Bovinos，含上年对比）
    o.push({
      k: 'u2',
      has: c('slaughterByEspecie'),
      t: '牛屠宰（按分类）',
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

    // u4: 屠宰按屠宰场 Top 15
    o.push({
      k: 'u4',
      has: c('slaughterByEstablishment'),
      t: '牛屠宰（按屠宰场Top 15）',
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
          { frequency: '月度', source: 'INAC', unit: '头', updateFrequency: '每月15号左右' }
        )
      })
    })

    // u6: 牛屠宰（按重量）—— 双Y轴：左轴重量(kg)，右轴出肉率(%)
    o.push({
      k: 'u6',
      has: c('pesoEspecie'),
      t: '牛屠宰（按重量）',
      m: M.UYW,
      h: '360px',
      o: computed(() => {
        const data = d.extended.pesoEspecie
        if (!data.length) return {}
        const sorted = [...data].sort((a, b) => a.date.localeCompare(b.date))
        const allDates = sorted.map((r) => r.date)
        const isMultiYear = allDates.length > 24
        return {
          title: buildTitle('牛屠宰（按重量）', M.UYW),
          tooltip: {
            trigger: 'axis',
            axisPointer: { type: 'cross' },
            // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
            formatter: (params: any) => {
              if (!Array.isArray(params) || !params.length) return ''
              const rawDate = params[0].axisValue ?? ''
              const tooltipDate = formatTooltipDate(rawDate, allDates)
              const lines = [`<strong>${tooltipDate}</strong>`]
              for (const p of params) {
                if (p.value == null || isNaN(Number(p.value))) continue
                const unit = p.seriesName === '出肉率' ? '%' : '千克'
                lines.push(
                  `${p.marker} ${p.seriesName}: <strong>${formatTooltipValue(p.value)} ${unit}</strong>`
                )
              }
              return lines.join('<br/>')
            }
          },
          legend: {
            data: ['活重', '胴体重', '出肉率'],
            bottom: 0,
            type: 'scroll',
            textStyle: { fontSize: 11, color: cssVar('--el-text-color-primary', '#303133') }
          },
          xAxis: {
            type: 'category',
            data: allDates,
            axisLabel: {
              rotate: allDates.length > 30 ? 45 : 0,
              formatter: (value: string) => formatXAxisDate(value, allDates)
            }
          },
          yAxis: [
            {
              type: 'value',
              name: '重量（kg）',
              alignTicks: true,
              axisLabel: { formatter: (v: number) => formatAxisValue(v) }
            },
            {
              type: 'value',
              name: '出肉率（%）',
              alignTicks: true,
              axisLabel: { formatter: (v: number) => `${v}%` }
            }
          ],
          series: injectEmphasis([
            {
              name: '活重',
              type: 'line',
              yAxisIndex: 0,
              data: sorted.map((r) => r.kgPie || null),
              smooth: true,
              connectNulls: true,
              symbol: 'none',
              lineStyle: { width: 2, color: PALETTE[0] },
              itemStyle: { color: PALETTE[0] }
            },
            {
              name: '胴体重',
              type: 'line',
              yAxisIndex: 0,
              data: sorted.map((r) => r.kg4ta || null),
              smooth: true,
              connectNulls: true,
              symbol: 'none',
              lineStyle: { width: 2, color: PALETTE[1] },
              itemStyle: { color: PALETTE[1] }
            },
            {
              name: '出肉率',
              type: 'line',
              yAxisIndex: 1,
              data: sorted.map((r) => r.yield || null),
              smooth: true,
              connectNulls: true,
              symbol: 'none',
              lineStyle: { width: 2, color: cssVar('--art-error', '#ef4444') },
              itemStyle: { color: cssVar('--art-error', '#ef4444') }
            }
          ]),
          grid: isMultiYear
            ? { ...ZOOM_GRID }
            : { left: 60, right: 60, top: 20, bottom: 60, containLabel: true },
          ...(isMultiYear ? { dataZoom: createDataZoom(allDates) } : {})
        } as EChartsCoreOption
      })
    })

    // u7: 屠宰序列（牛，按屠宰场×月，Top 10）
    o.push({
      k: 'u7',
      has: c('slaughterSerieFaena'),
      t: '牛屠宰数量（按屠宰场Top 10）',
      m: M.UY,
      h: '360px',
      o: computed(() =>
        buildStackedBarChart(
          groupStack(
            d.extended.slaughterSerieFaena,
            (r) => t(r.establishment),
            (r) => r.total
          )
        )
      )
    })

    // u9: 周度屠宰（牛，按5类）
    o.push({
      k: 'u9',
      has: c('weeklySlaughterBovinos'),
      t: '活牛周度屠宰',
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
          // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态表单/对象键访问（运行时 schema 未知）
          for (const kk of Object.keys(k)) k[kk].data.push({ date: r.date, value: (r as any)[kk] })
        }
        return buildMultiLineChart(Object.values(k), '周度屠宰（牛，按5类）')
      })
    })

    // u13: 活羊周度屠宰（ovinos）— 已移除（inac_weekly_slaughter_ovinos 在 SKIP_TABLES 中，数据永不加载）

    // u11: 年度屠宰按部门
    o.push({
      k: 'u11',
      has: c('annualSlaughterByDept'),
      t: '活牛年度屠宰按部门（19 省 Top10）',
      m: M.UY_ANNUAL,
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
          m[r.date][t(r.department)] = (m[r.date][t(r.department)] || 0) + r.head
        }
        return buildStackedBarChart(
          Object.entries(m).map(([date, cats]) => ({ date, categories: cats })),
          M.UY_ANNUAL
        )
      })
    })

    // u12: 年度屠宰按省份（3表合一，1991-至今，按年份×省份堆叠）
    o.push({
      k: 'u12',
      has: c('slaughterByDeptPivot'),
      t: '牛年度屠宰（按省份）',
      m: M.UY_ANNUAL,
      h: '360px',
      o: computed(() =>
        buildStackedBarChart(
          d.extended.slaughterByDeptPivot.map((r) => ({
            date: r.date,
            categories: Object.fromEntries(Object.entries(r.categories).map(([k, v]) => [t(k), v]))
          })),
          M.UY_ANNUAL
        )
      )
    })

    // u13: 乌拉圭公开通胀指数（IPC/IPCa/IPCb/IPCp 月度多线）
    // 上游 INAC 的 preciospbi 实体停更于 2024-12（已实拉上游确认，非适配器 bug）。

    // u14: 乌拉圭马匹价格（USD/kg en pie，单线）
    o.push({
      k: 'u14',
      has: c('equinosPrice'),
      t: '乌拉圭马匹价格（INAC）',
      m: M.UY,
      h: '360px',
      o: computed(() =>
        buildMultiLineChart(
          [
            {
              name: '马匹价格',
              data: d.extended.equinosPrice.map((r) => ({ date: r.date, value: r.kgPriceUsd })),
              unit: 'USD/kg'
            }
          ],
          '乌拉圭马匹价格（en pie）'
        )
      )
    })

    // u15: 乌拉圭活牛价殖比周度（Novillo/Vacas 含历史基线，多线）
    o.push({
      k: 'u15',
      has: c('rheBovinos'),
      t: '乌拉圭活牛价殖比（周度）',
      m: M.UYW,
      h: '360px',
      o: computed(() => {
        const m = groupBy(
          d.extended.rheBovinos,
          (r) => r.series,
          (r) => ({ date: r.date, value: r.value })
        )
        const s: { name: string; data: { date: string; value: number }[]; unit: string }[] = []
        for (const [cat, dd] of m) s.push({ name: t(cat), data: dd, unit: '价殖比' })
        return buildMultiLineChart(s, '乌拉圭活牛价殖比（周度）')
      })
    })

    // u16: 乌拉圭羊/牛价殖比月度（Cordero/Oveja gancho + Novillo/Vaca/Vaquillona 4ta，多线）
    o.push({
      k: 'u16',
      has: c('rheOvinos'),
      t: '乌拉圭羊/牛价殖比（月度）',
      m: M.UYW,
      h: '360px',
      o: computed(() => {
        const m = groupBy(
          d.extended.rheOvinos,
          (r) => r.series,
          (r) => ({ date: r.date, value: r.value })
        )
        const s: { name: string; data: { date: string; value: number }[]; unit: string }[] = []
        for (const [cat, dd] of m) s.push({ name: t(cat), data: dd, unit: 'USD/kg' })
        return buildMultiLineChart(s, '乌拉圭羊/牛价殖比（月度）')
      })
    })

    // u17: 乌拉圭鲜皮价格（USD/kg，单线）
    o.push({
      k: 'u17',
      has: c('cueroPrice'),
      t: '乌拉圭鲜皮价格（INAC）',
      m: M.UY,
      h: '360px',
      o: computed(() =>
        buildMultiLineChart(
          [
            {
              name: '鲜皮价格',
              data: d.extended.cueroPrice.map((r) => ({ date: r.date, value: r.usdKg })),
              unit: 'USD/kg'
            }
          ],
          '乌拉圭鲜皮价格'
        )
      )
    })

    // u18: 乌拉圭活畜出口（按品类，多线）
    o.push({
      k: 'u18',
      has: c('ganadoEnPieExport'),
      t: '乌拉圭活畜出口（按品类）',
      m: M.UY,
      h: '360px',
      o: computed(() => {
        const m = groupBy(
          d.extended.ganadoEnPieExport,
          (r) => r.category,
          (r) => ({ date: r.date, value: r.heads })
        )
        const s: { name: string; data: { date: string; value: number }[]; unit: string }[] = []
        for (const [cat, dd] of m) s.push({ name: t(cat), data: dd, unit: '头' })
        return buildMultiLineChart(s, '乌拉圭活畜出口（按品类）')
      })
    })

    // u19: 乌拉圭零售肉价（按 品类×币种，多线）
    o.push({
      k: 'u19',
      has: c('minoristaPrice'),
      t: '乌拉圭零售肉价（INAC）',
      m: M.UY,
      h: '360px',
      o: computed(() => {
        const m = groupBy(
          d.extended.minoristaPrice,
          (r) => r.series,
          (r) => ({ date: r.date, value: r.precio })
        )
        const s: { name: string; data: { date: string; value: number }[]; unit: string }[] = []
        for (const [cat, dd] of m) s.push({ name: t(cat), data: dd, unit: '' })
        return buildMultiLineChart(s, '乌拉圭零售肉价')
      })
    })

    // u20: 乌拉圭官方 IPC 指数（INE 直采，Base Octubre 2022=100）
    // INAC 的 preciospbi 实体停更于 2024-12，官方通胀序列改由 INE 提供。
    // INE 官方 IPC 指数（乌拉圭 CPI 唯一来源，Base Octubre 2022=100）。
    o.push({
      k: 'u20',
      has: c('ineIpc'),
      t: '乌拉圭官方 IPC 指数（INE）',
      m: M.UY_INE,
      h: '360px',
      o: computed(() =>
        buildMultiLineChart(
          [
            {
              name: 'IPC 指数',
              data: d.extended.ineIpc.map((r) => ({ date: r.date, value: r.indice })),
              unit: '指数'
            }
          ],
          '乌拉圭官方 IPC 指数（INE，Base Octubre 2022=100）'
        )
      )
    })

    // u21: 乌拉圭官方 IPC 同比（INE，Acum. 12 meses，%）
    // 与 u20 量级差异大（~118 vs ~4），同轴会压平变动率，故独立成图。
    o.push({
      k: 'u21',
      has: c('ineIpc'),
      t: '乌拉圭官方 IPC 同比（INE）',
      m: M.UY_INE_PCT,
      h: '360px',
      o: computed(() =>
        buildMultiLineChart(
          [
            {
              name: '同比（12 个月）',
              data: d.extended.ineIpc
                .filter((r) => r.var12m !== null)
                .map((r) => ({ date: r.date, value: r.var12m as number })),
              unit: '%'
            }
          ],
          '乌拉圭官方 IPC 同比（INE，Acum. 12 meses）'
        )
      )
    })

    // a8: USA 屠宰按年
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
          {
            frequency: '年度',
            source: 'USDA',
            unit: '头',
            updateFrequency: '每年（USDA 年度报告发布后）'
          }
        )
      )
    })
    // nz1: 周度屠宰
    o.push({
      k: 'nz1',
      has: c('nzSlaughterByType'),
      t: '周度屠宰',
      m: { ...M.NZ, unit: '' },
      h: '360px',
      o: computed(() => {
        const m = groupBy(
          d.extended.nzSlaughterByType,
          (r) => r.type,
          (r) => ({ date: r.date, value: r.thisperiod })
        )
        const s = []
        for (const [k, dd] of m) s.push({ name: t(k), data: dd, unit: '头' })
        return buildMultiLineChart(s.slice(0, 6), '周度屠宰')
      })
    })

    // nz2: NZL 周度屠宰（按类型，堆叠）
    o.push({
      k: 'nz2',
      has: c('nzSlaughterByTypeAndArea'),
      t: 'NZL 周度屠宰',
      m: { ...M.NZ, unit: '' },
      h: '360px',
      o: computed(() =>
        buildStackedBarChart(
          d.extended.nzSlaughterByTypeAndArea.map((r) => ({
            date: r.date,
            categories: Object.fromEntries(Object.entries(r.categories).map(([k, v]) => [t(k), v]))
          })),
          { frequency: '周度', source: 'NZ MPI', unit: '头', updateFrequency: '每周' }
        )
      )
    })

    // au3: AUS 屠宰量 vs 肉产量（双轴）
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

    // au4: AUS 屠宰按牛只类型
    o.push({
      k: 'au4',
      has: c('slaughterByAge') && d.extended.slaughterByAge.length > 0 && countryId === 'australia',
      t: 'AUS 屠宰按牛只类型',
      m: { frequency: '季度', source: 'ABS', unit: '头', updateFrequency: '每季度（ABS 发布后）' },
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

    // au5: 澳大利亚屠宰按州
    o.push({
      k: 'au5',
      has: (d.midstream.inventoryByCountry?.length ?? 0) > 0 && countryId === 'australia',
      t: '澳大利亚屠宰按州（不含犊牛）',
      m: { frequency: '季度', source: 'ABS', unit: '头', updateFrequency: '每季度（ABS 发布后）' },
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
          { frequency: '季度', source: 'ABS', unit: '头', updateFrequency: '每季度（ABS 发布后）' }
        )
      })
    })

    // uy_wd: 乌拉圭周度出肉率（按 Novillos+Vacas 头数聚合，主表 inac_weekly_dressing_dcp3_bdd）
    // 数据来自 d.weeklyDressing（extractUruguayWeeklyDressing 产物，DB 18W+ 行活）。
    o.push({
      k: 'uy_wd',
      has: (d.weeklyDressing?.length ?? 0) > 0,
      t: '乌拉圭周度出肉率（4ta/3ra）',
      m: M.UY,
      h: '360px',
      o: computed(() => {
        const data = d.weeklyDressing || []
        if (!data.length) return {}
        const series = [
          {
            name: '出肉率 4ta',
            data: data.map((r) => ({ date: r.date, value: r.yield4th })),
            unit: '%'
          },
          {
            name: '出肉率 3ra',
            data: data.map((r) => ({ date: r.date, value: r.yield3rd ?? 0 })),
            unit: '%'
          }
        ]
        return buildMultiLineChart(series, '乌拉圭周度出肉率（4ta/3ra）')
      })
    })

    // uy_em: 乌拉圭月度屠宰（按屠宰场，inac_faena_establecimiento_mes）
    // 数据来自 d.extended.slaughterByEstablecimientoMes（extractSlaughterByEstablecimientoMes 产物，DB 5K+ 行活）。
    o.push({
      k: 'uy_em',
      has: c('slaughterByEstablecimientoMes'),
      t: '乌拉圭月度屠宰（按屠宰场）',
      m: M.UY,
      h: '360px',
      o: computed(() => {
        const data = d.extended.slaughterByEstablecimientoMes
        if (!data.length) return {}
        const byDate: Record<string, Record<string, number>> = {}
        for (const r of data) {
          byDate[r.date] ||= {}
          const s = t(r.establishment)
          byDate[r.date][s] = (byDate[r.date][s] || 0) + r.cabezas
        }
        return buildStackedBarChart(
          Object.entries(byDate).map(([date, cats]) => ({ date, categories: cats })),
          { frequency: '月度', source: 'INAC', unit: '头', updateFrequency: '每月15号左右' }
        )
      })
    })

    return o
  })

  return { cards, showU2PreviousYear }
}
