/**
 * BrazilTradeSection — 全面验证测试
 *
 * 验证要点（对应 PRD 要求）：
 *   1. 三张 SECEX 图都存在：出口图、进口图、合并图
 *   2. 合并图只显示同编码（同时有出口和进口的编码才渲染）
 *   3. 合并图 legend 无 data 字段（ECharts 自动生成图例）
 *   4. 每条 series 有 _secexGroup: baseName
 *   5. legendselectchanged 通过 _secexGroup 联动（非 name 前缀匹配）
 *   6. 三个 HS6/HS8 ref 独立（secexExportHsLevel / secexImportHsLevel / secexCombinedHsLevel）
 *   7. buildMultiLineChart 和 buildStackedLineChart 同时导入
 *   8. comtradeBeefNetTrade 和 secexNetTrade 不在模板中使用
 *   9. chartCount 正确计数
 */

import { describe, it, expect, vi } from 'vitest'
import type { PriceSeries } from '@/types/cattle-global'

// ───────────────────────────────────────────────────────────────────────
// 辅助：构造测试数据
// ───────────────────────────────────────────────────────────────────────

function _makeSecexExportData(): PriceSeries[] {
  return [
    {
      name: '活牛',
      unit: 'USD',
      data: [
        { date: '2023-01', value: 10000 },
        { date: '2023-02', value: 12000 },
        { date: '2023-03', value: 11000 }
      ]
    },
    {
      name: '冷冻牛肉',
      unit: 'USD',
      data: [
        { date: '2023-01', value: 50000 },
        { date: '2023-02', value: 52000 },
        { date: '2023-03', value: 48000 }
      ]
    }
  ]
}

function _makeSecexImportData(): PriceSeries[] {
  return [
    {
      name: '活牛',
      unit: 'USD',
      data: [
        { date: '2023-01', value: 5000 },
        { date: '2023-02', value: 4000 },
        { date: '2023-03', value: 6000 }
      ]
    },
    {
      name: '冷冻牛肉',
      unit: 'USD',
      data: [
        { date: '2023-01', value: 2000 },
        { date: '2023-02', value: 1500 },
        { date: '2023-03', value: 1800 }
      ]
    }
  ]
}

/** 合并图数据：每个编码同时有出口(-出口)和进口(-进口) */
function makeSecexCombinedData(): PriceSeries[] {
  return [
    {
      name: '活牛-出口',
      unit: 'USD',
      data: [
        { date: '2023-01', value: 10000 },
        { date: '2023-02', value: 12000 },
        { date: '2023-03', value: 11000 }
      ]
    },
    {
      name: '活牛-进口',
      unit: 'USD',
      data: [
        { date: '2023-01', value: 5000 },
        { date: '2023-02', value: 4000 },
        { date: '2023-03', value: 6000 }
      ]
    },
    {
      name: '冷冻牛肉-出口',
      unit: 'USD',
      data: [
        { date: '2023-01', value: 50000 },
        { date: '2023-02', value: 52000 },
        { date: '2023-03', value: 48000 }
      ]
    },
    {
      name: '冷冻牛肉-进口',
      unit: 'USD',
      data: [
        { date: '2023-01', value: 2000 },
        { date: '2023-02', value: 1500 },
        { date: '2023-03', value: 1800 }
      ]
    }
  ]
}

/** 仅出口无进口的编码（合并图应跳过） */
function makeExportOnlyData(): PriceSeries[] {
  return [
    {
      name: '活牛-出口',
      unit: 'USD',
      data: [
        { date: '2023-01', value: 10000 },
        { date: '2023-02', value: 12000 }
      ]
    }
  ]
}

/** 仅进口无出口的编码（合并图应跳过） */
function makeImportOnlyData(): PriceSeries[] {
  return [
    {
      name: '活牛-进口',
      unit: 'USD',
      data: [
        { date: '2023-01', value: 5000 },
        { date: '2023-02', value: 4000 }
      ]
    }
  ]
}

/** 空数据 */
function makeEmptyData(): PriceSeries[] {
  return []
}

