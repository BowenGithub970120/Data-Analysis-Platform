"""``shared.common.strategy_meta`` 的单元测试。

**回归背景**：DB 化改造（``25a6aae0``）后，``backtest`` 与 ``system`` 两个 app 各自
手写 ``params`` 解析，都只处理了字典形态 —— 而 121 条 library 策略存的是**列表**形态，
于是 ``/api/backtrader/library-strategies`` 上的参数静默变成空数组。

本测试锁定「两种形态都正确解析」这一行为，防止再次回归。
"""

from backend.src.shared.common.strategy_meta import (
    infer_param_type,
    normalize_params,
    normalize_required_columns,
)


class TestNormalizeParams:
    def test_none_and_empty(self):
        assert normalize_params(None) == []
        assert normalize_params("") == []
        assert normalize_params([]) == []
        assert normalize_params({}) == []

    def test_invalid_json_returns_empty(self):
        assert normalize_params("{not json") == []
        assert normalize_params("[not json") == []

    def test_list_form(self):
        """library 行的列表形态 —— 回归中丢失的就是这一形态。"""
        raw = '[{"name":"short_period","label":"Short Period","default":5,"type":"integer"}]'
        params = normalize_params(raw)
        assert len(params) == 1
        assert params[0] == {
            "name": "short_period",
            "label": "Short Period",
            "type": "integer",
            "default": 5,
        }

    def test_dict_form(self):
        """builtin 行的字典形态。"""
        raw = '{"fast_period":{"label":"快线周期","type":"int","default":5,"min":2,"max":50}}'
        params = normalize_params(raw)
        assert len(params) == 1
        assert params[0]["name"] == "fast_period"
        assert params[0]["label"] == "快线周期"
        assert params[0]["default"] == 5
        assert params[0]["min"] == 2
        assert params[0]["max"] == 50

    def test_dict_form_type_alias_normalized(self):
        """``int`` / ``float`` 别名归一到前端认识的类型名。"""
        raw = '{"a":{"label":"A","type":"int","default":1},"b":{"label":"B","type":"float","default":1.5}}'
        params = normalize_params(raw)
        types = {p["name"]: p["type"] for p in params}
        assert types == {"a": "integer", "b": "number"}

    def test_dict_form_scalar_default(self):
        """退化形态 ``{"period": 14}`` —— 只有默认值也能解析出参数。"""
        params = normalize_params('{"period":14}')
        assert len(params) == 1
        assert params[0]["name"] == "period"
        assert params[0]["default"] == 14
        assert params[0]["type"] == "integer"

    def test_list_form_missing_type_inferred(self):
        """列表形态缺 ``type`` 时按默认值类型推断。"""
        params = normalize_params('[{"name":"x","default":2.5}]')
        assert params[0]["type"] == "number"

    def test_min_max_omitted_when_absent(self):
        """没有 min/max 时不产出这两个键（而非塞 None）。"""
        params = normalize_params('{"a":{"label":"A","type":"int","default":1}}')
        assert "min" not in params[0]
        assert "max" not in params[0]

    def test_list_form_skips_entries_without_name(self):
        assert normalize_params('[{"label":"无名字"}]') == []

    def test_already_parsed_object(self):
        """已解析的 Python 对象（非字符串）也能处理。"""
        params = normalize_params([{"name": "x", "default": 1, "type": "integer"}])
        assert params[0]["name"] == "x"

    def test_unsupported_type_returns_empty(self):
        assert normalize_params(123) == []


class TestInferParamType:
    def test_python_types(self):
        assert infer_param_type(True) == "boolean"
        assert infer_param_type(1) == "integer"
        assert infer_param_type(1.5) == "number"
        assert infer_param_type("x") == "text"


class TestNormalizeRequiredColumns:
    def test_none_and_empty(self):
        assert normalize_required_columns(None) == []
        assert normalize_required_columns("") == []
        assert normalize_required_columns("[]") == []

    def test_invalid_json(self):
        assert normalize_required_columns("not json") == []

    def test_json_array(self):
        raw = '["open","high","low","close","volume"]'
        assert normalize_required_columns(raw) == ["open", "high", "low", "close", "volume"]

    def test_filters_non_string(self):
        assert normalize_required_columns('["open", 1, null, "close"]') == ["open", "close"]
