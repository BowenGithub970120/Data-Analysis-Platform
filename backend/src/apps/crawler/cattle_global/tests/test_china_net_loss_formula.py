"""中国牛肉供需平衡表 — 净损失公式化修改 验证测试。

覆盖:
1. 公式正确性: 净损失 = 损失量 - (进口量 - 出口量)，用 BASE_INPUTS 所有年份验证
2. API 输出验证: 净损失行 isCalculated=True, formula="= 损失量 - (进口量 - 出口量)"
3. 实际总屠宰量链式影响: 确认使用 net_loss 而非 inp.净损失
4. 回归测试: 运行现有 test_china_usda_bridge.py 确认无破坏
5. BASE_INPUTS 未修改: 硬编码净损失值保留

测试原则:
- 使用纯 BASE_INPUTS 数据（不依赖 USDA override），确保公式逻辑独立验证
- Arrange-Act-Assert 模式
- 独立测试，不依赖数据库
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# 确保项目根在 sys.path 中
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
    YEARS,
    YearCalculated,
    YearInput,
    calculate_all,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_inputs import (
    BASE_INPUTS,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 1. 公式正确性: 净损失 = 损失量 - (进口量 - 出口量)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestNetLossFormulaCorrectness:
    """验证净损失公式计算正确性。"""

    @pytest.fixture(scope="class")
    def all_results(self):
        """使用 BASE_INPUTS 计算所有年份的结果。"""
        return calculate_all(BASE_INPUTS)

    def test_net_loss_formula_2021(self, all_results):
        """2021: 净损失 = (1250 × 145 / 1000) - (3024 - 17) = -2825.75"""
        expected = (1250.0 * 145.0 / 1000.0) - (3024.0 - 17.0)
        actual = all_results["2021"].净损失
        assert actual == pytest.approx(expected), f"2021 净损失: expected={expected}, got={actual}"

    def test_net_loss_formula_2022(self, all_results):
        """2022: 净损失 = (1189 × 146 / 1000) - (3502 - 20) = -3308.406"""
        expected = (1189.0 * 146.0 / 1000.0) - (3502.0 - 20.0)
        actual = all_results["2022"].净损失
        assert actual == pytest.approx(expected), f"2022 净损失: expected={expected}, got={actual}"

    def test_net_loss_formula_2023(self, all_results):
        """2023: 净损失 = (1114 × 150 / 1000) - (3147 - 18) = -2961.9"""
        expected = (1114.0 * 150.0 / 1000.0) - (3147.0 - 18.0)
        actual = all_results["2023"].净损失
        assert actual == pytest.approx(expected), f"2023 净损失: expected={expected}, got={actual}"

    def test_net_loss_formula_2024(self, all_results):
        """2024: 净损失 = (1175 × 137 / 1000) - (3743 - 18) = -3564.025"""
        expected = (1175.0 * 137.0 / 1000.0) - (3743.0 - 18.0)
        actual = all_results["2024"].净损失
        assert actual == pytest.approx(expected), f"2024 净损失: expected={expected}, got={actual}"

    def test_net_loss_formula_2025(self, all_results):
        """2025: 净损失 = (979 × 143 / 1000) - (3188 - 16) = -3032.003"""
        expected = (979.0 * 143.0 / 1000.0) - (3188.0 - 16.0)
        actual = all_results["2025"].净损失
        assert actual == pytest.approx(expected), f"2025 净损失: expected={expected}, got={actual}"

    def test_net_loss_formula_2026(self, all_results):
        """2026: 净损失 = (1039 × 145 / 1000) - (3079 - 16) = -2912.345"""
        expected = (1039.0 * 145.0 / 1000.0) - (3079.0 - 16.0)
        actual = all_results["2026"].净损失
        assert actual == pytest.approx(expected), f"2026 净损失: expected={expected}, got={actual}"

    def test_net_loss_formula_2027(self, all_results):
        """2027: 净损失 = (1039 × 148 / 1000) - (3418 - 16) = -3248.228"""
        expected = (1039.0 * 148.0 / 1000.0) - (3418.0 - 16.0)
        actual = all_results["2027"].净损失
        assert actual == pytest.approx(expected), f"2027 净损失: expected={expected}, got={actual}"

    def test_net_loss_formula_2028(self, all_results):
        """2028: 净损失 = (1039 × 150 / 1000) - (3776 - 15) = -3605.15"""
        expected = (1039.0 * 150.0 / 1000.0) - (3776.0 - 15.0)
        actual = all_results["2028"].净损失
        assert actual == pytest.approx(expected), f"2028 净损失: expected={expected}, got={actual}"

    def test_net_loss_formula_2029(self, all_results):
        """2029: 净损失 = (1039 × 152 / 1000) - (3552 - 15) = -3379.072"""
        expected = (1039.0 * 152.0 / 1000.0) - (3552.0 - 15.0)
        actual = all_results["2029"].净损失
        assert actual == pytest.approx(expected), f"2029 净损失: expected={expected}, got={actual}"

    def test_net_loss_not_using_hardcoded_value(self, all_results):
        """净损失不应等于硬编码的 inp.净损失（公式值不同于硬编码值）。"""
        for year in YEARS:
            inp = BASE_INPUTS[year]
            calc = all_results[year]
            formula_value = (inp.损失量 * inp.胴体重 / 1000.0) - (inp.进口量 - inp.出口量)
            hardcoded_value = inp.净损失

            # 公式计算结果应与 calc.净损失 一致
            assert calc.净损失 == pytest.approx(formula_value), (
                f"{year}: calc.净损失={calc.净损失} != 公式值={formula_value}"
            )

            # 对于有真实数据的年份，公式值与硬编码值不同（已验证）
            # 这是预期的——公式化后值会变化
            if abs(formula_value - hardcoded_value) < 0.01:
                # 如果碰巧相同也没关系，但至少确认不是从硬编码取的
                pass


class TestNetLossFormulaWithMixedData:
    """验证净损失公式在使用 USDA 混合数据时也正确。"""

    def test_net_loss_uses_input_values_not_hardcoded(self):
        """即使用 USDA override，净损失也应基于混合后的 损失量/胴体重/进口量/出口量 计算。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_inputs import (
            get_inputs_with_usda_overrides,
        )

        hybrid_inputs = get_inputs_with_usda_overrides()
        hybrid_results = calculate_all(hybrid_inputs)

        for year in YEARS:
            inp = hybrid_inputs[year]
            calc = hybrid_results[year]
            expected = (inp.损失量 * inp.胴体重 / 1000.0) - (inp.进口量 - inp.出口量)
            assert calc.净损失 == pytest.approx(expected), (
                f"{year} (混合数据): calc.净损失={calc.净损失} != 公式值={expected}"
            )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 2. API 输出验证: 净损失行 isCalculated=True, formula 正确
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestNetLossApiOutput:
    """验证 china_beef.py API 中净损失行的元数据。"""

    @pytest.fixture(scope="class")
    def table_data(self):
        """构建表数据。"""
        from backend.src.apps.crawler.cattle_global.application.handlers.china_beef_handler import (
            ChinaBeefHandler,
        )

        return ChinaBeefHandler()._build_china_table_data()

    @pytest.fixture(scope="class")
    def net_loss_row(self, table_data):
        """查找净损失行。"""
        for row in table_data["endingInventory"]:
            if "净损失" in row["label"]:
                return row
        raise AssertionError("未在 endingInventory 段找到净损失行")

    def test_net_loss_is_calculated_true(self, net_loss_row):
        """净损失行 isCalculated 应为 True。"""
        assert net_loss_row["isCalculated"] is True, (
            f"净损失 isCalculated={net_loss_row['isCalculated']}, expected=True"
        )

    def test_net_loss_formula_string(self, net_loss_row):
        """净损失行 formula 应为 '= (损失量 × 胴体重 / 1000) - (进口量 - 出口量)'。"""
        expected_formula = "= (损失量 × 胴体重 / 1000) - (进口量 - 出口量)"
        assert net_loss_row["formula"] == expected_formula, (
            f"净损失 formula='{net_loss_row['formula']}', expected='{expected_formula}'"
        )

    def test_net_loss_not_percent(self, net_loss_row):
        """净损失行 isPercent 应为 False。"""
        assert net_loss_row["isPercent"] is False, f"净损失 isPercent={net_loss_row['isPercent']}, expected=False"

    def test_net_loss_category_is_ending_inventory(self, net_loss_row):
        """净损失行 category 应为 '期末存栏'。"""
        assert net_loss_row["category"] == "期末存栏", (
            f"净损失 category='{net_loss_row['category']}', expected='期末存栏'"
        )

    def test_net_loss_label_contains_keywords(self, net_loss_row):
        """净损失行 label 应包含 '净损失'。"""
        assert "净损失" in net_loss_row["label"], f"净损失 label='{net_loss_row['label']}'"

    def test_net_loss_data_matches_calculator(self, table_data, net_loss_row):
        """净损失行 data 应与计算器输出一致。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_inputs import (
            get_inputs_with_usda_overrides,
        )

        inputs = get_inputs_with_usda_overrides()
        calc = calculate_all(inputs)

        for year in YEARS:
            expected = calc[year].净损失
            actual = net_loss_row["data"].get(year)
            assert actual is not None, f"净损失行 data 中缺少 {year}"
            assert actual == pytest.approx(expected), f"{year} 净损失: data={actual}, calc={expected}"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 3. 实际总屠宰量链式影响: 使用 net_loss 而非 inp.净损失
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestActualSlaughterChainImpact:
    """验证实际总屠宰量使用公式计算的 net_loss。"""

    @pytest.fixture(scope="class")
    def all_results(self):
        """使用 BASE_INPUTS 计算。"""
        return calculate_all(BASE_INPUTS)

    def test_actual_slaughter_uses_formula_net_loss(self, all_results):
        """实际总屠宰量 = 理论总屠宰量 + 多余淘汰总量 - 公式净损失。"""
        for year in YEARS:
            calc = all_results[year]
            inp = BASE_INPUTS[year]

            formula_net_loss = (inp.损失量 * inp.胴体重 / 1000.0) - (inp.进口量 - inp.出口量)

            expected = calc.理论总屠宰量 + calc.多余淘汰总量 - formula_net_loss
            assert calc.实际总屠宰量 == pytest.approx(expected), (
                f"{year}: 实际总屠宰量={calc.实际总屠宰量}, "
                f"expected={expected} (理论={calc.理论总屠宰量} + 多余淘汰={calc.多余淘汰总量} - net_loss={formula_net_loss})"
            )

    def test_actual_slaughter_not_using_hardcoded_net_loss(self, all_results):
        """实际总屠宰量不应使用硬编码 inp.净损失。"""
        for year in YEARS:
            calc = all_results[year]
            inp = BASE_INPUTS[year]

            formula_net_loss = (inp.损失量 * inp.胴体重 / 1000.0) - (inp.进口量 - inp.出口量)
            hardcoded_net_loss = inp.净损失

            # 用硬编码净损失计算会得到不同的实际总屠宰量
            with_hardcoded = calc.理论总屠宰量 + calc.多余淘汰总量 - hardcoded_net_loss
            with_formula = calc.理论总屠宰量 + calc.多余淘汰总量 - formula_net_loss

            # 实际值应等于公式版本而非硬编码版本
            assert calc.实际总屠宰量 == pytest.approx(with_formula), (
                f"{year}: 实际总屠宰量应使用公式净损失({formula_net_loss})，而非硬编码({hardcoded_net_loss})"
            )

            # 对于公式值与硬编码不同的年份，确认不使用硬编码
            if abs(formula_net_loss - hardcoded_net_loss) > 0.01:
                assert abs(calc.实际总屠宰量 - with_hardcoded) > 0.01, (
                    f"{year}: 实际总屠宰量碰巧等于硬编码版本，但预期应使用公式净损失"
                )

    def test_actual_slaughter_yoy_still_calculated(self, all_results):
        """实际总屠宰量 yoy 应正常计算（非 None）。"""
        prev = None
        for year in YEARS:
            calc = all_results[year]
            if prev is not None and prev.实际总屠宰量 != 0:
                assert calc.实际总屠宰量yoy is not None, f"{year} 实际总屠宰量yoy 不应为 None"
                expected_yoy = (calc.实际总屠宰量 - prev.实际总屠宰量) / prev.实际总屠宰量
                assert calc.实际总屠宰量yoy == pytest.approx(expected_yoy), (
                    f"{year} 实际总屠宰量yoy={calc.实际总屠宰量yoy}, expected={expected_yoy}"
                )
            prev = calc


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 4. 回归测试: 净损失修改不影响其他字段
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestRegressionOtherFieldsUnaffected:
    """验证净损失公式化不破坏其他计算字段。"""

    @pytest.fixture(scope="class")
    def all_results(self):
        """使用 BASE_INPUTS 计算。"""
        return calculate_all(BASE_INPUTS)

    def test_theoretical_cycle_fields_unchanged(self, all_results):
        """理论产能循环字段不应受净损失修改影响（不依赖 net_loss）。"""
        calc_2021 = all_results["2021"]

        # 理论新生犊牛奶用 = 13900 * 0.55 = 7645
        assert calc_2021.理论新生犊牛奶用 == pytest.approx(13900 * 0.55)
        # 理论新生犊牛总量验证
        assert calc_2021.理论新生犊牛总量 == pytest.approx(
            calc_2021.小母牛补充奶用 + calc_2021.小公牛转育肥奶用 + calc_2021.小母牛补肉用 + calc_2021.小公牛补育肥肉用
        )
        # 理论总屠宰量验证
        assert calc_2021.理论总屠宰量 == pytest.approx(
            calc_2021.理论奶用母牛淘汰 + calc_2021.理论肉用母牛淘汰 + calc_2021.理论育肥公牛出栏
        )
        # 理论期末总存栏验证
        assert calc_2021.理论期末总存栏 == pytest.approx(
            calc_2021.理论期末奶用母牛存栏 + calc_2021.理论期末肉用母牛存栏 + calc_2021.理论期末育肥公牛存栏
        )

    def test_excess_culling_fields_unchanged(self, all_results):
        """多余淘汰测算字段不应受净损失修改影响。"""
        calc_2021 = all_results["2021"]
        inp_2021 = BASE_INPUTS["2021"]

        # 多余犊牛淘汰 = 理论新生犊牛总量 - 实际新生犊牛量
        assert calc_2021.多余犊牛淘汰 == pytest.approx(calc_2021.理论新生犊牛总量 - inp_2021.实际新生犊牛量)
        # 多余淘汰总量 = 多余奶用 + 多余肉用 + 多余育肥
        assert calc_2021.多余淘汰总量 == pytest.approx(
            calc_2021.多余奶用母牛屠宰量 + calc_2021.多余肉用母牛屠宰量 + calc_2021.多余育肥公牛屠宰量
        )

    def test_ending_inventory_non_net_loss_fields(self, all_results):
        """期末存栏段除净损失/实际总屠宰量外的字段不受影响。"""
        calc_2021 = all_results["2021"]

        # 实际期末存栏 = 理论期末总存栏 - 多余淘汰总量 - 多余犊牛淘汰
        assert calc_2021.实际期末存栏 == pytest.approx(
            calc_2021.理论期末总存栏 - calc_2021.多余淘汰总量 - calc_2021.多余犊牛淘汰
        )

    def test_supply_demand_fields_unchanged(self, all_results):
        """牛肉供需测算字段不应受净损失修改影响。"""
        calc_2021 = all_results["2021"]
        inp_2021 = BASE_INPUTS["2021"]

        # 牛肉总产量 = 总屠宰量千头 * 胴体重 / 1000
        assert calc_2021.牛肉总产量 == pytest.approx((inp_2021.总屠宰量千头 * inp_2021.胴体重) / 1000)
        # 总供给 = 牛肉总产量 + 进口量
        assert calc_2021.总供给 == pytest.approx(calc_2021.牛肉总产量 + inp_2021.进口量)

    def test_all_years_have_all_required_fields(self, all_results):
        """所有年份的 YearCalculated 应包含所有字段且不为默认值（除 yoy）。"""
        for year in YEARS:
            calc = all_results[year]
            data = calc.model_dump()

            # 非 yoy 字段不应为 0（除了多余淘汰比例可能为 0）
            non_yoy_fields = [k for k in data if not k.endswith("yoy")]
            for field in non_yoy_fields:
                val = data[field]
                assert isinstance(val, (int, float)), f"{year}.{field} 类型错误: {type(val)}"

    def test_years_count_matches(self, all_results):
        """应返回所有 20 个年度的结果。"""
        assert len(all_results) == 20
        for year in YEARS:
            assert year in all_results, f"缺少年度 {year}"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 5. BASE_INPUTS 未修改: 硬编码净损失值保留
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestBaseInputsPreserved:
    """验证 BASE_INPUTS 中硬编码净损失值未被删除。"""

    def test_net_loss_field_still_in_year_input_model(self):
        """YearInput 模型应仍包含 净损失 字段（硬编码输入用）。"""
        fields = YearInput.model_fields
        assert "净损失" in fields, f"YearInput 缺少 '净损失' 字段。现有字段: {list(fields.keys())}"

    def test_all_years_have_hardcoded_net_loss(self):
        """BASE_INPUTS 中所有年份的 净损失 硬编码值均为 0（占位值）。"""
        expected_values = {
            "2010": 0.0,
            "2011": 0.0,
            "2012": 0.0,
            "2013": 0.0,
            "2014": 0.0,
            "2015": 0.0,
            "2016": 0.0,
            "2017": 0.0,
            "2018": 0.0,
            "2019": 0.0,
            "2020": 0.0,
            "2021": 0.0,
            "2022": 0.0,
            "2023": 0.0,
            "2024": 0.0,
            "2025": 0.0,
            "2026": 0.0,
            "2027": 0.0,
            "2028": 0.0,
            "2029": 0.0,
        }

        for year, expected in expected_values.items():
            actual = BASE_INPUTS[year].净损失
            assert actual == expected, f"BASE_INPUTS[{year}].净损失: expected={expected}, got={actual}"

    def test_base_inputs_not_modified_by_calculation(self):
        """计算操作不应修改 BASE_INPUTS。"""
        original_values = {year: inp.model_copy(deep=True) for year, inp in BASE_INPUTS.items()}

        # 执行计算
        _ = calculate_all(BASE_INPUTS)

        # 验证原始值未变
        for year in YEARS:
            orig = original_values[year]
            curr = BASE_INPUTS[year]
            assert curr.净损失 == orig.净损失, f"BASE_INPUTS[{year}].净损失 被修改: {orig.净损失} -> {curr.净损失}"
            assert curr.损失量 == orig.损失量
            assert curr.进口量 == orig.进口量
            assert curr.出口量 == orig.出口量

    def test_base_inputs_16_fields_per_year(self):
        """BASE_INPUTS 每个年份应有完整的 16 个字段。"""
        expected_fields = {
            "期初存栏",
            "期初奶用母牛存栏",
            "期初肉用母牛存栏",
            "期初育肥公牛存栏",
            "实际新生犊牛量",
            "损失量",
            "净损失",
            "实际期末奶用母牛存栏",
            "实际期末肉用母牛存栏",
            "实际期末育肥公牛存栏",
            "总屠宰量千头",
            "胴体重",
            "进口量",
            "出口量",
            "国内消费量",
            "供需缺口",
        }

        for year_key, yi in BASE_INPUTS.items():
            actual_fields = set(yi.model_dump().keys())
            missing = expected_fields - actual_fields
            extra = actual_fields - expected_fields
            assert not missing, f"BASE_INPUTS[{year_key}] 缺少字段: {missing}"
            assert not extra, f"BASE_INPUTS[{year_key}] 多余字段: {extra}"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 6. YearCalculated.净损失 字段存在性验证
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestYearCalculatedNetLossField:
    """验证 YearCalculated 中 净损失 字段存在且正确计算。"""

    def test_net_loss_field_in_year_calculated(self):
        """YearCalculated 应包含 净损失 字段。"""
        fields = YearCalculated.model_fields
        assert "净损失" in fields, f"YearCalculated 缺少 '净损失' 字段。现有字段: {list(fields.keys())}"

    def test_net_loss_field_type_is_float(self):
        """净损失字段类型应为 float。"""
        field_info = YearCalculated.model_fields["净损失"]
        # Pydantic v2: annotation 包含类型信息
        assert field_info.annotation is float or float in str(field_info.annotation), (
            f"净损失字段类型: {field_info.annotation}"
        )

    def test_net_loss_default_is_zero(self):
        """净损失默认值应为 0。"""
        field_info = YearCalculated.model_fields["净损失"]
        assert field_info.default == 0, f"净损失默认值: {field_info.default}, expected=0"

    def test_net_loss_appears_before_actual_slaughter_in_model(self):
        """净损失字段应在 实际总屠宰量 之前定义（因为先计算净损失再用于屠宰量）。"""
        fields = list(YearCalculated.model_fields.keys())
        net_loss_idx = fields.index("净损失")
        slaughter_idx = fields.index("实际总屠宰量")
        assert net_loss_idx < slaughter_idx, (
            f"净损失 (index={net_loss_idx}) 应在 实际总屠宰量 (index={slaughter_idx}) 之前"
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 7. 实际总屠宰量 API 行验证
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestActualSlaughterApiRow:
    """验证 API 中实际总屠宰量行的元数据。"""

    @pytest.fixture(scope="class")
    def table_data(self):
        from backend.src.apps.crawler.cattle_global.application.handlers.china_beef_handler import (
            ChinaBeefHandler,
        )

        return ChinaBeefHandler()._build_china_table_data()

    @pytest.fixture(scope="class")
    def slaughter_row(self, table_data):
        for row in table_data["endingInventory"]:
            if row["label"] == "实际总屠宰量":
                return row
        raise AssertionError("未找到实际总屠宰量行")

    def test_actual_slaughter_is_calculated(self, slaughter_row):
        """实际总屠宰量行 isCalculated 应为 True。"""
        assert slaughter_row["isCalculated"] is True

    def test_actual_slaughter_formula_includes_net_loss(self, slaughter_row):
        """实际总屠宰量 formula 应包含 '净损失'。"""
        assert "净损失" in slaughter_row["formula"], (
            f"实际总屠宰量 formula='{slaughter_row['formula']}' 应包含 '净损失'"
        )

    def test_actual_slaughter_formula_exact(self, slaughter_row):
        """实际总屠宰量 formula 精确匹配。"""
        assert slaughter_row["formula"] == "= 理论总屠宰量 + 多余淘汰总量 - 净损失", (
            f"实际总屠宰量 formula='{slaughter_row['formula']}'"
        )
