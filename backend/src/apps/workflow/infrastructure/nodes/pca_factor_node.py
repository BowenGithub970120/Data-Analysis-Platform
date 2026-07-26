"""
PCA因子降维节点

移植自 panda_plugins.internal.pca_factor_build_node.py
改动：
  - 装饰器注册：@work_node("pca_factor", ...)
  - 导入路径适配：backend.src.apps.workflow.infrastructure.engine.*
  - 去掉 MacroFactor/get_factors 依赖：从 input.data 获取训练数据，
    从 input.predict_data 获取预测数据
  - 保留 sklearn 依赖（PCA + StandardScaler + LinearRegression）
  - 类名改为 PCAFactorControl
"""

import logging
from typing import Any

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.src.apps.workflow.infrastructure.engine.base_node import BaseWorkNode
from backend.src.apps.workflow.infrastructure.engine.ui_control import ui
from backend.src.apps.workflow.infrastructure.engine.work_node_registry import work_node
from backend.src.apps.workflow.infrastructure.nodes._validators import validate_date_format, validate_date_range
from backend.src.apps.workflow.infrastructure.nodes.models.common_models import MLModel

logger = logging.getLogger(__name__)


def construct_composite_factor(
    factors_importance: np.ndarray,
    X: np.ndarray,
    standardize_X: bool = True,
) -> tuple:
    """根据因子重要性矩阵和因子暴露数据构建复合因子

    Args:
        factors_importance: 形状为 (n_factors, 3) 的数组，
            每行对应一个因子的 weight, gain, cover 指标
        X: 形状为 (n_stocks, n_factors) 的数组，
            每行对应一个股票在各个因子上的暴露值
        standardize_X: 是否对因子暴露值进行标准化（默认True）

    Returns:
        (F, weights) 元组：
        - F: 形状为 (n_stocks,) 的复合因子得分
        - weights: 形状为 (n_factors,) 的各因子权重
    """
    from sklearn.decomposition import PCA
    from sklearn.preprocessing import StandardScaler

    # 归一化因子重要性矩阵
    scaler_I = StandardScaler()
    I_normalized = scaler_I.fit_transform(factors_importance)

    # PCA降维提取第一主成分得分
    pca = PCA(n_components=1)
    Z = pca.fit_transform(I_normalized)  # 形状 (n_factors, 1)
    weights = Z.flatten()  # 形状 (n_factors,)

    # 构建复合因子
    F = np.dot(X, weights)

    return F, weights


@ui(
    predict_start_date={"input_type": "date_picker"},
    predict_end_date={"input_type": "date_picker"},
)
class PCAFactorInputModel(BaseModel):
    """PCA因子降维输入模型"""

    model: MLModel = Field(title="机器学习模型")
    data: pd.DataFrame = Field(
        default=None,
        title="测试期数据",
        description="测试期间的数据DataFrame，包含特征列和label列",
    )
    predict_data: pd.DataFrame = Field(
        default=None,
        title="预测期数据",
        description="预测期间的数据DataFrame，包含特征列和label列",
    )
    test_start_date: str = Field(default="20250101", title="因子回测开始时间")
    test_end_date: str = Field(default="20250301", title="因子回测结束时间")
    predict_start_date: str = Field(default="20250301", title="因子预测开始时间")
    predict_end_date: str = Field(default="20250501", title="因子预测结束时间")

    model_config = {"arbitrary_types_allowed": True}

    @field_validator("test_start_date", "test_end_date", "predict_start_date", "predict_end_date")
    @classmethod
    def _validate_date(cls, v):
        return validate_date_format(v)

    @model_validator(mode="after")
    def _validate_date_range(self):
        validate_date_range(self.test_start_date, self.test_end_date, max_years=3)
        validate_date_range(self.predict_start_date, self.predict_end_date, max_years=3)
        return self


class PCAFactorOutputModel(BaseModel):
    """PCA因子降维输出模型"""

    factor: Any = Field(default=None, title="复合因子得分")
    weights: list = Field(default=[], title="因子权重")

    model_config = ConfigDict(arbitrary_types_allowed=True)

    @field_validator("factor")
    def validate_factor(cls, v):
        if v is not None and not isinstance(v, pd.DataFrame):
            raise ValueError("factor must be a pandas DataFrame")
        return v


