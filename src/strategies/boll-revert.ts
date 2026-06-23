import type { ResearchStrategy } from './types'

const strategy: ResearchStrategy = {
  id: 'boll-revert',
  name: '布林带均值回归',
  category: '均值回归',
  assetType: '股票',
  version: 'v0.9.5',
  summary: '价格偏离布林带上下轨后回归中轨，适合震荡区间。',
  params: [
    {
      key: 'period',
      label: '布林周期',
      type: 'integer',
      defaultValue: 20,
      min: 5,
      max: 120,
      step: 1
    },
    {
      key: 'std_dev',
      label: '标准差倍数',
      type: 'number',
      defaultValue: 2,
      min: 0.5,
      max: 5,
      step: 0.1
    },
    { key: 'exit_mid', label: '回归中轨平仓', type: 'boolean', defaultValue: true }
  ],
  code: `import backtrader as bt

class BollingerBandsStrategy(BaseStrategy):
    params = (
        ('period', 20),
        ('std_dev', 2),
        ('exit_mid', True),
    )

    def __init__(self):
        super().__init__()
        self.boll = bt.ind.BollingerBands(period=self.p.period, devfactor=self.p.std_dev)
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
            if self.data.close[0] < self.boll.lines.bot[0]:
                size = max(1, int(self.broker.getcash() / max(self.data.close[0], 0.01)))
                if size > 0:
                    self.order = self.buy(size=size)
        else:
            if self.p.exit_mid and self.data.close[0] > self.boll.lines.mid[0]:
                self.order = self.close()
            elif self.data.close[0] > self.boll.lines.top[0]:
                self.order = self.close()`,
  updatedAt: '2026-04-13',
  tags: ['均值回归', '布林带', '震荡'],
  advancedConfig: { useMultiTimeframe: false, referencePeriod: '1d' }
}

export default strategy
