/**
 * 策略模板库 — 均值回归（布林带突破、RSI 超买超卖、MFI 资金流量、威廉指标 %R）
 *
 * 从 strategy-templates.ts 拆出，模板内容逐字保持不变；聚合顺序见 strategy-templates.ts。
 */
import type { StrategyCodeTemplate } from './template-types'

export const BOLLINGER_TEMPLATE: StrategyCodeTemplate = {
  id: 'bollinger',
  name: '布林带突破',
  description: '基于布林带的均值回归+突破策略，价格触及下轨做多，触及上轨做空。',
  category: 'mean-reversion',
  difficulty: 'beginner',
  tags: ['布林带', '均值回归', '波动率'],
  suitableFor: '震荡市、箱体行情',
  logic: '计算 N 日移动均线和标准差，价格低于下轨（均值-2σ）做多，高于上轨（均值+2σ）做空。',
  riskNote: '趋势市中价格可能沿轨道运行而不回归，需设置止损。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: 布林带突破
# 来源: 策略模板库

class BollingerBandStrategy:
    """
    布林带均值回归策略
    价格触及下轨 → 做多
    价格触及上轨 → 做空
    """

    params = dict(
        period=20,     # 布林带周期
        dev_factor=2,  # 标准差倍数
    )

    def __init__(self):
        pass

    def on_bar(self, bar):
        closes = [b.close for b in self.data.close[-self.params.period:]]
        if len(closes) < self.params.period:
            return

        # 计算布林带
        import statistics
        ma = sum(closes) / len(closes)
        std = statistics.stdev(closes)
        upper = ma + self.params.dev_factor * std
        lower = ma - self.params.dev_factor * std

        # 下轨做多
        if bar.close <= lower and self.position.size == 0:
            self.buy()

        # 上轨做空
        elif bar.close >= upper and self.position.size > 0:
            self.close()
`
}

export const RSI_TEMPLATE: StrategyCodeTemplate = {
  id: 'rsi',
  name: 'RSI 超买超卖',
  description: '基于 RSI 指标的超买超卖信号，RSI<30 超卖做多，RSI>70 超买做空。',
  category: 'mean-reversion',
  difficulty: 'beginner',
  tags: ['RSI', '超买超卖', '反转'],
  suitableFor: '震荡市、短线交易',
  logic: 'RSI 低于超卖线（如30）时市场过度悲观，做多博反弹；RSI 高于超买线（如70）时平仓。',
  riskNote: '强趋势中 RSI 可长期处于超买/超卖区，单一 RSI 信号需配合趋势确认。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: RSI 超买超卖
# 来源: 策略模板库

class RSIStrategy:
    """
    RSI 指标策略
    RSI < 超卖线 → 做多
    RSI > 超买线 → 平仓
    """

    params = dict(
        period=14,       # RSI 周期
        oversold=30,     # 超卖线
        overbought=70,   # 超买线
    )

    def _calc_rsi(self, closes):
        if len(closes) < self.params.period + 1:
            return None

        gains = []
        losses = []
        for i in range(1, len(closes)):
            diff = closes[i] - closes[i-1]
            if diff > 0:
                gains.append(diff)
                losses.append(0)
            else:
                gains.append(0)
                losses.append(abs(diff))

        avg_gain = sum(gains[-self.params.period:]) / self.params.period
        avg_loss = sum(losses[-self.params.period:]) / self.params.period

        if avg_loss == 0:
            return 100

        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        return rsi

    def on_bar(self, bar):
        closes = [b.close for b in self.data.close[-self.params.period * 3:]]
        rsi = self._calc_rsi(closes)

        if rsi is None:
            return

        # 超卖做多
        if rsi < self.params.oversold and self.position.size == 0:
            self.buy()

        # 超买平仓
        elif rsi > self.params.overbought and self.position.size > 0:
            self.close()
`
}