@work_node(
    name="PCA因子降维",
    group="07-ML模型",
    type="general",
    box_color="blue",
)
class PCAFactorControl(BaseWorkNode):
    """PCA因子降维节点

    从训练好的模型中提取特征重要性，结合测试期因子暴露度，
    使用 PCA 方法构建复合因子，并在预测期数据上生成因子得分。
    """

    @classmethod
    def input_model(cls) -> type[BaseModel] | None:
        return PCAFactorInputModel

    @classmethod
    def output_model(cls) -> type[BaseModel] | None:
        return PCAFactorOutputModel

    def run(self, input: PCAFactorInputModel) -> PCAFactorOutputModel:
        """执行PCA因子构建

        Args:
            input: PCAFactorInputModel，包含模型和数据

        Returns:
            PCAFactorOutputModel: 包含复合因子得分和权重
        """
        self.log_info("开始PCA因子构建")

        # 从前序节点获取 DataFrame
        test_df = input.data
        predict_df_input = input.predict_data

        if not isinstance(test_df, pd.DataFrame):
            test_df = pd.DataFrame(test_df) if test_df is not None else None
        if not isinstance(predict_df_input, pd.DataFrame):
            predict_df_input = pd.DataFrame(predict_df_input) if predict_df_input is not None else None

        if test_df is None or test_df.empty:
            raise ValueError("测试期数据不能为空，请确保前序节点已正确输出数据")
        if predict_df_input is None or predict_df_input.empty:
            raise ValueError("预测期数据不能为空，请确保前序节点已正确输出数据")

        # 分离特征和标签
        feature_cols = [col for col in test_df.columns if col != "label"]
        if "label" not in test_df.columns:
            raise ValueError("测试数据必须包含 'label' 列作为标签")
        if not feature_cols:
            raise ValueError("测试数据必须包含至少一个特征列")

        label_col = "label"

        self.log_info(f"特征列: {feature_cols}")
        self.log_info(f"标签列: {label_col}")

        # 使用 LinearRegression 计算因子暴露度
        from sklearn.linear_model import LinearRegression

        X_test = test_df[feature_cols].dropna()
        y_test = test_df[label_col].dropna()

        common_index = X_test.index.intersection(y_test.index)
        X_test = X_test.loc[common_index]
        y_test = y_test.loc[common_index]

        self.log_info(f"用于暴露度计算的样本数: {len(X_test)}")

        lr = LinearRegression(fit_intercept=True)
        lr.fit(X_test, y_test)

        exposures = pd.Series(lr.coef_, index=feature_cols, name="exposure")
        self.log_info(f"各因子暴露度:\n{exposures}")
        self.log_info(f"截距（常数项）: {lr.intercept_:.6f}")

        # 从训练好的模型中获取因子重要性指标
        weight_scores, gain_scores, cover_scores = self._get_feature_importance(input.model, feature_cols)

        # 构建因子重要性矩阵 (n_factors, 3)
        weights_list = []
        gains_list = []
        covers_list = []

        for feature in feature_cols:
            weights_list.append(weight_scores.get(feature, 0))
            gains_list.append(gain_scores.get(feature, 0))
            covers_list.append(cover_scores.get(feature, 0))

        factors_importance = np.array([weights_list, gains_list, covers_list]).T

        self.log_info(f"因子重要性矩阵形状: {factors_importance.shape}")

        # 对预测数据应用复合因子构建
        predict_df = predict_df_input.copy()
        predict_df["values"] = np.nan

        final_weights = None

        # 判断是否有多级索引（按日期分组）
        if isinstance(predict_df.index, pd.MultiIndex):
            predict_df.index.get_level_values(0)
            groups = predict_df.groupby(level=0)
        else:
            groups = [(None, predict_df)]

        for group_key, group in groups:
            X_features = group[feature_cols].values

            if np.isnan(X_features).any():
                self.log_info("数据包含缺失值，跳过")
                continue

            # 使用暴露度作为权重计算暴露值矩阵
            X_exposures = X_features * exposures.values.reshape(1, -1)

            # 使用复合因子构建方法
            F, pca_weights = construct_composite_factor(factors_importance, X_exposures, standardize_X=True)

            if final_weights is None:
                final_weights = pca_weights

            # 将复合因子得分填入对应的行
            if isinstance(predict_df.index, pd.MultiIndex):
                predict_df.loc[predict_df.index.get_level_values(0) == group_key, "values"] = F
            else:
                predict_df["values"] = F

        # 整理输出结果
        result_df = predict_df.reset_index()

        # 只保留需要的列：date, symbol, values
        if "date" in result_df.columns and "symbol" in result_df.columns:
            result_df = result_df[["date", "symbol", "values"]]
        else:
            # 尝试从索引级别获取
            index_names = predict_df.index.names if isinstance(predict_df.index, pd.MultiIndex) else [None, None]
            keep_cols = []
            for name in index_names:
                if name and name in result_df.columns:
                    keep_cols.append(name)
            keep_cols.append("values")
            if len(keep_cols) >= 3:
                result_df = result_df[keep_cols]
                result_df.columns = ["date", "symbol", "values"]
            else:
                result_df = result_df[["values"]]

        # 移除包含NaN的行
        result_df = result_df.dropna()

        weights_output = final_weights.tolist() if final_weights is not None else []

        self.log_info("PCA因子构建完成")

        return PCAFactorOutputModel(factor=result_df, weights=weights_output)

    def _get_feature_importance(self, model_info: MLModel, feature_cols: list) -> tuple:
        """从训练好的模型中获取特征重要性

        Args:
            model_info: MLModel 包含模型路径和类型
            feature_cols: 特征列名列表

        Returns:
            (weight_scores, gain_scores, cover_scores) 三个字典
        """
        import joblib

        if model_info.model_type == "xgboost":
            from xgboost import XGBRegressor

            model = XGBRegressor()
            model.load_model(model_info.model_path)

            weight_scores = model.get_booster().get_score(importance_type="weight")
            gain_scores = model.get_booster().get_score(importance_type="gain")
            cover_scores = model.get_booster().get_score(importance_type="cover")

        elif model_info.model_type == "lightgbm":
            import lightgbm as lgb

            model = lgb.Booster(model_file=model_info.model_path)

            weight_arr = model.feature_importance(importance_type="split")
            gain_arr = model.feature_importance(importance_type="gain")
            cover_arr = model.feature_importance(importance_type="split")

            feature_names = model.feature_name()
            weight_scores = dict(zip(feature_names, weight_arr, strict=False))
            gain_scores = dict(zip(feature_names, gain_arr, strict=False))
            cover_scores = dict(zip(feature_names, cover_arr, strict=False))

        elif model_info.model_type == "randomforest":
            model = joblib.load(model_info.model_path)

            feature_importances = model.feature_importances_
            feature_names = feature_cols

            weight_scores = dict(zip(feature_names, feature_importances, strict=False))
            gain_scores = dict(zip(feature_names, feature_importances, strict=False))

            # 计算每个特征在所有树中的使用频次作为cover
            n_features = len(feature_names)
            feature_usage = np.zeros(n_features)
            for tree in model.estimators_:
                tree_features = tree.tree_.feature
                valid_features = tree_features[tree_features >= 0]
                for feature_idx in valid_features:
                    if feature_idx < n_features:
                        feature_usage[feature_idx] += 1

            cover_scores = dict(zip(feature_names, feature_usage, strict=False))

        elif model_info.model_type == "svm":
            model = joblib.load(model_info.model_path)

            if hasattr(model, "coef_") and model.coef_ is not None:
                feature_coefs = np.abs(model.coef_[0]) if len(model.coef_.shape) > 1 else np.abs(model.coef_)
                feature_names = feature_cols
                weight_scores = dict(zip(feature_names, feature_coefs, strict=False))
                gain_scores = dict(zip(feature_names, feature_coefs, strict=False))
                cover_scores = dict(zip(feature_names, feature_coefs, strict=False))
            else:
                feature_names = feature_cols
                n_features = len(feature_names)
                equal_importance = np.ones(n_features) / n_features
                weight_scores = dict(zip(feature_names, equal_importance, strict=False))
                gain_scores = dict(zip(feature_names, equal_importance, strict=False))
                cover_scores = dict(zip(feature_names, equal_importance, strict=False))
                logger.warning("非线性SVM模型无法直接获取特征重要性，使用均等权重")

        else:
            raise ValueError(f"暂不支持从{model_info.model_type}模型中获取特征重要性")

        return weight_scores, gain_scores, cover_scores
