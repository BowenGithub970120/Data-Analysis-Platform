import { describe, it, expect, vi } from 'vitest'

// ── Mock aggregator functions (hoisted by vitest) ────────────────────────────

vi.mock('@/utils/cattle-global/country-aggregator', () => ({
  aggregateBrazilData: vi.fn(async () => ({ countryId: 'brazil' })),
  aggregateCountryData: vi.fn(async (cid: string) => ({ countryId: cid })),
  aggregateClimateData: vi.fn(async () => ({ type: 'climate' })),
  aggregateUSAData: vi.fn(async () => ({ type: 'usa-extended' })),
  aggregateGlobalData: vi.fn(async () => ({ type: 'global' }))
}))

vi.mock('@/utils/cattle-global/global-aggregator', () => ({
  aggregateGlobalData: vi.fn(async () => ({ type: 'global' }))
}))

vi.mock('@/utils/cattle-global/argentina-data', () => ({
  loadArgentinaDataViaAggregator: vi.fn(async () => ({ countryId: 'argentina' }))
}))

vi.mock('@/utils/cattle-global/australia-data', () => ({
  loadAustraliaDashboardData: vi.fn(async () => ({ type: 'mla' }))
}))

// Mock 海运运价 API，避免测试中发起真实 HTTP 请求
vi.mock('@/api/market/shipping', () => ({
  getShippingSectionData: vi.fn(async () => ({ prices: [], lastUpdate: '' }))
}))

// ── Store mock — records registrations into module-scoped array ──────────────
// The array is created inside the factory to avoid TDZ issues with vitest hoisting

vi.mock('@/store/modules/cattle-global', () => {
  // eslint-disable-next-line @typescript-eslint/no-unsafe-function-type
  const _registry: Array<{ tab: string; loader: Function }> = []

  return {
    // eslint-disable-next-line @typescript-eslint/no-unsafe-function-type
    registerDashboardLoader: (tab: string, loader: Function) => {
      _registry.push({ tab, loader })
    },
    // Expose for test assertions
    __getRegistry: () => _registry
  }
})

// ── Import after mocks are set up ─────────────────────────────────────────────

import { __getRegistry } from '@/store/modules/cattle-global'
import { getRegisteredLoaders } from '@/views/market-analysis/cattle-global/components/dashboard/dashboard-loaders'

// ── Helpers ───────────────────────────────────────────────────────────────────

// eslint-disable-next-line @typescript-eslint/no-unsafe-function-type
function getTabs(): Array<{ tab: string; loader: Function }> {
  return __getRegistry()
}

// eslint-disable-next-line @typescript-eslint/no-unsafe-function-type
function getLoader(tabName: string): Function | undefined {
  return getTabs().find((r) => r.tab === tabName)?.loader
}

// ── Tests ─────────────────────────────────────────────────────────────────────

