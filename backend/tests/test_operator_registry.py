"""
测试 backend.src.apps.strategies.infrastructure.factor_engine.operators.registry — 算子注册表
"""

from __future__ import annotations

from backend.src.apps.strategies.infrastructure.factor_engine.operators.registry import (
    FULL_REGISTRY,
    LEVEL0_REGISTRY,
    LEVEL1_REGISTRY,
    LEVEL2_REGISTRY,
    get_operator,
    list_operators,
)


class TestRegistryStructure:
    def test_level0_has_all_core_operators(self):
        expected = {
            "RD",
            "RET",
            "REF",
            "DIFF",
            "STD",
            "SUM",
            "CONST",
            "HHV",
            "LLV",
            "HHVBARS",
            "LLVBARS",
            "MA",
            "EMA",
            "SMA",
            "DMA",
            "WMA",
            "AVEDEV",
            "SLOPE",
            "FORCAST",
            "LAST",
            "DECAYLINEAR",
            "SIGN",
            "SIGNEDPOWER",
            "ABS",
            "LOG",
            "POWER",
            "DELAY",
            "SCALE",
            "AS_FLOAT",
        }
        assert set(LEVEL0_REGISTRY.keys()) == expected

    def test_level1_has_all_apply_operators(self):
        expected = {
            "RANK",
            "RETURNS",
            "FUTURE_RETURNS",
            "STDDEV",
            "CORRELATION",
            "MIN",
            "MAX",
            "TS_RANK",
            "DELTA",
            "ADV",
            "TS_MIN",
            "TS_MAX",
            "TS_ARGMAX",
            "TS_ARGMIN",
            "TS_MEAN",
            "DECAY_LINEAR",
            "PRODUCT",
            "COVARIANCE",
            "VWAP",
            "CAP",
            "COUNT",
            "EVERY",
            "EXIST",
            "FILTER",
            "SUMIF",
            "BARSLAST",
            "BARSLASTCOUNT",
            "CROSS",
            "LONGCROSS",
            "VALUEWHEN",
            "INDUSTRY_NEUTRALIZE",
            "IF",
        }
        assert set(LEVEL1_REGISTRY.keys()) == expected

    def test_level2_has_all_indicator_operators(self):
        expected = {
            "MACD",
            "KDJ",
            "RSI",
            "WR",
            "CCI",
            "BIAS",
            "PSY",
            "BOLL",
            "ATR",
            "KTN",
            "TAQ",
            "BBI",
            "OBV",
            "MFI",
            "EMV",
            "MTM",
            "ROC",
            "DPO",
            "BRAR",
            "MASS",
            "ASI",
            "DMI",
            "TRIX",
            "EXPMA",
            "DFMA",
        }
        assert set(LEVEL2_REGISTRY.keys()) == expected

    def test_full_registry_contains_all(self):
        assert len(FULL_REGISTRY) >= len(LEVEL0_REGISTRY)
        assert len(FULL_REGISTRY) >= len(LEVEL1_REGISTRY)

    def test_full_registry_priority_level0_over_level1(self):
        if "RANK" in LEVEL0_REGISTRY:
            assert FULL_REGISTRY["RANK"] is LEVEL0_REGISTRY["RANK"]


class TestGetOperator:
    def test_existing_operator(self):
        op = get_operator("MA")
        assert op is not None
        assert callable(op)

    def test_nonexistent_operator(self):
        assert get_operator("NONEXISTENT_OP") is None

    def test_level0_operator_callable(self):
        op = get_operator("STD")
        assert callable(op)

    def test_level1_operator_callable(self):
        op = get_operator("RANK")
        assert callable(op)

    def test_level2_operator_callable(self):
        op = get_operator("MACD")
        assert callable(op)


class TestListOperators:
    def test_list_all(self):
        result = list_operators()
        assert isinstance(result, dict)
        assert len(result) > 30

    def test_list_level0(self):
        result = list_operators(level=0)
        assert set(result.keys()) == set(LEVEL0_REGISTRY.keys())

    def test_list_level1(self):
        result = list_operators(level=1)
        assert set(result.keys()) == set(LEVEL1_REGISTRY.keys())

    def test_list_level2(self):
        result = list_operators(level=2)
        assert set(result.keys()) == set(LEVEL2_REGISTRY.keys())

    def test_list_returns_copy(self):
        result = list_operators()
        result["NEW_KEY"] = "new_value"
        assert "NEW_KEY" not in FULL_REGISTRY
