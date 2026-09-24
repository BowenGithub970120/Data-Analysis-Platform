/**
 * 策略模板库 — 趋势跟踪 — 突破 / 通道型（海龟交易法、动量突破、凯林通道、唐奇安通道、ATR 突破）
 *
 * 从 strategy-templates.ts 拆出，模板内容逐字保持不变；聚合顺序见 strategy-templates.ts。
 */
import type { StrategyCodeTemplate } from './template-types'

export const TURTLE_TEMPLATE: StrategyCodeTemplate = {
  id: 'turtle',
  name: '海龟交易法',
  description: '经典趋势跟踪策略，基于唐奇安通道突破入场，ATR 动态止损。',
  category: 'trend',
  difficulty: 'intermediate',
  tags: ['海龟', '通道突破', 'ATR止损', '趋势跟踪'],
  suitableFor: '趋势市、商品期货',
  logic: '价格突破 N 日最高价做多，跌破 N 日最低价做空；使用 ATR 动态计算仓位和止损。',
  riskNote: '震荡市中通道反复突破导致连续亏损，建议配合波动率过滤器。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: 海龟交易法
# 来源: 策略模板库

class TurtleStrategy:
    """
    海龟交易法
    唐奇安通道突破入场 + ATR 动态止损
    """

    params = dict(
        entry_period=20,   # 入场通道周期
        exit_period=10,    # 出场通道周期
        atr_period=20,     # ATR 周期
        risk_ratio=0.02,   # 单笔风险比例
    )

    def __init__(self):
        self.atr = 0

    def on_bar(self, bar):
        highs = [b.high for b in self.data.high[-self.params.entry_period:]]
        lows = [b.low for b in self.data.low[-self.params.entry_period:]]
        closes = [b.close for b in self.data.close[-self.params.atr_period:]]

        if len(highs) < self.params.entry_period:
            return

        # 计算 ATR
        tr_list = []
        for i in range(1, len(closes)):
            tr = max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i-1]),
                abs(lows[i] - closes[i-1])
            )
            tr_list.append(tr)
        self.atr = sum(tr_list) / len(tr_list) if tr_list else 0

        if self.atr == 0:
            return

        # 入场信号
        entry_high = max(highs[:-1])  # 不含当前 bar
        entry_low = min(lows[:-1])

        if bar.close > entry_high and self.position.size == 0:
            # 计算仓位
            risk_amount = self.broker.getvalue() * self.params.risk_ratio
            stop_loss = bar.close - 2 * self.atr
            size = int(risk_amount / (bar.close - stop_loss)) if bar.close > stop_loss else 0
            if size > 0:
                self.buy(size=size)

        # 出场信号
        exit_low = min(lows[-self.params.exit_period:])
        if bar.close < exit_low and self.position.size > 0:
            self.close()
`
}

export const MOMENTUM_BREAKOUT_TEMPLATE: StrategyCodeTemplate = {
  id: 'momentum-breakout',
  name: '动量突破',
  description: '价格突破 N 日高点做多，配合成交量确认突破有效性。',
  category: 'trend',
  difficulty: 'intermediate',
  tags: ['动量', '突破', '成交量确认'],
  suitableFor: '趋势市、突破行情',
  logic: '价格创 N 日新高且成交量大于均量时做多，跌破 M 日低点止损。',
  riskNote: '假突破是常见问题，建议结合多个时间周期确认。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: 动量突破
# 来源: 策略模板库

class MomentumBreakoutStrategy:
    """
    动量突破策略
    价格突破 N 日高点 + 成交量确认 → 做多
    """

    params = dict(
        breakout_period=20,   # 突破周期
        volume_ma_period=20,  # 成交量均线周期
        stop_period=10,       # 止损通道周期
        volume_confirm=1.5,   # 成交量确认倍数
    )

    def __init__(self):
        pass

    def on_bar(self, bar):
        highs = [b.high for b in self.data.high[-self.params.breakout_period:]]
        volumes = [b.volume for b in self.data.volume[-self.params.volume_ma_period:]]
        lows = [b.low for b in self.data.low[-self.params.stop_period:]]

        if len(highs) < self.params.breakout_period:
            return

        # 突破信号
        prev_high = max(highs[:-1])
        avg_volume = sum(volumes) / len(volumes) if volumes else 0

        if bar.close > prev_high and bar.volume > avg_volume * self.params.volume_confirm:
            if self.position.size == 0:
                self.buy()

        # 止损
        if self.position.size > 0 and len(lows) >= self.params.stop_period:
            stop_level = min(lows)
            if bar.close < stop_level:
                self.close()
`
}

