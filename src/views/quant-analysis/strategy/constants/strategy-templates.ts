// ── strategy-templates.ts ────────────────────────────────────────────────────
// 策略模板库常量（T11）
// 15 个经典策略模板，支持一键克隆到用户策略工作区
// =============================================================================

export interface StrategyCodeTemplate {
  /** 唯一标识 */
  id: string
  /** 模板名称 */
  name: string
  /** 简短描述 */
  description: string
  /** 分类 */
  category: 'trend' | 'mean-reversion' | 'arbitrage' | 'multi-factor'
  /** 难度 */
  difficulty: 'beginner' | 'intermediate' | 'advanced'
  /** 标签 */
  tags: string[]
  /** 适用场景 */
  suitableFor: string
  /** 策略逻辑说明 */
  logic: string
  /** 风险提示 */
  riskNote: string
  /** 策略代码框架 */
  code: string
}

export const STRATEGY_CODE_TEMPLATES: StrategyCodeTemplate[] = [
  {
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
  },
  {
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
  },
  {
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
  },
  {
    id: 'grid',
    name: '网格交易',
    description: '在预设价格区间内设置等距网格，价格下跌买入、上涨卖出，赚取波动收益。',
    category: 'arbitrage',
    difficulty: 'beginner',
    tags: ['网格', '震荡', '自动化'],
    suitableFor: '震荡市、区间行情',
    logic: '设定价格上下限和网格层数，价格每下跌一格买入一份，每上涨一格卖出一份。',
    riskNote: '价格突破网格区间后可能产生较大浮亏，建议设定总仓位上限和止损线。',
    code: `# -*- coding: utf-8 -*-
# 策略模板: 网格交易
# 来源: 策略模板库

class GridStrategy:
    """
    网格交易策略
    在价格区间内等距布网，低买高卖
    """

    params = dict(
        grid_low=90,     # 网格下限
        grid_high=110,   # 网格上限
        grid_levels=10,  # 网格层数
        base_size=100,   # 每格数量
    )

    def __init__(self):
        self.grid_step = (self.params.grid_high - self.params.grid_low) / self.params.grid_levels
        self.last_grid_idx = -1

    def on_bar(self, bar):
        if bar.close < self.params.grid_low or bar.close > self.params.grid_high:
            return  # 超出网格区间

        # 计算当前价格所在的网格索引
        grid_idx = int((bar.close - self.params.grid_low) / self.grid_step)
        grid_idx = max(0, min(self.params.grid_levels - 1, grid_idx))

        if self.last_grid_idx < 0:
            self.last_grid_idx = grid_idx
            return

        # 价格下跌到更低的网格 → 买入
        if grid_idx < self.last_grid_idx:
            levels = self.last_grid_idx - grid_idx
            size = levels * self.params.base_size
            self.buy(size=size)

        # 价格上涨到更高的网格 → 卖出
        elif grid_idx > self.last_grid_idx:
            levels = grid_idx - self.last_grid_idx
            size = min(levels * self.params.base_size, self.position.size)
            if size > 0:
                self.sell(size=size)

        self.last_grid_idx = grid_idx
`
  },
  {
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
  },
  {
    id: 'multi-factor',
    name: '多因子选股',
    description: '综合多个 Alpha 因子打分选股，按排名买入头部标的，定期调仓。',
    category: 'multi-factor',
    difficulty: 'advanced',
    tags: ['多因子', '选股', 'Alpha', '组合'],
    suitableFor: '结构化行情、量化选股',
    logic: '对全市场标的计算多个因子得分，加权求和后排序，买入排名前 N 的标的，月度调仓。',
    riskNote: '因子失效风险；需持续监控因子 IC 表现，及时淘汰失效因子。',
    code: `# -*- coding: utf-8 -*-
# 策略模板: 多因子选股
# 来源: 策略模板库

class MultiFactorStrategy:
    """
    多因子打分选股策略
    综合多个因子得分，买入头部标的
    """

    params = dict(
        top_n=10,         # 持仓数量
        rebalance_days=20,  # 调仓周期
        factors=['alpha001', 'alpha042', 'alpha012'],  # 因子列表
        weights=[0.4, 0.3, 0.3],  # 因子权重
    )

    def __init__(self):
        self.day_count = 0

    def on_bar(self, bar):
        self.day_count += 1

        # 非调仓日跳过
        if self.day_count % self.params.rebalance_days != 0:
            return

        # 获取全市场标的
        universe = self.get_universe()
        scores = {}

        for symbol in universe:
            score = 0
            for factor_name, weight in zip(self.params.factors, self.params.weights):
                factor_val = self.get_factor(symbol, factor_name)
                if factor_val is not None:
                    score += factor_val * weight
            scores[symbol] = score

        # 按得分排序
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        top_symbols = [s for s, _ in ranked[:self.params.top_n]]

        # 调仓：卖出不在 top N 的，买入新进入 top N 的
        current_holdings = set(self.position.symbols)
        target_holdings = set(top_symbols)

        for sym in current_holdings - target_holdings:
            self.close(symbol=sym)

        for sym in target_holdings - current_holdings:
            self.buy(symbol=sym)
`
  },
  {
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
  },
  {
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
  },
  {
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
  },
  {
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
  },
  {
    id: 'atr-breakout',
    name: 'ATR 突破',
    description: '基于 ATR 波动率自适应的突破策略，收盘价 ± N 倍 ATR 作为触发阈值。',
    category: 'trend',
    difficulty: 'intermediate',
    tags: ['ATR', '波动率', '突破', '自适应'],
    suitableFor: '波动率变化大、趋势启动行情',
    logic:
      '以昨日收盘价为基准，价格超过 收盘 + N*ATR 做多，低于 收盘 - N*ATR 做空，ATR 自适应波动。',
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
  },
  {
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
  },
  {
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
  },
  {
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
  },
  {
    id: 'momentum-rotation',
    name: '动量旋转',
    description: '多品种动量排名轮动策略，定期买入动量最强的 N 个品种，定期调仓。',
    category: 'multi-factor',
    difficulty: 'advanced',
    tags: ['动量', '轮动', '多品种', '组合'],
    suitableFor: '多品种组合、商品轮动',
    logic: '计算各品种过去 N 日动量（收益率），按动量排序，持有前 K 名，周期性调仓。',
    riskNote: '动量反转风险；需设置单品种仓位上限和止损，避免集中度过高。',
    code: `# -*- coding: utf-8 -*-
# 策略模板: 动量旋转
# 来源: 策略模板库

class MomentumRotationStrategy:
    """
    动量旋转策略
    每个调仓日：
      1. 计算各品种过去 lookback 日的动量（收益率）
      2. 按动量降序排序
      3. 持有前 top_k 名，等权配置
    """

    params = dict(
        lookback=20,          # 动量回看周期
        top_k=5,              # 持有品种数
        rebalance_days=10,    # 调仓周期
    )

    def __init__(self):
        self.day_count = 0
        self.price_history = {}  # symbol -> [close, ...]

    def on_bar(self, bar):
        self.day_count += 1

        # 记录各品种价格
        for sym in self.get_universe():
            close = self.get_close(sym)
            if close is not None:
                self.price_history.setdefault(sym, []).append(close)

        # 非调仓日跳过
        if self.day_count % self.params.rebalance_days != 0:
            return

        # 计算动量
        momenta = {}
        for sym, prices in self.price_history.items():
            if len(prices) >= self.params.lookback:
                momenta[sym] = (prices[-1] - prices[-self.params.lookback]) / prices[-self.params.lookback]

        if len(momenta) < self.params.top_k:
            return

        # 按动量降序排序
        ranked = sorted(momenta.items(), key=lambda x: x[1], reverse=True)
        target_symbols = {s for s, _ in ranked[:self.params.top_k]}

        # 调仓：卖出不在目标组合的品种
        current_holdings = set(self.position.symbols)
        for sym in current_holdings - target_symbols:
            self.close(symbol=sym)

        # 等权买入目标组合中的新品种
        for sym in target_symbols - current_holdings:
            self.buy(symbol=sym)
`
  }
]

/** 分类标签 */
export const STRATEGY_CATEGORIES = [
  { value: 'trend', label: '趋势跟踪', color: '#3b82f6' },
  { value: 'mean-reversion', label: '均值回归', color: '#22c55e' },
  { value: 'arbitrage', label: '套利/网格', color: '#f59e0b' },
  { value: 'multi-factor', label: '多因子', color: '#a855f7' }
] as const

/** 难度标签 */
export const STRATEGY_DIFFICULTY_LABELS: Record<string, { label: string; color: string }> = {
  beginner: { label: '入门', color: '#22c55e' },
  intermediate: { label: '进阶', color: '#3b82f6' },
  advanced: { label: '高级', color: '#ef4444' }
}
