import type { ResearchStrategy } from './types'

const strategy: ResearchStrategy = {
  id: 'ma-crossover',
  name: '双均线趋势策略',
  category: '趋势',
  assetType: '股票',
  version: 'v1.2.2',
  summary: '利用快慢均线交叉识别趋势切换，适合中短周期趋势跟随。',
  params: [
    {
      key: 'fast_period',
      label: '快线周期',
      type: 'integer',
      defaultValue: 5,
      min: 2,
      max: 120,
      step: 1
    },
    {
      key: 'slow_period',
      label: '慢线周期',
      type: 'integer',
      defaultValue: 20,
      min: 5,
      max: 250,
      step: 1
    },
    {
      key: 'stop_loss',
      label: '止损比例',
      type: 'number',
      defaultValue: 0.08,
      min: 0.01,
      max: 0.5,
      step: 0.01
    },
    {
      key: 'take_profit',
      label: '止盈比例',
      type: 'number',
      defaultValue: 0.15,
      min: 0.01,
      max: 1,
      step: 0.01
    }
  ],
  code: `import backtrader as bt

class MACrossStrategy(BaseStrategy):
    params = (
        ('fast_period', 5),
        ('slow_period', 20),
        ('stop_loss', 0.08),
        ('take_profit', 0.15),
    )

    def __init__(self):
        super().__init__()
        self.ma_fast = bt.ind.SMA(period=self.p.fast_period)
        self.ma_slow = bt.ind.SMA(period=self.p.slow_period)
        self.crossover = bt.ind.CrossOver(self.ma_fast, self.ma_slow)
        self.order = None
        self.entry_price = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status == order.Completed and order.isbuy():
            self.entry_price = order.executed.price
        elif order.status == order.Completed and not self.position:
            self.entry_price = None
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
            hit_stop = bool(self.entry_price) and self.data.close[0] <= self.entry_price * (1 - self.p.stop_loss)
            hit_target = bool(self.entry_price) and self.data.close[0] >= self.entry_price * (1 + self.p.take_profit)
            if self.crossover[0] < 0 or hit_stop or hit_target:
                self.order = self.close()`,
  updatedAt: '2026-04-13',
  tags: ['趋势', '均线', '经典'],
  advancedConfig: { useMultiTimeframe: false, referencePeriod: '1d' }
}

export default strategy