export const KELTNER_CHANNEL_TEMPLATE: StrategyCodeTemplate = {
  id: 'keltner-channel',
  name: '凯林通道突破',
  description: '基于 EMA 与 ATR 构建通道，价格突破上轨做多、跌破下轨做空，波动率自适应。',
  category: 'trend',
  difficulty: 'intermediate',
  tags: ['凯林通道', 'EMA', 'ATR', '通道突破'],
  suitableFor: '趋势市、波动率变化行情',
  logic: '以 EMA 为中轨，±N 倍 ATR 为上下轨；价格突破上轨做多，跌破下轨平仓/做空。',
  riskNote: '低波动时通道收窄易产生假突破，建议配合趋势方向或成交量过滤。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: 凯林通道突破
# 来源: 策略模板库

class KeltnerChannelStrategy:
    """
    凯林通道策略
    中轨 = EMA(close, period)
    上轨 = 中轨 + multiplier * ATR
    下轨 = 中轨 - multiplier * ATR
    突破上轨做多，跌破下轨平仓
    """

    params = dict(
        ema_period=20,       # EMA 周期
        atr_period=10,       # ATR 周期
        multiplier=2.0,      # ATR 倍数
    )

    def __init__(self):
        self.ema = None
        self.atr = 0
        self.upper = 0
        self.lower = 0

    def _calc_ema(self, closes, period):
        if len(closes) < period:
            return None
        k = 2 / (period + 1)
        ema = sum(closes[:period]) / period
        for val in closes[period:]:
            ema = val * k + ema * (1 - k)
        return ema

    def _calc_atr(self, highs, lows, closes, period):
        if len(closes) < period + 1:
            return 0
        tr_list = []
        for i in range(1, len(closes)):
            tr = max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i - 1]),
                abs(lows[i] - closes[i - 1])
            )
            tr_list.append(tr)
        return sum(tr_list[-period:]) / period if tr_list else 0

    def on_bar(self, bar):
        closes = [b.close for b in self.data.close[-self.params.ema_period * 2:]]
        highs = [b.high for b in self.data.high[-self.params.ema_period * 2:]]
        lows = [b.low for b in self.data.low[-self.params.ema_period * 2:]]

        self.ema = self._calc_ema(closes, self.params.ema_period)
        self.atr = self._calc_atr(highs, lows, closes, self.params.atr_period)

        if self.ema is None or self.atr == 0:
            return

        self.upper = self.ema + self.params.multiplier * self.atr
        self.lower = self.ema - self.params.multiplier * self.atr

        # 突破上轨做多
        if bar.close > self.upper and self.position.size == 0:
            self.buy()

        # 跌破下轨平仓
        elif bar.close < self.lower and self.position.size > 0:
            self.close()
