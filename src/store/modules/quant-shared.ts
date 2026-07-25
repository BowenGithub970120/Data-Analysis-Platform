// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
/**
 * 共享状态子 Store — 量化分析跨模块共享状态
 *
 * 从 quant-analysis.ts 拆分而来（P1-3）
 * 循环依赖修复：移除对 quant-backtest 的静态 import，改用 QuantEventBus 通信
 *
 * ADR-008（2026-06-06）：当前职责已膨胀，承载 4 种弱关联领域。未来按以下方向拆分：
 *   - 域 A: sharedBacktestParams + BroadcastChannel → quant-bridge store
 *   - 域 B: evalData → quant-eval store
 *   - 域 C: lastBacktestResult + portfolioPositions → quant-results store
 *   - 域 D: currentRegime → quant-regime store
 * 拆分前请确保所有 29 处引用已迁移，且更新相关 composable。
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'
import type { SharedBacktestParams, EvalData, BacktestResult } from '@/types/quant-analysis'
import { quantEventBus } from './quant-event-bus'

export interface RegimeInfo {
  regime: string
  label?: string
  volatility?: number
  trend_strength?: number
  detected_at?: string
  symbol?: string
}

export const useQuantSharedStore = defineStore(
  'quantShared',
  () => {
    const evalData = ref<EvalData | null>(null)
    const lastBacktestResult = ref<BacktestResult | null>(null)
    const portfolioPositions = ref<any[]>([])
    /** 当前市场环境状态（P1-2 新增） */
    const currentRegime = ref<RegimeInfo | null>(null)

    const sharedBacktestParams = ref<SharedBacktestParams>({
      startDate: '2022-01-01',
      endDate: new Date().toISOString().slice(0, 10),
      initialCapital: 1000000,
      commission: 0.0003,
      period: '1d',
      benchmarkSymbol: '',
      referencePeriod: '1d',
      marginRatio: 0.12,
      contractMultiplier: 300,
      optionType: 'call',
      expiryDate: '',
      strikePrice: 3,
      riskFreeRate: 0.025,
      commissionTemplate: 'stock_a_share',
      stampDuty: 0.001,
      minCommission: 5,
      futuresFeeMode: 'value',
      futuresFeePerLot: 10,
      slippageMode: 'none',
      slippageValue: 0,
      slipOpen: true,
      slipMatch: true,
      slipOut: false,
      slipLimit: true,
      liquidityLimitMode: 'none',
      liquidityLimitValue: 0,
      liquidityMinmov: 0.01,
      executionMode: 'default'
    })

    // ── BroadcastChannel ──────────────────────────────────────────────────────

    let _channel: BroadcastChannel | null = null
    const initBroadcastChannel = () => {
      if (typeof BroadcastChannel !== 'undefined' && !_channel) {
        _channel = new BroadcastChannel('quant-store-sync')
        _channel.onmessage = async (event: MessageEvent) => {
          const { type, payload } = event.data || {}
          if (type === 'sharedBacktestParams' && payload) {
            sharedBacktestParams.value = { ...sharedBacktestParams.value, ...payload }
          }
          if (type === 'strategySelected' && payload) {
            quantEventBus.emit('remoteStrategySelected', payload)
          }
          if (type === 'backtestRecordAdded' && payload) {
            quantEventBus.emit('remoteBacktestRecordAdded', payload)
          }
        }
      }
    }

    const broadcast = (type: string, payload?: Record<string, unknown>) => {
      _channel?.postMessage({ type, payload })
    }

    // ── 事件总线订阅 ──────────────────────────────────────────────────────────

    // Backtest 本地新增记录时，转发到 BroadcastChannel 实现跨 Tab 同步
    const _onBacktestRecordAdded = (record: Record<string, unknown>) => {
      broadcast('backtestRecordAdded', record)
    }
    quantEventBus.on('backtestRecordAdded', _onBacktestRecordAdded)

    // Backtest 响应评估数据请求时，设置 evalData
    const _onEvalDataSettled = (data: Record<string, unknown>) => {
      setEvalData(data)
    }
    quantEventBus.on('evalDataSettled', _onEvalDataSettled)

    // ── EvalData ──────────────────────────────────────────────────────────────

    const setEvalData = (data: EvalData) => {
      evalData.value = data
    }

    const clearEvalData = () => {
      evalData.value = null
    }

    const setEvalDataFromBacktest = (backtestId: string) => {
      quantEventBus.emit('evalDataRequested', { backtestId })
    }

    // ── 共享参数 ──────────────────────────────────────────────────────────────

    const updateSharedBacktestParams = (params: Partial<SharedBacktestParams>) => {
      sharedBacktestParams.value = { ...sharedBacktestParams.value, ...params }
      broadcast('sharedBacktestParams', params)
    }

    const setLastBacktestResult = (result: BacktestResult) => {
      lastBacktestResult.value = result
    }

    const setPortfolioPositions = (positions: unknown[]) => {
      portfolioPositions.value = positions
    }

    // ── 初始化 ────────────────────────────────────────────────────────────────

    initBroadcastChannel()

    // ── 清理 ──────────────────────────────────────────────────────────────────
    // Pinia $dispose 钩子：清理 BroadcastChannel 和事件监听
    // 支持 HMR 热更新和动态 Store 注册场景
    const _cleanup = () => {
      quantEventBus.off('backtestRecordAdded', _onBacktestRecordAdded)
      quantEventBus.off('evalDataSettled', _onEvalDataSettled)
      if (_channel) {
        _channel.close()
        _channel = null
      }
    }

    return {
      evalData,
      lastBacktestResult,
      portfolioPositions,
      sharedBacktestParams,
      currentRegime,
      setEvalData,
      clearEvalData,
      setEvalDataFromBacktest,
      updateSharedBacktestParams,
      setLastBacktestResult,
      setPortfolioPositions,
      broadcast,
      _cleanup
    }
  },
  {
    persist: {
      pick: ['sharedBacktestParams']
    }
  }
)
