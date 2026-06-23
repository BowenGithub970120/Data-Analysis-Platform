import type { ResearchStrategy } from './types'

const strategy: ResearchStrategy = {
  id: 'signal-sma-cross',
  name: '双均线信号策略',
  category: '趋势',
  assetType: '股票',
  version: 'v1.0.2',
  summary: '使用双均线交叉信号构建基础趋势策略，适合作为信号型策略模板。',
  params: [
    { key: 'sma1', label: '快均线', type: 'integer', defaultValue: 10, min: 2, max: 120, step: 1 },
    { key: 'sma2', label: '慢均线', type: 'integer', defaultValue: 20, min: 5, max: 240, step: 1 }
  ],
  code: `import backtrader as bt

class SmaCrossStrategy(BaseStrategy):
    params = (
        ('sma1', 10),
        ('sma2', 20),
    )

    def __init__(self):
        super().__init__()
        self.fast_sma = bt.ind.SMA(period=self.p.sma1)
        self.slow_sma = bt.ind.SMA(period=self.p.sma2)
        self.crossover = bt.ind.CrossOver(self.fast_sma, self.slow_sma)
        self.order = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status not in [order.Submitted, order.Accepted]:
            self.order = None

    def next(self):
        super().next()
        if self.order:
            return

        if not self.position:
            if self.crossover[0] > 0:
                size = max(1, int(self.broker.getcash() / max(self.data.close[0], 0.01)))
                if size > 0:
                    self.order = self.buy(size=size)
        else:
            if self.crossover[0] < 0:
                self.order = self.close()`,
  updatedAt: '2026-04-13',
  tags: ['股票', '均线', '信号'],
  advancedConfig: { useMultiTimeframe: false, referencePeriod: '1d' }
}

export default strategy