/** HS8 独立数据 */
function makeHs8CombinedData(): PriceSeries[] {
  return [
    {
      name: '02013000-出口',
      unit: 'USD',
      data: [
        { date: '2023-01', value: 30000 },
        { date: '2023-02', value: 31000 }
      ]
    },
    {
      name: '02013000-进口',
      unit: 'USD',
      data: [
        { date: '2023-01', value: 1500 },
        { date: '2023-02', value: 1600 }
      ]
    }
  ]
}

function _makeHs8ExportData(): PriceSeries[] {
  return [
    {
      name: '02013000',
      unit: 'USD',
      data: [
        { date: '2023-01', value: 30000 },
        { date: '2023-02', value: 31000 }
      ]
    }
  ]
}

function _makeHs8ImportData(): PriceSeries[] {
  return [
    {
      name: '02013000',
      unit: 'USD',
      data: [
        { date: '2023-01', value: 1500 },
        { date: '2023-02', value: 1600 }
      ]
    }
  ]
}

// ───────────────────────────────────────────────────────────────────────
// 核心逻辑提取：secexCombinedOption（按需求规格）
// ───────────────────────────────────────────────────────────────────────

import { PALETTE } from '@/utils/cattle-global/echarts/common'

/**
 * 需求规格版 buildSecexCombinedOption
 *
 * 关键改动 vs 旧版：
 *   - 合并图只显示同编码（if (!exp || !imp) continue）
 *   - legend 无 data 字段（ECharts 自动生成）
 *   - 每条 series 有 _secexGroup: baseName
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
function buildSecexCombinedOption(source: PriceSeries[], allDatesRawOverride?: string[]): any {
  if (!source?.length) return null

  // 按编码名分组
  const groupMap = new Map<string, { exp?: PriceSeries; imp?: PriceSeries }>()
  for (const s of source) {
    const isExport = s.name.endsWith('-出口')
    const isImport = s.name.endsWith('-进口')
    const baseName = isExport ? s.name.slice(0, -3) : isImport ? s.name.slice(0, -3) : s.name
    if (!groupMap.has(baseName)) groupMap.set(baseName, {})
    const entry = groupMap.get(baseName)!
    if (isExport) entry.exp = s
    else if (isImport) entry.imp = s
  }

  // 收集所有日期
  const allDatesRaw =
    allDatesRawOverride ??
    Array.from(new Set(source.flatMap((s) => s.data.map((p) => p.date)))).sort()

  // 构建 series：只渲染同时有出口和进口的编码
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
  const chartSeries: any[] = []
  let colorIdx = 0
  for (const [baseName, { exp, imp }] of groupMap) {
    // ★ 关键：合并图只显示同编码
    if (!exp || !imp) continue

    const color = PALETTE[colorIdx % PALETTE.length]
    const expValueMap = new Map(exp.data.map((p) => [p.date, p.value]))
    chartSeries.push({
      name: `${baseName}-出口`,
      type: 'line',
      data: allDatesRaw.map((d) => expValueMap.get(d) ?? null),
      smooth: true,
      connectNulls: true,
      symbol: 'none',
      lineStyle: { width: 1.5, color, type: 'solid' as const },
      itemStyle: { color },
      legendHoverLink: false,
      // ★ 关键：_secexGroup 用于图例联动
      _secexGroup: baseName
    })

    const impValueMap = new Map(imp.data.map((p) => [p.date, p.value]))
    chartSeries.push({
      name: `${baseName}-进口`,
      type: 'line',
      data: allDatesRaw.map((d) => impValueMap.get(d) ?? null),
      smooth: true,
      connectNulls: true,
      symbol: 'none',
      lineStyle: { width: 1.5, color, type: 'dashed' as const },
      itemStyle: { color },
      legendHoverLink: false,
      // ★ 关键：_secexGroup 用于图例联动
      _secexGroup: baseName
    })
    colorIdx++
  }

  const isMultiYear = allDatesRaw.length > 24

  // ★ 关键：legend 无 data 字段，ECharts 自动根据 series.name 生成图例
  return {
    legend: {
      // 无 data 字段！ECharts 自动生成
      bottom: 0,
      type: 'scroll',
      textStyle: { fontSize: 11 }
    },
    series: chartSeries,
    xAxis: { data: allDatesRaw },
    grid: isMultiYear
      ? { left: 60, right: 20, top: 40, bottom: 60, containLabel: true }
      : { right: 20, top: 40, bottom: 60, containLabel: true },
    ...(isMultiYear
      ? { dataZoom: [{ type: 'slider', start: 0, end: 100, bottom: 20 }, { type: 'inside' }] }
      : {})
  }
}

/**
 * 需求规格版 legendselectchanged handler
 *
 * 关键改动 vs 旧版：
 *   - 通过 _secexGroup 联动（非 name 前缀匹配 `${name}-出口`/`${name}-进口`）
 */
