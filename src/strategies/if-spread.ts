import type { ResearchStrategy } from './types'

const strategy: ResearchStrategy = {
  id: 'if-spread',
  name: '股指期货价差策略',
  category: '套利',
  assetType: '期货',
  version: 'v2.0.3',
  summary: '监控主连与次连价差偏离，适合跨期套利验证。',
  params: [
    {
      key: 'entry_zscore',
      label: '开仓 Z 分数',
      type: 'number',
      defaultValue: 2,
      min: 0.5,
      max: 5,
      step: 0.1
    },
    {
      key: 'exit_zscore',
      label: '平仓 Z 分数',
      type: 'number',
      defaultValue: 0.5,
      min: 0.1,
      max: 3,
      step: 0.1
    },
    {
      key: 'max_holding',
      label: '最大持仓天数',
      type: 'integer',
      defaultValue: 10,
      min: 1,
      max: 120,
      step: 1
    },
    {
      key: 'margin_ratio',
      label: '保证金比率',
      type: 'number',
      defaultValue: 0.12,
      min: 0.05,
      max: 1,
      step: 0.01
    },
    {
      key: 'contract_multiplier',
      label: '合约乘数',
      type: 'integer',
      defaultValue: 300,
      min: 1,
      max: 10000,
      step: 1
    }
  ],
  code: `import backtrader as bt

class IFSpreadStrategy(BaseStrategy):
    params = (
        ('entry_zscore', 2.0),
        ('exit_zscore', 0.5),
        ('max_holding', 10),
        ('margin_ratio', 0.12),
        ('contract_multiplier', 300),
    )

    def __init__(self):
        super().__init__()
        self.spread_series = self.data.close - self.data.open
        self.entry_bar = None
        self.order = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status == order.Completed and self.position:
            self.entry_bar = len(self)
        elif order.status == order.Completed:
            self.entry_bar = None
        if order.status not in [order.Submitted, order.Accepted]:
            self.order = None

    def next(self):
        super().next()
        if self.order:
            return

        spread = self.data.close[0] - self.data.open[0]
        baseline = max(0.0001, abs(self.data.open[0]) * self.p.margin_ratio)
        zscore = spread / baseline
        size = max(1, int((self.broker.getcash() / max(abs(self.data.close[0]), 0.01)) / max(self.p.contract_multiplier / 100, 1)))

        if not self.position:
            if zscore >= self.p.entry_zscore and size > 0:
                self.order = self.sell(size=size)
            elif zscore <= -self.p.entry_zscore and size > 0:
                self.order = self.buy(size=size)
        else:
            holding_bars = 0 if self.entry_bar is None else len(self) - self.entry_bar
            if abs(zscore) <= self.p.exit_zscore or holding_bars >= self.p.max_holding:
                self.order = self.close()`,
  updatedAt: '2026-04-13',
  tags: ['套利', '期货', '价差'],
  advancedConfig: { useMultiTimeframe: true, referencePeriod: '30m' }
}

export default strategy