`
}

export const DONCHIAN_CHANNEL_TEMPLATE: StrategyCodeTemplate = {
  id: 'donchian-channel',
  name: '唐奇安通道',
  description: '经典的 N 日高低点突破策略，价格创 N 日新高做多，创 M 日新低平仓。',
  category: 'trend',
  difficulty: 'beginner',
  tags: ['唐奇安通道', '高低点突破', '趋势跟踪'],
  suitableFor: '趋势市、商品期货',
  logic: '价格突破过去 N 日最高价做多，跌破过去 M 日最低价平仓；通道宽度可衡量趋势强度。',
  riskNote: '震荡市中通道窄幅波动导致频繁假突破，建议配合 ATR 或波动率过滤。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: 唐奇安通道
# 来源: 策略模板库

class DonchianChannelStrategy:
    """
    唐奇安通道策略
    突破 N 日最高价 → 做多
    跌破 M 日最低价 → 平仓
    """

    params = dict(
        entry_period=20,   # 入场通道周期
        exit_period=10,    # 出场通道周期
    )

    def __init__(self):
        self.upper = 0
        self.lower = 0

    def on_bar(self, bar):
        highs = [b.high for b in self.data.high[-self.params.entry_period - 1:]]
        lows = [b.low for b in self.data.low[-self.params.exit_period - 1:]]

        if len(highs) < self.params.entry_period:
            return

        # 不含当前 bar 的历史高低点
        entry_high = max(highs[:-1])
        exit_low = min(lows[:-1]) if len(lows) > self.params.exit_period else min(lows)

        self.upper = entry_high
        self.lower = exit_low

        # 突破上轨做多
        if bar.close > entry_high and self.position.size == 0:
            self.buy()

        # 跌破下轨平仓
        elif bar.close < exit_low and self.position.size > 0:
            self.close()
`
}

export const ATR_BREAKOUT_TEMPLATE: StrategyCodeTemplate = {
  id: 'atr-breakout',
  name: 'ATR 突破',
  description: '基于 ATR 波动率自适应的突破策略，收盘价 ± N 倍 ATR 作为触发阈值。',
  category: 'trend',
  difficulty: 'intermediate',
  tags: ['ATR', '波动率', '突破', '自适应'],
  suitableFor: '波动率变化大、趋势启动行情',
  logic: '以昨日收盘价为基准，价格超过 收盘 + N*ATR 做多，低于 收盘 - N*ATR 做空，ATR 自适应波动。',
  riskNote: 'ATR 过小时阈值过窄易被噪声触发，建议设置最小 ATR 下限。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: ATR 突破
# 来源: 策略模板库

class ATRBreakoutStrategy:
    """
    ATR 波动率自适应突破策略
    突破 = close[-1] + multiplier * ATR → 做多
    跌破 = close[-1] - multiplier * ATR → 平仓
    """

    params = dict(
        atr_period=14,       # ATR 周期
        multiplier=1.5,      # ATR 倍数
        min_atr=0.0,         # ATR 下限，避免阈值过窄
    )

    def __init__(self):
        self.atr = 0
        self.ref_close = 0

    def _calc_atr(self, highs, lows, closes, period):
        if len(closes) < period + 1:
            return 0
        tr_list = []
        for i in range(1, len(closes)):
            tr = max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i - 1]),
                abs(lows[i] - closes[i - 1])
            )
            tr_list.append(tr)
        return sum(tr_list[-period:]) / period if tr_list else 0

    def on_bar(self, bar):
        closes = [b.close for b in self.data.close[-self.params.atr_period - 1:]]
        highs = [b.high for b in self.data.high[-self.params.atr_period - 1:]]
        lows = [b.low for b in self.data.low[-self.params.atr_period - 1:]]

        if len(closes) < self.params.atr_period + 1:
            return

        self.atr = max(self._calc_atr(highs, lows, closes, self.params.atr_period), self.params.min_atr)
        self.ref_close = closes[-2]  # 昨日收盘

        upper = self.ref_close + self.params.multiplier * self.atr
        lower = self.ref_close - self.params.multiplier * self.atr

        # 突破做多
        if bar.close > upper and self.position.size == 0:
            self.buy()

        # 跌破平仓
        elif bar.close < lower and self.position.size > 0:
            self.close()
`
}
