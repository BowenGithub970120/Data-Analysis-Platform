"""CPI 预测引擎 NaN 传播和缓存 bug 验证测试。

覆盖：
  1. 导入验证
  2. sub_synthesis_forecast NaN 传播修复
  3. 分阶段模式跳过缓存
  4. 回归测试（现有模块导入和基本功能）
"""

import logging
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# ── 确保 backend 在 sys.path 中 ──
PROJECT_ROOT = Path(__file__).resolve().parents[5]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# ═══════════════════════════════════════════════════════════════
#  1. 导入验证
# ═══════════════════════════════════════════════════════════════


class TestImports:
    """验证所有修改的文件可以正常导入。"""

    def test_import_forecaster(self):
        """forecaster.py 应可正常导入，无 NameError / ImportError。"""
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine import forecaster

        assert forecaster is not None

    def test_import_services(self):
        """domain/services.py 应可正常导入。"""
        from backend.src.apps.macro_analysis.domain import services

        assert services is not None

    def test_import_sub_synthesis_forecast(self):
        """sub_synthesis_forecast 函数应可正常导入。"""
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            sub_synthesis_forecast,
        )

        assert callable(sub_synthesis_forecast)

    def test_import_all_public_functions(self):
        """验证 forecaster.py 中所有公开函数可导入。"""
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            _compute_cpi_yoy,
            forecast_long_cpi,
            forecast_short_single,
            forecast_staged_cpi,
            forecast_sub_items,
            get_predictions,
            sub_synthesis_forecast,
        )

        assert callable(_compute_cpi_yoy)
        assert callable(forecast_long_cpi)
        assert callable(forecast_short_single)
        assert callable(forecast_staged_cpi)
        assert callable(forecast_sub_items)
        assert callable(get_predictions)
        assert callable(sub_synthesis_forecast)


# ═══════════════════════════════════════════════════════════════
#  2. NaN 传播验证
# ═══════════════════════════════════════════════════════════════


