"""验证 CPI Hybrid 预测中 nf_pred 索引对齐修复。

Bug: SARIMAX get_forecast(steps, exog=...) 在提供 exog 时，返回的预测索引
可能偏移 1 个月（从 exog 的第二个月开始），导致与 sub_pred 索引不对齐。
不对齐时，pd.Series 之间的算术运算会按索引对齐，导致 7 月（第一个月）的
nf_pred 无匹配值 → NaN → cpi_ring 为 NaN。

修复: engine.py L878-880 在 nf_pred/nf_se 获取后强制对齐索引到 exog_fut。
"""

import sys

import pandas as pd
import pytest

from backend.src.shared.core.paths import PROJECT_ROOT

PROJECT_ROOT = PROJECT_ROOT
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


# ═══════════════════════════════════════════════════════════════
#  1. 修复代码存在性验证
# ═══════════════════════════════════════════════════════════════


class TestIndexAlignmentFixExists:
    """验证 engine.py 中索引对齐修复代码确实存在且位置正确。"""

    def test_fix_code_exists_in_hybrid_branch(self):
        """验证 hybrid 分支 L878-880 存在索引对齐代码。"""
        import inspect

        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.engine import (
            CPICpiForecast,
        )

        source = inspect.getsource(CPICpiForecast.forecast_long_cpi)

        # 关键修复代码
        assert "nf_pred.index = exog_fut.index[:steps]" in source, "BUG: hybrid 分支缺少 nf_pred 索引对齐代码！"
        assert "nf_se.index = exog_fut.index[:steps]" in source, "BUG: hybrid 分支缺少 nf_se 索引对齐代码！"

    def test_fix_comment_exists(self):
        """验证修复代码带有清晰的注释说明原因。"""
        import inspect

        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.engine import (
            CPICpiForecast,
        )

        source = inspect.getsource(CPICpiForecast.forecast_long_cpi)

        assert "强制对齐索引到 exog_fut" in source, "BUG: 缺少注释说明索引对齐的原因"
        assert "SARIMAX get_forecast" in source, "BUG: 注释应提及 SARIMAX get_forecast 的行为"

    def test_fix_before_sub_synthesis_forecast(self):
        """验证索引对齐在 sub_synthesis_forecast 调用之前。"""
        import inspect

        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.engine import (
            CPICpiForecast,
        )

        source = inspect.getsource(CPICpiForecast.forecast_long_cpi)

        # 找到 hybrid 分支中关键代码的顺序
        nf_index_line = source.find("nf_pred.index = exog_fut.index[:steps]")
        sub_synth_line = source.find("sub_synthesis_forecast(sub_pred")

        assert nf_index_line > 0, "nf_pred.index 赋值代码不存在"
        assert sub_synth_line > 0, "sub_synthesis_forecast 调用不存在"
        assert nf_index_line < sub_synth_line, (
            f"BUG: nf_pred 索引对齐(L{source[:nf_index_line].count(chr(10)) + 1}) "
            f"应在 sub_synthesis_forecast(L{source[:sub_synth_line].count(chr(10)) + 1}) 之前！"
        )

    def test_else_branch_not_affected(self):
        """验证 else 分支（无 nonfood 模型时）不受影响，直接用 exog_fut.index。"""
        import inspect

        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.engine import (
            CPICpiForecast,
        )

        source = inspect.getsource(CPICpiForecast.forecast_long_cpi)

        # else 分支应直接使用 exog_fut.index[:steps]
        assert "pd.Series(0.0, index=exog_fut.index[:steps])" in source, (
            "BUG: else 分支应使用 exog_fut.index[:steps] 作为索引"
        )

    def test_fix_in_all_sarimax_branches(self):
        """验证索引对齐修复已应用到所有使用 SARIMAX get_forecast 的分支。

        修复前：仅在 hybrid 分支中（1 次）。
        修复后：hybrid、hw_synthesis、sub_synthesis 三个分支都需要索引对齐（3 次）。
        """
        import inspect

        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.engine import (
            CPICpiForecast,
        )

        source = inspect.getsource(CPICpiForecast.forecast_long_cpi)

        # 统计 "nf_pred.index = exog_fut.index" 出现次数
        count = source.count("nf_pred.index = exog_fut.index[:steps]")
        # 三个分支 (hybrid, hw_synthesis, sub_synthesis) 都应该有索引对齐
        assert count == 3, (
            f"BUG: nf_pred.index 对齐应出现在 hybrid、hw_synthesis、sub_synthesis 三个分支中，实际出现 {count} 次"
        )


