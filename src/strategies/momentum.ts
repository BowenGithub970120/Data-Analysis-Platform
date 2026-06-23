import type { ResearchStrategy } from './types'

const strategy: ResearchStrategy = {
  id: 'momentum',
  name: '动量策略',
  category: '动量',
  assetType: '股票',
  version: 'v1.0.2',
  summary: '追踪一段时间内的强势方向，适用于趋势延续场景。',
  params: [
    { key: 'lookback', label: '回看周期', type: 'integer', defaultValue: 20 },
    { key: 'top_n', label: '候选数量', type: 'integer', defaultValue: 10 },
    { key: 'rebalance_days', label: '调仓周期', type: 'integer', defaultValue: 5 }
  ],
  code: `import backtrader as bt

class MomentumStrategy(BaseStrategy):
    params = (
        ('lookback', 20),
        ('top_n', 10),
        ('rebalance_days', 5),
    )

    def __init__(self):
        super().__init__()
        self.momentum = bt.ind.ROC(period=self.p.lookback)
        self.counter = 0
        self.order = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status not in [order.Submitted, order.Accepted]:
            self.order = None

    def next(self):
        super().next()
        self.counter += 1
        if self.order or self.counter % self.p.rebalance_days != 0:
            return

        if not self.position:
            if self.momentum[0] > 0:
                size = max(1, int(self.broker.getcash() / max(self.data.close[0], 0.01)))
                if size > 0:
                    self.order = self.buy(size=size)
        else:
            if self.momentum[0] < 0:
                self.order = self.close()`,
  updatedAt: '2026-04-13',
  tags: ['动量', '趋势', '追涨'],
  advancedConfig: { useMultiTimeframe: false, referencePeriod: '1d' }
}

export default strategy
