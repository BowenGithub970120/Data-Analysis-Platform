/**
 * sankey.ts — 贸易流向桑基图公共构建函数
 *
 * 供 ComtradeSection（UN COMTRADE）与 FAS 牛肉贸易流向（FAS GATS）共用。
 * 逻辑迁移自 ComtradeSection.vue 原 chartOption 实现：
 *   1. 过滤脏数据（自环、Partner-XXX 编码）
 *   2. 双向边只保留主指标更大的方向
 *   3. Kahn 拓扑排序打破所有环（桑基图要求 DAG）
 *   4. Top N 截断（默认 35 条边）
 *   5. 节点构建（reporter 蓝 / partner-only 绿）
 *
 * 连线权重可切换：weightBy = 'usd'（金额）| 'kg'（数量/吨数），
 * 切换后连线粗细、Top N 排序、tooltip 数值均跟随主指标。
 */

import type { EChartsCoreOption } from 'echarts/core'

/** 桑基图数据点（reporter/partner/value_usd 即可，年份筛选在调用方完成） */
export interface TradeFlowLike {
  reporter: string
  partner: string
  value_usd: number
  /** 数量（kg） */
  netweight_kg?: number
}

/** 连线权重指标 */
export type SankeyWeightBy = 'usd' | 'kg'

/** 聚合后的边：金额(USD) + 吨数(kg) 双维度并存 */
interface FlowEdge {
  usd: number
  kg: number
}

/**
 * 构建贸易流向桑基图 ECharts option。
 *
 * @param points 已按年份过滤的贸易流数据点
 * @param opts.maxEdges 最多保留的边数（默认 35）
 * @param opts.weightBy 连线主指标：'usd'（金额，默认）| 'kg'（数量）
 */