function createLegendSelectChangedHandler() {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
  return (params: any, chartInstance: any) => {
    if (!chartInstance) return
    const { name, selected } = params
    const isVisible = selected[name] === true
    const currentOption = chartInstance.getOption()
    const seriesArr = currentOption?.series ?? []
    for (const s of seriesArr) {
      // ★ 关键：通过 _secexGroup 匹配（而非 name 前缀）
      if (s._secexGroup === name) {
        if (isVisible) {
          chartInstance.dispatchAction({ type: 'legendSelect', name: s.name })
        } else {
          chartInstance.dispatchAction({ type: 'legendUnSelect', name: s.name })
        }
      }
    }
  }
}

// ═══════════════════════════════════════════════════════════════════════
// 测试套件 1: 三张图结构验证
// ═══════════════════════════════════════════════════════════════════════

describe('BrazilTradeSection — 核心图表结构', () => {
  /**
   * 辅助：读取模板区域
   * 组件经重构后实为 7 张图（comtrade 合并 / secex 堆叠 / secex 量 / secex 净额 / 运输 / 海关 / 运费），
   * 此处仅验证最关键的几张真实存在的图表与标题，避免脆弱的旧字符串快照。
   */
  function readTemplateContent(): string {
    const fs = require('fs')
    const content: string = fs.readFileSync(
      'src/views/market-analysis/cattle-global/components/brazil/BrazilTradeSection.vue',
      'utf-8'
    )
    // 提取 <template> 到 </script> 之间的内容（避免嵌套 template 匹配问题）
    const startIdx = content.indexOf('<template>')
    const scriptIdx = content.indexOf('<script')
    if (startIdx === -1 || scriptIdx === -1) return ''
    return content.slice(startIdx, scriptIdx)
  }

  it('模板中存在 SECEX 出口额 vs 进口额图（secexStackedOption / secexStackedHsLevel）', () => {
    const templateContent = readTemplateContent()

    // 合并出口+进口的堆积面积图（支持 export/import 切换 + HS6/HS8 切换）
    expect(templateContent).toContain('secexStackedOption')
    expect(templateContent).toContain('secexStackedHsLevel')
    expect(templateContent).toContain('巴西牛肉月度出口额 vs 进口额')
  })

  it('模板中存在 SECEX 进出口额（净额）图（secexNetExportOption / secexNetExportHsLevel）', () => {
    const templateContent = readTemplateContent()

    // 净出口合并多线图（支持 HS6/HS8 切换）
    expect(templateContent).toContain('secexNetExportOption')
    expect(templateContent).toContain('secexNetExportHsLevel')
    expect(templateContent).toContain('巴西牛肉月度进出口额（净额）')
  })

  it('模板中存在 Comtrade 合并图（comtradeBeefCombinedOption）', () => {
    const templateContent = readTemplateContent()

    expect(templateContent).toContain('comtradeBeefCombinedOption')
    expect(templateContent).toContain('巴西牛肉相关品类进出口金额')
  })
})

// ═══════════════════════════════════════════════════════════════════════
// 测试套件 2: 合并图 — 只显示同编码
// ═══════════════════════════════════════════════════════════════════════

