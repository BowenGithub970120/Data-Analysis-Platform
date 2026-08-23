/**
 * 监控大盘 Mock 数据
 * 为前端开发提供模拟的监控指标数据
 */

// ─── 类型定义 ───────────────────────────────────────────────────────────────

export interface HttpLatencyData {
  endpoint: string
  method: string
  timestamp: number
  latency: number
  statusCode: number
}

export interface SlowRequestData {
  endpoint: string
  method: string
  duration: number
  count: number
  severity: 'warn' | 'error' | 'critical'
}

export interface CacheHitRateData {
  timestamp: number
  memory: number
  redis: number
}

export interface DbQueryDurationData {
  bucket: string
  count: number
  avgDuration: number
}

export interface CircuitBreakerState {
  name: string
  state: 'closed' | 'open' | 'half-open'
  failureCount: number
  successCount: number
  lastFailureTime?: number
  totalRequests: number
}

export interface SystemResourceData {
  cpu: number
  memory: number
  disk: number
  networkIn: number
  networkOut: number
}

// ─── Mock 数据生成 ───────────────────────────────────────────────────────────

/**
 * 生成 HTTP 延迟热力图数据
 */
export function generateHttpLatencyData(): HttpLatencyData[] {
  const endpoints = [
    '/api/v1/users',
    '/api/v1/orders',
    '/api/v1/products',
    '/api/v1/analytics',
    '/api/market/data',
    '/api/quant/backtest'
  ]
  const methods = ['GET', 'POST', 'PUT', 'DELETE']
  const data: HttpLatencyData[] = []
  const now = Date.now()

  endpoints.forEach((endpoint) => {
    methods.forEach((method) => {
      // 生成最近 24 小时的数据点
      for (let i = 0; i < 24; i++) {
        const _hour = Math.floor(i / 4)
        const baseLatency = Math.random() * 100 + 10
        const spike = Math.random() > 0.9 ? Math.random() * 500 : 0
        data.push({
          endpoint,
          method,
          timestamp: now - (24 - i) * 3600000,
          latency: baseLatency + spike,
          statusCode: Math.random() > 0.05 ? 200 : 500
        })
      }
    })
  })

  return data
}

/**
 * 生成慢请求 Top 10 数据
 */
export function generateSlowRequestsData(): SlowRequestData[] {
  const endpoints = [
    { endpoint: '/api/v1/analytics/summary', method: 'GET' },
    { endpoint: '/api/v1/reports/generate', method: 'POST' },
    { endpoint: '/api/quant/backtest/run', method: 'POST' },
    { endpoint: '/api/v1/export/csv', method: 'GET' },
    { endpoint: '/api/market/history', method: 'GET' },
    { endpoint: '/api/v1/users/batch', method: 'POST' },
    { endpoint: '/api/strategy/optimize', method: 'POST' },
    { endpoint: '/api/v1/dashboard/stats', method: 'GET' },
    { endpoint: '/api/cache/clear', method: 'POST' },
    { endpoint: '/api/v1/search/full', method: 'GET' }
  ]

  return endpoints
    .map((item) => {
      const duration = Math.random() * 15000 + 1000
      let severity: 'warn' | 'error' | 'critical'
      if (duration > 10000) severity = 'critical'
      else if (duration > 5000) severity = 'error'
      else severity = 'warn'

      return {
        ...item,
        duration: Math.round(duration),
        count: Math.floor(Math.random() * 50) + 5,
        severity
      }
    })
    .sort((a, b) => b.duration - a.duration)
}

/**
 * 生成缓存命中率数据
 */
export function generateCacheHitRateData(): CacheHitRateData[] {
  const data: CacheHitRateData[] = []
  const now = Date.now()

  for (let i = 0; i < 60; i++) {
    data.push({
      timestamp: now - (60 - i) * 60000,
      memory: 0.75 + Math.random() * 0.2,
      redis: 0.85 + Math.random() * 0.1
    })
  }

  return data
}

/**
 * 生成数据库查询耗时分布数据
 */
export function generateDbQueryDurationData(): DbQueryDurationData[] {
  return [
    { bucket: '<5ms', count: 1250, avgDuration: 2.3 },
    { bucket: '5-10ms', count: 820, avgDuration: 7.2 },
    { bucket: '10-25ms', count: 540, avgDuration: 16.8 },
    { bucket: '25-50ms', count: 280, avgDuration: 35.2 },
    { bucket: '50-100ms', count: 120, avgDuration: 72.1 },
    { bucket: '100-250ms', count: 65, avgDuration: 168.5 },
    { bucket: '250-500ms', count: 28, avgDuration: 362.4 },
    { bucket: '>500ms', count: 12, avgDuration: 892.6 }
  ]
}

/**
 * 生成熔断器状态数据
 */
export function generateCircuitBreakerData(): CircuitBreakerState[] {
  const states: Array<'closed' | 'open' | 'half-open'> = [
    'closed',
    'closed',
    'closed',
    'half-open',
    'closed'
  ]
  const names = [
    'MarketDataAPI',
    'UserService',
    'PaymentGateway',
    'ExternalStockAPI',
    'NotificationService'
  ]

  return names.map((name, index) => ({
    name,
    state: states[index % states.length],
    failureCount: Math.floor(Math.random() * 10),
    successCount: Math.floor(Math.random() * 100) + 50,
    lastFailureTime: Math.random() > 0.5 ? Date.now() - Math.random() * 3600000 : undefined,
    totalRequests: Math.floor(Math.random() * 200) + 100
  }))
}

/**
 * 生成系统资源数据
 */
export function generateSystemResourceData(): SystemResourceData {
  return {
    cpu: 35 + Math.random() * 30,
    memory: 45 + Math.random() * 25,
    disk: 60 + Math.random() * 15,
    networkIn: Math.random() * 100,
    networkOut: Math.random() * 80
  }
}

/**
 * 生成所有监控数据
 */
export function generateAllMonitorData() {
  return {
    httpLatency: generateHttpLatencyData(),
    slowRequests: generateSlowRequestsData(),
    cacheHitRate: generateCacheHitRateData(),
    dbQueryDuration: generateDbQueryDurationData(),
    circuitBreaker: generateCircuitBreakerData(),
    systemResource: generateSystemResourceData()
  }
}

// ─── Mock API 导出 ───────────────────────────────────────────────────────────

export const monitorMockApi = {
  /** 获取 HTTP 延迟热力图数据 */
  getHttpLatencyData() {
    return Promise.resolve(generateHttpLatencyData())
  },

  /** 获取慢请求 Top 10 数据 */
  getSlowRequestsData() {
    return Promise.resolve(generateSlowRequestsData())
  },

  /** 获取缓存命中率数据 */
  getCacheHitRateData() {
    return Promise.resolve(generateCacheHitRateData())
  },

  /** 获取数据库查询耗时分布数据 */
  getDbQueryDurationData() {
    return Promise.resolve(generateDbQueryDurationData())
  },

  /** 获取熔断器状态数据 */
  getCircuitBreakerData() {
    return Promise.resolve(generateCircuitBreakerData())
  },

  /** 获取系统资源数据 */
  getSystemResourceData() {
    return Promise.resolve(generateSystemResourceData())
  },

  /** 获取所有监控数据 */
  getAllData() {
    return Promise.resolve(generateAllMonitorData())
  }
}

export default monitorMockApi
