"""
随机森林回归节点

移植自 panda_plugins.internal.randomforest_node.py
改动：
  - 装饰器注册：@work_node("random_forest", ...)
  - 导入路径适配：backend.src.apps.workflow.infrastructure.engine.*
  - 去掉 MacroFactor 依赖：从 input.data (DataFrame) 获取训练数据
  - 保留 sklearn 依赖
"""

import logging
import uuid
from datetime import datetime
from pathlib import Path

import joblib
import pandas as pd
from pydantic import BaseModel, Field
from sklearn.ensemble import RandomForestRegressor

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node
from backend.src.apps.workflow.infrastructure.nodes.models.common_models import MLModel, MLOutputModel

logger = logging.getLogger(__name__)


@ui(
    data={"input_type": "None"},
    n_estimators={"input_type": "number_field", "allow_link": False},
    max_depth={"input_type": "number_field", "allow_link": False},
    min_samples_split={"input_type": "number_field", "allow_link": False},
    min_samples_leaf={"input_type": "number_field", "allow_link": False},
    max_features={"input_type": "select", "options": ["auto", "sqrt", "log2"], "allow_link": False},
    bootstrap={"input_type": "checkbox", "allow_link": False},
    oob_score={"input_type": "checkbox", "allow_link": False},
)
class RandomForestInputModel(BaseModel):
    """随机森林回归输入模型"""

    data: pd.DataFrame = Field(
        default=None,
        title="训练数据",
        description="包含特征列和label列的DataFrame，由前序节点传入",
    )
    n_estimators: int = Field(default=100, title="决策树数量", description="越大越容易过拟合")
    max_depth: int | None = Field(default=None, title="最大深度", description="越大越容易过拟合")
    min_samples_split: int = Field(default=2, title="最小分裂样本数", description="越大越容易欠拟合")
    min_samples_leaf: int = Field(default=1, title="叶节点最小样本数", description="越大越容易欠拟合")
    max_features: str = Field(default="sqrt", title="最大特征数", description="特征采样方式")
    bootstrap: bool = Field(default=True, title="自助采样", description="是否使用自助采样")
    oob_score: bool = Field(default=False, title="OOB评分", description="是否计算袋外评分")
    random_state: int | None = Field(default=42, title="随机种子", description="设置随机数种子以复现结果")
    n_jobs: int = Field(default=-1, title="并行任务数", description="使用的CPU核数，-1表示全部")

    model_config = {"arbitrary_types_allowed": True}


@work_node(
    name="随机森林回归",
    group="07-ML模型",
    type="general",
    box_color="red",
)
class RandomForestControl(BaseWorkNode):
    """随机森林回归训练节点

    从前序节点获取训练数据 DataFrame，训练随机森林回归模型，
    保存模型文件并返回模型路径信息。
    """

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return RandomForestInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return MLOutputModel

    def run(self, input: RandomForestInputModel) -> MLOutputModel:
        """训练随机森林模型并返回模型信息

        Args:
            input: RandomForestInputModel，包含训练数据和模型参数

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

        # 开始训练
        self.log_info("开始随机森林训练")
        model = RandomForestRegressor(
            n_estimators=input.n_estimators,
            max_depth=input.max_depth,
            min_samples_split=input.min_samples_split,
            min_samples_leaf=input.min_samples_leaf,
            max_features=input.max_features,
            bootstrap=input.bootstrap,
            oob_score=input.oob_score,
            random_state=input.random_state,
            n_jobs=input.n_jobs,
        )
        model.fit(X, y)
        self.log_info("随机森林训练结束")

        # 输出特征重要性
        feature_importance = pd.DataFrame(
            {"feature": feature_cols, "importance": model.feature_importances_}
        ).sort_values("importance", ascending=False)
        self.log_info(f"特征重要性:\n{feature_importance.to_string()}")

        # 保存模型
        model_dir = Path(__file__).parent / "models"
        model_dir.mkdir(parents=True, exist_ok=True)
        short_uuid = uuid.uuid4().hex[:8]
        model_path = model_dir / (f"randomforest_model_{datetime.now().strftime('%Y%m%d%H%M')}_{short_uuid}.pkl")
        with open(model_path, "wb") as f:
            joblib.dump(model, f)

        ml_model = MLModel(model_path=str(model_path), model_type="randomforest")
        return MLOutputModel(model=ml_model)