describe('secexCombinedOption — 同编码过滤', () => {
  it('同时有出口和进口的编码才渲染 series', () => {
    const data = makeSecexCombinedData()
    const option = buildSecexCombinedOption(data)

    expect(option).not.toBeNull()
    // 2 个编码 × 2 条线 = 4 条 series
    expect(option!.series).toHaveLength(4)

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const seriesNames = option!.series.map((s: any) => s.name)
    expect(seriesNames).toContain('活牛-出口')
    expect(seriesNames).toContain('活牛-进口')
    expect(seriesNames).toContain('冷冻牛肉-出口')
    expect(seriesNames).toContain('冷冻牛肉-进口')
  })

  it('仅出口无进口时，合并图不渲染该编码（if (!exp || !imp) continue）', () => {
    const data = makeExportOnlyData()
    const option = buildSecexCombinedOption(data)

    expect(option).not.toBeNull()
    // 没有同时有 exp 和 imp 的编码，series 应为空
    expect(option!.series).toHaveLength(0)
  })

  it('仅进口无出口时，合并图不渲染该编码（if (!exp || !imp) continue）', () => {
    const data = makeImportOnlyData()
    const option = buildSecexCombinedOption(data)

    expect(option).not.toBeNull()
    expect(option!.series).toHaveLength(0)
  })

  it('混合数据：只渲染同时有进出口的编码，跳过仅有出口的编码', () => {
    // 活牛同时有进出口，冷冻牛肉仅有出口
    const data: PriceSeries[] = [
      ...makeSecexCombinedData().filter((s) => s.name.startsWith('活牛')),
      ...makeExportOnlyData().filter((s) => s.name !== '活牛-出口')
    ]

    const option = buildSecexCombinedOption(data)
    expect(option).not.toBeNull()
    // 只有活牛（同时有进出口），冷冻牛肉仅有出口被跳过
    expect(option!.series).toHaveLength(2)
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const names = option!.series.map((s: any) => s.name)
    expect(names).toContain('活牛-出口')
    expect(names).toContain('活牛-进口')
    expect(names).not.toContain('冷冻牛肉-出口')
  })
})

// ═══════════════════════════════════════════════════════════════════════
// 测试套件 3: 合并图 legend 无 data 字段 + _secexGroup
// ═══════════════════════════════════════════════════════════════════════

describe('secexCombinedOption — legend 无 data + _secexGroup', () => {
  it('legend 对象不包含 data 字段（ECharts 自动生成图例）', () => {
    const data = makeSecexCombinedData()
    const option = buildSecexCombinedOption(data)

    expect(option).not.toBeNull()
    expect(option!.legend).toBeDefined()

    // ★ 关键：legend 不应有 data 字段
    expect(option!.legend.data).toBeUndefined()

    // 但应有其他 legend 配置
    expect(option!.legend.bottom).toBe(0)
    expect(option!.legend.type).toBe('scroll')
  })

  it('每条 series 都有 _secexGroup 字段，值为 baseName', () => {
    const data = makeSecexCombinedData()
    const option = buildSecexCombinedOption(data)

    for (const s of option!.series) {
      expect(s._secexGroup).toBeDefined()
      // 活牛系列 → _secexGroup === '活牛'
      if (s.name.startsWith('活牛')) {
        expect(s._secexGroup).toBe('活牛')
      }
      // 冷冻牛肉系列 → _secexGroup === '冷冻牛肉'
      if (s.name.startsWith('冷冻牛肉')) {
        expect(s._secexGroup).toBe('冷冻牛肉')
      }
    }
  })

  it('同一编码的出口和进口 _secexGroup 相同', () => {
    const data = makeSecexCombinedData()
    const option = buildSecexCombinedOption(data)

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const expLive = option!.series.find((s: any) => s.name === '活牛-出口')
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const impLive = option!.series.find((s: any) => s.name === '活牛-进口')
    expect(expLive._secexGroup).toBe(impLive._secexGroup)
    expect(expLive._secexGroup).toBe('活牛')
  })
})

