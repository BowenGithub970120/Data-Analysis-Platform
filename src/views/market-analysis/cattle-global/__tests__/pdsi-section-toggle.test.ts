/**
 * QA 回归验证：PasturePdsiSection / UsaPdsiSection 热力图/折线图切换冒烟测试
 *
 * 验证目标（对照 PRD）：
 *   1. 默认 viewMode = 'line'（不改变用户现有浏览行为）
 *   2. 切换到 heatmap 后渲染热力图卡片（heatmapOption 生效）
 *   3. 折线模式原有逻辑保留（州选择器存在 / loading-error-empty 三态完好）
 */
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import PasturePdsiSection from '../sections/pasture/PasturePdsiSection.vue'
import UsaPdsiSection from '../sections/us/UsaPdsiSection.vue'

// ── Stubs ──────────────────────────────────────────────────────────────
// ChartTableCard：stub 掉真实 ECharts 渲染，仅暴露 title + option 的 series 类型
const ChartTableCardStub = {
  name: 'ChartTableCard',
  props: ['title', 'option', 'meta', 'badge', 'height'],
  template: `
    <div class="chart-card-stub">
      <span class="card-title">{{ title }}</span>
      <span class="card-series-type">{{ option && option.series ? option.series[0].type : 'none' }}</span>
      <slot name="title-extra" />
      <slot />
    </div>
  `
}

// el-radio-group：模拟用户点击"热力图/折线图"切换
const ElRadioGroupStub = {
  name: 'ElRadioGroup',
  props: ['modelValue'],
  emits: ['update:modelValue', 'change'],
  template: `
    <div class="radio-group-stub">
      <button class="radio-option" data-mode="heatmap" @click="$emit('update:modelValue', 'heatmap')">热力图</button>
      <button class="radio-option" data-mode="line" @click="$emit('update:modelValue', 'line')">折线图</button>
    </div>
  `
}

const ElRadioButtonStub = { name: 'ElRadioButton', props: ['value'], template: '<span />' }
const ElSelectStub = {
  name: 'ElSelect',
  props: ['modelValue'],
  template: '<div class="el-select-stub"><slot /></div>'
}
const ElOptionStub = { name: 'ElOption', props: ['value', 'label'], template: '<span />' }
const ElSkeletonStub = { name: 'ElSkeleton', template: '<div class="el-skeleton-stub" />' }

const stubs = {
  ChartTableCard: ChartTableCardStub,
  'el-radio-group': ElRadioGroupStub,
  'el-radio-button': ElRadioButtonStub,
  'el-select': ElSelectStub,
  'el-option': ElOptionStub,
  'el-skeleton': ElSkeletonStub
}

/** 构造 15 州 × 3 个月的 PdsiStatePoint[]（牧区数据形状） */
function makePastureData() {
  const states = [
    'TX',
    'OK',
    'KS',
    'NE',
    'SD',
    'MO',
    'MT',
    'KY',
    'FL',
    'ND',
    'AR',
    'TN',
    'IA',
    'CO',
    'WY'
  ]
  const out: { date: string; stateCode: string; stateName: string; pdsi: number }[] = []
  for (const s of states) {
    for (const m of ['01', '02', '03']) {
      out.push({ date: `2023-${m}`, stateCode: s, stateName: s, pdsi: -1.2 })
    }
  }
  return out
}

/** 构造 15 州 × 3 个月的 {date,state,value}[]（美国 tab 数据形状） */
function makeUsaData() {
  const states = [
    'TX',
    'KS',
    'NE',
    'IA',
    'CO',
    'OK',
    'SD',
    'MO',
    'MT',
    'CA',
    'ND',
    'MN',
    'WI',
    'WY',
    'NM'
  ]
  const out: { date: string; state: string; value: number }[] = []
  for (const s of states) {
    for (const m of ['01', '02', '03']) {
      out.push({ date: `2023-${m}`, state: s, value: -0.8 })
    }
  }
  return out
}

describe('PasturePdsiSection — 切换冒烟', () => {
  it('默认 viewMode=line：渲染折线图卡片（含州选择器）', () => {
    const wrapper = mount(PasturePdsiSection, {
      props: { data: makePastureData() },
      global: { stubs }
    })
    const titles = wrapper.findAll('.card-title').map((n) => n.text())
    expect(titles.some((t) => t.includes('PDSI 干旱指数'))).toBe(true)
    expect(wrapper.find('.el-select-stub').exists()).toBe(true) // 州选择器保留
    expect(wrapper.find('.card-series-type').text()).toBe('line')
  })

  it('切换到热力图：渲染热力图卡片（heatmap series）', async () => {
    const wrapper = mount(PasturePdsiSection, {
      props: { data: makePastureData() },
      global: { stubs }
    })
    await wrapper.find('.radio-option[data-mode="heatmap"]').trigger('click')
    const title = wrapper.find('.card-title').text()
    expect(title).toContain('热力图')
    expect(wrapper.find('.card-series-type').text()).toBe('heatmap')
  })

  it('空数据：显示空态，无卡片', () => {
    const wrapper = mount(PasturePdsiSection, {
      props: { data: [] },
      global: { stubs }
    })
    expect(wrapper.find('.section-empty').exists()).toBe(true)
    expect(wrapper.find('.chart-card-stub').exists()).toBe(false)
  })
})

describe('UsaPdsiSection — 切换冒烟', () => {
  it('loading 态完好', () => {
    const wrapper = mount(UsaPdsiSection, {
      props: { data: [], loading: true, error: null, open: true },
      global: { stubs }
    })
    expect(wrapper.find('.section-loading').exists()).toBe(true)
  })

  it('error 态完好', () => {
    const wrapper = mount(UsaPdsiSection, {
      props: { data: [], loading: false, error: '网络错误', open: true },
      global: { stubs }
    })
    expect(wrapper.find('.section-error').exists()).toBe(true)
    expect(wrapper.text()).toContain('网络错误')
  })

  it('空数据：显示空态', () => {
    const wrapper = mount(UsaPdsiSection, {
      props: { data: [], loading: false, error: null, open: true },
      global: { stubs }
    })
    expect(wrapper.find('.section-empty').exists()).toBe(true)
  })

  it('默认 viewMode=line：渲染折线图卡片', () => {
    const wrapper = mount(UsaPdsiSection, {
      props: { data: makeUsaData(), loading: false, error: null, open: true },
      global: { stubs }
    })
    expect(wrapper.find('.card-title').text()).toContain('美国主要畜牧州')
    expect(wrapper.find('.card-series-type').text()).toBe('line')
  })

  it('切换到热力图：渲染热力图卡片（heatmap series，15 州×12 月=180 格）', async () => {
    const wrapper = mount(UsaPdsiSection, {
      props: { data: makeUsaData(), loading: false, error: null, open: true },
      global: { stubs }
    })
    await wrapper.find('.radio-option[data-mode="heatmap"]').trigger('click')
    const title = wrapper.find('.card-title').text()
    expect(title).toContain('热力图')
    expect(wrapper.find('.card-series-type').text()).toBe('heatmap')
    // 通过真实 heatmapOption 校验数据格数（组件内部 computed 已生效）
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- 动态边界：运行时结构未知（ADR-003 动态边界分类）
    const option = (wrapper.vm as any).heatmapOption
    expect(option).not.toBeNull()
    expect(option.series[0].data).toHaveLength(15 * 12)
  })
})
