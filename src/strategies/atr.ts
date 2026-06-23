import type { ResearchStrategy } from './types'

const strategy: ResearchStrategy = {
  id: 'atr',
  name: 'ATR 突破策略',
  category: '趋势',
  assetType: '期货',
  version: 'v1.0.2',
  summary: '利用 ATR 波动率指标设置动态止损的突破策略。',
  params: [
    { key: 'atr_period', label: 'ATR 周期', type: 'integer', defaultValue: 14 },
    { key: 'atr_mult', label: 'ATR 倍数', type: 'number', defaultValue: 2 },
    { key: 'use_trailing', label: '启用移动止损', type: 'boolean', defaultValue: true }
  ],
  code: `import backtrader as bt

class ATRBreakoutStrategy(BaseStrategy):
    params = (
        ('atr_period', 14),
        ('atr_mult', 2.0),
        ('use_trailing', True),
    )

    def __init__(self):
        super().__init__()
        self.highest = bt.ind.Highest(self.data.high, period=20)
        self.atr = bt.ind.ATR(period=self.p.atr_period)
        self.order = None
        self.stop_price = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status == order.Completed and order.isbuy() and self.position:
            self.stop_price = order.executed.price - self.p.atr_mult * self.atr[0]
        elif order.status == order.Completed and not self.position:
            self.stop_price = None
        if order.status not in [order.Submitted, order.Accepted]:
            self.order = None

    def next(self):
        super().next()
        if self.order:
            return

        price = max(self.data.close[0], 0.01)
        size = max(1, int(self.broker.getcash() / price))

        if not self.position:
            if self.data.close[0] > self.highest[-1] and size > 0:
                self.order = self.buy(size=size)
        else:
            current_stop = self.data.close[0] - self.p.atr_mult * self.atr[0]
            if self.p.use_trailing:
                self.stop_price = current_stop if self.stop_price is None else max(self.stop_price, current_stop)
            else:
                self.stop_price = self.stop_price if self.stop_price is not None else current_stop
            if self.stop_price is not None and self.data.close[0] < self.stop_price:
                self.order = self.close()`,
  updatedAt: '2026-04-13',
  tags: ['趋势', 'ATR', '止损', '期货'],
  advancedConfig: { useMultiTimeframe: true, referencePeriod: '30m' }
}

export default strategy