class TestNaNPropagationFix:
    """验证 sub_synthesis_forecast 中 NaN 传播已修复。"""

    @pytest.fixture
    def sub_synthesis_forecast(self):
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            sub_synthesis_forecast,
        )

        return sub_synthesis_forecast

    def test_all_nan_column_excluded(self, sub_synthesis_forecast, caplog):
        """核心测试：当某子项列全为 NaN 时，food_ring 不应全为 NaN。

        场景：food_veg_ring 模型训练失败，sub_pred 中该列全 NaN。
        期望：food_ring 应为其他有效子项的加权和，不为 NaN。
        """
        caplog.set_level(logging.WARNING)

        # 构造 12 个月的预测数据，其中 food_veg_ring 全为 NaN
        dates = pd.date_range("2025-01-01", periods=12, freq="MS")
        sub_pred = pd.DataFrame(
            {
                "food_oil_ring": [0.2, 0.1, 0.3, 0.2, 0.1, 0.2, 0.3, 0.1, 0.2, 0.3, 0.1, 0.2],
                "food_meat_ring": [0.1, 0.2, 0.1, 0.3, 0.2, 0.1, 0.2, 0.3, 0.1, 0.2, 0.3, 0.1],
                "food_pork_ring": [-0.5, -0.3, 0.0, 0.2, 0.1, -0.2, 0.0, 0.3, 0.1, -0.1, 0.2, 0.0],
                "food_egg_ring": [0.5, -0.2, 0.3, 0.1, 0.4, 0.2, -0.1, 0.3, 0.2, 0.1, 0.0, 0.3],
                "food_veg_ring": [np.nan] * 12,  # 全 NaN — 模型训练失败
                "food_fruit_ring": [0.0, 0.1, 0.2, 0.1, 0.0, 0.2, 0.1, 0.0, 0.2, 0.1, 0.0, 0.2],
                "food_aquatic_ring": [0.3, 0.2, 0.1, 0.0, 0.2, 0.3, 0.1, 0.2, 0.0, 0.1, 0.2, 0.3],
            },
            index=dates,
        )

        # 子项权重
        sub_weights = {
            "food_oil_ring": 0.05,
            "food_meat_ring": 0.10,
            "food_pork_ring": 0.08,
            "food_egg_ring": 0.03,
            "food_veg_ring": 0.06,  # 该列全 NaN，应被排除
            "food_fruit_ring": 0.04,
            "food_aquatic_ring": 0.04,
        }

        food_weight_total = 30.0  # 食品权重 30%

        result = sub_synthesis_forecast(sub_pred, sub_weights, food_weight_total)

        # ── 断言 ──
        # food_ring 不应全为 NaN
        assert not result["food_ring"].isna().all(), "BUG: food_ring 全为 NaN — NaN 传播未修复！"

        # food_ring 不应含任何 NaN
        assert not result["food_ring"].isna().any(), f"BUG: food_ring 含 NaN 值: {result['food_ring'].tolist()}"

        # cpi_ring 不应全为 NaN
        assert not result["cpi_ring"].isna().all(), "BUG: cpi_ring 全为 NaN — NaN 传播至最终结果！"

        # 日志应有警告信息（跳过全 NaN 的子项）
        warning_messages = [r.message for r in caplog.records if r.levelno >= logging.WARNING]
        assert any("food_veg_ring" in msg for msg in warning_messages), (
            f"BUG: 未记录关于排除 food_veg_ring 的警告日志。日志: {warning_messages}"
        )

        # food_ring 应等于剩余有效列的加权和（归一化后）
        valid_weights = {k: v for k, v in sub_weights.items() if k != "food_veg_ring"}
        weight_sum = sum(valid_weights.values())
        expected_food_ring = pd.Series(0.0, index=dates)
        for col, w in valid_weights.items():
            expected_food_ring += sub_pred[col] * (w / weight_sum)

        pd.testing.assert_series_equal(
            result["food_ring"],
            expected_food_ring,
            check_names=False,
            rtol=1e-10,
        )

    def test_multiple_all_nan_columns(self, sub_synthesis_forecast, caplog):
        """多个子项列全为 NaN 时，food_ring 仍应为剩余有效列的加权和。"""
        caplog.set_level(logging.WARNING)

        dates = pd.date_range("2025-01-01", periods=6, freq="MS")
        sub_pred = pd.DataFrame(
            {
                "food_oil_ring": [0.2, 0.1, 0.3, 0.2, 0.1, 0.2],
                "food_meat_ring": [np.nan] * 6,  # 全 NaN
                "food_pork_ring": [np.nan] * 6,  # 全 NaN
                "food_egg_ring": [0.5, -0.2, 0.3, 0.1, 0.4, 0.2],
                "food_veg_ring": [0.0, 0.1, 0.2, 0.1, 0.0, 0.2],
                "food_fruit_ring": [np.nan] * 6,  # 全 NaN
                "food_aquatic_ring": [0.3, 0.2, 0.1, 0.0, 0.2, 0.3],
            },
            index=dates,
        )

        sub_weights = {
            "food_oil_ring": 0.05,
            "food_meat_ring": 0.10,
            "food_pork_ring": 0.08,
            "food_egg_ring": 0.03,
            "food_veg_ring": 0.06,
            "food_fruit_ring": 0.04,
            "food_aquatic_ring": 0.04,
        }

        result = sub_synthesis_forecast(sub_pred, sub_weights, food_weight_total=30.0)

        assert not result["food_ring"].isna().any(), (
            f"BUG: 多列 NaN 时 food_ring 含 NaN: {result['food_ring'].tolist()}"
        )

        # 验证日志记录了多个被跳过的子项
        warning_messages = [r.message for r in caplog.records if r.levelno >= logging.WARNING]
        skip_msg = [m for m in warning_messages if "已从合成中排除" in m]
        assert len(skip_msg) >= 1, f"未找到排除警告。日志: {warning_messages}"

    def test_partial_nan_column_not_excluded(self, sub_synthesis_forecast, caplog):
        """部分 NaN 的列不应被排除（仅全 NaN 列应被排除）。"""
        caplog.set_level(logging.WARNING)

        dates = pd.date_range("2025-01-01", periods=6, freq="MS")
        sub_pred = pd.DataFrame(
            {
                "food_oil_ring": [0.2, 0.1, 0.3, 0.2, 0.1, 0.2],
                "food_veg_ring": [0.0, np.nan, 0.2, 0.1, np.nan, 0.2],  # 部分 NaN
            },
            index=dates,
        )

        sub_weights = {
            "food_oil_ring": 0.05,
            "food_veg_ring": 0.06,
        }

        result = sub_synthesis_forecast(sub_pred, sub_weights, food_weight_total=30.0)

        # 部分 NaN 的列参与计算时，只有该列为 NaN 的月份 food_ring 会是 NaN
        # 这是预期行为（该月该子项无预测值）
        assert not result["food_ring"].isna().all(), "BUG: 部分 NaN 列不应导致 food_ring 全为 NaN"

    def test_all_columns_nan(self, sub_synthesis_forecast, caplog):
        """所有子项列全为 NaN 时，food_ring 应为 0（权重和为 0）。"""
        caplog.set_level(logging.WARNING)

        dates = pd.date_range("2025-01-01", periods=3, freq="MS")
        sub_pred = pd.DataFrame(
            {
                "food_oil_ring": [np.nan] * 3,
                "food_meat_ring": [np.nan] * 3,
            },
            index=dates,
        )

        sub_weights = {
            "food_oil_ring": 0.05,
            "food_meat_ring": 0.10,
        }

        result = sub_synthesis_forecast(sub_pred, sub_weights, food_weight_total=30.0)

        # food_ring 应全为 0（无有效子项，权重和为 0）
        assert (result["food_ring"] == 0.0).all(), (
            f"BUG: 全 NaN 时 food_ring 应为 0，实际: {result['food_ring'].tolist()}"
        )

    def test_missing_column_in_sub_pred(self, sub_synthesis_forecast, caplog):
        """有权重但 sub_pred 中无对应列时，应被排除且不崩溃。"""
        caplog.set_level(logging.WARNING)

        dates = pd.date_range("2025-01-01", periods=3, freq="MS")
        sub_pred = pd.DataFrame(
            {
                "food_oil_ring": [0.2, 0.1, 0.3],
            },
            index=dates,
        )

        sub_weights = {
            "food_oil_ring": 0.05,
            "food_veg_ring": 0.06,  # sub_pred 中不存在
        }

        result = sub_synthesis_forecast(sub_pred, sub_weights, food_weight_total=30.0)

        # 不应崩溃，food_ring 应仅由 food_oil_ring 驱动
        assert not result["food_ring"].isna().any()
        expected = sub_pred["food_oil_ring"] * 1.0  # 归一化：0.05/0.05 = 1.0
        pd.testing.assert_series_equal(result["food_ring"], expected, check_names=False, rtol=1e-10)

    def test_nonfood_pred_with_nan(self, sub_synthesis_forecast, caplog):
        """nonfood_pred 含 NaN 时应替换为 0，不传播 NaN。"""
        caplog.set_level(logging.WARNING)

        dates = pd.date_range("2025-01-01", periods=4, freq="MS")
        sub_pred = pd.DataFrame(
            {
                "food_oil_ring": [0.2, 0.1, 0.3, 0.2],
            },
            index=dates,
        )

        sub_weights = {"food_oil_ring": 0.05}
        nonfood_pred = pd.Series([0.1, np.nan, 0.2, np.nan], index=dates)

        result = sub_synthesis_forecast(sub_pred, sub_weights, food_weight_total=30.0, nonfood_pred=nonfood_pred)

        # cpi_ring 不应含 NaN
        assert not result["cpi_ring"].isna().any(), (
            f"BUG: nonfood_pred NaN 导致 cpi_ring 含 NaN: {result['cpi_ring'].tolist()}"
        )

    def test_empty_sub_pred(self, sub_synthesis_forecast):
        """空 sub_pred 不应崩溃，返回全 0 结果。"""
        dates = pd.date_range("2025-01-01", periods=3, freq="MS")
        sub_pred = pd.DataFrame(index=dates)

        result = sub_synthesis_forecast(sub_pred, {}, food_weight_total=30.0)

        assert (result["food_ring"] == 0.0).all()
        assert (result["cpi_ring"] == 0.0).all()


