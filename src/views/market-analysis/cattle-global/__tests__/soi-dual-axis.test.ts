/**
 * QA 回归验证：SOI 月频双源双轴同图（Long Paddock 柱左轴 ±40 阈值 ±8 + NOAA CPC 折线右轴 ±5）
 *
 * 覆盖 PRD/收尾需求：
 *   1. buildSoiMonthlyDualAxisOption 返回 option 的 yAxis 为双轴数组（LP 左轴 / CPC 右轴）
 *   2. series[0] = LP 柱（xAxisIndex 0 / yAxisIndex 0），series[1] = CPC 折线（xAxisIndex 0 / yAxisIndex 1）
 *   3. ±8 阈值 markLine 挂在 LP 柱系列（yAxisIndex 0 → 左轴），+8 拉尼娜 / -8 厄尔尼诺
 *   4. 两序列日期并集对齐（同一月份落在同一 x 类别，缺失值 null 占位）
 *   5. 多年度（>24 个月）自动 dataZoom；≤24 个月不生成
 *   6. 空数组边界：soiLpMonthly / soi 为空时不崩溃
 */
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import TropicalSection from '../components/climate/TropicalSection.vue'
import type { ClimateData } from '@/types/cattle-global'

// ── Stubs：屏蔽真实 ECharts / 诊断卡渲染，仅暴露 option ──
const ChartTableCardStub = {
  name: 'ChartTableCard',
  props: ['title', 'option', 'meta', 'latestValue', 'height'],
  template: `
    <div class="chart-card-stub">
      <span class="card-title">{{ title }}</span>
      <slot name="title-extra" />
      <slot />
    </div>
  `
}
const ChainSectionStub = {
  name: 'ChainSection',
  props: ['chain', 'title', 'count', 'open'],
  template: '<div class="chain-stub"><slot /></div>'
}
const EnsoPhaseCardStub = {
  name: 'EnsoPhaseCard',
  props: ['diagnosis', 'loading'],
  template: '<div class="enso-stub" />'
}
const IodPhaseCardStub = {
  name: 'IodPhaseCard',
  props: ['diagnosis', 'loading'],
  template: '<div class="iod-stub" />'
}
const ElCardStub = { name: 'ElCard', template: '<div class="el-card-stub"><slot /></div>' }
const ElRadioGroupStub = {
  name: 'ElRadioGroup',
  props: ['modelValue'],
  emits: ['update:modelValue'],
  template: '<div class="radio-group-stub"><slot /></div>'
}
const ElRadioButtonStub = { name: 'ElRadioButton', props: ['value'], template: '<span />' }
const ElTagStub = {
  name: 'ElTag',
  props: ['type', 'size'],
  template: '<span class="el-tag-stub"><slot /></span>'
}

const stubs = {
  ChartTableCard: ChartTableCardStub,
  ChainSection: ChainSectionStub,
  EnsoPhaseCard: EnsoPhaseCardStub,
  IodPhaseCard: IodPhaseCardStub,
  ElCard: ElCardStub,
  'el-card': ElCardStub,
  'el-radio-group': ElRadioGroupStub,
  'el-radio-button': ElRadioButtonStub,
  'el-tag': ElTagStub
}

/** 构造空 ClimateData（与 EMPTY_CLIMATE 形状一致，全部数组为空） */
function makeEmptyClimate(): ClimateData {
  return {
    oni: [],
    roni: [],
    soi: [],
    soiDaily: [],
    soiLpMonthly: [],
    mei: [],
    ninoSstAnom: [],
    ninoWeekly: [],
    pdo: [],
    pacWarmpool: [],
    whwp: [],
    iod: [],
    iodWeekly: [],
    aoAao: [],
    nao: [],
    eaWr: [],
    teleconn: [],
    atlSst: [],
    tnaTsa: [],
    tni: [],
    amo: [],
    nino34Bom: [],
    mjoRmm: [],
    gistempMonthly: [],
    gistempAnnual: [],
    mjoVp200: [],
    olr: [],
    grainFutures: [],
    qbo: [],
    pastureDrought: [],
    pastureNdvi: [],
    pastureSpei: [],
    pastureWeatherDaily: [],
    pastureWeatherMonthly: [],
    pastureWeather125: [],
    pdsiState: []
  }
}

/** LP 月度（日期形态与 extractor 一致：YYYY-MM-01） */
function makeLpData(
  count = 30,
  startYear = 1991,
  startMonth = 6
): { date: string; value: number }[] {
  const out: { date: string; value: number }[] = []
  for (let i = 0; i < count; i++) {
    const y = startYear + Math.floor((startMonth - 1 + i) / 12)
    const m = ((startMonth - 1 + i) % 12) + 1
    out.push({ date: `${y}-${String(m).padStart(2, '0')}-01`, value: (i % 40) - 15 })
  }
  return out
}

