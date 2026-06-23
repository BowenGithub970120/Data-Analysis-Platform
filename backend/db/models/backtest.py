"""
回测历史 ORM Model
==================
对应原表 backtest_history（database/data/backtest_history.db）
"""

from datetime import datetime

from sqlalchemy import (
    Column,
    Float,
    Index,
    String,
    Text,
)

from backend.db.engine import Base


class BacktestHistory(Base):
    __tablename__ = "backtest_history"

    # 主键 & 基本信息
    id = Column(String, primary_key=True)
    strategy_id = Column(String, index=True)
    strategy_name = Column(String(100), nullable=False)
    strategy_type = Column(String(50), nullable=False)
    asset_type = Column(String(20), nullable=False, default="stock")
    stock_code = Column(String(20), nullable=False, default="")
    stock_name = Column(String(50), nullable=False, default="")
    start_date = Column(String(20), nullable=False, default="")
    end_date = Column(String(20), nullable=False, default="")

    # 核心指标
    total_return = Column(Float, nullable=False, default=0)
    annual_return = Column(Float, nullable=False, default=0)
    max_drawdown = Column(Float, nullable=False, default=0)
    sharpe_ratio = Column(Float, nullable=False, default=0)
    win_rate = Column(Float, nullable=False, default=0)
    profit_loss_ratio = Column(Float, nullable=False, default=0)
    calmar_ratio = Column(Float, nullable=False, default=0)

    # JSON 序列化字段
    returns_json = Column(Text, default="[]")
    equity_curve_json = Column(Text, default="[]")
    timestamps_json = Column(Text, default="[]")
    trades_json = Column(Text, default="[]")
    summary_json = Column(Text)

    # 扩展指标
    alpha = Column(Float)
    beta = Column(Float)
    volatility = Column(Float)
    benchmark_symbol = Column(String(20), default="")
    benchmark_returns_json = Column(Text, default="[]")
    relative_return = Column(Float)
    note = Column(Text)

    # 时间戳
    created_at = Column(String(30), nullable=False, default=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    __table_args__ = (Index("idx_bh_created_at", "created_at"),)

    def to_frontend_dict(self) -> dict:
        """转换为前端兼容的字典（驼峰命名 + JSON 展开）。"""
        import json as _json

        def _safe_json(val, default=None):
            try:
                return _json.loads(val) if val else default
            except (_json.JSONDecodeError, TypeError):
                return default

        return {
            "id": self.id,
            "strategyId": self.strategy_id,
            "strategyName": self.strategy_name,
            "strategyType": self.strategy_type,
            "assetType": self.asset_type,
            "stockCode": self.stock_code,
            "stockName": self.stock_name,
            "startDate": self.start_date,
            "endDate": self.end_date,
            "totalReturn": self.total_return,
            "annualReturn": self.annual_return,
            "maxDrawdown": self.max_drawdown,
            "sharpeRatio": self.sharpe_ratio,
            "winRate": self.win_rate,
            "profitLossRatio": self.profit_loss_ratio,
            "calmarRatio": self.calmar_ratio,
            "returns": _safe_json(self.returns_json, []),
            "equityCurve": _safe_json(self.equity_curve_json, []),
            "timestamps": _safe_json(self.timestamps_json, []),
            "trades": _safe_json(self.trades_json, []),
            "summary": _safe_json(self.summary_json),
            "alpha": self.alpha,
            "beta": self.beta,
            "volatility": self.volatility,
            "benchmarkSymbol": self.benchmark_symbol,
            "benchmarkReturns": _safe_json(self.benchmark_returns_json, []),
            "relativeReturn": self.relative_return,
            "note": self.note,
            "createdAt": self.created_at,
        }