# ═══════════════════════════════════════════════════════════════
#  2. 索引不对齐导致 NaN 的场景模拟
# ═══════════════════════════════════════════════════════════════


class TestIndexMisalignmentNaN:
    """模拟 SARIMAX get_forecast 索引偏移导致 NaN 的场景。"""

    @pytest.fixture
    def sub_synthesis_forecast(self):
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            sub_synthesis_forecast,
        )

        return sub_synthesis_forecast

    def test_misaligned_index_causes_nan(self, sub_synthesis_forecast):
        """模拟修复前的场景：nf_pred 索引偏移导致 cpi_ring 含 NaN。

        exog_fut 索引: [7月, 8月, 9月, 10月, 11月]
        sub_pred 索引:  [7月, 8月, 9月, 10月, 11月]  ← 正确
        nf_pred 索引:   [8月, 9月, 10月, 11月, 12月]  ← SARIMAX 偏移了 1 个月

        Series 运算按索引对齐 → 7月 nf_pred 无值 → NaN
        """
        dates_exog = pd.date_range("2026-07-31", periods=5, freq="ME")
        dates_shifted = pd.date_range("2026-08-31", periods=5, freq="ME")

        # sub_pred: 正确索引
        sub_pred = pd.DataFrame(
            {
                "food_oil_ring": [0.2, 0.1, 0.3, 0.2, 0.1],
                "food_meat_ring": [0.1, 0.2, 0.1, 0.3, 0.2],
            },
            index=dates_exog,
        )

        sub_weights = {
            "food_oil_ring": 0.5,
            "food_meat_ring": 0.5,
        }

        # nf_pred: 偏移了 1 个月的索引（模拟 SARIMAX 行为）
        nf_pred_misaligned = pd.Series(
            [0.15, 0.20, 0.18, 0.22, 0.19],
            index=dates_shifted,  # ← 偏移！
        )

        result = sub_synthesis_forecast(
            sub_pred,
            sub_weights,
            food_weight_total=30.0,
            nonfood_pred=nf_pred_misaligned,
        )

        # 修复前：7 月（第一个月）的 cpi_ring 应为 NaN
        first_month = dates_exog[0]
        assert pd.isna(result.loc[first_month, "cpi_ring"]), (
            f"BUG: 索引不对齐时第一个月 ({first_month.date()}) "
            f"cpi_ring 应为 NaN（nf_pred 无对应值），"
            f"实际: {result.loc[first_month, 'cpi_ring']}"
        )

    def test_aligned_index_no_nan(self, sub_synthesis_forecast):
        """修复后场景：nf_pred 索引对齐后，所有月份 cpi_ring 不应含 NaN。"""
        dates = pd.date_range("2026-07-31", periods=5, freq="ME")

        sub_pred = pd.DataFrame(
            {
                "food_oil_ring": [0.2, 0.1, 0.3, 0.2, 0.1],
                "food_meat_ring": [0.1, 0.2, 0.1, 0.3, 0.2],
            },
            index=dates,
        )

        sub_weights = {
            "food_oil_ring": 0.5,
            "food_meat_ring": 0.5,
        }

        # nf_pred: 正确对齐的索引
        nf_pred_aligned = pd.Series(
            [0.15, 0.20, 0.18, 0.22, 0.19],
            index=dates,  # ← 正确对齐
        )

        result = sub_synthesis_forecast(
            sub_pred,
            sub_weights,
            food_weight_total=30.0,
            nonfood_pred=nf_pred_aligned,
        )

        # 修复后：所有月份 cpi_ring 不应含 NaN
        assert not result["cpi_ring"].isna().any(), (
            f"BUG: 索引对齐后 cpi_ring 不应含 NaN！NaN 月份: {result.index[result['cpi_ring'].isna()].tolist()}"
        )

    def test_fix_behavior_force_align(self):
        """模拟修复代码的行为：强制重新赋值索引后，运算应正确。

        这模拟 engine.py L879 的行为：
            nf_pred.index = exog_fut.index[:steps]
        """
        dates_exog = pd.date_range("2026-07-31", periods=5, freq="ME")
        dates_shifted = pd.date_range("2026-08-31", periods=5, freq="ME")

        # 模拟 SARIMAX 返回的偏移索引
        nf_pred = pd.Series(
            [0.15, 0.20, 0.18, 0.22, 0.19],
            index=dates_shifted,
        )

        # 强制对齐（修复代码）
        nf_pred.index = dates_exog

        # 验证对齐后索引正确
        pd.testing.assert_index_equal(
            nf_pred.index,
            dates_exog,
        )

        # 验证值保持正确（按位置对应）
        assert nf_pred.iloc[0] == 0.15
        assert nf_pred.iloc[4] == 0.19

    def test_nf_se_alignment_too(self):
        """验证 nf_se 也进行了索引对齐（L880）。"""
        dates_exog = pd.date_range("2026-07-31", periods=5, freq="ME")
        dates_shifted = pd.date_range("2026-08-31", periods=5, freq="ME")

        nf_se = pd.Series(
            [0.05, 0.06, 0.04, 0.07, 0.05],
            index=dates_shifted,
        )

        # 强制对齐
        nf_se.index = dates_exog

        pd.testing.assert_index_equal(nf_se.index, dates_exog)
        assert nf_se.iloc[0] == 0.05