export function buildTradeSankeyOption(
  points: TradeFlowLike[],
  opts?: { maxEdges?: number; weightBy?: SankeyWeightBy }
): EChartsCoreOption {
  const MAX_EDGES = opts?.maxEdges ?? 35
  const weightBy: SankeyWeightBy = opts?.weightBy ?? 'usd'

  if (!points || points.length === 0) {
    return {} as EChartsCoreOption
  }

  // ── 第一步：聚合 + 过滤脏数据（金额 + 吨数同步累加）──
  const rawMap = new Map<string, FlowEdge>()
  for (const point of points) {
    const reporter = (point.reporter ?? '').trim()
    const partner = (point.partner ?? '').trim()
    if (!reporter || !partner) continue
    if (reporter === partner) continue // 过滤自环

    // 过滤 Partner-XXX 编码（数据质量问题：未映射的国家代码）
    if (reporter.startsWith('Partner-') || partner.startsWith('Partner-')) continue

    const key = `${reporter}→${partner}`
    const prev = rawMap.get(key)
    rawMap.set(key, {
      usd: (prev?.usd ?? 0) + (Number(point.value_usd) || 0),
      kg: (prev?.kg ?? 0) + (Number(point.netweight_kg) || 0)
    })
  }

  /** 取主指标 */
  const primaryOf = (e: FlowEdge) => (weightBy === 'usd' ? e.usd : e.kg)

  // ── 第二步：去双向边 — 对每对双向边只保留主指标更大的方向 ──
  const processed = new Set<string>()
  const deduped = new Map<string, FlowEdge>()

  for (const [key, edge] of rawMap) {
    const [src, tgt] = key.split('→')
    const reverseKey = `${tgt}→${src}`
    const pairKey = [src, tgt].sort().join('↔')

    if (processed.has(pairKey)) continue

    const reverseEdge = rawMap.get(reverseKey)
    if (reverseEdge && primaryOf(reverseEdge) > 0) {
      // 双向边：保留主指标更大的方向
      processed.add(pairKey)
      if (primaryOf(edge) >= primaryOf(reverseEdge)) {
        deduped.set(key, edge)
      } else {
        deduped.set(reverseKey, reverseEdge)
      }
    } else {
      // 单向边：直接保留
      deduped.set(key, edge)
    }
  }

  // ── 第三步：Kahn 拓扑排序打破所有环 ──
  function breakAllCycles(edges: Map<string, FlowEdge>): Map<string, FlowEdge> {
    const result = new Map(edges)
    let hasCycle = true
    let safety = 0

    while (hasCycle && safety < 100) {
      safety++
      const adj = new Map<string, { tgt: string; key: string; value: number }[]>()
      const inDegree = new Map<string, number>()

      for (const [key, edge] of result) {
        const [src, tgt] = key.split('→')
        if (!adj.has(src)) adj.set(src, [])
        adj.get(src)!.push({ tgt, key, value: primaryOf(edge) })
        inDegree.set(tgt, (inDegree.get(tgt) ?? 0) + 1)
        if (!inDegree.has(src)) inDegree.set(src, 0)
      }

      const queue: string[] = []
      for (const [node, deg] of inDegree) {
        if (deg === 0) queue.push(node)
      }

      let removed = 0
      while (queue.length > 0) {
        const node = queue.shift()!
        removed++
        for (const edge of adj.get(node) || []) {
          const newDeg = (inDegree.get(edge.tgt) ?? 0) - 1
          inDegree.set(edge.tgt, newDeg)
          if (newDeg === 0) queue.push(edge.tgt)
        }
      }

      if (removed === inDegree.size) {
        hasCycle = false
        break
      }

      const cycleEdges: { key: string; value: number }[] = []
      for (const [node, deg] of inDegree) {
        if (deg === 0) continue
        for (const edge of adj.get(node) || []) {
          if ((inDegree.get(edge.tgt) ?? 0) > 0) {
            cycleEdges.push(edge)
          }
        }
      }

      if (cycleEdges.length === 0) break

      cycleEdges.sort((a, b) => a.value - b.value)
      result.delete(cycleEdges[0].key)
    }

    return result
  }

  let acyclicEdges = breakAllCycles(deduped)

  if (acyclicEdges.size === 0) return {} as EChartsCoreOption

  // ── 第四步：Top N 截断（按主指标，只保留最大的 N 条边）──
  if (acyclicEdges.size > MAX_EDGES) {
    const sorted = Array.from(acyclicEdges.entries()).sort(
      (a, b) => primaryOf(b[1]) - primaryOf(a[1])
    )
    acyclicEdges = new Map(sorted.slice(0, MAX_EDGES))
    // Top N 截断可能重新引入环，再做一次破环
    acyclicEdges = breakAllCycles(acyclicEdges)
  }

  // ── 第五步：构建节点和链接 ──
  const reporterSet = new Set<string>()
  const partnerSet = new Set<string>()

  for (const key of acyclicEdges.keys()) {
    const [src, tgt] = key.split('→')
    reporterSet.add(src)
    partnerSet.add(tgt)
  }

  const reporters = Array.from(reporterSet).sort()
  const partnersOnly = Array.from(partnerSet)
    .filter((p) => !reporterSet.has(p))
    .sort()
  const nodes = [
    ...reporters.map((name) => ({ name, itemStyle: { color: '#3b82f6' } })),
    ...partnersOnly.map((name) => ({ name, itemStyle: { color: '#10b981' } }))
  ]

  const links = Array.from(acyclicEdges.entries()).map(([key, edge]) => {
    const [source, target] = key.split('→')
    return {
      source,
      target,
      value: Math.round(primaryOf(edge)), // 连线粗细 + tooltip 主数值 = 主指标
      usd: Math.round(edge.usd),
      kg: Math.round(edge.kg)
    }
  })

  // ── 第六步：按主指标降序排列 links（大额连线渲染在底层，视觉更清晰）──
  links.sort((a, b) => b.value - a.value)

  return {
    tooltip: {
      trigger: 'item',
      triggerOn: 'mousemove',
      backgroundColor: 'var(--default-box-color, #fff)',
      borderColor: 'var(--art-gray-300, #e6eaeb)',
      textStyle: { color: 'var(--text-primary, #323251)', fontSize: 12 },
      // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
      formatter: (params: any) => {
        if (params.dataType === 'edge') {
          const usd = Number(params.data.usd)
          const kg = Number(params.data.kg)
          let html = `<b>${params.data.source}</b> → <b>${params.data.target}</b>`
          if (weightBy === 'usd') {
            html += `<br/>贸易额: ${usd.toLocaleString()} 美元`
          } else {
            html += `<br/>数量: ${kg.toLocaleString()} kg (${(kg / 1e6).toFixed(2)} 千吨)`
          }
          return html
        }
        return `${params.name}`
      }
    },
    series: [
      {
        type: 'sankey',
        layout: 'none',
        emphasis: { focus: 'adjacency' },
        nodeAlign: 'left',
        layoutIterations: 0,
        data: nodes,
        links,
        label: {
          show: true,
          position: 'right',
          color: 'var(--text-primary, #323251)',
          fontSize: 11
        },
        lineStyle: {
          color: 'gradient',
          curveness: 0.5,
          opacity: 0.25
        }
      }
    ]
  } as EChartsCoreOption
}
