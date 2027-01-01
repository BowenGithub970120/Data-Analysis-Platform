/**
 * 美国 B15 周度表 0 行 → insufficient-data 变体
 * 字段路径：data.midstream.production.weekly = []（usda_weekly_meat_production 仅 1 行）
 */
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import CountryEmptyState from '@views/market-analysis/cattle-global/components/empty/CountryEmptyState.vue'
import { EMPTY_STATE_VARIANTS } from '@views/market-analysis/cattle-global/components/empty/empty-state-variants'

describe('USA B15 weekly empty state', () => {
  it('renders insufficient-data variant for zero-row table', () => {
    const w = mount(CountryEmptyState, {
      props: {
        variant: 'insufficient-data',
        meta: { country: 'usa', section: 'midstream', field: 'production.weekly' }
      }
    })
    expect(w.find('.mac-empty__title').text()).toBe(EMPTY_STATE_VARIANTS['insufficient-data'].title)
    expect(w.find('.mac-empty__desc').text()).toBe(
      EMPTY_STATE_VARIANTS['insufficient-data'].description
    )
  })
})
