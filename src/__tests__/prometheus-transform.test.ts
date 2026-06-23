/**
 * prometheus.ts transform* 函数测试
 * mock @/utils/http/api-base 以绕过顶层 createApi 调用
 */
import { describe, it, expect, vi } from 'vitest'

vi.mock('@/utils/http/api-base', () => ({
  createApi: () => ({ get: vi.fn() })
}))

import {
  transformHttpLatency,
  transformSlowRequests,
  transformCacheHitRate,
  transformDbQueryDuration,
  transformCircuitBreaker,
  transformSystemResource,
  type HttpLatencyPoint,
  type DbQueryDurationPoint,
  type CircuitBreakerState as PromCircuitBreaker,
  type SystemResourceData as PromSysResource
} from '@/api/monitor/prometheus'

describe('api/monitor/prometheus transform*', () => {
  describe('transformHttpLatency', () => {
    it('should convert status_code to statusCode', () => {
      const input: HttpLatencyPoint[] = [
        { endpoint: '/api/test', method: 'GET', timestamp: 1e12, latency: 50, status_code: 200 }
      ]
      expect(transformHttpLatency(input)).toEqual([
        {
          endpoint: '/api/test',
          method: 'GET',
          timestamp: 1e12,
          latency: 50,
          statusCode: 200
        }
      ])
    })

    it('should handle empty array', () => {
      expect(transformHttpLatency([])).toEqual([])
    })
  })

  describe('transformSlowRequests', () => {
    it('should return data unchanged', () => {
      const input = [
        { endpoint: '/a', method: 'POST', duration: 1, count: 1, severity: 'warn' as const }
      ]
      expect(transformSlowRequests(input)).toEqual(input)
    })

    it('should handle empty array', () => {
      expect(transformSlowRequests([])).toEqual([])
    })
  })

  describe('transformCacheHitRate', () => {
    it('should return data unchanged', () => {
      const input = [{ timestamp: 1, memory: 0.8, redis: 0.9 }]
      expect(transformCacheHitRate(input)).toEqual(input)
    })
  })

  describe('transformDbQueryDuration', () => {
    it('should convert avg_duration to avgDuration', () => {
      expect(
        transformDbQueryDuration([{ bucket: '5-10ms', count: 100, avg_duration: 7.5 }])
      ).toEqual([{ bucket: '5-10ms', count: 100, avgDuration: 7.5 }])
    })
  })

  describe('transformCircuitBreaker', () => {
    it('should convert snake_case fields to camelCase', () => {
      const input: PromCircuitBreaker[] = [
        {
          name: 'API',
          state: 'closed',
          failure_count: 2,
          success_count: 50,
          last_failure_time: 1e12,
          total_requests: 52
        }
      ]
      expect(transformCircuitBreaker(input)).toEqual([
        {
          name: 'API',
          state: 'closed',
          failureCount: 2,
          successCount: 50,
          lastFailureTime: 1e12,
          totalRequests: 52
        }
      ])
    })

    it('should handle null last_failure_time → undefined', () => {
      const input: PromCircuitBreaker[] = [
        {
          name: 'X',
          state: 'open',
          failure_count: 0,
          success_count: 0,
          last_failure_time: null,
          total_requests: 0
        }
      ]
      expect(transformCircuitBreaker(input)[0].lastFailureTime).toBeUndefined()
    })
  })

  describe('transformSystemResource', () => {
    it('should convert network_in/out + drop suffix', () => {
      expect(
        transformSystemResource({
          cpu: 25,
          memory: 60,
          disk: 45,
          network_in: 100,
          network_out: 50
        })
      ).toEqual({ cpu: 25, memory: 60, disk: 45, networkIn: 100, networkOut: 50 })
    })
  })
})