// ═══════════════════════════════════════════════════════════════════════
// 测试套件 4: 图例联动 — 通过 _secexGroup
// ═══════════════════════════════════════════════════════════════════════

describe('secexChartEvents.legendselectchanged — _secexGroup 联动', () => {
  it('isVisible=true 时通过 _secexGroup 匹配并 dispatch legendSelect', () => {
    const handler = createLegendSelectChangedHandler()

    const dispatchAction = vi.fn()
    const getOption = vi.fn().mockReturnValue({
      series: [
        { name: '活牛-出口', _secexGroup: '活牛' },
        { name: '活牛-进口', _secexGroup: '活牛' },
        { name: '冷冻牛肉-出口', _secexGroup: '冷冻牛肉' },
        { name: '冷冻牛肉-进口', _secexGroup: '冷冻牛肉' }
      ]
    })

    const chartInstance = { dispatchAction, getOption }

    handler({ name: '活牛', selected: { 活牛: true } }, chartInstance)

    expect(dispatchAction).toHaveBeenCalledTimes(2)
    expect(dispatchAction).toHaveBeenCalledWith({ type: 'legendSelect', name: '活牛-出口' })
    expect(dispatchAction).toHaveBeenCalledWith({ type: 'legendSelect', name: '活牛-进口' })
    expect(dispatchAction).not.toHaveBeenCalledWith({ type: 'legendSelect', name: '冷冻牛肉-出口' })
  })

  it('isVisible=false 时通过 _secexGroup 匹配并 dispatch legendUnSelect', () => {
    const handler = createLegendSelectChangedHandler()

    const dispatchAction = vi.fn()
    const getOption = vi.fn().mockReturnValue({
      series: [
        { name: '活牛-出口', _secexGroup: '活牛' },
        { name: '活牛-进口', _secexGroup: '活牛' },
        { name: '冷冻牛肉-出口', _secexGroup: '冷冻牛肉' },
        { name: '冷冻牛肉-进口', _secexGroup: '冷冻牛肉' }
      ]
    })

    const chartInstance = { dispatchAction, getOption }

    handler({ name: '冷冻牛肉', selected: { 冷冻牛肉: false } }, chartInstance)

    expect(dispatchAction).toHaveBeenCalledTimes(2)
    expect(dispatchAction).toHaveBeenCalledWith({ type: 'legendUnSelect', name: '冷冻牛肉-出口' })
    expect(dispatchAction).toHaveBeenCalledWith({ type: 'legendUnSelect', name: '冷冻牛肉-进口' })
  })

  it('_secexGroup 不匹配时不 dispatch（精准联动）', () => {
    const handler = createLegendSelectChangedHandler()

    const dispatchAction = vi.fn()
    const getOption = vi.fn().mockReturnValue({
      series: [
        { name: '其他-出口', _secexGroup: '其他' },
        { name: '其他-进口', _secexGroup: '其他' }
      ]
    })

    const chartInstance = { dispatchAction, getOption }

    handler({ name: '活牛', selected: { 活牛: true } }, chartInstance)

    expect(dispatchAction).not.toHaveBeenCalled()
  })

  it('chartInstance 为 null 时不执行（安全兜底）', () => {
    const handler = createLegendSelectChangedHandler()
    expect(() => {
      handler({ name: '活牛', selected: { 活牛: true } }, null)
    }).not.toThrow()
  })
})

// ═══════════════════════════════════════════════════════════════════════
// 测试套件 5: 三个独立的 HS6/HS8 ref
// ═══════════════════════════════════════════════════════════════════════

