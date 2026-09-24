/**
 * 策略模板库 — 趋势跟踪 — 均线 / 指标型（双均线交叉、MACD 金叉死叉、鳄鱼指标）
 *
 * 从 strategy-templates.ts 拆出，模板内容逐字保持不变；聚合顺序见 strategy-templates.ts。
 */
import type { StrategyCodeTemplate } from './template-types'

export const DUAL_MA_TEMPLATE: StrategyCodeTemplate = {
  id: 'dual-ma',
  name: '双均线交叉',
  description: '经典双均线金叉/死叉策略，短周期均线上穿长周期均线做多，下穿做空。',
  category: 'trend',
  difficulty: 'beginner',
  tags: ['均线', '趋势跟踪', '金叉死叉'],
  suitableFor: '趋势市、单边行情',
  logic: '当短期均线（如 5 日）上穿长期均线（如 20 日）时做多，下穿时平仓/做空。',
  riskNote: '震荡市中频繁假信号导致连续亏损，建议配合趋势过滤器使用。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: 双均线交叉
# 来源: 策略模板库

class DualMAStrategy:
    """
    双均线金叉死叉策略
    短周期均线上穿长周期均线 → 做多
    短周期均线下穿长周期均线 → 平仓
    """

    params = dict(
        fast_period=5,   # 短周期均线
        slow_period=20,  # 长周期均线
    )

    def __init__(self):
        self.fast_ma = []
        self.slow_ma = []

    def on_bar(self, bar):
        # 计算均线
        closes = [b.close for b in self.data.close[-self.params.slow_period:]]
        if len(closes) < self.params.slow_period:
            return

        fast_val = sum(closes[-self.params.fast_period:]) / self.params.fast_period
        slow_val = sum(closes) / self.params.slow_period

        self.fast_ma.append(fast_val)
        self.slow_ma.append(slow_val)

        if len(self.fast_ma) < 2:
            return

        # 金叉做多
        if self.fast_ma[-2] <= self.slow_ma[-2] and self.fast_ma[-1] > self.slow_ma[-1]:
            if self.position.size == 0:
                self.buy()

        # 死叉平仓
        elif self.fast_ma[-2] >= self.slow_ma[-2] and self.fast_ma[-1] < self.slow_ma[-1]:
            if self.position.size > 0:
                self.close()
`
}

export const MACD_TEMPLATE: StrategyCodeTemplate = {
  id: 'macd',
  name: 'MACD 金叉死叉',
  description: '基于 MACD 指标的金叉/死叉信号进行交易，配合零轴判断趋势方向。',
  category: 'trend',
  difficulty: 'beginner',
  tags: ['MACD', '指标', '金叉死叉'],
  suitableFor: '趋势市、波段操作',
  logic: 'MACD 线（DIF）上穿信号线（DEA）金叉做多，下穿死叉做空；零轴上方只做多，下方只做空。',
  riskNote: 'MACD 是滞后指标，金叉时可能已错过最佳入场点，死叉时可能已回吐较多利润。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: MACD 金叉死叉
# 来源: 策略模板库

class MACDStrategy:
    """
    MACD 指标策略
    DIF 上穿 DEA → 金叉做多
    DIF 下穿 DEA → 死叉平仓
    """

    params = dict(
        fast_period=12,
        slow_period=26,
        signal_period=9,
    )

    def __init__(self):
        self.dif = []
        self.dea = []
        self.macd_hist = []

    def _ema(self, data, period):
        if len(data) < period:
            return None
        k = 2 / (period + 1)
        ema = sum(data[:period]) / period
        for val in data[period:]:
            ema = val * k + ema * (1 - k)
        return ema

    def on_bar(self, bar):
        closes = [b.close for b in self.data.close[-self.params.slow_period * 2:]]
        if len(closes) < self.params.slow_period * 2:
            return

        fast_ema = self._ema(closes, self.params.fast_period)
        slow_ema = self._ema(closes, self.params.slow_period)

        if fast_ema is None or slow_ema is None:
            return

        dif_val = fast_ema - slow_ema
        self.dif.append(dif_val)

        if len(self.dif) >= self.params.signal_period:
            dea_val = self._ema(self.dif, self.params.signal_period)
            if dea_val is not None:
                self.dea.append(dea_val)
                self.macd_hist.append(2 * (dif_val - dea_val))

        if len(self.dea) < 2:
            return

        # 金叉做多
        if self.dif[-2] <= self.dea[-2] and self.dif[-1] > self.dea[-1]:
            if self.position.size == 0:
                self.buy()

        # 死叉平仓
        elif self.dif[-2] >= self.dea[-2] and self.dif[-1] < self.dea[-1]:
            if self.position.size > 0:
                self.close()
`
}

