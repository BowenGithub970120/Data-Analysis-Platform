import type { ResearchStrategy } from './types'

const strategy: ResearchStrategy = {
  id: 'rsi',
  name: 'RSI 超买超卖策略',
  category: '均值回归',
  assetType: '股票',
  version: 'v1.0.2',
  summary: 'RSI 低于 30 超卖买入，高于 70 超买卖出。',
  params: [
    { key: 'rsi_period', label: 'RSI 周期', type: 'integer', defaultValue: 14 },
    { key: 'oversold', label: '超卖阈值', type: 'number', defaultValue: 30 },
    { key: 'overbought', label: '超买阈值', type: 'number', defaultValue: 70 }
  ],
  code: `import backtrader as bt

class RSIStrategy(BaseStrategy):
    params = (
        ('rsi_period', 14),
        ('oversold', 30),
        ('overbought', 70),
    )

    def __init__(self):
        super().__init__()
        self.rsi = bt.ind.RSI(period=self.p.rsi_period)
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
            if self.rsi[0] < self.p.oversold:
                size = max(1, int(self.broker.getcash() / max(self.data.close[0], 0.01)))
                if size > 0:
                    self.order = self.buy(size=size)
        else:
            if self.rsi[0] > self.p.overbought:
                self.order = self.close()`,
  updatedAt: '2026-04-13',
  tags: ['均值回归', 'RSI', '逆势'],
  advancedConfig: { useMultiTimeframe: false, referencePeriod: '1d' }
}

export default strategy
