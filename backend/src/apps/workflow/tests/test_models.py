"""workflow 模型层测试

覆盖 infrastructure/nodes/models/common_models.py 和各节点的
Pydantic 输入/输出模型。
"""

from __future__ import annotations

import pandas as pd
import pytest
from pydantic import BaseModel

from backend.src.apps.workflow.infrastructure.nodes.merge_lists import (
    MergeListsInputModel,
    MergeListsOutputModel,
)
from backend.src.apps.workflow.infrastructure.nodes.merge_to_list import (
    MergeToListInputModel,
    MergeToListOutputModel,
)
from backend.src.apps.workflow.infrastructure.nodes.formula_node import (
    FormulaInputModel,
    FormulaOutputModel,
)
from backend.src.apps.workflow.infrastructure.nodes.read_csv_node import (
    ReadCSVInput,
    ReadCSVOutput,
)
from backend.src.apps.workflow.infrastructure.nodes.models.common_models import (
    FeatureModel,
    MLModel,
    MLOutputModel,
)


# ── common_models ────────────────────────────────────────────────────────────


class TestFeatureModel:
    """FeatureModel 测试"""

    def test_default_values(self):
        model = FeatureModel()
        assert model.features == ""
        assert model.label == ""

    def test_with_values(self):
        model = FeatureModel(features="close,open", label="价格特征")
        assert model.features == "close,open"
        assert model.label == "价格特征"


class TestMLModel:
    """MLModel 测试"""

    def test_default_values(self):
        model = MLModel()
        assert model.model_path == ""
        assert model.model_type == "xgboost"

    def test_with_values(self):
        model = MLModel(model_path="/tmp/model.pkl", model_type="lightgbm")
        assert model.model_path == "/tmp/model.pkl"
        assert model.model_type == "lightgbm"


class TestMLOutputModel:
    """MLOutputModel 测试"""

    def test_default_model_is_none(self):
        model = MLOutputModel()
        assert model.model is None

    def test_with_ml_model(self):
        ml = MLModel(model_path="/tmp/m.pkl", model_type="xgboost")
        output = MLOutputModel(model=ml)
        assert output.model is not None
        assert output.model.model_path == "/tmp/m.pkl"


# ── MergeLists I/O 模型 ──────────────────────────────────────────────────────


class TestMergeListsModels:
    """MergeLists 节点 I/O 模型测试"""

    def test_input_default_empty_lists(self):
        model = MergeListsInputModel()
        assert model.list1 == []
        assert model.list2 == []
        assert model.list5 == []

    def test_input_with_values(self):
        model = MergeListsInputModel(list1=[1, 2], list2=["a", "b"])
        assert model.list1 == [1, 2]
        assert model.list2 == ["a", "b"]

    def test_output_requires_result(self):
        model = MergeListsOutputModel(result=[1, 2, 3])
        assert model.result == [1, 2, 3]

    def test_output_validation_error_on_missing_result(self):
        with pytest.raises(Exception):
            MergeListsOutputModel()  # type: ignore[call-arg]


# ── MergeToList I/O 模型 ─────────────────────────────────────────────────────


class TestMergeToListModels:
    """MergeToList 节点 I/O 模型测试"""

    def test_input_all_defaults_none(self):
        model = MergeToListInputModel()
        assert model.element1 is None
        assert model.element10 is None

    def test_input_with_values(self):
        model = MergeToListInputModel(element1="foo", element2=42)
        assert model.element1 == "foo"
        assert model.element2 == 42

    def test_output_requires_result(self):
        model = MergeToListOutputModel(result=["a"])
        assert model.result == ["a"]


# ── Formula I/O 模型 ─────────────────────────────────────────────────────────


class TestFormulaModels:
    """FormulaControl 节点 I/O 模型测试"""

    def test_input_default_empty(self):
        model = FormulaInputModel()
        assert model.formulas == ""

    def test_input_with_formula(self):
        model = FormulaInputModel(formulas="close / open")
        assert model.formulas == "close / open"

    def test_output_default_empty(self):
        model = FormulaOutputModel()
        assert model.formulas == ""

    def test_output_with_value(self):
        model = FormulaOutputModel(formulas="close + open")
        assert model.formulas == "close + open"


# ── ReadCSV I/O 模型 ─────────────────────────────────────────────────────────


class TestReadCSVModels:
    """ReadCSVNode 节点 I/O 模型测试"""

    def test_input_required_file_path(self):
        """file_path 是必填字段。"""
        with pytest.raises(Exception):
            ReadCSVInput()  # type: ignore[call-arg]

    def test_input_with_file_path(self):
        model = ReadCSVInput(file_path="/tmp/data.csv")
        assert model.file_path == "/tmp/data.csv"
        assert model.encoding == "utf-8"
        assert model.sep == ","
        assert model.header == 0

    def test_input_custom_options(self):
        model = ReadCSVInput(file_path="/tmp/data.csv", encoding="gbk", sep=";", header=None)
        assert model.encoding == "gbk"
        assert model.sep == ";"
        assert model.header is None

    def test_output_with_dataframe(self):
        df = pd.DataFrame({"a": [1, 2], "b": [3, 4]})
        model = ReadCSVOutput(data=df)
        assert model.data is not None
        assert len(model.data) == 2

    def test_output_validation_error_on_missing_data(self):
        with pytest.raises(Exception):
            ReadCSVOutput()  # type: ignore[call-arg]
