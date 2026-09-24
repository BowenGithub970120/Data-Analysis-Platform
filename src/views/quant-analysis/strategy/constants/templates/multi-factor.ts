/**
 * 策略模板库 — 多因子（多因子选股、动量旋转）
 *
 * 从 strategy-templates.ts 拆出，模板内容逐字保持不变；聚合顺序见 strategy-templates.ts。
 */
import type { StrategyCodeTemplate } from './template-types'

export const MULTI_FACTOR_TEMPLATE: StrategyCodeTemplate = {
  id: 'multi-factor',
  name: '多因子选股',
  description: '综合多个 Alpha 因子打分选股，按排名买入头部标的，定期调仓。',
  category: 'multi-factor',
  difficulty: 'advanced',
  tags: ['多因子', '选股', 'Alpha', '组合'],
  suitableFor: '结构化行情、量化选股',
  logic: '对全市场标的计算多个因子得分，加权求和后排序，买入排名前 N 的标的，月度调仓。',
  riskNote: '因子失效风险；需持续监控因子 IC 表现，及时淘汰失效因子。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: 多因子选股
# 来源: 策略模板库

class MultiFactorStrategy:
    """
    多因子打分选股策略
    综合多个因子得分，买入头部标的
    """

    params = dict(
        top_n=10,         # 持仓数量
        rebalance_days=20,  # 调仓周期
        factors=['alpha001', 'alpha042', 'alpha012'],  # 因子列表
        weights=[0.4, 0.3, 0.3],  # 因子权重
    )

    def __init__(self):
        self.day_count = 0

    def on_bar(self, bar):
        self.day_count += 1

        # 非调仓日跳过
        if self.day_count % self.params.rebalance_days != 0:
            return

        # 获取全市场标的
        universe = self.get_universe()
        scores = {}

        for symbol in universe:
            score = 0
            for factor_name, weight in zip(self.params.factors, self.params.weights):
                factor_val = self.get_factor(symbol, factor_name)
                if factor_val is not None:
                    score += factor_val * weight
            scores[symbol] = score

        # 按得分排序
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        top_symbols = [s for s, _ in ranked[:self.params.top_n]]

        # 调仓：卖出不在 top N 的，买入新进入 top N 的
        current_holdings = set(self.position.symbols)
        target_holdings = set(top_symbols)

        for sym in current_holdings - target_holdings:
            self.close(symbol=sym)

        for sym in target_holdings - current_holdings:
            self.buy(symbol=sym)
`
}

export const MOMENTUM_ROTATION_TEMPLATE: StrategyCodeTemplate = {
  id: 'momentum-rotation',
  name: '动量旋转',
  description: '多品种动量排名轮动策略，定期买入动量最强的 N 个品种，定期调仓。',
  category: 'multi-factor',
  difficulty: 'advanced',
  tags: ['动量', '轮动', '多品种', '组合'],
  suitableFor: '多品种组合、商品轮动',
  logic: '计算各品种过去 N 日动量（收益率），按动量排序，持有前 K 名，周期性调仓。',
  riskNote: '动量反转风险；需设置单品种仓位上限和止损，避免集中度过高。',
  code: `# -*- coding: utf-8 -*-
# 策略模板: 动量旋转
# 来源: 策略模板库

class MomentumRotationStrategy:
    """
    动量旋转策略
    每个调仓日：
      1. 计算各品种过去 lookback 日的动量（收益率）
      2. 按动量降序排序
      3. 持有前 top_k 名，等权配置
    """

    params = dict(
        lookback=20,          # 动量回看周期
        top_k=5,              # 持有品种数
        rebalance_days=10,    # 调仓周期
    )

    def __init__(self):
        self.day_count = 0
        self.price_history = {}  # symbol -> [close, ...]

    def on_bar(self, bar):
        self.day_count += 1

        # 记录各品种价格
        for sym in self.get_universe():
            close = self.get_close(sym)
            if close is not None:
                self.price_history.setdefault(sym, []).append(close)

        # 非调仓日跳过
        if self.day_count % self.params.rebalance_days != 0:
            return

        # 计算动量
        momenta = {}
        for sym, prices in self.price_history.items():
            if len(prices) >= self.params.lookback:
                momenta[sym] = (prices[-1] - prices[-self.params.lookback]) / prices[-self.params.lookback]

        if len(momenta) < self.params.top_k:
            return

        # 按动量降序排序
        ranked = sorted(momenta.items(), key=lambda x: x[1], reverse=True)
        target_symbols = {s for s, _ in ranked[:self.params.top_k]}

        # 调仓：卖出不在目标组合的品种
        current_holdings = set(self.position.symbols)
        for sym in current_holdings - target_symbols:
            self.close(symbol=sym)

        # 等权买入目标组合中的新品种
        for sym in target_symbols - current_holdings:
            self.buy(symbol=sym)
`
}
