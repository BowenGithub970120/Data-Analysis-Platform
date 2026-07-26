"""
测试 chart_serializer — serialize_ic_density scipy 回退路径和边缘情况
"""

from __future__ import annotations

import sys
from unittest.mock import patch

import numpy as np
import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.analysis.chart_serializer import (
    serialize_ic_density,
    serialize_ic_sequential,
)


class TestSerializeICDensityFallback:
    def test_without_scipy(self):
        ic_series = pd.Series(
            np.random.randn(50) * 0.05 + 0.01,
            name="ic",
        )
        with patch.dict(sys.modules, {"scipy.stats": None}):
            result = serialize_ic_density(ic_series)
        assert "bins_center" in result
        assert "counts" in result
        assert result["normal_x"] == []
        assert result["normal_y"] == []

    def test_too_few_values(self):
        ic_series = pd.Series([0.01, 0.02], name="ic")
        result = serialize_ic_density(ic_series)
        assert result == {}

    def test_exactly_five_values(self):
        ic_series = pd.Series([0.01, -0.02, 0.03, -0.01, 0.02], name="ic")
        result = serialize_ic_density(ic_series)
        assert "bins_center" in result
        assert len(result["bins_center"]) > 0

    def test_all_nan_values(self):
        ic_series = pd.Series([np.nan, np.nan, np.nan, np.nan, np.nan], name="ic")
        result = serialize_ic_density(ic_series)
        assert result == {}


class TestSerializeICSequentialEdgeCases:
    def test_empty_df(self):
        ic_df = pd.DataFrame()
        result = serialize_ic_sequential(ic_df)
        assert result == {}