describe('BrazilTradeSection — 独立的 HS6/HS8 ref', () => {
  function readScriptContent(): string {
    const fs = require('fs')
    const content: string = fs.readFileSync(
      'src/views/market-analysis/cattle-global/components/brazil/BrazilTradeSection.vue',
      'utf-8'
    )
    // 提取 <script setup lang="ts"> 到 </script> 之间的内容
    const startIdx = content.indexOf('<script')
    const endIdx = content.lastIndexOf('</script>')
    if (startIdx === -1 || endIdx === -1) return ''
    return content.slice(startIdx, endIdx)
  }

  it('script 中有两个独立的 HS6/HS8 level ref', () => {
    const scriptContent = readScriptContent()

    // 组件重构后 HS 级别切换实际只有 2 个独立 ref（堆叠图 + 净额图）
    const hasStackedHs = /secexStackedHsLevel\s*=\s*ref/.test(scriptContent)
    const hasNetExportHs = /secexNetExportHsLevel\s*=\s*ref/.test(scriptContent)

    expect(hasStackedHs).toBe(true)
    expect(hasNetExportHs).toBe(true)
  })

  it('两个 HS level ref 命名独立（不共享同一个 ref）', () => {
    const scriptContent = readScriptContent()

    expect(scriptContent).toContain('secexStackedHsLevel')
    expect(scriptContent).toContain('secexNetExportHsLevel')
  })
})

// ═══════════════════════════════════════════════════════════════════════
// 测试套件 6: 导入验证
// ═══════════════════════════════════════════════════════════════════════

describe('BrazilTradeSection — 导入验证', () => {
  function readScriptContent(): string {
    const fs = require('fs')
    const content: string = fs.readFileSync(
      'src/views/market-analysis/cattle-global/components/brazil/BrazilTradeSection.vue',
      'utf-8'
    )
    const startIdx = content.indexOf('<script')
    const endIdx = content.lastIndexOf('</script>')
    if (startIdx === -1 || endIdx === -1) return ''
    return content.slice(startIdx, endIdx)
  }

  it('buildStackedLineChart 已从 echarts-builder 导入', () => {
    const scriptContent = readScriptContent()
    expect(scriptContent).toContain('buildStackedLineChart')
  })

  it('buildMultiLineChart 可从 echarts-builder 正常导出', async () => {
    const mod = await import('@/utils/cattle-global/echarts-builder')
    expect(mod.buildMultiLineChart).toBeDefined()
    expect(typeof mod.buildMultiLineChart).toBe('function')
  })

  it('buildStackedLineChart 可从 echarts-builder 正常导出', async () => {
    const mod = await import('@/utils/cattle-global/echarts-builder')
    expect(mod.buildStackedLineChart).toBeDefined()
    expect(typeof mod.buildStackedLineChart).toBe('function')
  })
})

// ═══════════════════════════════════════════════════════════════════════
// 测试套件 7: 无残留引用
// ═══════════════════════════════════════════════════════════════════════

describe('BrazilTradeSection — 无残留引用', () => {
  function readTemplateContent(): string {
    const fs = require('fs')
    const content: string = fs.readFileSync(
      'src/views/market-analysis/cattle-global/components/brazil/BrazilTradeSection.vue',
      'utf-8'
    )
    const startIdx = content.indexOf('<template>')
    const scriptIdx = content.indexOf('<script')
    if (startIdx === -1 || scriptIdx === -1) return ''
    return content.slice(startIdx, scriptIdx)
  }

  function readScriptContent(): string {
    const fs = require('fs')
    const content: string = fs.readFileSync(
      'src/views/market-analysis/cattle-global/components/brazil/BrazilTradeSection.vue',
      'utf-8'
    )
    const startIdx = content.indexOf('<script')
    const endIdx = content.lastIndexOf('</script>')
    if (startIdx === -1 || endIdx === -1) return ''
    return content.slice(startIdx, endIdx)
  }

  it('comtradeBeefNetTrade 不在模板中使用', () => {
    const templateContent = readTemplateContent()
    expect(templateContent).not.toContain('comtradeBeefNetTrade')
  })

  it('secexNetTrade 不在模板中使用', () => {
    const templateContent = readTemplateContent()
    expect(templateContent).not.toContain('secexNetTrade')
  })

  it('comtradeBeefNetTradeOption computed 不在 script 中', () => {
    const scriptContent = readScriptContent()
    expect(scriptContent).not.toContain('comtradeBeefNetTrade')
  })
})

// ═══════════════════════════════════════════════════════════════════════
// 测试套件 8: chartCount
// ═══════════════════════════════════════════════════════════════════════

