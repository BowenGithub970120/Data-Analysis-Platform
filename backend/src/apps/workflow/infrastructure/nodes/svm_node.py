"""
SVM回归预测节点

移植自 panda_plugins.internal.svm_node.py
改动：
  - 装饰器注册：@work_node("svm_regression", ...)
  - 导入路径适配：backend.src.apps.workflow.infrastructure.engine.*
  - 去掉 MacroFactor 依赖：从 input.data (DataFrame) 获取训练数据
  - 保留 sklearn 依赖（SVR + StandardScaler + MultiOutputRegressor）
  - 保留 SVMModelWrapper 封装类
"""

import logging
import uuid
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from pydantic import BaseModel, Field
from sklearn.multioutput import MultiOutputRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node
from backend.src.apps.workflow.infrastructure.nodes.models.common_models import MLModel, MLOutputModel

logger = logging.getLogger(__name__)


class SVMModelWrapper:
    """SVM模型包装类，封装模型和标准化器

    将训练好的 SVR 模型与其对应的 StandardScaler 打包，
    以便预测时对输入/输出进行正确的标准化/反标准化。
    """

    def __init__(
        self,
        model: MultiOutputRegressor,
        scaler_X: StandardScaler,
        scaler_y: StandardScaler,
    ) -> None:
        self.model = model
        self.scaler_X = scaler_X
        self.scaler_y = scaler_y

    def predict(self, X: np.ndarray) -> np.ndarray:
        """使用包装模型进行预测

        Args:
            X: 特征数据（未标准化）

        Returns:
            预测值（反标准化后的原始尺度）
        """
        X_scaled = self.scaler_X.transform(X)
        predictions_scaled = self.model.predict(X_scaled)
        return self.scaler_y.inverse_transform(predictions_scaled.reshape(-1, 1)).flatten()

    def save(self, model_path: str) -> None:
        """保存模型和scaler到文件

        Args:
            model_path: 模型保存路径
        """
        save_dict = {
            "model": self.model,
            "scaler_X": self.scaler_X,
            "scaler_y": self.scaler_y,
        }
        joblib.dump(save_dict, model_path)

    @classmethod
    def load(cls, model_path: str) -> "SVMModelWrapper":
        """从文件加载模型和scaler

        Args:
            model_path: 模型文件路径

        Returns:
            SVMModelWrapper 实例
        """
        try:
            save_dict = joblib.load(model_path)
        except Exception:
            import pickle
            import warnings

            warnings.warn(
                f"joblib 加载失败，回退到 pickle 加载旧模型: {model_path}，请重新训练以迁移",
                DeprecationWarning,
                stacklevel=2,
            )
            with open(model_path, "rb") as f:
                save_dict = pickle.load(f)
        return cls(save_dict["model"], save_dict["scaler_X"], save_dict["scaler_y"])


@ui(
    data={"input_type": "None"},
    kernel={"input_type": "select", "options": ["linear", "poly", "rbf", "sigmoid"], "allow_link": False},
    degree={"input_type": "number_field", "allow_link": False},
    gamma={"input_type": "select", "options": ["scale", "auto"], "allow_link": False},
    C={"input_type": "slider", "min": 0.1, "max": 10, "allow_link": False},
    epsilon={"input_type": "slider", "min": 0.01, "max": 1, "allow_link": False},
    shrinking={"input_type": "checkbox", "allow_link": False},
    max_iter={"input_type": "number_field", "allow_link": False},
)
class SVMInputModel(BaseModel):
    """SVM回归预测输入模型"""

    data: pd.DataFrame = Field(
        default=None,
        title="训练数据",
        description="包含特征列和label列的DataFrame，由前序节点传入",
    )
    kernel: str = Field(default="rbf", title="核函数类型")
    degree: int = Field(default=3, title="多项式核函数次数")
    gamma: str = Field(default="scale", title="核函数系数")
    coef0: float = Field(default=0.0, title="核函数独立项")
    C: float = Field(default=1.0, title="正则化参数")
    epsilon: float = Field(default=0.1, title="SVR模型中的Epsilon值")
    shrinking: bool = Field(default=True, title="是否使用收缩启发式")
    cache_size: int = Field(default=200, title="核缓存大小(MB)")
    max_iter: int = Field(default=1000, title="最大迭代次数")
    tol: float = Field(default=0.001, title="停止准则容差")

    model_config = {"arbitrary_types_allowed": True}


@work_node(
    name="SVM回归预测",
    group="07-ML模型",
    type="general",
    box_color="red",
)
class SVMControl(BaseWorkNode):
    """SVM回归预测节点

    从前序节点获取训练数据 DataFrame，对数据进行标准化后
    训练 SVR 回归模型，保存模型文件并返回模型路径信息。
    """

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return SVMInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return MLOutputModel

    def run(self, input: SVMInputModel) -> MLOutputModel:
        """训练SVM模型并返回模型信息

        Args:
            input: SVMInputModel，包含训练数据和模型参数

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

        # 数据标准化
        scaler_X = StandardScaler()
        scaler_y = StandardScaler()
        X_scaled = scaler_X.fit_transform(X)
        y_scaled = scaler_y.fit_transform(y.values.reshape(-1, 1))

        # 开始训练
        self.log_info("开始SVM训练")
        base_model = SVR(
            kernel=input.kernel,
            degree=input.degree,
            gamma=input.gamma,
            coef0=input.coef0,
            C=input.C,
            epsilon=input.epsilon,
            shrinking=input.shrinking,
            cache_size=input.cache_size,
            max_iter=input.max_iter,
            tol=input.tol,
        )
        model = MultiOutputRegressor(base_model)
        model.fit(X_scaled, y_scaled)
        self.log_info("SVM训练结束")

        # 保存模型
        model_dir = Path(__file__).parent / "models"
        model_dir.mkdir(parents=True, exist_ok=True)
        short_uuid = uuid.uuid4().hex[:8]
        model_path = model_dir / (f"svm_model_{datetime.now().strftime('%Y%m%d%H%M')}_{short_uuid}.pkl")

        svm_wrapper = SVMModelWrapper(model, scaler_X, scaler_y)
        svm_wrapper.save(str(model_path))

        ml_model = MLModel(model_path=str(model_path), model_type="svm")
        return MLOutputModel(model=ml_model)
