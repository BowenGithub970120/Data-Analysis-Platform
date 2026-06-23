import type { ResearchStrategy } from './types'

const strategy: ResearchStrategy = {
  id: 'sma-hold',
  name: 'SMA 定期持有策略',
  category: '趋势',
  assetType: '股票',
  version: 'v1.0.2',
  summary: '价格站上均线后满仓买入，持有固定 bar 数后平仓，适合作为基础样板策略。',
  params: [
    {
      key: 'maperiod',
      label: '均线周期',
      type: 'integer',
      defaultValue: 15,
      min: 2,
      max: 120,
      step: 1
    },
    {
      key: 'exitbars',
      label: '持有 Bar 数',
      type: 'integer',
      defaultValue: 5,
      min: 1,
      max: 60,
      step: 1
    },
    { key: 'printlog', label: '输出日志', type: 'boolean', defaultValue: false }
  ],
  code: `import backtrader as bt

class SimpleSMAStrategy(BaseStrategy):
    params = (
        ('maperiod', 15),
        ('exitbars', 5),
        ('printlog', False),
    )

    def __init__(self):
        super().__init__()
        self.sma = bt.ind.SMA(period=self.p.maperiod)
        self.bar_executed = 0
        self.order = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status == order.Completed and order.isbuy():
            self.bar_executed = len(self)
        if order.status not in [order.Submitted, order.Accepted]:
            self.order = None

    def next(self):
        super().next()
        if self.order:
            return

        if not self.position:
            if self.data.close[0] > self.sma[0]:
                size = max(1, int(self.broker.getcash() / max(self.data.close[0], 0.01)))
                if size > 0:
                    self.order = self.buy(size=size)
        elif len(self) >= self.bar_executed + self.p.exitbars:
            self.order = self.close()`,
  updatedAt: '2026-04-13',
  tags: ['股票', 'SMA', '样板'],
  advancedConfig: { useMultiTimeframe: false, referencePeriod: '1d' }
}

export default strategy