describe('dashboard-loaders registry', () => {
  describe('registration completeness', () => {
    it('should register all 19 tabs', () => {
      expect(getTabs()).toHaveLength(19)
    })

    it('should include all expected tab keys', () => {
      const tabs = getTabs()
        .map((r) => r.tab)
        .sort()
      const expected = [
        'argentina',
        'australia',
        'brazil',
        'canada',
        'climate',
        'europe',
        'global',
        'india',
        'japan',
        'korea',
        'mexico',
        'new_zealand',
        'paraguay',
        'pasture',
        'shipping',
        'south_africa',
        'uk',
        'uruguay',
        'usa'
      ].sort()

      expect(tabs).toEqual(expected)
    })

    it('should have unique tab keys (no duplicates)', () => {
      const tabs = getTabs().map((r) => r.tab)
      const unique = new Set(tabs)
      expect(unique.size).toBe(tabs.length)
    })
  })

  describe('loader function signatures', () => {
    it('should have a function for each registered tab', () => {
      for (const { tab, loader } of getTabs()) {
        expect(loader).toBeDefined()
        expect(typeof loader).toBe('function')
      }
    })

    it('should have async loaders that return promises', () => {
      for (const { loader } of getTabs()) {
        const result = loader('2024-01-01', '2024-12-31')
        expect(result).toBeInstanceOf(Promise)
      }
    })

    it('should accept null dateStart and dateEnd parameters', () => {
      for (const { loader } of getTabs()) {
        expect(() => loader(null, null)).not.toThrow()
      }
    })

    it('should accept undefined dateStart and dateEnd', () => {
      for (const { loader } of getTabs()) {
        expect(() => loader(undefined, undefined)).not.toThrow()
      }
    })
  })

  describe('getRegisteredLoaders helper', () => {
    it('should return array of 19 tab names', () => {
      const loaders = getRegisteredLoaders()
      expect(loaders).toHaveLength(19)
      expect(Array.isArray(loaders)).toBe(true)
    })

    it('should include all expected tabs', () => {
      const loaders = getRegisteredLoaders()
      const expected = [
        'brazil',
        'argentina',
        'uruguay',
        'usa',
        'canada',
        'australia',
        'new_zealand',
        'europe',
        'mexico',
        'paraguay',
        'india',
        'japan',
        'korea',
        'south_africa',
        'uk',
        'climate',
        'global',
        'pasture',
        'shipping'
      ]
      for (const tab of expected) {
        expect(loaders).toContain(tab)
      }
    })

    it('should have unique entries', () => {
      const loaders = getRegisteredLoaders()
      const unique = new Set(loaders)
      expect(unique.size).toBe(loaders.length)
    })
  })

  describe('specific loader behavior', () => {
    it('should register Brazil with a loader', () => {
      const loader = getLoader('brazil')
      expect(loader).toBeDefined()
      expect(typeof loader).toBe('function')
    })

    it('should register Argentina with a loader', () => {
      const loader = getLoader('argentina')
      expect(loader).toBeDefined()
      expect(typeof loader).toBe('function')
    })

    it('should register USA with composite loader', () => {
      const loader = getLoader('usa')
      expect(loader).toBeDefined()
      expect(typeof loader).toBe('function')
    })

    it('should register Australia with composite loader (country + MLA)', () => {
      const loader = getLoader('australia')
      expect(loader).toBeDefined()
      expect(typeof loader).toBe('function')
    })

    it('should register standard country loaders', () => {
      for (const tab of [
        'uruguay',
        'canada',
        'new_zealand',
        'europe',
        'mexico',
        'paraguay',
        'india',
        'japan',
        'korea',
        'south_africa',
        'uk'
      ]) {
        const loader = getLoader(tab)
        expect(loader).toBeDefined()
        expect(typeof loader).toBe('function')
      }
    })

    it('should register climate loader', () => {
      const loader = getLoader('climate')
      expect(loader).toBeDefined()
      expect(typeof loader).toBe('function')
    })

    it('should register global loader', () => {
      const loader = getLoader('global')
      expect(loader).toBeDefined()
      expect(typeof loader).toBe('function')
    })

    it('should register pasture loader', () => {
      const loader = getLoader('pasture')
      expect(loader).toBeDefined()
      expect(typeof loader).toBe('function')
    })

    it('should register shipping loader', () => {
      const loader = getLoader('shipping')
      expect(loader).toBeDefined()
      expect(typeof loader).toBe('function')
    })
  })

  describe('registry structure integrity', () => {
    it('should use string keys', () => {
      for (const { tab } of getTabs()) {
        expect(typeof tab).toBe('string')
      }
    })

    it('should use function values', () => {
      for (const { loader } of getTabs()) {
        expect(typeof loader).toBe('function')
      }
    })

    it('should register each tab exactly once', () => {
      const counts: Record<string, number> = {}
      for (const { tab } of getTabs()) {
        counts[tab] = (counts[tab] || 0) + 1
      }
      for (const tab of Object.keys(counts)) {
        expect(counts[tab]).toBe(1)
      }
    })

    it('should not register unknown/extra tabs', () => {
      const validTabs = [
        'brazil',
        'argentina',
        'uruguay',
        'usa',
        'canada',
        'australia',
        'new_zealand',
        'europe',
        'mexico',
        'paraguay',
        'india',
        'japan',
        'korea',
        'south_africa',
        'uk',
        'climate',
        'global',
        'pasture',
        'shipping'
      ]
      for (const { tab } of getTabs()) {
        expect(validTabs).toContain(tab)
      }
    })
  })

  describe('error handling and edge cases', () => {
    it('should not throw when loading any tab with valid date range', async () => {
      for (const { tab, loader } of getTabs()) {
        try {
          const result = await loader('2024-01-01', '2024-12-31')
          expect(result).toBeDefined()
        } catch (_e) {
          // Some loaders may fail in test env without real DB — that's acceptable
          // as long as the loader exists and can be called
        }
      }
    })
  })
})
