import logging
logger = logging.getLogger(__name__)

"""
File: ml_lstm_node.py
Description: LSTM机器学习模型
"""

import json
import logging
import uuid
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from pydantic import BaseModel, Field
from sklearn.preprocessing import StandardScaler
from tensorflow.keras.layers import LSTM, Dense, Dropout
from tensorflow.keras.models import Sequential, load_model
from tensorflow.keras.optimizers import Adam

from backend.src.apps.workflow.infrastructure.nodes.models.common_models import MLModel, MLOutputModel
from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node

logger = logging.getLogger(__name__)

"""
LSTM节点
"""


@ui(
    data={"input_type": "None"},
    time_step={"input_type": "number_field", "min": 1, "max": 100, "allow_link": False},
    units={"input_type": "number_field", "min": 10, "max": 200, "allow_link": False},
    batch_size={"input_type": "number_field", "min": 16, "max": 128, "allow_link": False},
    epochs={"input_type": "number_field", "min": 1, "max": 100, "allow_link": False},
    dropout_rate={"input_type": "slider", "min": 0.0, "max": 0.5, "allow_link": False},
    learning_rate={"input_type": "slider", "min": 0, "max": 0.01, "allow_link": False},
)
class LSTMInputModel(BaseModel):
    data: pd.DataFrame = Field(..., title="特征值")
    time_step: int = Field(default=10, title="时间步长")
    units: int = Field(default=50, title="LSTM单元数")
    batch_size: int = Field(default=32, title="批大小")
    epochs: int = Field(default=10, title="训练轮数")
    dropout_rate: float = Field(default=0.2, title="Dropout比例")
    learning_rate: float = Field(default=0.001, title="学习率")

    model_config = {"arbitrary_types_allowed": True}


class LSTMModelWrapper:
    """LSTM模型包装类，封装模型和标准化器"""

    def __init__(self, model, scaler_X, scaler_y):
        self.model = model
        self.scaler_X = scaler_X
        self.scaler_y = scaler_y

    def predict(self, X):
        """使用LSTM模型进行预测"""
        X_scaled = self.scaler_X.transform(X)
        X_scaled = X_scaled.reshape((X_scaled.shape[0], X_scaled.shape[1], 1))
        predictions_scaled = self.model.predict(X_scaled)
        return self.scaler_y.inverse_transform(predictions_scaled).flatten()

    def save(self, model_path: str) -> None:
        """保存LSTM模型和scaler"""
        keras_path = str(model_path).replace(".pkl", ".h5")
        scaler_path = str(model_path).replace(".pkl", "_scaler.json")

        self.model.save(keras_path)
        scaler_meta = {
            "scaler_X_mean": self.scaler_X.mean_.tolist(),
            "scaler_X_scale": self.scaler_X.scale_.tolist(),
            "scaler_y_mean": self.scaler_y.mean_.tolist(),
            "scaler_y_scale": self.scaler_y.scale_.tolist(),
            "scaler_X_var": self.scaler_X.var_.tolist(),
            "scaler_X_n_features_in": int(self.scaler_X.n_features_in_),
            "scaler_X_n_samples_seen": int(self.scaler_X.n_samples_seen_),
            "scaler_y_var": self.scaler_y.var_.tolist(),
            "scaler_y_n_features_in": int(self.scaler_y.n_features_in_),
            "scaler_y_n_samples_seen": int(self.scaler_y.n_samples_seen_),
        }
        with open(scaler_path, "w") as f:
            json.dump(scaler_meta, f)

    @classmethod
    def load(cls, model_path: str) -> "LSTMModelWrapper":
        """加载LSTM模型和scaler"""
        import pickle  # noqa: F401 — 向后兼容 fallback

        keras_path = str(model_path).replace(".pkl", ".h5")
        scaler_path = str(model_path).replace(".pkl", "_scaler.json")
        pkl_path = str(model_path)

        # 优先加载 .h5 格式
        if Path(keras_path).exists():
            model = load_model(keras_path)
            with open(scaler_path) as f:
                scaler_meta = json.load(f)
            scaler_X = StandardScaler()
            scaler_X.mean_ = np.array(scaler_meta["scaler_X_mean"])
            scaler_X.scale_ = np.array(scaler_meta["scaler_X_scale"])
            scaler_X.var_ = np.array(scaler_meta["scaler_X_var"])
            scaler_X.n_features_in_ = scaler_meta["scaler_X_n_features_in"]
            scaler_X.n_samples_seen_ = scaler_meta["scaler_X_n_samples_seen"]
            scaler_y = StandardScaler()
            scaler_y.mean_ = np.array(scaler_meta["scaler_y_mean"])
            scaler_y.scale_ = np.array(scaler_meta["scaler_y_scale"])
            scaler_y.var_ = np.array(scaler_meta["scaler_y_var"])
            scaler_y.n_features_in_ = scaler_meta["scaler_y_n_features_in"]
            scaler_y.n_samples_seen_ = scaler_meta["scaler_y_n_samples_seen"]
            return cls(model, scaler_X, scaler_y)

        # 向后兼容：回退到旧 pickle 文件
        if Path(pkl_path).exists():
            import warnings

            warnings.warn(
                f"正在从旧 pickle 文件加载模型: {pkl_path}，请重新训练以迁移到 .h5 格式",
                DeprecationWarning,
                stacklevel=2,
            )
            with open(pkl_path, "rb") as f:
                save_dict = pickle.load(f)
            return cls(save_dict["model"], save_dict["scaler_X"], save_dict["scaler_y"])

        raise FileNotFoundError(f"模型文件不存在: {keras_path}")


