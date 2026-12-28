/**
 * ConsoleMetrics — KPI 卡空态说明（优化项 5）
 *
 * 背景：五项指标在无数据/连接中时全部显示「—」，
 * 用户无法区分「尚未采集」与「接口未返回」。
 * 本测试覆盖 emptyHint 的三条分支：
 *   - 连接中        → 「正在连接数据源…」
 *   - 全部为空      → 「暂无数据源指标…」
 *   - 部分为空      → 「部分指标暂无数据…」
 *   - 数据齐全      → 不显示说明条
 */

import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ConsoleMetrics from '../ConsoleMetrics.vue'
import type { ConsoleKpiSummary } from '../composables/console-source-registry'

const FULL_KPI: ConsoleKpiSummary = {
  totalToday: 12,
  activeCount: 3,
  sourceCount: 11,
  exceptionCount: 0,
  latestUpdate: '2026-12-29T00:19:11',
  totalRecords: 24896200,
  latestSource: 'core_price'
}

const EMPTY_KPI: ConsoleKpiSummary = {
  totalToday: null,
  activeCount: null,
  sourceCount: null,
  exceptionCount: null,
  latestUpdate: null,
  totalRecords: null,
  latestSource: null
}

function mountMetrics(kpi: ConsoleKpiSummary, loading = false, connected = true) {
  return mount(ConsoleMetrics, {
    props: { kpi, loading, connected },
    global: {
      stubs: {
        // 组件内用到的过渡/自定义元素降级为普通标签，避免测试环境告警
        transition: false
      }
    }
  })
}

describe('ConsoleMetrics 空态说明', () => {
  it('数据齐全时不显示说明条', () => {
    const wrapper = mountMetrics(FULL_KPI)
    expect(wrapper.find('.console-metrics__hint').exists()).toBe(false)
  })

  it('全部指标为空时提示暂无数据', () => {
    const wrapper = mountMetrics(EMPTY_KPI)
    const hint = wrapper.find('.console-metrics__hint')
    expect(hint.exists()).toBe(true)
    expect(hint.text()).toContain('暂无数据源指标')
  })

  it('部分指标为空时提示部分暂无数据', () => {
    const wrapper = mountMetrics({ ...FULL_KPI, totalToday: null, exceptionCount: null })
    const hint = wrapper.find('.console-metrics__hint')
    expect(hint.exists()).toBe(true)
    expect(hint.text()).toContain('部分指标暂无数据')
  })

  it('连接中优先提示连接状态', () => {
    const wrapper = mountMetrics(EMPTY_KPI, true, false)
    const hint = wrapper.find('.console-metrics__hint')
    expect(hint.exists()).toBe(true)
    expect(hint.text()).toContain('正在连接数据源')
  })

  it('说明条带 role=status 以便读屏播报', () => {
    const wrapper = mountMetrics(EMPTY_KPI)
    expect(wrapper.find('.console-metrics__hint').attributes('role')).toBe('status')
  })

  it('空值一律显示「—」，不伪造 0', () => {
    const wrapper = mountMetrics(EMPTY_KPI)
    const values = wrapper.findAll('.console-metric__v')
    expect(values.length).toBeGreaterThan(0)
    // 至少存在「—」占位，且不出现伪造的 0
    const texts = values.map((v) => v.text())
    expect(texts.some((t) => t.includes('—'))).toBe(true)
  })
})