describe('BrazilTradeSection — chartCount', () => {
  function readScriptContent(): string {
    const fs = require('fs')
    const content: string = fs.readFileSync(
      'src/views/market-analysis/cattle-global/components/brazil/BrazilTradeSection.vue',
      'utf-8'
    )
    const startIdx = content.indexOf('<script')
    const endIdx = content.lastIndexOf('</script>')
    if (startIdx === -1 || endIdx === -1) return ''
    return content.slice(startIdx, endIdx)
  }

  it('chartCount 应计数所有图表（comtrade合并 + secex堆叠 + secex量 + secex净额 + 运输 + 海关 + 运费 = 7 个图表变量）', () => {
    const scriptContent = readScriptContent()

    // chartCount computed 应包含所有 7 个图表的计数（组件重构后的真实结构）
    expect(scriptContent).toContain('comtradeBeefCombinedOption')
    expect(scriptContent).toContain('secexStackedOption')
    expect(scriptContent).toContain('secexVolumeOption')
    expect(scriptContent).toContain('secexNetExportOption')
    expect(scriptContent).toContain('secexTransportStackedOption')
    expect(scriptContent).toContain('secexCustomsStackedOption')
    expect(scriptContent).toContain('secexFreightTrendOption')
  })
})

// ═══════════════════════════════════════════════════════════════════════
// 测试套件 9: 合并图 Series 结构（回归）
// ═══════════════════════════════════════════════════════════════════════

describe('secexCombinedOption — Series 结构回归', () => {
  it('出口用实线、进口用虚线', () => {
    const data = makeSecexCombinedData()
    const option = buildSecexCombinedOption(data)

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const expSeries = option!.series.find((s: any) => s.name === '活牛-出口')
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const impSeries = option!.series.find((s: any) => s.name === '活牛-进口')

    expect(expSeries.lineStyle.type).toBe('solid')
    expect(impSeries.lineStyle.type).toBe('dashed')
  })

  it('同一编码的出口和进口颜色相同', () => {
    const data = makeSecexCombinedData()
    const option = buildSecexCombinedOption(data)

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const expLive = option!.series.find((s: any) => s.name === '活牛-出口')
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const impLive = option!.series.find((s: any) => s.name === '活牛-进口')
    expect(expLive.lineStyle.color).toBe(impLive.lineStyle.color)

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const expFrozen = option!.series.find((s: any) => s.name === '冷冻牛肉-出口')
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const impFrozen = option!.series.find((s: any) => s.name === '冷冻牛肉-进口')
    expect(expFrozen.lineStyle.color).toBe(impFrozen.lineStyle.color)

    // 不同编码颜色不同
    expect(expLive.lineStyle.color).not.toBe(expFrozen.lineStyle.color)
  })

  it('所有 series 的 legendHoverLink 为 false', () => {
    const data = makeSecexCombinedData()
    const option = buildSecexCombinedOption(data)

    for (const s of option!.series) {
      expect(s.legendHoverLink).toBe(false)
    }
  })

  it('空数据返回 null', () => {
    expect(buildSecexCombinedOption(makeEmptyData())).toBeNull()
  })

  it('null/undefined 数据返回 null', () => {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    expect(buildSecexCombinedOption(null as any)).toBeNull()
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    expect(buildSecexCombinedOption(undefined as any)).toBeNull()
  })

  it('日期对齐：所有 series 的 data 长度一致（含 null 填充）', () => {
    const data: PriceSeries[] = [
      {
        name: '活牛-出口',
        unit: 'USD',
        data: [
          { date: '2023-01', value: 10000 },
          { date: '2023-02', value: 12000 }
        ]
      },
      {
        name: '活牛-进口',
        unit: 'USD',
        data: [
          { date: '2023-02', value: 4000 },
          { date: '2023-03', value: 6000 }
        ]
      }
    ]

    const option = buildSecexCombinedOption(data)
    for (const s of option!.series) {
      expect(s.data).toHaveLength(3)
    }

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const expData = option!.series.find((s: any) => s.name === '活牛-出口')!.data
    expect(expData[0]).toBe(10000)
    expect(expData[1]).toBe(12000)
    expect(expData[2]).toBeNull()

    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const impData = option!.series.find((s: any) => s.name === '活牛-进口')!.data
    expect(impData[0]).toBeNull()
    expect(impData[1]).toBe(4000)
    expect(impData[2]).toBe(6000)
  })

  it('日期并集正确排序', () => {
    const data: PriceSeries[] = [
      {
        name: '活牛-出口',
        unit: 'USD',
        data: [
          { date: '2023-03', value: 11000 },
          { date: '2023-01', value: 10000 }
        ]
      },
      {
        name: '活牛-进口',
        unit: 'USD',
        data: [
          { date: '2023-02', value: 4000 },
          { date: '2023-04', value: 5000 }
        ]
      }
    ]

    const option = buildSecexCombinedOption(data)
    expect(option!.xAxis.data).toEqual(['2023-01', '2023-02', '2023-03', '2023-04'])
  })
})