# ═══════════════════════════════════════════════════════════════
#  3. 分阶段模式缓存验证
# ═══════════════════════════════════════════════════════════════


class TestStagedModeCacheSkip:
    """验证分阶段模式（staged）下不会尝试加载/保存缓存。"""

    def test_staged_mode_skips_cache_in_services(self):
        """services.py 中 run_forecast：food_sub_mode='staged' 时应跳过缓存。

        验证逻辑：当 config.food_sub_mode 为 'staged' 时，
        代码走 '跳过模型缓存，直接训练' 分支，不调用 compute_cache_key。

        实际实现将 staged 与其他不可序列化模式（hw_synthesis/hybrid）归为一组，
        使用 `config.food_sub_mode in ("staged", ...)` 元组成员判断，
        因此这里同时兼容 `== "staged"` 直接比较与 `in ("staged"` 成员判断两种写法。
        """
        # 检查源代码是否包含分阶段跳过缓存的逻辑
        import inspect

        from backend.src.apps.macro_analysis.domain.services import MacroAnalysisService

        source = inspect.getsource(MacroAnalysisService.run_forecast)
        assert (
            'food_sub_mode == "staged"' in source
            or "food_sub_mode == 'staged'" in source
            or 'food_sub_mode in ("staged"' in source
            or "food_sub_mode in ('staged'" in source
        ), "BUG: services.py 中未检测到 staged 模式跳过缓存的逻辑"
        assert "跳过模型缓存" in source, "BUG: services.py 中缺少 staged 模式跳过缓存的日志"

    def test_staged_mode_trains_directly(self):
        """验证 engine.train_long_model 在 staged 模式下不设置 model_food_long。

        staged 模式下：model_food_long 和 model_nonfood_long 应为 None，
        因为不需要缓存 SARIMAX 模型（分阶段模型存储在 _staged_models 中）。
        """
        # 检查 train_long_model 中 staged 分支
        import inspect

        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.engine import CPICpiForecast

        source = inspect.getsource(CPICpiForecast.train_long_model)
        assert 'food_sub_mode == "staged"' in source or "food_sub_mode == 'staged'" in source, (
            "BUG: engine.py train_long_model 中未检测到 staged 分支"
        )

    def test_forecast_long_cpi_uses_staged_branch(self):
        """engine.forecast_long_cpi 在 staged 模式下应走 forecast_staged_cpi 路径。"""
        import inspect

        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.engine import CPICpiForecast

        source = inspect.getsource(CPICpiForecast.forecast_long_cpi)
        assert 'food_sub_mode == "staged"' in source or "food_sub_mode == 'staged'" in source, (
            "BUG: engine.py forecast_long_cpi 中未检测到 staged 分支"
        )
        assert "forecast_staged_cpi" in source, "BUG: staged 模式未调用 forecast_staged_cpi"