export const MFI_TEMPLATE: StrategyCodeTemplate = {
  id: 'mfi',
  name: 'MFI 资金流量',
  description: '结合价格与成交量的超买超卖指标，MFI<20 超卖做多，MFI>80 超买平仓。',
  category: 'mean-reversion',
  difficulty: 'intermediate',
  tags: ['MFI', '资金流量', '价量结合', '超买超卖'],
  suitableFor: '震荡市、短线反转',
  logic: '计算资金流量指标（含成交量），低于超卖线做多，高于超买线平仓，比 RSI 更反映量价关系。',
  riskNote: '强趋势中 MFI 可长期处于超买区，单一指标需配合趋势确认。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: MFI 资金流量
# 来源: 策略模板库

class MFIStrategy:
    """
    MFI 资金流量指标策略
    MFI < oversold → 做多
    MFI > overbought → 平仓
    MFI = 100 - 100 / (1 + MoneyFlowRatio)
    """

    params = dict(
        period=14,         # MFI 周期
        oversold=20,       # 超卖线
        overbought=80,     # 超买线
    )

    def _calc_mfi(self, highs, lows, closes, volumes, period):
        if len(closes) < period + 1:
            return None

        # 典型价格 = (high + low + close) / 3
        tp_list = [(h + l + c) / 3 for h, l, c in zip(highs, lows, closes)]
        raw_mf = [tp * v for tp, v in zip(tp_list, volumes)]

        pos_mf = 0
        neg_mf = 0
        for i in range(1, len(tp_list)):
            if tp_list[i] > tp_list[i - 1]:
                pos_mf += raw_mf[i]
            else:
                neg_mf += raw_mf[i]

        if neg_mf == 0:
            return 100
        money_flow_ratio = pos_mf / neg_mf
        return 100 - (100 / (1 + money_flow_ratio))

    def on_bar(self, bar):
        highs = [b.high for b in self.data.high[-self.params.period - 1:]]
        lows = [b.low for b in self.data.low[-self.params.period - 1:]]
        closes = [b.close for b in self.data.close[-self.params.period - 1:]]
        volumes = [b.volume for b in self.data.volume[-self.params.period - 1:]]

        mfi = self._calc_mfi(highs, lows, closes, volumes, self.params.period)

        if mfi is None:
            return

        # 超卖做多
        if mfi < self.params.oversold and self.position.size == 0:
            self.buy()

        # 超买平仓
        elif mfi > self.params.overbought and self.position.size > 0:
            self.close()
`
}

export const WILLIAMS_R_TEMPLATE: StrategyCodeTemplate = {
  id: 'williams-r',
  name: '威廉指标 %R',
  description: '基于威廉指标的超买超卖反转策略，%R 高于 -20 超买平仓，低于 -80 超卖做多。',
  category: 'mean-reversion',
  difficulty: 'beginner',
  tags: ['威廉指标', 'Williams %R', '超买超卖', '反转'],
  suitableFor: '震荡市、短线反转',
  logic: '%R = -100 * (HH - close) / (HH - LL)，%R < -80 视为超卖做多，%R > -20 视为超买平仓。',
  riskNote: '强趋势中 %R 可长期贴在超买/超卖边界，需配合趋势过滤。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: 威廉指标 %R
# 来源: 策略模板库

class WilliamsRStrategy:
    """
    威廉指标 %R 策略
    %R < oversold(-80) → 做多
    %R > overbought(-20) → 平仓
    %R = -100 * (HH - close) / (HH - LL)
    """

    params = dict(
        period=14,          # 回看周期
        oversold=-80,       # 超卖线
        overbought=-20,     # 超买线
    )

    def _calc_williams_r(self, highs, lows, close):
        hh = max(highs)
        ll = min(lows)
        if hh == ll:
            return -50
        return -100 * (hh - close) / (hh - ll)

    def on_bar(self, bar):
        highs = [b.high for b in self.data.high[-self.params.period:]]
        lows = [b.low for b in self.data.low[-self.params.period:]]

        if len(highs) < self.params.period:
            return

        wr = self._calc_williams_r(highs, lows, bar.close)

        # 超卖做多
        if wr < self.params.oversold and self.position.size == 0:
            self.buy()

        # 超买平仓
        elif wr > self.params.overbought and self.position.size > 0:
            self.close()
`
}
