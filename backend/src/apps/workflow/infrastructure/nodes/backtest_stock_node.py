"""
股票回测节点

桥接说明：
  原始依赖 panda_backtest.main_workflow_stock.start / get_backtest_id
  已替换为本地桥接，调用当前项目的 BacktestRunner Protocol。

DDD 编排豁免：workflow 节点作为跨域编排层，直接导入 backtest/infrastructure
是合理的编排模式，不视为 DDD 分层违规。
"""

import logging
import uuid

import pandas as pd
from pydantic import BaseModel, Field, field_validator, model_validator

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node
from backend.src.apps.workflow.infrastructure.nodes._validators import validate_date_format, validate_date_range

logger = logging.getLogger(__name__)


@ui(
    factors={"input_type": "None"},
    code={"input_type": "text_field", "placeholder": "策略代码"},
    frequency={"input_type": "combobox", "options": ["1d"], "placeholder": "回测频率", "allow_link": False},
    start_capital={"input_type": "number_field", "placeholder": "请输入初始资金", "allow_link": False},
    standard_symbol={"input_type": "combobox", "options": ["上证指数", "沪深300", "中证500", "中证1000"]},
    commission_rate={"input_type": "number_field", "placeholder": "请输入佣金率", "allow_link": False},
    start_date={"input_type": "date_field", "placeholder": "开始日期", "allow_link": False},
    end_date={"input_type": "date_field", "placeholder": "结束日期", "allow_link": False},
)
class StockBacktestInputModel(BaseModel):
    code: str = Field(default="", title="策略代码")
    factors: pd.DataFrame = Field(default_factory=pd.DataFrame, title="因子值")
    start_capital: int = Field(default=10000000, title="初始资金")
    standard_symbol: str = Field(default="上证指数", title="基准指数")
    commission_rate: int = Field(default=1, title="佣金率")
    frequency: str = Field(default="1d", title="回测频率")
    start_date: str = Field(default="20241001", title="回测开始时间")
    end_date: str = Field(default="20241231", title="回测结束时间")

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("factors")
    @classmethod
    def validate_df_factor(cls, v):
        if not isinstance(v, pd.DataFrame):
            raise ValueError("factors must be a pandas DataFrame")
        return v

    @field_validator("start_date", "end_date")
    @classmethod
    def _validate_date(cls, v):
        return validate_date_format(v)

    @model_validator(mode="after")
    def _validate_date_range(self):
        validate_date_range(self.start_date, self.end_date, max_years=3)
        return self


class StockBacktestOutputModel(BaseModel):
    """股票回测输出模型

    Q-P0.7：历史实现只回填一个随机 uuid（backtest_id），把真实回测结果丢弃，
    调用方无法判断回测成败与收益。现补充真实指标与完整结果。
    """

    backtest_id: str = Field(default="error", title="回测id")
    status: str = Field(default="unknown", title="执行状态")
    total_return: float = Field(default=0.0, title="总收益率")
    sharpe_ratio: float = Field(default=0.0, title="夏普比率")
    max_drawdown: float = Field(default=0.0, title="最大回撤")
    result: dict = Field(default_factory=dict, title="完整回测结果")


def _to_float(value: object, default: float = 0.0) -> float:
    """把引擎返回的指标安全转成 float（兼容 "10.00%" 这类字符串）。"""
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace("%", "").replace("¥", "").replace(",", "")
    if not text:
        return default
    try:
        return float(text)
    except ValueError:
        return default


def _run_backtest_bridge(
    backtest_id: str,
    code: str,
    start_date: str,
    end_date: str,
    frequency: str,
    start_capital: int,
    standard_symbol: str,
    commission_rate: int,
    df_factor: pd.DataFrame,
) -> dict:
    """股票回测桥接函数

    替代 panda_backtest.main_workflow_stock.start。
    构造 BacktestRequest 格式的快照字典，调用 BacktestRunner Protocol 实现。
    """
    snapshot = {
        "strategy_code": code,
        "start_date": start_date,
        "end_date": end_date,
        "period": frequency,
        "initial_capital": float(start_capital),
        "benchmark_symbol": standard_symbol,
        "commission": float(commission_rate) / 10000.0,
        "df_factor": df_factor,
    }
    logger.info("股票回测桥接: backtest_id=%s, 参数已构造完成", backtest_id)

    try:
        from backend.src.apps.backtest.api.experiment_port import BacktraderAdapter

        runner = BacktraderAdapter()
        result = runner.run_strategy_snapshot(snapshot, start_date, end_date)
        logger.info(
            "股票回测桥接: 回测完成, total_return=%.4f, sharpe=%.2f",
            result.get("total_return", 0.0),
            result.get("sharpe_ratio", 0.0),
        )
        return result
    except Exception as e:
        logger.error("股票回测桥接: 回测执行失败, backtest_id=%s, error=%s", backtest_id, e)
        raise


@work_node(name="股票回测", group="05-回测相关", type="general", box_color="yellow")
class StockBacktestControl(BaseWorkNode):
    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return StockBacktestInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return StockBacktestOutputModel

    def run(self, input: BaseModel) -> BaseModel:
        # backtest_id 在此处是**本次运行的关联号**（用于日志串联），
        # 真实回测指标来自桥接函数的返回结果。
        backtest_id = uuid.uuid4().hex[:12]
        result = _run_backtest_bridge(
            backtest_id=backtest_id,
            code=input.code,
            start_date=input.start_date,
            end_date=input.end_date,
            frequency=input.frequency,
            start_capital=input.start_capital,
            standard_symbol=input.standard_symbol,
            commission_rate=input.commission_rate,
            df_factor=input.factors,
        )
        summary = result.get("summary") if isinstance(result, dict) else None
        summary = summary if isinstance(summary, dict) else {}
        return StockBacktestOutputModel(
            backtest_id=str(backtest_id),
            status=str((result or {}).get("status") or "completed") if isinstance(result, dict) else "unknown",
            total_return=_to_float(summary.get("total_return")),
            sharpe_ratio=_to_float(summary.get("sharpe_ratio")),
            max_drawdown=_to_float(summary.get("max_drawdown")),
            result=result if isinstance(result, dict) else {},
        )
