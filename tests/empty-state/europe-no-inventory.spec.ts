/**
 * 欧盟存栏字段 null 占位 → CountryEmptyState db-missing 变体
 * 字段路径：data.midstream.inventory（euro_cattle_herds 已移除）
 */
import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import CountryEmptyState from '@views/market-analysis/cattle-global/components/empty/CountryEmptyState.vue'
import { EMPTY_STATE_VARIANTS } from '@views/market-analysis/cattle-global/components/empty/empty-state-variants'

describe('Europe inventory empty state', () => {
  it('renders db-missing variant for inventory', () => {
    const w = mount(CountryEmptyState, {
      props: { variant: 'db-missing', meta: { country: 'europe', section: 'midstream', field: 'inventory' } }
    })
    expect(w.find('.mac-empty__title').text()).toBe(EMPTY_STATE_VARIANTS['db-missing'].title)
  })
})
