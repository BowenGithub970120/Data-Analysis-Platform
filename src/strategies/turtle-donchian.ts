import type { ResearchStrategy } from './types'

const strategy: ResearchStrategy = {
  id: 'turtle-donchian',
  name: '唐奇安海龟趋势策略',
  category: '趋势',
  assetType: '股票',
  version: 'v1.0.2',
  summary: '使用唐奇安通道突破入场、ATR 控制仓位与止损，支持分批加仓的经典海龟思路。',
  params: [
    {
      key: 'donchian_hi_period',
      label: '上轨周期',
      type: 'integer',
      defaultValue: 20,
      min: 5,
      max: 120,
      step: 1
    },
    {
      key: 'donchian_lo_period',
      label: '下轨周期',
      type: 'integer',
      defaultValue: 10,
      min: 5,
      max: 120,
      step: 1
    },
    {
      key: 'atr_period',
      label: 'ATR 周期',
      type: 'integer',
      defaultValue: 14,
      min: 2,
      max: 60,
      step: 1
    },
    {
      key: 'risk_ratio',
      label: '单次风险占比',
      type: 'number',
      defaultValue: 0.01,
      min: 0.001,
      max: 0.1,
      step: 0.001
    },
    {
      key: 'max_add_times',
      label: '最大加仓次数',
      type: 'integer',
      defaultValue: 5,
      min: 1,
      max: 10,
      step: 1
    }
  ],
  code: `import backtrader as bt

class TurtleDonchianStrategy(BaseStrategy):
    params = (
        ('donchian_hi_period', 20),
        ('donchian_lo_period', 10),
        ('atr_period', 14),
        ('risk_ratio', 0.01),
        ('max_add_times', 5),
    )

    def __init__(self):
        super().__init__()
        self.upper = bt.ind.Highest(self.data.high, period=self.p.donchian_hi_period)
        self.lower = bt.ind.Lowest(self.data.low, period=self.p.donchian_lo_period)
        self.atr = bt.ind.ATR(period=self.p.atr_period)
        self.add_times = 0
        self.order = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status == order.Completed and not self.position:
            self.add_times = 0
        if order.status not in [order.Submitted, order.Accepted]:
            self.order = None

    def next(self):
        super().next()
        if self.order:
            return

        price = max(self.data.close[0], 0.01)
        atr_value = max(self.atr[0], 0.01)
        cash = self.broker.getcash()
        unit_size = max(1, int((cash * self.p.risk_ratio) / atr_value))

        if not self.position:
            if self.data.close[0] > self.upper[-1] and unit_size > 0:
                self.order = self.buy(size=unit_size)
                self.add_times = 1
        else:
            stop_price = self.position.price - atr_value * 2
            add_trigger = self.position.price + atr_value * 0.5
            if self.data.close[0] < stop_price or self.data.close[0] < self.lower[-1]:
                self.order = self.close()
            elif self.add_times < self.p.max_add_times and self.data.close[0] > add_trigger:
                max_affordable = max(1, int(cash / price))
                add_size = min(unit_size, max_affordable)
                if add_size > 0:
                    self.order = self.buy(size=add_size)
                    self.add_times += 1`,
  updatedAt: '2026-04-13',
  tags: ['股票', '海龟', '唐奇安', 'ATR'],
  advancedConfig: { useMultiTimeframe: false, referencePeriod: '1d' }
}

export default strategy
