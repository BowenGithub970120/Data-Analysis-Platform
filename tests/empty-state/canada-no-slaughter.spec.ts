/**
 * 加拿大屠宰字段 null 占位 → CountryEmptyState db-missing 变体
 *
 * CountryAggregatedData.midstream.slaughter 在加拿大 case = null
 * （无 statcan_slaughter 表，缺漏指标）
 */
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import CountryEmptyState from '@views/market-analysis/cattle-global/components/empty/CountryEmptyState.vue'
import { EMPTY_STATE_VARIANTS } from '@views/market-analysis/cattle-global/components/empty/empty-state-variants'

describe('Canada slaughter empty state', () => {
  it('renders db-missing variant with "指标待补" title', () => {
    const w = mount(CountryEmptyState, {
      props: {
        variant: 'db-missing',
        meta: { country: 'canada', section: 'midstream', field: 'slaughter' }
      }
    })
    expect(w.find('.mac-empty__title').text()).toBe(EMPTY_STATE_VARIANTS['db-missing'].title)
    expect(w.find('.mac-empty__desc').text()).toBe(EMPTY_STATE_VARIANTS['db-missing'].description)
    expect(w.attributes('data-variant')).toBe('db-missing')
  })
})