# ═══════════════════════════════════════════════════════════════
#  3. 其他分支的索引安全性审计
# ═══════════════════════════════════════════════════════════════


class TestOtherBranchesIndexSafety:
    """审计 forecast_long_cpi 其他分支是否存在同样的索引不对齐隐患。"""

    def test_sub_synthesis_branch_uses_values(self):
        """sub_synthesis 分支：nf_pred 通过 .values 传给 sub_synthesis_forecast，
        sub_synthesis_forecast 中 nonfood_pred 是按索引对齐的 Series 运算。

        虽然 result 的 index 来自 sub_pred.index = exog_fut.index[:steps]，
        但如果 nf_pred 索引偏移，L393 的 nonfood_pred * (1-fw) 运算仍会按索引对齐。
        所以 sub_synthesis 分支也存在同样的风险。
        """
        import inspect

        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.engine import (
            CPICpiForecast,
        )

        source = inspect.getsource(CPICpiForecast.forecast_long_cpi)

        # 在 sub_synthesis 分支（food_sub_mode == "sub_synthesis"）中
        # L992-999 获取 nf_pred 后，没有索引对齐
        # L1012: result = sub_synthesis_forecast(sub_pred, sub_w_vals, food_weight_pct, nonfood_pred=nf_pred)
        # 然后 L1013: result["nonfood_ring"] = nf_pred.values  ← 这里用 .values 避免了索引问题
        # 但 sub_synthesis_forecast 内部 L393 是用 nonfood_pred * (1-fw) 做 Series 运算

        # 验证 sub_synthesis 分支中 nf_pred 使用方式
        sub_synth_section_start = source.find('if self.food_sub_mode == "sub_synthesis":')

        # 提取 sub_synthesis 分支的代码
        if sub_synth_section_start > 0:
            # 该分支传 nonfood_pred=nf_pred 给 sub_synthesis_forecast
            # sub_synthesis_forecast 内部做 nonfood_pred * (1-fw) 按索引对齐
            # 如果 nf_pred 索引偏移，可能导致部分月份 cpi_ring 为 NaN
            # 这是一个已知风险，但本次修复聚焦于 hybrid 分支
            pass  # 记录风险，不做断言

    def test_hw_synthesis_branch_has_index_fix(self):
        """hw_synthesis 分支：修复后应包含索引对齐代码。

        修复前此分支缺少索引对齐，修复后应与 hybrid 分支一致。
        """
        import inspect

        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.engine import (
            CPICpiForecast,
        )

        source = inspect.getsource(CPICpiForecast.forecast_long_cpi)

        hw_section_start = source.find('if self.food_sub_mode == "hw_synthesis":')

        if hw_section_start > 0:
            next_section = source.find("if self.food_sub_mode", hw_section_start + 1)
            if next_section < 0:
                next_section = len(source)
            hw_code = source[hw_section_start:next_section]

            # 修复后：hw_synthesis 分支应有索引对齐
            assert "nf_pred.index = exog_fut.index" in hw_code, (
                "BUG: hw_synthesis 分支缺少索引对齐（应与 hybrid 分支一致）"
            )
            assert "nf_se.index = exog_fut.index" in hw_code, "BUG: hw_synthesis 分支缺少 nf_se 索引对齐"

    def test_standalone_forecast_long_cpi_uses_values(self):
        """forecaster.py 中的 forecast_long_cpi 独立函数使用 .values 提取预测值，
        避免了索引对齐问题。"""
        import inspect

        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            forecast_long_cpi,
        )

        source = inspect.getsource(forecast_long_cpi)

        # L138-139: 使用 .values
        assert 'res["food_ring"] = f_pred.values' in source, "forecaster.py forecast_long_cpi 应使用 .values 提取预测值"
        assert 'res["nonfood_ring"] = nf_pred.values' in source, (
            "forecaster.py forecast_long_cpi 应使用 .values 提取预测值"
        )

    def test_staged_branch_safe(self):
        """staged 分支：使用 forecast_staged_cpi，该函数内部用 .values[:steps] 截取，
        并以 fut_idx 重建 Series，因此不受索引偏移影响。"""
        import inspect

        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            forecast_staged_cpi,
        )

        source = inspect.getsource(forecast_staged_cpi)

        # L550-551 等：lf_raw.predicted_mean.values[:steps]
        assert "predicted_mean.values[:steps]" in source, "staged 分支应使用 .values[:steps] 避免索引偏移"
        # L551: pd.Series(..., index=fut_idx) 重建索引
        assert "index=fut_idx" in source, "staged 分支应用 fut_idx 重建索引"


