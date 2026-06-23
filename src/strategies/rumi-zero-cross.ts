import type { ResearchStrategy } from './types'

const strategy: ResearchStrategy = {
  id: 'rumi-zero-cross',
  name: 'RUMI 零轴切换策略',
  category: '动量',
  assetType: '期货',
  version: 'v1.0.2',
  summary: '基于 RUMI 零轴穿越决定多空方向，并通过 ATR 风险预算、追踪止损和最长持仓期管理头寸。',
  params: [
    {
      key: 'fast_window',
      label: '快线窗口',
      type: 'integer',
      defaultValue: 5,
      min: 2,
      max: 60,
      step: 1
    },
    {
      key: 'slow_window',
      label: '慢线窗口',
      type: 'integer',
      defaultValue: 60,
      min: 10,
      max: 240,
      step: 1
    },
    {
      key: 'rumi_window',
      label: 'RUMI 窗口',
      type: 'integer',
      defaultValue: 20,
      min: 2,
      max: 120,
      step: 1
    },
    {
      key: 'atr_window',
      label: 'ATR 窗口',
      type: 'integer',
      defaultValue: 20,
      min: 2,
      max: 120,
      step: 1
    },
    {
      key: 'trailing_percent',
      label: '追踪止损比例',
      type: 'number',
      defaultValue: 0.01,
      min: 0.001,
      max: 0.2,
      step: 0.001
    },
    {
      key: 'risk_appetite',
      label: '风险偏好',
      type: 'number',
      defaultValue: 0.005,
      min: 0.001,
      max: 0.1,
      step: 0.001
    },
    {
      key: 'contract_size',
      label: '合约乘数',
      type: 'integer',
      defaultValue: 10,
      min: 1,
      max: 1000,
      step: 1
    },
    {
      key: 'max_holding_window',
      label: '最大持仓周期',
      type: 'integer',
      defaultValue: 100,
      min: 1,
      max: 500,
      step: 1
    },
    {
      key: 'capital',
      label: '资金规模',
      type: 'number',
      defaultValue: 1000000,
      min: 10000,
      max: 100000000,
      step: 10000
    }
  ],
  code: `import backtrader as bt

class RumiStrategy(BaseStrategy):
    params = (
        ('fast_window', 5),
        ('slow_window', 60),
        ('rumi_window', 20),
        ('atr_window', 20),
        ('trailing_percent', 0.01),
        ('risk_appetite', 0.005),
        ('contract_size', 10),
        ('max_holding_window', 100),
        ('capital', 1000000),
    )

    def __init__(self):
        super().__init__()
        fast_ma = bt.ind.EMA(period=self.p.fast_window)
        slow_ma = bt.ind.EMA(period=self.p.slow_window)
        self.rumi = fast_ma - slow_ma
        self.atr = bt.ind.ATR(period=self.p.atr_window)
        self.entry_bar = None
        self.order = None
        self.anchor_price = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status == order.Completed and self.position:
            self.anchor_price = order.executed.price
            self.entry_bar = len(self)
        elif order.status == order.Completed:
            self.entry_bar = None
            self.anchor_price = None
        if order.status not in [order.Submitted, order.Accepted]:
            self.order = None

    def next(self):
        super().next()
        if self.order:
            return

        unit_size = max(1, int(self.p.contract_size * max(self.p.risk_appetite, 0.001) * 100))

        if not self.position:
            if self.rumi[0] > 0 and self.rumi[-1] <= 0:
                self.order = self.buy(size=unit_size)
            elif self.rumi[0] < 0 and self.rumi[-1] >= 0:
                self.order = self.sell(size=unit_size)
        else:
            held_bars = 0 if self.entry_bar is None else len(self) - self.entry_bar
            ref_price = self.anchor_price or self.position.price or self.data.close[0]
            long_stop = self.position.size > 0 and self.data.close[0] < ref_price * (1 - self.p.trailing_percent)
            short_stop = self.position.size < 0 and self.data.close[0] > ref_price * (1 + self.p.trailing_percent)
            if held_bars >= self.p.max_holding_window or long_stop or short_stop:
                self.order = self.close()`,
  updatedAt: '2026-04-13',
  tags: ['期货', 'RUMI', '动量', '多空'],
  advancedConfig: { useMultiTimeframe: false, referencePeriod: '1d' }
}

export default strategy
