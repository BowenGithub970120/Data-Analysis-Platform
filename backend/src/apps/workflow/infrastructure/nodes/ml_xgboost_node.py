"""
ML-XGBoost预测节点

移植自 panda_plugins.internal.ml_xgboost_node.py
改动：
  - 装饰器注册：@work_node("ml_xgboost", ...)
  - 导入路径适配：backend.src.apps.workflow.infrastructure.engine.*
  - 去掉 get_factors/MacroFactor 依赖：从 input.data (DataFrame) 获取训练数据
  - 保留 xgboost 依赖
"""

import logging
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd
from pydantic import BaseModel, Field
from xgboost import XGBRegressor

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node
from backend.src.apps.workflow.infrastructure.nodes.models.common_models import MLModel, MLOutputModel

logger = logging.getLogger(__name__)


@ui(
    data={"input_type": "None"},
    n_estimators={"input_type": "number_field", "allow_link": False},
    max_depth={"input_type": "number_field", "allow_link": False},
    learning_rate={"input_type": "slider", "min": 0, "max": 1, "allow_link": False},
    min_child_weight={"input_type": "number_field", "allow_link": False},
    gamma={"input_type": "number_field", "allow_link": False},
    subsample={"input_type": "number_field", "allow_link": False},
    colsample_bytree={"input_type": "number_field", "allow_link": False},
    reg_alpha={"input_type": "slider", "min": 0, "max": 10, "allow_link": False},
    reg_lambda={"input_type": "slider", "min": 0, "max": 100, "allow_link": False},
)
class MLXgboostInputModel(BaseModel):
    """ML-XGBoost预测输入模型"""

    data: pd.DataFrame = Field(
        default=None,
        title="训练数据",
        description="包含特征列和label列的DataFrame，由前序节点传入",
    )
    n_estimators: int = Field(default=100, title="决策树数量", description="越大越容易过拟合")
    max_depth: int = Field(default=3, title="最大深度", description="越大越容易过拟合")
    learning_rate: float = Field(default=0.1, title="学习率", description="越小越容易欠拟合")
    min_child_weight: int = Field(default=1, title="最小子权重", description="越大越容易欠拟合")
    gamma: float = Field(default=0, title="Gamma", description="越大越容易欠拟合")
    subsample: float = Field(default=1, title="子样本比例", description="越大越容易过拟合")
    colsample_bytree: float = Field(default=1, title="列采样比例", description="越大越容易过拟合")
    reg_alpha: int = Field(default=0, title="L1正则化", description="越大越容易欠拟合")
    reg_lambda: int = Field(default=1, title="L2正则化", description="越大越容易欠拟合")

    model_config = {"arbitrary_types_allowed": True}


@work_node(
    name="ML-XGBoost预测",
    group="07-ML模型",
    type="general",
    box_color="red",
)
class MLXgboostControl(BaseWorkNode):
    """ML-XGBoost预测节点

    从前序节点获取训练数据 DataFrame，训练 XGBoost 回归模型，
    保存模型文件并返回模型路径信息。
    """

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return MLXgboostInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return MLOutputModel

    def run(self, input: MLXgboostInputModel) -> MLOutputModel:
        """训练XGBoost模型并返回模型信息

        Args:
            input: MLXgboostInputModel，包含训练数据和模型参数

        Returns:
            MLOutputModel: 包含模型路径和类型的信息
        """
        # 从前序节点获取 DataFrame
        df = input.data
        if not isinstance(df, pd.DataFrame):
            df = pd.DataFrame(df)

        if df is None or df.empty:
            raise ValueError("训练数据不能为空，请确保前序节点已正确输出数据")

        # 构造特征 X 和标签 y
        feature_cols = [col for col in df.columns if col != "label"]
        if "label" not in df.columns:
            raise ValueError("训练数据必须包含 'label' 列作为标签")
        if not feature_cols:
            raise ValueError("训练数据必须包含至少一个特征列")

        X = df[feature_cols]
        y = df["label"]

        # 处理NaN值：删除标签为NaN的样本
        valid_idx = ~y.isna()
        if valid_idx.sum() < len(valid_idx):
            nan_count = len(valid_idx) - valid_idx.sum()
            self.log_info(f"删除了 {nan_count} 个含有NaN标签的样本（占比 {nan_count / len(y):.2%}）")
            X = X.loc[valid_idx]
            y = y.loc[valid_idx]

        if len(X) == 0:
            raise ValueError("处理NaN后没有可用的训练数据，请检查label列的计算是否正确")

        self.log_info(f"训练数据样本数: {len(X)}")
        self.log_info(f"特征数量: {X.shape[1]}")

        # 开始训练
        self.log_info("开始ML-XGBoost训练")
        model = XGBRegressor(
            objective="reg:squarederror",
            n_estimators=input.n_estimators,
            max_depth=input.max_depth,
            learning_rate=input.learning_rate,
            min_child_weight=input.min_child_weight,
            gamma=input.gamma,
            subsample=input.subsample,
            colsample_bytree=input.colsample_bytree,
            reg_alpha=input.reg_alpha,
            reg_lambda=input.reg_lambda,
        )
        model.fit(X, y, eval_set=[(X, y)], verbose=False)
        self.log_info("ML-XGBoost训练结束")

        # 保存模型
        model_dir = Path(__file__).parent / "models"
        model_dir.mkdir(parents=True, exist_ok=True)
        short_uuid = uuid.uuid4().hex[:8]
        model_path = model_dir / (f"xgboost_model_{datetime.now().strftime('%Y%m%d%H%M')}_{short_uuid}.json")
        model.save_model(str(model_path))

        ml_model = MLModel(model_path=str(model_path), model_type="xgboost")
        return MLOutputModel(model=ml_model)