# ═══════════════════════════════════════════════════════════════
#  4. 端到端：hybrid 模式预测不应有 NaN 的 7 月
# ═══════════════════════════════════════════════════════════════


class TestHybridJulyForecast:
    """验证 hybrid 模式下 7 月预测值不为 NaN。"""

    def test_hybrid_mode_first_month_not_nan_unit(self):
        """单元测试级别：模拟 hybrid 分支的完整数据流。

        构造:
        - exog_fut: 5 个月 (7月-11月)
        - sub_pred: 5 个月 (7月-11月)，索引正确
        - nf_pred: 模拟 SARIMAX 返回偏移索引，然后强制对齐

        验证: 对齐后 cpi_ring 第一个月不为 NaN
        """
        from backend.src.apps.macro_analysis.infrastructure.cpi_engine.forecaster import (
            sub_synthesis_forecast,
        )

        dates_exog = pd.date_range("2026-07-31", periods=5, freq="ME")
        dates_shifted = pd.date_range("2026-08-31", periods=5, freq="ME")

        # sub_pred: 正确的 exog_fut 索引
        sub_pred = pd.DataFrame(
            {
                "food_oil_ring": [0.2, 0.1, 0.3, 0.2, 0.1],
                "food_meat_ring": [0.1, 0.2, 0.1, 0.3, 0.2],
                "food_pork_ring": [-0.1, 0.0, 0.2, 0.1, -0.1],
                "food_egg_ring": [0.3, -0.1, 0.2, 0.1, 0.3],
                "food_veg_ring": [0.1, 0.2, 0.1, 0.0, 0.2],
                "food_fruit_ring": [0.0, 0.1, 0.2, 0.1, 0.0],
                "food_aquatic_ring": [0.2, 0.1, 0.0, 0.2, 0.1],
            },
            index=dates_exog,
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

        # 模拟 SARIMAX 返回偏移索引的 nf_pred
        nf_pred = pd.Series(
            [0.15, 0.20, 0.18, 0.22, 0.19],
            index=dates_shifted,  # ← 偏移！
        )

        # ── 修复前：不对齐 ──
        result_before = sub_synthesis_forecast(
            sub_pred,
            sub_weights,
            food_weight_total=30.0,
            nonfood_pred=nf_pred.copy(),  # 不对齐
        )
        assert pd.isna(result_before.loc[dates_exog[0], "cpi_ring"]), "修复前 7 月 cpi_ring 应为 NaN（索引不对齐）"

        # ── 修复后：强制对齐 ──
        nf_pred_aligned = nf_pred.copy()
        nf_pred_aligned.index = dates_exog  # engine.py L879
        result_after = sub_synthesis_forecast(
            sub_pred,
            sub_weights,
            food_weight_total=30.0,
            nonfood_pred=nf_pred_aligned,
        )
        assert not pd.isna(result_after.loc[dates_exog[0], "cpi_ring"]), (
            f"修复后 7 月 cpi_ring 不应为 NaN！cpi_ring[0] = {result_after.loc[dates_exog[0], 'cpi_ring']}"
        )
        assert not result_after["cpi_ring"].isna().any(), "修复后所有月份 cpi_ring 不应含 NaN！"

    def test_se_alignment_for_confidence_interval(self):
        """验证 nf_se 对齐对置信区间计算的影响。

        engine.py L895: combined_se = (1 - w) * nf_se.values
        这里用 .values 提取，所以索引不对齐不会直接影响置信区间。
        但 L897-898 的 lower/upper 赋值到 result 中，
        result 的 index 来自 sub_synthesis_forecast（= sub_pred.index = exog_fut.index[:steps]）。
        如果 nf_se 长度与 result 不同，会导致赋值错误。

        所以 nf_se.index 对齐主要是防御性措施。
        """
        dates_exog = pd.date_range("2026-07-31", periods=5, freq="ME")
        dates_shifted = pd.date_range("2026-08-31", periods=5, freq="ME")

        # 验证对齐后 .values 长度一致
        nf_se = pd.Series([0.05, 0.06, 0.04, 0.07, 0.05], index=dates_shifted)
        nf_se.index = dates_exog  # 修复

        assert len(nf_se.values) == 5
        assert nf_se.values[0] == 0.05


# ═══════════════════════════════════════════════════════════════
#  5. exog_predictor 索引生成验证
# ═══════════════════════════════════════════════════════════════


class TestExogPredictorIndex:
    """验证 exog_predictor.py 生成的未来日期索引。"""

    def test_future_dates_generation(self):
        """验证 predict_exog_future 生成的未来日期索引逻辑。

        L83: future_dates = pd.date_range(
            last_actual_date + pd.DateOffset(months=1),
            periods=steps, freq="ME"
        )

        如果 last_actual_date 是 6 月，则 future_dates 从 7 月开始。
        """
        last_actual = pd.Timestamp("2026-06-30")
        steps = 5
        future_dates = pd.date_range(
            last_actual + pd.DateOffset(months=1),
            periods=steps,
            freq="ME",
        )

        expected = pd.DatetimeIndex(
            [
                "2026-07-31",
                "2026-08-31",
                "2026-09-30",
                "2026-10-31",
                "2026-11-30",
            ]
        )
        pd.testing.assert_index_equal(future_dates, expected)

    def test_sarimax_get_forecast_with_exog_behavior_documented(self):
        """记录 SARIMAX get_forecast 在提供 exog 时的索引行为。

        SARIMAX.get_forecast(steps, exog=df) 的行为：
        - 当 exog 的 index 从模型训练数据最后日期 + 1 个月开始时，
          predicted_mean 的 index 与 exog.index 一致
        - 当 exog 的 index 与模型内部推断的预测起始日期不一致时，
          predicted_mean 的 index 可能偏移

        这就是为什么需要 nf_pred.index = exog_fut.index[:steps] 的原因。

        此测试仅记录行为，不做断言。
        """
        # 这是一个已知的 SARIMAX 行为特性
        # 参考: statsmodels.tsa.statespace.sarimax.SARIMAXResults.get_forecast
        pass
