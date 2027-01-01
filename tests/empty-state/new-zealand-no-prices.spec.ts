/**
 * 新西兰价格字段 null 占位 → CountryEmptyState db-missing 变体
 * 字段路径：data.downstream.prices（无 nz_prices 表）
 */
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import CountryEmptyState from '@views/market-analysis/cattle-global/components/empty/CountryEmptyState.vue'
import { EMPTY_STATE_VARIANTS } from '@views/market-analysis/cattle-global/components/empty/empty-state-variants'

describe('New Zealand prices empty state', () => {
  it('renders db-missing variant for prices', () => {
    const w = mount(CountryEmptyState, {
      props: {
        variant: 'db-missing',
        meta: { country: 'new_zealand', section: 'downstream', field: 'prices' }
      }
    })
    expect(w.find('.mac-empty__title').text()).toBe(EMPTY_STATE_VARIANTS['db-missing'].title)
  })
})