export const ALLIGATOR_TEMPLATE: StrategyCodeTemplate = {
  id: 'alligator',
  name: '鳄鱼指标',
  description: '比尔·威廉姆斯的三线 EMA 趋势跟踪策略，三线张开顺势做多，三线收敛休息。',
  category: 'trend',
  difficulty: 'advanced',
  tags: ['鳄鱼指标', 'Alligator', '三线交叉', '趋势跟踪'],
  suitableFor: '趋势启动、中长期持仓',
  logic: '下颚/牙齿/嘴唇三根 SMMA 线，嘴唇上穿牙齿且牙齿上穿下颚时做多，嘴唇下穿牙齿时平仓。',
  riskNote: '震荡市中三线频繁缠绕产生大量假信号，建议配合 AO/AC 振荡器过滤。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: 鳄鱼指标
# 来源: 策略模板库

class AlligatorStrategy:
    """
    鳄鱼指标策略
    下颚 Jaw   = SMMA(median, 13, offset=8)
    牙齿 Teeth = SMMA(median, 8,  offset=5)
    嘴唇 Lips  = SMMA(median, 5,  offset=3)
    嘴唇上穿牙齿 + 牙齿上穿下颚 → 做多
    嘴唇下穿牙齿 → 平仓
    """

    params = dict(
        jaw_period=13,      # 下颚周期
        teeth_period=8,     # 牙齿周期
        lips_period=5,      # 嘴唇周期
    )

    def __init__(self):
        self.jaw = []
        self.teeth = []
        self.lips = []

    def _smma(self, data, period):
        if len(data) < period:
            return None
        # SMMA = 前值为 SMA，后续为 (prev*(period-1) + val) / period
        smma = sum(data[:period]) / period
        for val in data[period:]:
            smma = (smma * (period - 1) + val) / period
        return smma

    def on_bar(self, bar):
        # 中位数价格
        medians = [(b.high + b.low) / 2 for b in self.data.close[-self.params.jaw_period * 3:]]

        if len(medians) < self.params.jaw_period:
            return

        jaw_val = self._smma(medians, self.params.jaw_period)
        teeth_val = self._smma(medians, self.params.teeth_period)
        lips_val = self._smma(medians, self.params.lips_period)

        if jaw_val is None or teeth_val is None or lips_val is None:
            return

        self.jaw.append(jaw_val)
        self.teeth.append(teeth_val)
        self.lips.append(lips_val)

        if len(self.lips) < 2 or len(self.teeth) < 2:
            return

        # 嘴唇上穿牙齿 + 牙齿在上 → 做多
        lips_cross_up = self.lips[-2] <= self.teeth[-2] and self.lips[-1] > self.teeth[-1]
        teeth_above_jaw = self.teeth[-1] > self.jaw[-1]

        if lips_cross_up and teeth_above_jaw and self.position.size == 0:
            self.buy()

        # 嘴唇下穿牙齿 → 平仓
        lips_cross_down = self.lips[-2] >= self.teeth[-2] and self.lips[-1] < self.teeth[-1]
        if lips_cross_down and self.position.size > 0:
            self.close()
`
}