/** CPC 月度（日期形态与 extractor 一致：经 normDate 归一为 YYYY-MM-01） */
function makeCpcData(
  count = 40,
  startYear = 1951,
  startMonth = 1
): { date: string; value: number }[] {
  const out: { date: string; value: number }[] = []
  for (let i = 0; i < count; i++) {
    const y = startYear + Math.floor((startMonth - 1 + i) / 12)
    const m = ((startMonth - 1 + i) % 12) + 1
    out.push({ date: `${y}-${String(m).padStart(2, '0')}-01`, value: ((i % 7) - 3) / 10 })
  }
  return out
}

/** 挂载组件并返回 SOI 卡片的 option */
function mountAndGetSoiOption(
  lp: { date: string; value: number }[],
  cpc: { date: string; value: number }[]
) {
  const data = makeEmptyClimate()
  data.soiLpMonthly = lp
  data.soi = cpc
  const wrapper = mount(TropicalSection, {
    props: { data, open: true },
    global: { stubs }
  })
  const soiCard = wrapper
    .findAllComponents(ChartTableCardStub)
    .find((c) => c.props('title') === 'SOI 南方涛动指数')
  expect(soiCard, '应渲染 SOI 卡片').toBeTruthy()
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const option = (soiCard as any).props('option') as any
  wrapper.unmount()
  return option
}

