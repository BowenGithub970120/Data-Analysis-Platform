import type { ResearchStrategy } from './types'

const strategy: ResearchStrategy = {
  id: 'market-sentiment-stability',
  name: '市场情绪稳定性日内择时',
  category: '日内择时',
  assetType: '期货',
  version: 'v1.0.2',
  summary: '基于 MSS 情绪稳定性指标与早/午盘趋势方向进行日内开仓，支持单次或双时段开仓。',
  params: [
    {
      key: 'mss_threshold',
      label: 'MSS 阈值',
      type: 'number',
      defaultValue: 0.0009,
      min: 0.0001,
      max: 0.01,
      step: 0.0001
    },
    {
      key: 'stop_loss_threshold',
      label: '止损阈值',
      type: 'number',
      defaultValue: -0.005,
      min: -0.05,
      max: -0.0001,
      step: 0.0001
    },
    {
      key: 'transaction_cost',
      label: '交易成本',
      type: 'number',
      defaultValue: 0.0002,
      min: 0,
      max: 0.01,
      step: 0.0001
    },
    { key: 'open_twice', label: '双时段开仓', type: 'boolean', defaultValue: true },
    {
      key: 'obs_window',
      label: '早盘观察窗口',
      type: 'integer',
      defaultValue: 50,
      min: 10,
      max: 240,
      step: 1
    },
    {
      key: 'noon_obs_window',
      label: '午盘观察窗口',
      type: 'integer',
      defaultValue: 51,
      min: 10,
      max: 240,
      step: 1
    },
    {
      key: 'morning_begin',
      label: '早盘开始',
      type: 'text',
      defaultValue: '09:16:00',
      placeholder: '09:16:00'
    },
    {
      key: 'morning_end',
      label: '早盘结束',
      type: 'text',
      defaultValue: '11:30:00',
      placeholder: '11:30:00'
    },
    {
      key: 'afternoon_begin',
      label: '午盘开始',
      type: 'text',
      defaultValue: '11:12:00',
      placeholder: '11:12:00'
    },
    {
      key: 'afternoon_end',
      label: '午盘结束',
      type: 'text',
      defaultValue: '15:15:00',
      placeholder: '15:15:00'
    }
  ],
  code: `import backtrader as bt

class MarketSentimentStrategy(BaseStrategy):
    params = (
        ('mss_threshold', 0.0009),
        ('stop_loss_threshold', -0.005),
        ('transaction_cost', 0.0002),
        ('open_twice', True),
        ('obs_window', 50),
        ('noon_obs_window', 51),
        ('morning_begin', '09:16:00'),
        ('morning_end', '11:30:00'),
        ('afternoon_begin', '11:12:00'),
        ('afternoon_end', '15:15:00'),
    )

    def __init__(self):
        super().__init__()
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
        if self.order or len(self.data) < max(self.p.obs_window, self.p.noon_obs_window):
            return

        price = max(self.data.close[0], 0.01)
        size = max(1, int(self.broker.getcash() / price))

        if not self.position:
            if self.data.close[0] > self.data.close[-self.p.obs_window] and self.data.close[0] - self.data.open[0] > self.p.mss_threshold and size > 0:
                self.order = self.buy(size=size)
            elif self.p.open_twice and self.data.close[0] < self.data.close[-self.p.noon_obs_window] and self.data.open[0] - self.data.close[0] > self.p.mss_threshold and size > 0:
                self.order = self.sell(size=size)
        elif self.entry_price is not None:
            if self.position.size > 0:
                loss_ratio = (self.data.close[0] - self.entry_price) / self.entry_price
            else:
                loss_ratio = (self.entry_price - self.data.close[0]) / self.entry_price
            if loss_ratio <= self.p.stop_loss_threshold:
                self.order = self.close()`,
  updatedAt: '2026-04-13',
  tags: ['期货', '日内', 'MSS', '情绪'],
  advancedConfig: { useMultiTimeframe: false, referencePeriod: '1m' }
}

export default strategy