# ═══════════════════════════════════════════════════════════════
#  4. 回归测试
# ═══════════════════════════════════════════════════════════════


class TestRegression:
    """验证现有功能未被破坏。"""

    def test_compute_cpi_yoy_basic(self):
        """_compute_cpi_yoy 基本功能验证。"""
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            _compute_cpi_yoy,
        )

        # 构造 11 个历史环比值 + 预测值
        hist_ring = np.array([0.1] * 11)
        ring_series = pd.Series([0.2, 0.3, 0.1], index=[0, 1, 2])

        result = _compute_cpi_yoy(ring_series, hist_ring, steps=3)

        assert len(result) == 3
        # 同比不应为 NaN（正常数据）
        assert not np.isnan(result).any()

    def test_compute_cpi_yoy_with_nan_hist(self, caplog):
        """_compute_cpi_yoy：历史含 NaN 时应前向填充，不崩溃。"""
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            _compute_cpi_yoy,
        )

        caplog.set_level(logging.WARNING)

        hist_ring = np.array([np.nan, np.nan, 0.1, 0.2, 0.1, 0.0, 0.1, 0.2, 0.0, 0.1, 0.2])
        ring_series = pd.Series([0.2, 0.3, 0.1], index=[0, 1, 2])

        result = _compute_cpi_yoy(ring_series, hist_ring, steps=3)
        assert len(result) == 3

    def test_compute_cpi_yoy_with_nan_pred(self):
        """_compute_cpi_yoy：预测值含 NaN 时，同比应为 NaN。"""
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            _compute_cpi_yoy,
        )

        hist_ring = np.array([0.1] * 11)
        ring_series = pd.Series([np.nan, 0.3, 0.1], index=[0, 1, 2])

        result = _compute_cpi_yoy(ring_series, hist_ring, steps=3)
        assert np.isnan(result[0]), f"第一个值应为 NaN（预测值为 NaN），实际: {result[0]}"

    def test_config_import(self):
        """验证 config.py 可正常导入，所有常量存在。"""
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.config import (
            BEST_LONG_EXOG,
            EXOG_META,
            FOOD_CANDIDATE,
            NONFOOD_CANDIDATE,
            SPRING_TABLE,
            STAGED_LONG_EXOG,
            SUB_ENDOG_MAP,
        )

        assert isinstance(SPRING_TABLE, dict)
        assert len(SPRING_TABLE) >= 16
        assert isinstance(EXOG_META, dict)
        assert len(FOOD_CANDIDATE) > 0
        assert len(NONFOOD_CANDIDATE) > 0
        assert "food" in BEST_LONG_EXOG
        assert "nonfood" in BEST_LONG_EXOG
        assert "food" in STAGED_LONG_EXOG
        assert "nonfood" in STAGED_LONG_EXOG
        assert len(SUB_ENDOG_MAP) >= 6

    def test_cache_key_includes_food_sub_mode(self):
        """compute_cache_key 应将 food_sub_mode 纳入哈希，确保 staged 模式不命中缓存。"""
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.cache import (
            compute_cache_key,
        )

        # 创建简单测试数据
        data = pd.DataFrame({"a": [1, 2, 3]})
        fw = pd.Series([30.0, 30.0, 30.0])

        key1 = compute_cache_key(
            data,
            fw,
            ["exog1"],
            ["exog2"],
            {
                "food": {"order": (1, 0, 0), "seasonal_order": (0, 0, 0, 12)},
                "nonfood": {"order": (1, 0, 0), "seasonal_order": (0, 0, 0, 12)},
            },
            food_sub_mode="sub_synthesis",
        )
        key2 = compute_cache_key(
            data,
            fw,
            ["exog1"],
            ["exog2"],
            {
                "food": {"order": (1, 0, 0), "seasonal_order": (0, 0, 0, 12)},
                "nonfood": {"order": (1, 0, 0), "seasonal_order": (0, 0, 0, 12)},
            },
            food_sub_mode="staged",
        )

        assert key1 != key2, f"BUG: food_sub_mode 不同但缓存键相同！{key1} == {key2}"

    def test_forecast_staged_cpi_nan_safety(self):
        """forecast_staged_cpi：全 NaN 预测时不应崩溃，应降级处理。"""
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            forecast_staged_cpi,
        )

        # 构造最小化 staged_models
        dates = pd.date_range("2025-01-01", periods=6, freq="MS")
        mock_model = type(
            "MockModel",
            (),
            {
                "get_forecast": lambda self, steps, exog: type(
                    "MockResult",
                    (),
                    {
                        "predicted_mean": type("MockPM", (), {"values": np.full(steps, np.nan)})(),
                        "summary_frame": lambda self: pd.DataFrame({0: [np.nan] * steps, 1: [np.nan] * steps}),
                    },
                )(),
                "fittedvalues": pd.Series([np.nan] * 6, index=dates),
            },
        )()

        staged_models = {
            "model_long_food": mock_model,
            "model_long_nonfood": mock_model,
            "model_short_food": mock_model,
            "model_short_nonfood": mock_model,
            "long_exog_cols": {"food": ["spring_pre"], "nonfood": ["spring_pre"]},
            "short_exog_cols": {"food": ["spring_pre"], "nonfood": ["spring_pre"]},
            "train_end_date": dates[-1],
        }

        fusion_weights = {"alpha_long": 0.6, "alpha_short": 0.4}
        food_weight = pd.Series([30.0] * 20, index=pd.date_range("2023-01-01", periods=20, freq="MS"))
        exog_fut = pd.DataFrame(
            {"spring_pre": [0.0] * 6, "spring_dur": [0.0] * 6, "spring_post": [0.0] * 6},
            index=dates,
        )
        data = pd.DataFrame(
            {"cpi_ring": [0.1] * 20},
            index=pd.date_range("2023-01-01", periods=20, freq="MS"),
        )

        # 不应抛出异常
        result = forecast_staged_cpi(
            staged_models,
            fusion_weights,
            food_weight,
            steps=6,
            exog_fut=exog_fut,
            data=data,
        )

        assert "food_ring" in result.columns
        assert "cpi_ring" in result.columns
        assert len(result) == 6
        # 降级后应全为 0（两个窗口都 NaN）
        assert (result["cpi_ring"] == 0.0).all(), f"全 NaN 降级后 cpi_ring 应为 0，实际: {result['cpi_ring'].tolist()}"

    def test_domain_services_run_forecast_staged_branch(self):
        """验证 services.py run_forecast 中 staged 分支的代码结构。"""
        import inspect

        from backend.src.apps.macro_analysis.domain.services import MacroAnalysisService

        source = inspect.getsource(MacroAnalysisService.run_forecast)

        # 关键检查点
        # 实际实现：config.food_sub_mode in ("staged", "hw_synthesis", "hybrid")
        # 同时兼容 == 直接比较 与 in 元组成员判断 两种写法
        staged_branch_found = (
            'food_sub_mode == "staged"' in source
            or "food_sub_mode == 'staged'" in source
            or 'food_sub_mode in ("staged"' in source
            or "food_sub_mode in ('staged'" in source
        )
        assert staged_branch_found, (
            "services.py 缺少 staged 分支检测: "
            "'food_sub_mode == \"staged\"' 或等价的 in (\"staged\" ...) 写法"
        )

        # 其余必须命中的字面量
        for pattern, desc in [
            ("跳过模型缓存", "staged 跳过缓存日志"),
            ("直接训练", "staged 直接训练"),
        ]:
            assert pattern in source, f"services.py 缺少 {desc}: '{pattern}'"


