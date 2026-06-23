/**
 * API mock/monitor.ts 测试
 * 该文件无外部依赖，所有函数均为纯函数
 */
import { describe, it, expect } from 'vitest'
import {
  generateHttpLatencyData,
  generateSlowRequestsData,
  generateCacheHitRateData,
  generateDbQueryDurationData,
  generateCircuitBreakerData,
  generateSystemResourceData,
  generateAllMonitorData,
  type HttpLatencyData,
  type SlowRequestData,
  type CacheHitRateData,
  type DbQueryDurationData,
  type CircuitBreakerState,
  type SystemResourceData
} from '@/api/mock/monitor'

describe('api/mock/monitor', () => {
  describe('generateHttpLatencyData', () => {
    it('should generate http latency data', () => {
      const data = generateHttpLatencyData()
      expect(Array.isArray(data)).toBe(true)
      expect(data.length).toBeGreaterThan(0)
    })

    it('each entry should have correct structure', () => {
      const data = generateHttpLatencyData()
      data.forEach((item) => {
        expect(item).toHaveProperty('endpoint')
        expect(item).toHaveProperty('method')
        expect(item).toHaveProperty('timestamp')
        expect(item).toHaveProperty('latency')
        expect(item).toHaveProperty('statusCode')
        expect(typeof item.endpoint).toBe('string')
        expect(typeof item.method).toBe('string')
        expect(typeof item.timestamp).toBe('number')
        expect(typeof item.latency).toBe('number')
        expect([200, 500]).toContain(item.statusCode)
      })
    })

    it('should include unique endpoints', () => {
      const data = generateHttpLatencyData()
      const endpoints = new Set(data.map((d) => d.endpoint))
      expect(endpoints.size).toBeGreaterThan(1)
    })

    it('should use http methods GET/POST/PUT/DELETE', () => {
      const data = generateHttpLatencyData()
      const methods = new Set(data.map((d) => d.method))
      expect(methods.has('GET')).toBe(true)
      expect(methods.has('POST')).toBe(true)
    })

    it('should generate timestamps in last 24 hours', () => {
      const data = generateHttpLatencyData()
      const now = Date.now()
      data.forEach((item) => {
        expect(item.timestamp).toBeLessThanOrEqual(now)
        expect(item.timestamp).toBeGreaterThanOrEqual(now - 25 * 3600000)
      })
    })
  })

  describe('generateSlowRequestsData', () => {
    it('should generate 10 entries', () => {
      const data = generateSlowRequestsData()
      expect(data).toHaveLength(10)
    })

    it('should be sorted by duration descending', () => {
      const data = generateSlowRequestsData()
      for (let i = 1; i < data.length; i++) {
        expect(data[i].duration).toBeLessThanOrEqual(data[i - 1].duration)
      }
    })

    it('each entry should have correct structure', () => {
      const data = generateSlowRequestsData()
      data.forEach((item) => {
        expect(item).toHaveProperty('endpoint')
        expect(item).toHaveProperty('method')
        expect(item).toHaveProperty('duration')
        expect(item).toHaveProperty('count')
        expect(item).toHaveProperty('severity')
        expect(['warn', 'error', 'critical']).toContain(item.severity)
        expect(item.duration).toBeGreaterThan(0)
        expect(item.count).toBeGreaterThan(0)
      })
    })

    it('severity should correspond to duration thresholds', () => {
      const data = generateSlowRequestsData()
      data.forEach((item) => {
        if (item.severity === 'critical') {
          expect(item.duration).toBeGreaterThan(10000)
        } else if (item.severity === 'error') {
          expect(item.duration).toBeGreaterThan(5000)
        } else {
          expect(item.duration).toBeGreaterThan(1000)
        }
      })
    })
  })

  describe('generateCacheHitRateData', () => {
    it('should generate 60 entries', () => {
      const data = generateCacheHitRateData()
      expect(data).toHaveLength(60)
    })

    it('each entry should have memory and redis hit rates between 0 and 1', () => {
      const data = generateCacheHitRateData()
      data.forEach((item) => {
        expect(item.timestamp).toBeGreaterThan(0)
        expect(item.memory).toBeGreaterThanOrEqual(0.75)
        expect(item.memory).toBeLessThanOrEqual(0.95)
        expect(item.redis).toBeGreaterThanOrEqual(0.85)
        expect(item.redis).toBeLessThanOrEqual(0.95)
      })
    })
  })

  describe('generateDbQueryDurationData', () => {
    it('should generate 8 buckets', () => {
      const data = generateDbQueryDurationData()
      expect(data).toHaveLength(8)
    })

    it('should have expected bucket labels', () => {
      const data = generateDbQueryDurationData()
      const buckets = data.map((d) => d.bucket)
      expect(buckets).toContain('<5ms')
      expect(buckets).toContain('>500ms')
    })

    it('each entry should have count and avgDuration', () => {
      const data = generateDbQueryDurationData()
      data.forEach((item) => {
        expect(item.count).toBeGreaterThan(0)
        expect(item.avgDuration).toBeGreaterThan(0)
      })
    })
  })

  describe('generateCircuitBreakerData', () => {
    it('should generate 5 entries', () => {
      const data = generateCircuitBreakerData()
      expect(data).toHaveLength(5)
    })

    it('each entry should have correct state', () => {
      const data = generateCircuitBreakerData()
      data.forEach((item) => {
        expect(['closed', 'open', 'half-open']).toContain(item.state)
        expect(item.name).toBeTruthy()
        expect(item.failureCount).toBeGreaterThanOrEqual(0)
        expect(item.successCount).toBeGreaterThan(0)
        expect(item.totalRequests).toBeGreaterThan(0)
      })
    })
  })

  describe('generateSystemResourceData', () => {
    it('should generate a single resource data object', () => {
      const data = generateSystemResourceData()
      expect(data).toHaveProperty('cpu')
      expect(data).toHaveProperty('memory')
      expect(data).toHaveProperty('disk')
      expect(data).toHaveProperty('networkIn')
      expect(data).toHaveProperty('networkOut')
    })

    it('resource values should be in valid ranges', () => {
      const data = generateSystemResourceData()
      expect(data.cpu).toBeGreaterThanOrEqual(35)
      expect(data.cpu).toBeLessThanOrEqual(65)
      expect(data.memory).toBeGreaterThanOrEqual(45)
      expect(data.memory).toBeLessThanOrEqual(70)
      expect(data.disk).toBeGreaterThanOrEqual(60)
      expect(data.disk).toBeLessThanOrEqual(75)
    })
  })

  describe('generateAllMonitorData', () => {
    it('should return all 6 data types', () => {
      const data = generateAllMonitorData()
      expect(data).toHaveProperty('httpLatency')
      expect(data).toHaveProperty('slowRequests')
      expect(data).toHaveProperty('cacheHitRate')
      expect(data).toHaveProperty('dbQueryDuration')
      expect(data).toHaveProperty('circuitBreaker')
      expect(data).toHaveProperty('systemResource')
    })

    it('each data type should be valid', () => {
      const data = generateAllMonitorData()
      expect(Array.isArray(data.httpLatency)).toBe(true)
      expect(Array.isArray(data.slowRequests)).toBe(true)
      expect(Array.isArray(data.cacheHitRate)).toBe(true)
      expect(Array.isArray(data.dbQueryDuration)).toBe(true)
      expect(Array.isArray(data.circuitBreaker)).toBe(true)
      expect(typeof data.systemResource).toBe('object')
    })
  })
})
