/**
 * API 路径配置测试 — 验证 API_PREFIX 和 API_CONFIG
 */
import { describe, it, expect } from 'vitest'
import { API_PREFIX } from '@/config/app.config'
import { API_CONFIG, API_PATHS, PROXY_PATHS } from '@/config/api.config'

describe('config/app.config - API_PREFIX', () => {
  it('should export API_PREFIX with at least 18 entries', () => {
    const keys = Object.keys(API_PREFIX)
    expect(keys.length).toBeGreaterThanOrEqual(18)
  })

  it('should have BACKTRADER prefix', () => {
    expect(API_PREFIX.BACKTRADER).toBe('/api/v1/backtrader')
  })

  it('should have FACTOR prefix', () => {
    expect(API_PREFIX.FACTOR).toBe('/api/v1/factor')
  })

  it('should have STRATEGY prefix', () => {
    expect(API_PREFIX.STRATEGY).toBe('/api/v1/strategy')
  })

  it('should have PAPER_TRADE prefix', () => {
    expect(API_PREFIX.PAPER_TRADE).toBe('/api/v1/paper')
  })

  it('should have PERFORMANCE prefix', () => {
    expect(API_PREFIX.PERFORMANCE).toBe('/api/v1/performance')
  })

  it('should have MARKET_DATA prefix', () => {
    expect(API_PREFIX.MARKET_DATA).toBe('/api/v1/market-data')
  })

  it('should have MONITOR prefix', () => {
    expect(API_PREFIX.MONITOR).toBe('/api/v1/monitor')
  })

  it('should have GATEWAY prefix', () => {
    expect(API_PREFIX.GATEWAY).toBe('/api/v1/gateway')
  })

  it('should have EASYXT prefix', () => {
    expect(API_PREFIX.EASYXT).toBe('/api/v1/easyxt')
  })

  it('should have all prefixes start with /api/', () => {
    for (const [key, value] of Object.entries(API_PREFIX)) {
      expect(value, `${key} should start with /api/`).toMatch(/^\/api\//)
    }
  })

  it('should have all prefixes contain /v1/', () => {
    for (const [key, value] of Object.entries(API_PREFIX)) {
      expect(value, `${key} should contain /v1/`).toContain('/v1/')
    }
  })

  it('should have unique prefix values', () => {
    const values = Object.values(API_PREFIX)
    expect(new Set(values).size).toBe(values.length)
  })
})

describe('config/api.config - API_CONFIG', () => {
  it('should have version as v1', () => {
    expect(API_CONFIG.version).toBe('v1')
  })

  it('should compute base correctly', () => {
    expect(API_CONFIG.base).toBe('/api/v1')
  })
})

describe('config/api.config - API_PATHS', () => {
  it('should compute base from API_CONFIG', () => {
    expect(API_PATHS.base).toBe('/api/v1')
  })

  it('should detect proxy paths correctly', () => {
    expect(API_PATHS.shouldUseProxy('/api/v1/factor')).toBe(true)
    expect(API_PATHS.shouldUseProxy('/api/crawler')).toBe(true)
    expect(API_PATHS.shouldUseProxy('/api/backtrader')).toBe(true)
    expect(API_PATHS.shouldUseProxy('/other/path')).toBe(false)
    expect(API_PATHS.shouldUseProxy('/ap')).toBe(false)
  })

  it('should detect proxy path with leading slash', () => {
    expect(API_PATHS.shouldUseProxy('/api/v1/monitor')).toBe(true)
  })

  it('should build URL correctly', () => {
    expect(API_PATHS.buildUrl('/factor/analyze')).toBe('/api/v1/factor/analyze')
  })

  it('should build URL with query-like path', () => {
    expect(API_PATHS.buildUrl('/strategy/list')).toBe('/api/v1/strategy/list')
  })
})

describe('config/api.config - PROXY_PATHS', () => {
  it('should contain /api as the proxy path', () => {
    expect(PROXY_PATHS).toContain('/api')
  })

  it('should be readonly tuple', () => {
    expect(Array.isArray(PROXY_PATHS)).toBe(true)
  })
})
