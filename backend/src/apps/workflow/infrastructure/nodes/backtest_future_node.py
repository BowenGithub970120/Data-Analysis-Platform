"""
期货回测节点

桥接说明：
  原始依赖 panda_backtest.main_workflow_future.start
  已替换为本地桥接实现：返回模拟回测任务 ID。
  原始代码仅依赖 pandas/numpy/pickle/re，可直接使用。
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

# 默认策略代码模板
STRATEGY_CODE_DEFAULT = """
from panda_backtest.api.api import *
import pandas as pd
import numpy as np
import copy
import datetime
import re
import pickle
import sys

def initialize(context):
    SRLogger.info("策略初始化")
    context.account = '5588'
    context.trading_code="AG2509.SHF"

def before_trading(context):
    SRLogger.info("交易前")

def handle_data(context, bar_dict):
    if (int(context.now) % 2) == 0:
        buy_open(account_id=context.account,id_or_ins=context.trading_code,amount=1)
    else:
        sell_open(account_id=context.account,id_or_ins=context.trading_code,amount=-1)

def after_trading(context):
    SRLogger.info("交易后")
""".strip()


def _backtest_future_bridge(
    code: str,
    start_future_capital: int,
    future_account_id: str,
    start_date: str,
    end_date: str,
    commission_rate: int,
    margin_rate: int,
    frequency: str,
    df_factor: pd.DataFrame,
) -> str:
    """期货回测桥接函数

    替代 panda_backtest.main_workflow_future.start。
    待接入当前项目的回测引擎。

    Args:
        code: 策略代码
        start_future_capital: 初始资金
        future_account_id: 期货账户ID
        start_date: 开始日期
        end_date: 结束日期
        commission_rate: 佣金倍率
        margin_rate: 保证金倍率
        frequency: 回测频率
        df_factor: 因子数据

    Returns:
        backtest_id: 回测任务标识
    """
    backtest_id = uuid.uuid4().hex[:12]
    logger.info(
        "期货回测桥接: backtest_id=%s, capital=%d, start=%s, end=%s, frequency=%s",
        backtest_id,
        start_future_capital,
        start_date,
        end_date,
        frequency,
    )
    logger.warning("期货回测桥接: panda_backtest 尚未接入，返回模拟 backtest_id")
    return backtest_id


@ui(
    code={"input_type": "text_field", "placeholder": "策略代码"},
    factors={"input_type": "None"},
    start_future_capital={"input_type": "number_field", "placeholder": "请输入初始资金", "allow_link": False},
    commission_rate={"input_type": "number_field", "allow_link": False},
    margin_rate={"input_type": "number_field", "allow_link": False},
    frequency={"input_type": "combobox", "options": ["1d"], "placeholder": "回测频率", "allow_link": False},
    start_date={"input_type": "date_field", "placeholder": "开始日期", "allow_link": False},
    end_date={"input_type": "date_field", "placeholder": "结束日期", "allow_link": False},
)
class FutureBacktestInputModel(BaseModel):
    """期货回测输入模型"""

    code: str = Field(default="", title="策略代码")
    factors: pd.DataFrame = Field(default_factory=pd.DataFrame, title="因子值")
    start_future_capital: int = Field(default=10000000, title="初始资金")
    commission_rate: int = Field(default=1, title="佣金倍率")
    margin_rate: int = Field(default=1, title="保证金倍率")
    frequency: str = Field(default="1d", title="回测频率")
    start_date: str = Field(default="20241022", title="开始日期")
    end_date: str = Field(default="20241231", title="结束日期")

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


class FutureBacktestOutputModel(BaseModel):
    """期货回测输出模型"""

    backtest_id: str = Field(default="error", title="回测任务")


@work_node(name="期货回测", group="05-回测相关", type="general", box_color="yellow")
class FutureBacktestControl(BaseWorkNode):
    """期货回测节点

    执行期货策略回测，支持自定义策略代码、
    初始资金、佣金/保证金倍率、回测频率等参数。
    """

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return FutureBacktestInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return FutureBacktestOutputModel

    def run(self, input: BaseModel) -> BaseModel:
        backtest_id = _backtest_future_bridge(
            code=input.code,
            start_future_capital=input.start_future_capital,
            future_account_id="8888",
            start_date=input.start_date,
            end_date=input.end_date,
            commission_rate=input.commission_rate,
            margin_rate=input.margin_rate,
            frequency=input.frequency,
            df_factor=input.factors,
        )

        logger.info("期货回测完成: backtest_id=%s", backtest_id)

        return FutureBacktestOutputModel(backtest_id=str(backtest_id))