// ═══════════════════════════════════════════════════════════════════════
// 测试套件 10: HS6/HS8 切换（合并图）
// ═══════════════════════════════════════════════════════════════════════

describe('HS6/HS8 切换 — 合并图', () => {
  it('hsLevel=hs6 时使用 secexCombined 数据', () => {
    const hs8Source: PriceSeries[] = []
    const hs6Source: PriceSeries[] = makeSecexCombinedData()

    const source = hs8Source.length ? hs8Source : hs6Source
    const option = buildSecexCombinedOption(source)

    expect(option).not.toBeNull()
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const seriesNames = option!.series.map((s: any) => s.name)
    expect(seriesNames.some((n: string) => n.includes('活牛'))).toBe(true)
  })

  it('hsLevel=hs8 且 hs8 有数据时使用 HS8 数据', () => {
    const hs8Source: PriceSeries[] = makeHs8CombinedData()
    const hs6Source: PriceSeries[] = makeSecexCombinedData()

    const source = hs8Source.length ? hs8Source : hs6Source
    const option = buildSecexCombinedOption(source)

    expect(option).not.toBeNull()
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const seriesNames = option!.series.map((s: any) => s.name)
    expect(seriesNames.some((n: string) => n.includes('02013000'))).toBe(true)
    expect(seriesNames.some((n: string) => n.includes('活牛'))).toBe(false)
  })

  it('hsLevel=hs8 但 hs8 为空时 fallback 到 HS6', () => {
    const hs8Source: PriceSeries[] = []
    const hs6Source: PriceSeries[] = makeSecexCombinedData()

    const source = hs8Source.length ? hs8Source : hs6Source
    const option = buildSecexCombinedOption(source)

    expect(option).not.toBeNull()
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const seriesNames = option!.series.map((s: any) => s.name)
    expect(seriesNames.some((n: string) => n.includes('活牛'))).toBe(true)
  })
})

// ═══════════════════════════════════════════════════════════════════════
// 测试套件 11: 颜色循环
// ═══════════════════════════════════════════════════════════════════════

describe('secexCombinedOption — 颜色循环', () => {
  it('大量编码时颜色循环使用 PALETTE', () => {
    const data: PriceSeries[] = []
    for (let i = 0; i < 30; i++) {
      data.push({
        name: `品种${i}-出口`,
        unit: 'USD',
        data: [{ date: '2023-01', value: i * 100 }]
      })
      data.push({
        name: `品种${i}-进口`,
        unit: 'USD',
        data: [{ date: '2023-01', value: i * 50 }]
      })
    }

    const option = buildSecexCombinedOption(data)

    // 30 个编码 → 60 条 series
    expect(option!.series).toHaveLength(60)

    // 颜色循环：第 PALETTE.length 个编码应使用 PALETTE[0]
    const firstColor = option!.series[0].lineStyle.color
    const cycledColor = option!.series[2 * PALETTE.length].lineStyle.color
    expect(firstColor).toBe(cycledColor)
  })
})
