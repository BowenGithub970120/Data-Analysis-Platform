/**
 * 策略模板库 — 套利 / 网格（网格交易）
 *
 * 从 strategy-templates.ts 拆出，模板内容逐字保持不变；聚合顺序见 strategy-templates.ts。
 */
import type { StrategyCodeTemplate } from './template-types'

export const GRID_TEMPLATE: StrategyCodeTemplate = {
  id: 'grid',
  name: '网格交易',
  description: '在预设价格区间内设置等距网格，价格下跌买入、上涨卖出，赚取波动收益。',
  category: 'arbitrage',
  difficulty: 'beginner',
  tags: ['网格', '震荡', '自动化'],
  suitableFor: '震荡市、区间行情',
  logic: '设定价格上下限和网格层数，价格每下跌一格买入一份，每上涨一格卖出一份。',
  riskNote: '价格突破网格区间后可能产生较大浮亏，建议设定总仓位上限和止损线。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: 网格交易
# 来源: 策略模板库

class GridStrategy:
    """
    网格交易策略
    在价格区间内等距布网，低买高卖
    """

    params = dict(
        grid_low=90,     # 网格下限
        grid_high=110,   # 网格上限
        grid_levels=10,  # 网格层数
        base_size=100,   # 每格数量
    )

    def __init__(self):
        self.grid_step = (self.params.grid_high - self.params.grid_low) / self.params.grid_levels
        self.last_grid_idx = -1

    def on_bar(self, bar):
        if bar.close < self.params.grid_low or bar.close > self.params.grid_high:
            return  # 超出网格区间

        # 计算当前价格所在的网格索引
        grid_idx = int((bar.close - self.params.grid_low) / self.grid_step)
        grid_idx = max(0, min(self.params.grid_levels - 1, grid_idx))

        if self.last_grid_idx < 0:
            self.last_grid_idx = grid_idx
            return

        # 价格下跌到更低的网格 → 买入
        if grid_idx < self.last_grid_idx:
            levels = self.last_grid_idx - grid_idx
            size = levels * self.params.base_size
            self.buy(size=size)

        # 价格上涨到更高的网格 → 卖出
        elif grid_idx > self.last_grid_idx:
            levels = grid_idx - self.last_grid_idx
            size = min(levels * self.params.base_size, self.position.size)
            if size > 0:
                self.sell(size=size)

        self.last_grid_idx = grid_idx
`
}