# ═══════════════════════════════════════════════════════════════
#  5. 边缘情况
# ═══════════════════════════════════════════════════════════════


class TestEdgeCases:
    """边缘情况和边界条件。"""

    def test_weight_sum_zero(self):
        """权重和为 0 时（所有子项全 NaN），food_ring 应为 0。"""
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            sub_synthesis_forecast,
        )

        dates = pd.date_range("2025-01-01", periods=3, freq="MS")
        sub_pred = pd.DataFrame(index=dates)
        sub_weights = {}

        result = sub_synthesis_forecast(sub_pred, sub_weights, food_weight_total=30.0)
        assert (result["food_ring"] == 0.0).all()

    def test_single_valid_column(self):
        """仅一个有效子项时，food_ring = 该子项预测值（权重归一化为 1.0）。"""
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            sub_synthesis_forecast,
        )

        dates = pd.date_range("2025-01-01", periods=5, freq="MS")
        sub_pred = pd.DataFrame(
            {
                "food_oil_ring": [0.2, 0.1, 0.3, 0.2, 0.1],
                "food_veg_ring": [np.nan] * 5,
            },
            index=dates,
        )
        sub_weights = {"food_oil_ring": 0.05, "food_veg_ring": 0.06}

        result = sub_synthesis_forecast(sub_pred, sub_weights, food_weight_total=30.0)

        pd.testing.assert_series_equal(
            result["food_ring"],
            sub_pred["food_oil_ring"],
            check_names=False,
            rtol=1e-10,
        )

    def test_negative_predictions(self):
        """负的预测值（环比为负）应正常处理。"""
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            sub_synthesis_forecast,
        )

        dates = pd.date_range("2025-01-01", periods=4, freq="MS")
        sub_pred = pd.DataFrame(
            {
                "food_oil_ring": [-0.5, -0.3, -0.1, -0.2],
                "food_meat_ring": [-0.1, -0.2, -0.3, -0.1],
            },
            index=dates,
        )
        sub_weights = {"food_oil_ring": 0.5, "food_meat_ring": 0.5}

        result = sub_synthesis_forecast(sub_pred, sub_weights, food_weight_total=30.0)

        # food_ring 应为两列的算术平均（权重相等，归一化后各 0.5）
        expected = (sub_pred["food_oil_ring"] + sub_pred["food_meat_ring"]) / 2
        pd.testing.assert_series_equal(result["food_ring"], expected, check_names=False, rtol=1e-10)

    def test_sub_synthesis_preserves_index(self):
        """sub_synthesis_forecast 应保持输入的 index。"""
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            sub_synthesis_forecast,
        )

        dates = pd.date_range("2025-06-15", periods=4, freq="MS")
        sub_pred = pd.DataFrame(
            {"food_oil_ring": [0.2, 0.1, 0.3, 0.2]},
            index=dates,
        )
        sub_weights = {"food_oil_ring": 0.05}

        result = sub_synthesis_forecast(sub_pred, sub_weights, food_weight_total=30.0)

        pd.testing.assert_index_equal(result.index, dates)


