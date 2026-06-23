import type { ResearchStrategy } from './types'

const strategy: ResearchStrategy = {
  id: 'sijia-four-price',
  name: '菲阿里四价策略',
  category: '突破',
  assetType: '期货',
  version: 'v1.0.2',
  summary: '结合前一日高低点与 ATR 止盈止损进行日内突破交易，并限制单日交易次数。',
  params: [
    {
      key: 'atr_period',
      label: 'ATR 周期',
      type: 'integer',
      defaultValue: 5,
      min: 2,
      max: 60,
      step: 1
    },
    {
      key: 'atr_mult_stoploss',
      label: 'ATR 止损倍数',
      type: 'number',
      defaultValue: 3,
      min: 0.5,
      max: 10,
      step: 0.1
    },
    {
      key: 'atr_mult_takeprofit',
      label: 'ATR 止盈倍数',
      type: 'number',
      defaultValue: 3,
      min: 0.5,
      max: 10,
      step: 0.1
    },
    { key: 'use_stop', label: '启用止盈止损', type: 'boolean', defaultValue: true },
    { key: 'printlog', label: '输出日志', type: 'boolean', defaultValue: true }
  ],
  code: `import backtrader as bt

class SijiaFourPriceStrategy(BaseStrategy):
    params = (
        ('atr_period', 5),
        ('atr_mult_stoploss', 3),
        ('atr_mult_takeprofit', 3),
        ('use_stop', True),
        ('printlog', True),
    )

    def __init__(self):
        super().__init__()
        self.atr = bt.ind.ATR(period=self.p.atr_period)
        self.prev_high = self.data.high(-1)
        self.prev_low = self.data.low(-1)
        self.entry_price = None
        self.order = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status == order.Completed and self.position:
            self.entry_price = order.executed.price
        elif order.status == order.Completed:
            self.entry_price = None
        if order.status not in [order.Submitted, order.Accepted]:
            self.order = None

    def next(self):
        super().next()
        if self.order:
            return

        upper = self.prev_high[0]
        lower = self.prev_low[0]
        price = max(self.data.close[0], 0.01)
        size = max(1, int(self.broker.getcash() / price))

        if not self.position:
            if self.data.close[0] > upper and size > 0:
                self.order = self.buy(size=size)
            elif self.data.close[0] < lower and size > 0:
                self.order = self.sell(size=size)
        elif self.p.use_stop and self.entry_price is not None:
            take_profit = self.atr[0] * self.p.atr_mult_takeprofit
            stop_loss = self.atr[0] * self.p.atr_mult_stoploss
            if self.position.size > 0:
                hit_take = self.data.close[0] >= self.entry_price + take_profit
                hit_stop = self.data.close[0] <= self.entry_price - stop_loss
            else:
                hit_take = self.data.close[0] <= self.entry_price - take_profit
                hit_stop = self.data.close[0] >= self.entry_price + stop_loss
            if hit_take or hit_stop:
                self.order = self.close()`,
  updatedAt: '2026-04-13',
  tags: ['期货', '突破', 'ATR', '日内'],
  advancedConfig: { useMultiTimeframe: true, referencePeriod: '30m' }
}

export default strategy
