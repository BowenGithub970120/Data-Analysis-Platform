/**
 * 阿根廷屠宰段不存在（巴阿零改动）— 已用 ArgentinaDashboard 自实现，无 EmptyState
 * 字段路径：ArgentinaDashboard 不暴露 midstream.slaughter
 *
 * 用途：占位测试，确保巴阿零改动约束（不接通用段组件）
 */
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import ArgentinaDashboard from '@views/market-analysis/cattle-global/components/ArgentinaDashboard.vue'

describe('Argentina slaughter untouched (no midstream.slaughter key)', () => {
  it('ArgentinaDashboard still uses self-contained data load (no empty state)', () => {
    const w = mount(ArgentinaDashboard, { props: { countryId: 'argentina' } })
    // 不挂载通用 CountryEmptyState 即可
    expect(w.find('.country-empty-state').exists()).toBe(false)
  })
})
