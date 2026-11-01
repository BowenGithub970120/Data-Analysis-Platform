# 市场情绪稳定性日内择时 (Market Sentiment Stability Intraday Timing)

## 策略简介

基于 MSS（市场情绪稳定性）阈值与早/午盘趋势方向进行日内开仓，支持单时段或双时段开仓，并设置固定止损阈值。

## 策略原理

### 指标构成

**MSS 情绪稳定性**

- 以「当根涨跌幅」与「观察窗口内的价格变化方向」共同刻画情绪稳定性
- 默认阈值：0.0009

**观察窗口**

- 早盘观察窗口 `obs_window`（默认 50）
- 午盘观察窗口 `noon_obs_window`（默认 51）

### 交易逻辑

#### 入场条件

- 做多：当前收盘价高于 `obs_window` 根之前，且当根涨幅超过 `mss_threshold`
- 做空：`open_twice` 为真时，当前收盘价低于 `noon_obs_window` 根之前，且当根跌幅超过 `mss_threshold`

#### 出场条件

- 持仓浮动亏损（相对开仓价）达到 `stop_loss_threshold` 时平仓

### 时段参数

- 早盘：`morning_begin` ~ `morning_end`（默认 09:16:00 ~ 11:30:00）
- 午盘：`afternoon_begin` ~ `afternoon_end`（默认 11:12:00 ~ 15:15:00）

## 策略参数

| 参数                | 默认值   | 说明           |
| ------------------- | -------- | -------------- |
| mss_threshold       | 0.0009   | MSS 阈值       |
| stop_loss_threshold | -0.005   | 止损阈值       |
| transaction_cost    | 0.0002   | 交易成本       |
| open_twice          | true     | 是否双时段开仓 |
| obs_window          | 50       | 早盘观察窗口   |
| noon_obs_window     | 51       | 午盘观察窗口   |
| morning_begin       | 09:16:00 | 早盘开始时间   |
| morning_end         | 11:30:00 | 早盘结束时间   |
| afternoon_begin     | 11:12:00 | 午盘开始时间   |
| afternoon_end       | 15:15:00 | 午盘结束时间   |

## 适用场景

### 最佳适用

- 日内波动规律性较强的期货品种
- 情绪驱动明显、开盘方向延续性较好的品种

### 不适用场景

- 无日内数据的日频回测
- 时段参数与实际交易时段不匹配的场景

## 风险提示

1. **时段参数依赖**：早/午盘时间窗需与真实交易时段一致，否则信号失真
2. **止损阈值固定**：单一时点止损，遇跳空可能有滑点
3. **观察窗口敏感**：窗口长度直接影响信号频率与稳健性

## 迁移说明

本策略由前端预置研究策略（`src/strategies/market-sentiment-stability.ts`）迁移为策略库目录，参数与逻辑保持一致。