# ═══════════════════════════════════════════════════════════════
#  6. P0-2: np.interp → ffill/bfill 边界测试
# ═══════════════════════════════════════════════════════════════


class TestComputeCpiYoyBoundary:
    """验证 _compute_cpi_yoy 中 ffill/bfill 替换 np.interp 的边界行为。"""

    @pytest.fixture
    def _compute_cpi_yoy(self):
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            _compute_cpi_yoy,
        )

        return _compute_cpi_yoy

    def test_nan_at_start_of_hist(self, _compute_cpi_yoy):
        """历史序列开头有 NaN：ffill 无法前向填充，应被 bfill 处理。"""
        hist_ring = np.array([np.nan, np.nan, np.nan, 0.1, 0.2, 0.1, 0.0, 0.1, 0.2, 0.0, 0.1])
        ring_series = pd.Series([0.2, 0.3, 0.1], index=[0, 1, 2])
        result = _compute_cpi_yoy(ring_series, hist_ring, steps=3)
        assert len(result) == 3
        assert not np.isnan(result).any(), f"开头的 NaN 应被 bfill 填充，结果不应含 NaN: {result}"

    def test_nan_at_end_of_hist(self, _compute_cpi_yoy):
        """历史序列末尾有 NaN：bfill 无法后向填充，应被 ffill 处理。"""
        hist_ring = np.array([0.1, 0.2, 0.1, 0.0, 0.1, 0.2, 0.0, 0.1, np.nan, np.nan, np.nan])
        ring_series = pd.Series([0.2, 0.3, 0.1], index=[0, 1, 2])
        result = _compute_cpi_yoy(ring_series, hist_ring, steps=3)
        assert len(result) == 3
        assert not np.isnan(result).any(), f"末尾的 NaN 应被 ffill 填充，结果不应含 NaN: {result}"

    def test_nan_at_both_ends(self, _compute_cpi_yoy):
        """历史序列两端都有 NaN：ffill+bfill 组合应能处理。"""
        hist_ring = np.array([np.nan, np.nan, 0.1, 0.2, 0.1, 0.0, 0.1, 0.2, 0.0, np.nan, np.nan])
        ring_series = pd.Series([0.2, 0.3, 0.1], index=[0, 1, 2])
        result = _compute_cpi_yoy(ring_series, hist_ring, steps=3)
        assert len(result) == 3
        assert not np.isnan(result).any(), f"两端的 NaN 应被 ffill+bfill 填充，结果不应含 NaN: {result}"

    def test_all_nan_hist(self, _compute_cpi_yoy):
        """历史序列全为 NaN：ffill+bfill 无法填充，但不应崩溃。"""
        hist_ring = np.array([np.nan] * 11)
        ring_series = pd.Series([0.2, 0.3, 0.1], index=[0, 1, 2])
        result = _compute_cpi_yoy(ring_series, hist_ring, steps=3)
        assert len(result) == 3
        # 全 NaN 的历史导致同比也为 NaN（无法计算连乘基准）
        assert np.isnan(result).all(), f"全 NaN 历史应导致同比全为 NaN，实际: {result}"

    def test_single_valid_value_hist(self, _compute_cpi_yoy):
        """历史序列仅一个有效值：ffill+bfill 将其传播到所有位置。"""
        hist_ring = np.array([np.nan] * 5 + [0.1] + [np.nan] * 5)
        ring_series = pd.Series([0.2, 0.3, 0.1], index=[0, 1, 2])
        result = _compute_cpi_yoy(ring_series, hist_ring, steps=3)
        assert len(result) == 3
        assert not np.isnan(result).any(), f"单个有效值应被 ffill+bfill 传播，结果不应含 NaN: {result}"

    def test_no_nan_hist_unchanged(self, _compute_cpi_yoy):
        """无 NaN 的历史序列应保持不变（回归验证）。"""
        hist_ring = np.array([0.1, 0.2, 0.1, 0.0, 0.1, 0.2, 0.0, 0.1, 0.2, 0.0, 0.1])
        ring_series = pd.Series([0.2, 0.3, 0.1], index=[0, 1, 2])
        result = _compute_cpi_yoy(ring_series, hist_ring, steps=3)
        assert len(result) == 3
        assert not np.isnan(result).any(), f"无 NaN 的历史应产生正常同比值: {result}"