describe('TropicalSection — SOI 月频双源双轴同图', () => {
  it('双轴配置：yAxis 数组 LP 左轴(±40) / CPC 右轴(±5, 关 splitLine)', () => {
    const opt = mountAndGetSoiOption(makeLpData(30), makeCpcData(40))
    expect(Array.isArray(opt.yAxis)).toBe(true)
    expect(opt.yAxis).toHaveLength(2)

    const lpAxis = opt.yAxis[0]
    expect(lpAxis.name).toBe('SOI (LP)')
    expect(lpAxis.type).toBe('value')
    expect(lpAxis.min).toBe(-40)
    expect(lpAxis.max).toBe(40)

    const cpcAxis = opt.yAxis[1]
    expect(cpcAxis.name).toBe('SOI (CPC)')
    expect(cpcAxis.type).toBe('value')
    expect(cpcAxis.min).toBe(-5)
    expect(cpcAxis.max).toBe(5)
    expect(cpcAxis.splitLine).toEqual({ show: false })
  })

  it('双序列：LP 柱→左轴(yAxisIndex 0)，CPC 折线→右轴(yAxisIndex 1)，轴映射不反', () => {
    const opt = mountAndGetSoiOption(makeLpData(30), makeCpcData(40))
    expect(opt.series).toHaveLength(2)

    const lp = opt.series[0]
    expect(lp.name).toBe('Long Paddock')
    expect(lp.type).toBe('bar')
    expect(lp.xAxisIndex).toBe(0)
    expect(lp.yAxisIndex).toBe(0) // LP → 左轴

    const cpc = opt.series[1]
    expect(cpc.name).toBe('NOAA CPC')
    expect(cpc.type).toBe('line')
    expect(cpc.xAxisIndex).toBe(0)
    expect(cpc.yAxisIndex).toBe(1) // CPC → 右轴
    expect(cpc.smooth).toBe(true)
    expect(cpc.symbol).toBe('none')
    expect(cpc.color).toBe('#3b82f6')
  })

  it('±8 阈值 markLine 挂在 LP 柱系列（对应左轴量纲 ±40）', () => {
    const opt = mountAndGetSoiOption(makeLpData(30), makeCpcData(40))
    // markLine 是 ECharts 系列级配置；LP 系列 yAxisIndex=0 → 阈值线落在左轴
    const lp = opt.series[0]
    expect(lp.markLine).toBeTruthy()
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- API 数据行（schema 未知，raw 行边界）
    const ys = (lp.markLine.data as any[]).map((d) => d.yAxis)
    expect(ys).toContain(8)
    expect(ys).toContain(-8)
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
    const labels = (lp.markLine.data as any[]).map((d) => d.label?.formatter)
    expect(labels.some((f) => String(f)?.includes('拉尼娜'))).toBe(true)
    expect(labels.some((f) => String(f)?.includes('厄尔尼诺'))).toBe(true)
  })

  it('tooltip axis trigger + legend 双序列', () => {
    const opt = mountAndGetSoiOption(makeLpData(30), makeCpcData(40))
    expect(opt.tooltip.trigger).toBe('axis')
    expect(opt.legend.data).toEqual(['Long Paddock', 'NOAA CPC'])
  })

  it('日期并集对齐：x 轴类别唯一、两序列数据等长、共享月份同索引对齐、缺失 null 占位', () => {
    const lp = makeLpData(45, 1991, 6) // 1991-06-01 .. 1995-02-01（比 CPC 更长）
    const cpc = makeCpcData(40, 1991, 5) // 1991-05-01 .. 1994-08-01
    const opt = mountAndGetSoiOption(lp, cpc)

    // xAxis 标签经 formatXAxisLabels 截断为 YYYY-MM（月度频率）
    const x = opt.xAxis.data as string[]
    const fmt = (d: string) => d.slice(0, 7)
    // 并集：CPC 40 个 + LP 独有的 1994-09..1995-02 共 6 个 = 46
    expect(x).toHaveLength(46)
    expect(new Set(x).size).toBe(x.length) // 无重复类别
    expect(opt.series[0].data).toHaveLength(x.length)
    expect(opt.series[1].data).toHaveLength(x.length)

    // 共享月份：两序列在同一索引都有值
    const shared = new Set(lp.map((p) => p.date).filter((d) => cpc.some((c) => c.date === d)))
    expect(shared.size).toBe(39) // 1991-06..1994-08
    for (const d of shared) {
      const i = x.indexOf(fmt(d))
      expect(i).toBeGreaterThanOrEqual(0)
      expect(opt.series[0].data[i]).not.toBeNull() // LP bar value
      expect(opt.series[1].data[i]).not.toBeNull() // CPC line value
    }
    // 仅 LP 有、CPC 缺失（1994-09..1995-02）→ CPC 折线为 null
    const cpcOnlyMissing = [
      '1994-09-01',
      '1994-10-01',
      '1994-11-01',
      '1994-12-01',
      '1995-01-01',
      '1995-02-01'
    ]
    for (const d of cpcOnlyMissing) {
      const i = x.indexOf(fmt(d))
      expect(opt.series[1].data[i]).toBeNull()
      expect(opt.series[0].data[i]).not.toBeNull()
    }
    // 仅 CPC 有、LP 缺失（1991-05）→ LP 柱为 null
    expect(opt.series[0].data[x.indexOf(fmt('1991-05-01'))]).toBeNull()
    expect(opt.series[1].data[x.indexOf(fmt('1991-05-01'))]).not.toBeNull()
  })

  it('LP 柱正负着色：正值 #22c55e / 负值 #ef4444', () => {
    const opt = mountAndGetSoiOption(makeLpData(30), makeCpcData(40))
    const data = opt.series[0].data as { value: number; itemStyle: { color: string } }[]
    const positives = data.filter((d) => d != null && d.value >= 0)
    const negatives = data.filter((d) => d != null && d.value < 0)
    expect(positives.length).toBeGreaterThan(0)
    expect(negatives.length).toBeGreaterThan(0)
    for (const p of positives) expect(p.itemStyle.color).toBe('#22c55e')
    for (const n of negatives) expect(n.itemStyle.color).toBe('#ef4444')
  })

  it('多年度（>24 个月）自动生成 dataZoom', () => {
    const opt = mountAndGetSoiOption(makeLpData(30), makeCpcData(40))
    expect(opt.dataZoom).toBeTruthy()
    expect(Array.isArray(opt.dataZoom)).toBe(true)
    expect(opt.dataZoom.length).toBeGreaterThanOrEqual(1)
  })

  it('≤24 个月不生成 dataZoom', () => {
    const opt = mountAndGetSoiOption(makeLpData(12), makeCpcData(12))
    expect(opt.dataZoom).toBeUndefined()
  })

  it('空数组边界：soiLpMonthly / soi 全空不崩溃，双轴双序列结构仍完整', () => {
    const opt = mountAndGetSoiOption([], [])
    expect(opt.yAxis).toHaveLength(2)
    expect(opt.series).toHaveLength(2)
    expect(opt.series[0].data).toEqual([])
    expect(opt.series[1].data).toEqual([])
  })

  it('单侧为空：仅 CPC 有数据时 LP 柱全 null 不崩溃；仅 LP 有数据时 CPC 折线全 null 不崩溃', () => {
    const onlyCpc = mountAndGetSoiOption([], makeCpcData(12))
    expect(onlyCpc.series[0].data.every((d: unknown) => d === null)).toBe(true)
    expect(onlyCpc.series[1].data.some((d: unknown) => d !== null)).toBe(true)

    const onlyLp = mountAndGetSoiOption(makeLpData(12), [])
    expect(onlyLp.series[1].data.every((d: unknown) => d === null)).toBe(true)
    expect(onlyLp.series[0].data.some((d: unknown) => d !== null)).toBe(true)
  })
})
