import type { ResearchStrategy } from './types'

const strategy: ResearchStrategy = {
  id: 'atr-intraday-breakout',
  name: 'ATR 日内突破策略',
  category: '突破',
  assetType: '期货',
  version: 'v1.0.2',
  summary: '以 30 分钟 ATR 构建动态上下轨，突破即入场，尾盘或反向突破时离场。',
  params: [
    {
      key: 'period_atr',
      label: 'ATR 周期',
      type: 'integer',
      defaultValue: 14,
      min: 2,
      max: 60,
      step: 1
    },
    {
      key: 'period_ma',
      label: '均线周期',
      type: 'integer',
      defaultValue: 14,
      min: 2,
      max: 120,
      step: 1
    },
    {
      key: 'atr_mult',
      label: 'ATR 倍数',
      type: 'number',
      defaultValue: 0.3,
      min: 0.1,
      max: 5,
      step: 0.1
    },
    { key: 'printlog', label: '输出日志', type: 'boolean', defaultValue: true }
  ],
  code: `import backtrader as bt

class ATRIntradayBreakoutStrategy(BaseStrategy):
    params = (
        ('period_atr', 14),
        ('period_ma', 14),
        ('atr_mult', 0.3),
        ('printlog', True),
    )

    def __init__(self):
        super().__init__()
        self.atr = bt.ind.ATR(period=self.p.period_atr)
        self.mid = bt.ind.SMA(period=self.p.period_ma)
        self.order = None

    def notify_order(self, order):
        super().notify_order(order)
        if order.status not in [order.Submitted, order.Accepted]:
            self.order = None

    def next(self):
        super().next()
        if self.order:
            return

        upper = self.mid[0] + self.atr[0] * self.p.atr_mult
        lower = self.mid[0] - self.atr[0] * self.p.atr_mult
        price = max(self.data.close[0], 0.01)
        size = max(1, int(self.broker.getcash() / price))

        if not self.position:
            if self.data.close[0] > upper and size > 0:
                self.order = self.buy(size=size)
            elif self.data.close[0] < lower and size > 0:
                self.order = self.sell(size=size)
        else:
            if self.position.size > 0 and self.data.close[0] < self.mid[0]:
                self.order = self.close()
            elif self.position.size < 0 and self.data.close[0] > self.mid[0]:
                self.order = self.close()`,
  updatedAt: '2026-04-13',
  tags: ['期货', 'ATR', '突破', '日内'],
  advancedConfig: { useMultiTimeframe: true, referencePeriod: '30m' }
}

export default strategy