@work_node(name="LSTM模型", group="07-ML模型", type="general", box_color="blue")
class LSTMControl(BaseWorkNode):
    """Node for LSTM model training and prediction"""

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return LSTMInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return MLOutputModel

    def run(self, input: LSTMInputModel) -> MLOutputModel:
        factor_values = input.data
        time_step = input.time_step
        units = input.units
        batch_size = input.batch_size
        epochs = input.epochs
        dropout_rate = input.dropout_rate
        learning_rate = input.learning_rate

        # 开始训练
        logger.info("开始训练")

        # 初始化标准化器
        scaler_X = StandardScaler()
        scaler_y = StandardScaler()

        # 构造特征 X 和标签 y
        feature_cols = [col for col in factor_values.columns if col != "label"]
        X = factor_values[feature_cols]
        y = factor_values["label"]

        # 处理NaN值
        # 删除标签为NaN的样本
        valid_idx = ~y.isna()
        if sum(~valid_idx) > 0:
            logger.warning(f"警告：删除了 {sum(~valid_idx)} 个含有NaN标签的样本（占比 {sum(~valid_idx) / len(y):.2%}）")
            X = X.loc[valid_idx]
            y = y.loc[valid_idx]

        if len(X) == 0:
            logger.error("处理NaN后没有可用的训练数据，请检查label列的计算是否正确")
            raise ValueError("处理NaN后没有可用的训练数据，请检查label列的计算是否正确")

        logger.info(f"训练数据样本数: {len(X)}")
        logger.info(f"特征数量: {X.shape[1]}")

        # 数据标准化
        X_scaled = scaler_X.fit_transform(X)
        y_scaled = scaler_y.fit_transform(y.values.reshape(-1, 1))

        # 创建时间序列数据：使用滑动窗口方法来创建 (样本数, 时间步长, 特征数)
        def create_lstm_data(X, y, time_step):
            X_lstm, y_lstm = [], []
            for i in range(len(X) - time_step):
                X_lstm.append(X[i : (i + time_step)])
                y_lstm.append(y[i + time_step])

            return np.array(X_lstm), np.array(y_lstm)

        X_scaled, y_scaled = create_lstm_data(X_scaled, y_scaled, time_step)

        logger.info(f"[样本数, 时间步长, 特征数]: [{X_scaled.shape[0]},{time_step},{X.shape[1]}]")

        # 将数据转换为3D输入 [样本数, 时间步长, 特征数]
        X_scaled = X_scaled.reshape((X_scaled.shape[0], time_step, X.shape[1]))

        # 初始化并训练LSTM模型
        model = Sequential()
        model.add(LSTM(units=units, return_sequences=False))

        if dropout_rate > 0:
            model.add(Dropout(dropout_rate))

        model.add(Dense(1))
        model.compile(optimizer=Adam(learning_rate=learning_rate), loss="mean_squared_error")

        # 训练模型
        model.fit(X_scaled, y_scaled, epochs=epochs, batch_size=batch_size, verbose=1)
        logger.info("训练结束")
        logger.info("训练结束")

        # 设置模型保存路径 - 保存到models文件夹
        model_dir = Path(__file__).parent / "models"
        model_dir.mkdir(parents=True, exist_ok=True)  # 确保目录存在
        short_uuid = str(uuid.uuid4())[:8]  # 生成8位短UUID
        model_path = model_dir / f"lstm_model_{datetime.now().strftime('%Y%m%d%H%M')}_{short_uuid}.pkl"

        # 创建包装对象并保存
        lstm_wrapper = LSTMModelWrapper(model, scaler_X, scaler_y)
        lstm_wrapper.save(model_path)

        ml_model = MLModel(model_path=str(model_path), model_type="lstm")
        return MLOutputModel(model=ml_model)
