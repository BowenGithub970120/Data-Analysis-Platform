"""
Backtest 业务域 - Model 层
============================
Pydantic 请求和响应模型定义。

从 routers/quant/backtrader_schemas.py 迁移至此处，
原文件保留 re-export 以保持向后兼容。

2026-06-06 重构：将 BacktestRequest 从 85 字段拆分为：
  - BacktestRequest（核心 30 字段）：市场/资金/佣金/执行
  - StrategyParams（策略参数子模型）：各策略特定参数
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

# ── 策略参数子模型 ─────────────────────────────────────────────────────────────


class GridParams(BaseModel):
    """网格策略参数"""

    grid_size: float | None = Field(None, description="网格间距比例")
    grid_count: int | None = Field(None, description="网格层数")
    upper_price: float | None = Field(None, description="价格上限")
    lower_price: float | None = Field(None, description="价格下限")
    base_price: float | None = Field(None, description="基准价格")
    base_volume: int | None = Field(None, description="基础交易量")
    max_position: int | None = Field(None, description="最大持仓")


class MACrossParams(BaseModel):
    """双均线策略参数"""

    fast_period: int | None = Field(None, description="快线周期")
    slow_period: int | None = Field(None, description="慢线周期")


class SMAParams(BaseModel):
    """SMA 策略参数"""

    maperiod: int | None = Field(None, description="均线周期")
    exitbars: int | None = Field(None, description="持有 K 线数")
    hold_bars: int | None = Field(None, description="持仓K线数量")


class RUMIParams(BaseModel):
    """RUMI 策略参数"""

    fast_window: int | None = Field(None, description="快线窗口")
    slow_window: int | None = Field(None, description="慢线窗口")
    atr_window: int | None = Field(None, description="ATR 窗口")
    risk_appetite: float | None = Field(None, description="风险偏好")
    contract_size: int | None = Field(None, description="合约乘数")
    max_holding_window: int | None = Field(None, description="最大持仓周期")
    rumi_window: int | None = Field(None, description="平滑窗口")
    capital: float | None = Field(None, description="资金参数")


class IntradayParams(BaseModel):
    """日内策略参数"""

    period_atr: int | None = Field(None, description="ATR 周期")
    printlog: bool | None = Field(None, description="是否打印日志")
    open_twice: bool | None = Field(None, description="是否双时段开仓")
    obs_window: int | None = Field(None, description="观察窗口")
    noon_obs_window: int | None = Field(None, description="午盘观察窗口")
    morning_begin: str | None = Field(None, description="早盘开始时间")
    morning_end: str | None = Field(None, description="早盘结束时间")
    afternoon_begin: str | None = Field(None, description="午盘开始时间")
    afternoon_end: str | None = Field(None, description="午盘结束时间")
    trade_start_time: str | None = Field(None, description="交易开始时间")
    force_close_time: str | None = Field(None, description="强制平仓时间")


class BollingerParams(BaseModel):
    """布林带策略参数"""

    period_value: int | None = Field(None, description="周期值")
    devfactor: float | None = Field(None, description="标准差倍数")


class RSIParams(BaseModel):
    """RSI 策略参数"""

    oversold: int | None = Field(None, description="超卖阈值")
    overbought: int | None = Field(None, description="超买阈值")


class MomentumParams(BaseModel):
    """动量策略参数"""

    threshold: float | None = Field(None, description="阈值")


class DonchianParams(BaseModel):
    """Donchian 通道策略参数"""

    entry_period: int | None = Field(None, description="突破入场周期")
    exit_period: int | None = Field(None, description="突破出场周期")


class RiskParams(BaseModel):
    """风险管理参数"""

    atr_period: int | None = Field(None, description="ATR 周期")
    atr_mult: float | None = Field(None, description="ATR 倍数")
    risk_pct: float | None = Field(None, description="风险比例")
    max_pyramids: int | None = Field(None, description="最大加仓次数")
    trailing_percent: float | None = Field(None, description="移动止损百分比")
    use_stop: bool | None = Field(None, description="是否启用止盈止损")
    atr_mult_stoploss: float | None = Field(None, description="止损 ATR 倍数")
    atr_mult_takeprofit: float | None = Field(None, description="止盈 ATR 倍数")


class SignalParams(BaseModel):
    """信号策略参数"""

    sma1: int | None = Field(None, description="快均线")
    sma2: int | None = Field(None, description="慢均线")
    rev: bool | None = Field(None, description="是否启用反转")


class StrategyParams(BaseModel):
    """策略参数聚合（按策略类型拆分）"""

    macross: MACrossParams | None = Field(None, description="双均线策略")
    sma: SMAParams | None = Field(None, description="SMA 策略")
    rumi: RUMIParams | None = Field(None, description="RUMI 策略")
    intraday: IntradayParams | None = Field(None, description="日内策略")
    bollinger: BollingerParams | None = Field(None, description="布林带策略")
    rsi: RSIParams | None = Field(None, description="RSI 策略")
    momentum: MomentumParams | None = Field(None, description="动量策略")
    donchian: DonchianParams | None = Field(None, description="Donchian 策略")
    risk: RiskParams | None = Field(None, description="风险管理")
    signal: SignalParams | None = Field(None, description="信号策略")
    grid: GridParams | None = Field(None, description="网格策略")
    params: dict[str, Any] | None = Field(None, description="通用策略参数对象（兼容模式）")


# ── 请求模型 ─────────────────────────────────────────────────────────────────


class BacktestRequest(BaseModel):
    """回测请求模型（2026-06-06 重构：策略参数拆分到 strategy_params）"""

    # 市场/标的
    symbol: str = Field(..., description="股票代码，如 000001.SZ")
    benchmark_symbol: str | None = Field(None, description="基准代码，用于计算 Alpha/Beta/信息比率")
    batch_symbols: list[str] | None = Field(None, description="批量回测标的列表")
    asset_type: str | None = Field(None, description="资产类型：stock/futures/options")
    data_profile: str | None = Field(None, description="数据画像：ohlcv / bond_premium / fear_greed_sentiment 等")
    required_columns: list[str] | None = Field(None, description="显式声明所需列，通常由策略元数据自动填充")

    # 策略
    strategy: str = Field(..., description="策略名称，如 MACross, BollingerBand, RSI, Momentum, Grid")
    strategy_type: str | None = Field(None, description="策略子类型，如 grid（兼容 EasyXT）")
    strategy_code: str | None = Field(None, description="用户自定义策略代码（Python/Backtrader）")

    # 日期/资金
    start_date: str = Field(..., description="开始日期 YYYY-MM-DD")
    end_date: str = Field(..., description="结束日期 YYYY-MM-DD")
    initial_capital: float = Field(100000, description="初始资金")

    # 佣金/税费
    commission: float = Field(0.001, description="手续费率")
    commission_template: str | None = Field("stock_a_share", description="佣金模板")
    stamp_duty: float | None = Field(0.001, description="印花税")
    min_commission: float | None = Field(5.0, description="最低佣金")
    futures_fee_mode: str | None = Field("value", description="期货手续费模式：value/fixed")
    futures_fee_per_lot: float | None = Field(10.0, description="期货按手固定手续费")

    # 周期/时间框架
    period: str = Field("1d", description="主K线周期，如 1d/1w/1m/5m/15m/30m/60m")
    reference_period: str | None = Field(None, description="参考周期，如 1d/30m")
    use_multi_timeframe: bool = Field(False, description="是否启用多时间框架")

    # 数据源
    data_source: str | None = Field("akshare", description="数据源类型：akshare / xtquant / csv")
    csv_path: str | None = Field(None, description="服务器侧 CSV 文件路径，仅内部使用")

    # 滑点/流动性
    slippage_mode: str | None = Field("none", description="滑点模式：none/percent/fixed")
    slippage_value: float | None = Field(0.0, description="滑点值")
    slip_open: bool | None = Field(True, description="是否对开盘价应用滑点")
    slip_match: bool | None = Field(True, description="是否在价格区间内撮合")
    slip_out: bool | None = Field(False, description="是否允许超出价格区间成交")
    slip_limit: bool | None = Field(True, description="是否对限价单应用滑点")
    liquidity_limit_mode: str | None = Field("none", description="流动性限制模式")
    liquidity_limit_value: float | None = Field(0.0, description="流动性限制值")
    liquidity_minmov: float | None = Field(0.01, description="BarPointPerc 最小变动单位")

    # 执行
    execution_mode: str | None = Field("default", description="成交时机模式")

    # 策略参数（拆分为子模型）
    strategy_params: StrategyParams | None = Field(None, description="策略参数（按策略类型拆分）")


class BacktestResponse(BaseModel):
    """回测响应模型"""

    data: dict[str, Any] | None = None
    error: str | None = None
    message: str = "success"


class BatchBacktestRequest(BaseModel):
    """批量回测请求"""

    symbol_list: list[str]
    base_request: BacktestRequest


class OptimizeBacktestRequest(BaseModel):
    """参数优化请求"""

    base_request: BacktestRequest
    param_grid: dict[str, list[Any]]
    objective: str | None = "sharpe_ratio"
    top_k: int | None = 10
    constraints: list[dict[str, Any]] | None = None
    execution: dict[str, Any] | None = None


class BacktestHistoryRecord(BaseModel):
    """回测历史记录"""

    id: str
    strategyId: str | None = None
    strategyName: str
    strategyType: str
    assetType: str
    stockCode: str
    stockName: str
    startDate: str
    endDate: str
    totalReturn: float = 0.0
    annualReturn: float = 0.0
    maxDrawdown: float = 0.0
    sharpeRatio: float = 0.0
    winRate: float = 0.0
    profitLossRatio: float = 0.0
    calmarRatio: float = 0.0
    returns: list[float] = Field(default_factory=list)
    equityCurve: list[float] = Field(default_factory=list)
    timestamps: list[str] = Field(default_factory=list)
    trades: list[dict[str, Any]] = Field(default_factory=list)
    createdAt: str | None = None
    summary: dict[str, Any] | None = None
    alpha: float | None = None
    beta: float | None = None
    volatility: float | None = None
    benchmarkSymbol: str | None = None
    benchmarkReturns: list[float] = Field(default_factory=list)
    relativeReturn: float | None = None
    note: str | None = None
