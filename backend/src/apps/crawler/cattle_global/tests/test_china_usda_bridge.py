"""中国牛肉供需平衡表 — USDA Bridge 层 & 混合数据源 单元测试。

覆盖:
- load_usda_overrides() (Beef and Veal 0111000)
- load_usda_cattle_overrides() (Animal Numbers, Cattle 0011000)
- get_inputs_with_usda_overrides() (混合数据源)

测试原则:
- 使用真实 global_psd.db（221 条 CH Cattle 数据 + 85 条 CH Beef 数据）
- 不 mock 数据库，确保与真实数据一致
- 按 Arrange-Act-Assert 模式组织
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

import pytest

# 确保项目根在 sys.path 中
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.src.apps.crawler.cattle_global.infrastructure.db.global_psd_db import (
    get_db_path,
    init_schema,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
    YearInput,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_inputs import (
    BASE_INPUTS,
    CATTLE_FIELD_MAP,
    get_inputs_with_usda_overrides,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_usda_bridge import (
    ATTRIBUTE_FIELD_MAP,
    USDA_CATTLE_ATTR_MAP,
    USDA_CATTLE_TARGET_IDS,
    USDA_TARGET_ATTRIBUTES,
    load_usda_cattle_overrides,
    load_usda_overrides,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Step 2: bridge 数据加载验证 — load_usda_cattle_overrides()
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestLoadUsdaCattleOverrides:
    """验证 load_usda_cattle_overrides() 函数。"""

    def test_returns_dict(self):
        """返回类型应为 dict。"""
        result = load_usda_cattle_overrides()
        assert isinstance(result, dict)

    def test_has_data_for_2021_to_2026(self):
        """2021-2026 每年都应该有数据。"""
        result = load_usda_cattle_overrides()
        for year in ["2021", "2022", "2023", "2024", "2025", "2026"]:
            assert year in result, f"缺少年份 {year}"

    def test_no_data_for_2027_and_beyond(self):
        """2027 及以后应该没有数据（USDA 无覆盖）。"""
        result = load_usda_cattle_overrides()
        for year in ["2027", "2028", "2029"]:
            assert year not in result, f"年份 {year} 不应有 USDA Cattle 数据"

    def test_dict_structure_per_year(self):
        """每个年份应包含正确的 6 个字段，且不包含内部字段。"""
        result = load_usda_cattle_overrides()
        expected_fields = {
            "beg_stocks",
            "dairy_cow_beg",
            "beef_cow_beg",
            "calf_crop",
            "total_slaughter",
            "loss",
        }
        internal_fields = {"total_supply", "total_distribution"}

        for year_key, fields in result.items():
            field_names = set(fields.keys())
            # 必须包含 6 个外部字段
            assert field_names == expected_fields, (
                f"年份 {year_key} 字段集不匹配: got {field_names}, expected {expected_fields}"
            )
            # 不能包含内部字段
            for internal in internal_fields:
                assert internal not in fields, f"年份 {year_key} 不应暴露内部字段 '{internal}'"

    def test_loss_equals_usda_attr_172_value(self):
        """损失量 = USDA attr_id=172 直接读取值（修复后不再从 total_supply - total_distribution 推导）。"""
        import sqlite3

        # 使用 settings.DB_PATH_GLOBAL_PSD（与 repository 一致），并确保 schema 已初始化
        db_path = get_db_path()
        init_schema(db_path)
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row

        result = load_usda_cattle_overrides()

        for year_key in ["2021", "2022", "2023", "2024", "2025", "2026"]:
            year_int = int(year_key)
            row_loss = conn.execute(
                "SELECT value FROM psd_raw WHERE country_code='CH' AND commodity_code='0011000'"
                " AND market_year=? AND attribute_id=172",
                (year_int,),
            ).fetchone()

            assert row_loss is not None, f"年份 {year_key} DB 中无 attr_id=172 (Loss) 数据"
            expected_loss = row_loss["value"]
            actual_loss = result[year_key]["loss"]

            assert actual_loss == expected_loss, (
                f"年份 {year_key} 损失量不匹配: bridge={actual_loss}, DB attr_172={expected_loss}"
            )

        conn.close()

    def test_all_values_are_float(self):
        """所有字段值应为 float 类型。"""
        result = load_usda_cattle_overrides()
        for year_key, fields in result.items():
            for field_name, value in fields.items():
                assert isinstance(value, float), (
                    f"年份 {year_key} 字段 {field_name} 类型错误: {type(value).__name__} (expected float)"
                )

    def test_2021_known_values(self):
        """验证 2021 年已知值。"""
        result = load_usda_cattle_overrides()
        assert result["2021"]["beg_stocks"] == 95621.0
        assert result["2021"]["dairy_cow_beg"] == 13900.0
        assert result["2021"]["beef_cow_beg"] == 53400.0
        assert result["2021"]["total_slaughter"] == 47070.0  # USDA attr_117 (Total Slaughter) DB value

    def test_loss_values_match_expected(self):
        """验证 2021-2026 年损失量 = USDA attr_172 值（1250/1189/1114/1175/979/1039）。"""
        result = load_usda_cattle_overrides()
        expected = {
            "2021": 1250.0,
            "2022": 1189.0,
            "2023": 1114.0,
            "2024": 1175.0,
            "2025": 979.0,
            "2026": 1039.0,
        }
        for year_key, expected_loss in expected.items():
            actual_loss = result[year_key]["loss"]
            assert actual_loss == expected_loss, (
                f"年份 {year_key} 损失量不匹配: expected={expected_loss}, got={actual_loss}"
            )

    def test_beg_stocks_values_match_db(self):
        """期初存栏总量应与 DB 中 attr_id=20 的值一致。"""
        import sqlite3

        # 使用 settings.DB_PATH_GLOBAL_PSD（与 repository 一致），并确保 schema 已初始化
        db_path = get_db_path()
        init_schema(db_path)
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row

        result = load_usda_cattle_overrides()

        for year_key in ["2021", "2022", "2023", "2024", "2025", "2026"]:
            year_int = int(year_key)
            row = conn.execute(
                "SELECT value FROM psd_raw WHERE country_code='CH' AND commodity_code='0011000'"
                " AND market_year=? AND attribute_id=20",
                (year_int,),
            ).fetchone()
            assert row is not None, f"DB 中缺少年份 {year_key} 的 attr_id=20 数据"
            assert result[year_key]["beg_stocks"] == row["value"], (
                f"年份 {year_key} beg_stocks 不匹配: bridge={result[year_key]['beg_stocks']}, DB={row['value']}"
            )

        conn.close()


class TestLoadUsdaCattleOverridesGracefulDegradation:
    """验证 load_usda_cattle_overrides() 的优雅降级行为。"""

    def test_empty_dict_on_nonexistent_country(self, monkeypatch, caplog):
        """当 repo 抛出异常时，应返回空 dict + WARNING 日志。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.db.global_psd_repository import (
            GlobalPsdRepository,
        )

        original = GlobalPsdRepository.get_raw_by_country

        def mock_get_raw(*args, **kwargs):
            raise RuntimeError("Simulated DB connection failure")

        monkeypatch.setattr(GlobalPsdRepository, "get_raw_by_country", mock_get_raw)

        with caplog.at_level(logging.WARNING):
            result = load_usda_cattle_overrides()

        assert result == {}, f"异常时应返回空 dict, 实际返回: {result}"
        # 至少有一条 WARNING 日志包含关键信息
        warning_messages = [r.message for r in caplog.records if r.levelno == logging.WARNING]
        assert any("Cattle" in msg or "0011000" in msg for msg in warning_messages), (
            f"WARNING 日志应提及 Cattle/0011000, 实际日志: {warning_messages}"
        )

        # 恢复原始方法
        monkeypatch.setattr(GlobalPsdRepository, "get_raw_by_country", original)

    def test_empty_dict_on_empty_result(self, monkeypatch, caplog):
        """当 repo 返回空列表时，应返回空 dict + WARNING 日志。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.db.global_psd_repository import (
            GlobalPsdRepository,
        )

        original = GlobalPsdRepository.get_raw_by_country

        def mock_get_raw(*args, **kwargs):
            return []

        monkeypatch.setattr(GlobalPsdRepository, "get_raw_by_country", mock_get_raw)

        with caplog.at_level(logging.WARNING):
            result = load_usda_cattle_overrides()

        assert result == {}
        warning_messages = [r.message for r in caplog.records if r.levelno == logging.WARNING]
        assert any("无" in msg for msg in warning_messages), f"WARNING 日志应提示无数据, 实际: {warning_messages}"

        monkeypatch.setattr(GlobalPsdRepository, "get_raw_by_country", original)


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Step 2 (扩展): bridge 数据加载验证 — load_usda_overrides() (Beef and Veal)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestLoadUsdaOverrides:
    """验证 load_usda_overrides() 函数。"""

    def test_returns_dict(self):
        """返回类型应为 dict。"""
        result = load_usda_overrides()
        assert isinstance(result, dict)

    def test_has_data_for_2021_to_2026(self):
        """2021-2026 每年都应该有数据。"""
        result = load_usda_overrides()
        for year in ["2021", "2022", "2023", "2024", "2025", "2026"]:
            assert year in result, f"缺少年份 {year}"

    def test_contains_imports_exports(self):
        """每个年份应包含 imports 和 exports。"""
        result = load_usda_overrides()
        for year_key, fields in result.items():
            assert "imports" in fields, f"年份 {year_key} 缺少 imports"
            assert "exports" in fields, f"年份 {year_key} 缺少 exports"

    def test_2021_known_imports(self):
        """2021 年进口量已知值验证。"""
        result = load_usda_overrides()
        assert result["2021"]["imports"] == 3024.0


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Step 3: 混合数据源验证 — get_inputs_with_usda_overrides()
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestGetInputsWithUsdaOverrides:
    """验证 get_inputs_with_usda_overrides() 混合数据源。"""

    def test_returns_dict_of_year_inputs(self):
        """返回类型应为 dict[str, YearInput]。"""
        result = get_inputs_with_usda_overrides()
        assert isinstance(result, dict)
        for key, val in result.items():
            assert isinstance(key, str)
            assert isinstance(val, YearInput), f"key={key} 的值不是 YearInput"

    def test_all_expected_years_present(self):
        """应包含所有 20 个年度（2010-2029）。"""
        result = get_inputs_with_usda_overrides()
        expected_years = {
            "2010",
            "2011",
            "2012",
            "2013",
            "2014",
            "2015",
            "2016",
            "2017",
            "2018",
            "2019",
            "2020",
            "2021",
            "2022",
            "2023",
            "2024",
            "2025",
            "2026",
            "2027",
            "2028",
            "2029",
        }
        assert set(result.keys()) == expected_years, f"年份集合不匹配: got {set(result.keys())}"

    def test_2021_beg_stocks_is_usda_value(self):
        """2021 年期初存栏 = USDA 值 95621（非硬编码）。"""
        result = get_inputs_with_usda_overrides()
        assert result["2021"].期初存栏 == 95621.0, f"2021 期初存栏应为 USDA 值 95621.0, 实际: {result['2021'].期初存栏}"

    def test_2024_beg_stocks_is_usda_value(self):
        """2024 年期初存栏 = USDA 值（覆盖硬编码，即使相同）。"""
        result = get_inputs_with_usda_overrides()
        # USDA 中 2024 attr_id=20 = 105090.0, 硬编码也是 105090
        assert result["2024"].期初存栏 == 105090.0, (
            f"2024 期初存栏应为 USDA 值 105090.0, 实际: {result['2024'].期初存栏}"
        )

    def test_2027_beg_stocks_is_forecast_derived(self):
        """2027 期初存栏 = USDA 2026 值 × (1 + growth_rate)（链式推导）。"""
        result = get_inputs_with_usda_overrides()
        # USDA 2026 beg_stocks = 94080.0, growth_rate = 0.015
        expected = 94080.0 * 1.015  # = 95491.2
        assert abs(result["2027"].期初存栏 - expected) < 0.1, (
            f"2027 期初存栏应为 USDA 2026 × 1.015 = {expected}, 实际: {result['2027'].期初存栏}"
        )

    def test_2027_cattle_fields_are_forecast_derived(self):
        """2027 的 Cattle 字段来自 USDA 2026 链式推导（非硬编码）。"""
        result = get_inputs_with_usda_overrides()
        hybrid = result["2027"]

        # 2027 不应有 USDA 直接覆盖，应来自 apply_forecast_growth
        # 期初存栏 = 94080 * 1.015 = 95491.2
        assert abs(hybrid.期初存栏 - 95491.2) < 0.1
        # 奶用母牛 = 12500 * 1.005 = 12562.5
        assert abs(hybrid.期初奶用母牛存栏 - 12562.5) < 0.1
        # 肉用母牛 = 47000 * 1.02 = 47940
        assert abs(hybrid.期初肉用母牛存栏 - 47940.0) < 0.1
        # 新生犊牛 = 44000 * 1.001 = 44044
        assert abs(hybrid.实际新生犊牛量 - 44044.0) < 0.1
        # 总屠宰量 = 49500 * 1.01 = 49995.0
        assert abs(hybrid.总屠宰量千头 - 49995.0) < 0.1
        # 损失量 = 1039 * 1.0 = 1039
        assert hybrid.损失量 == 1039.0

    def test_base_inputs_not_modified(self):
        """BASE_INPUTS 原始字典未被修改。"""
        # 调用前先深拷贝原始值
        original_values = {}
        for year_key, yi in BASE_INPUTS.items():
            original_values[year_key] = {
                "期初存栏": yi.期初存栏,
                "期初奶用母牛存栏": yi.期初奶用母牛存栏,
                "期初肉用母牛存栏": yi.期初肉用母牛存栏,
                "实际新生犊牛量": yi.实际新生犊牛量,
                "总屠宰量千头": yi.总屠宰量千头,
                "损失量": yi.损失量,
                "进口量": yi.进口量,
                "出口量": yi.出口量,
            }

        # 调用混合数据源
        _result = get_inputs_with_usda_overrides()

        # 验证 BASE_INPUTS 未被修改
        for year_key, orig in original_values.items():
            yi = BASE_INPUTS[year_key]
            for field, expected in orig.items():
                actual = getattr(yi, field)
                assert actual == expected, f"BASE_INPUTS[{year_key}].{field} 被修改: 原值={expected}, 现值={actual}"

    def test_usda_cattle_fields_applied_correctly(self):
        """验证 USDA Cattle 字段正确应用到混合数据。"""
        result = get_inputs_with_usda_overrides()

        # 对每个 USDA 覆盖年份，验证值与 bridge 直接返回的一致
        from backend.src.apps.crawler.cattle_global.infrastructure.services.china_usda_bridge import (
            load_usda_cattle_overrides,
        )

        cattle = load_usda_cattle_overrides()

        # USDA 年份是纯数字 "2021".."2026", 混合数据中也是纯数字
        USDA_TO_HYBRID_YEAR = {
            "2021": "2021",
            "2022": "2022",
            "2023": "2023",
            "2024": "2024",
            "2025": "2025",
            "2026": "2026",
        }

        for usda_year, hybrid_year in USDA_TO_HYBRID_YEAR.items():
            usda_data = cattle[usda_year]
            hybrid = result[hybrid_year]

            for usda_key, cn_field in CATTLE_FIELD_MAP.items():
                if usda_key in usda_data:
                    expected = usda_data[usda_key]
                    actual = getattr(hybrid, cn_field)
                    assert actual == expected, f"{hybrid_year}.{cn_field}: expected USDA={expected}, got={actual}"

    def test_usda_beef_imports_exports_applied(self):
        """验证 USDA Beef and Veal 进口/出口量正确应用。"""
        result = get_inputs_with_usda_overrides()
        usda = load_usda_overrides()

        # USDA 年份是纯数字，混合数据中也是纯数字
        USDA_TO_HYBRID_YEAR = {
            "2021": "2021",
            "2022": "2022",
            "2023": "2023",
            "2024": "2024",
            "2025": "2025",
            "2026": "2026",
        }

        for usda_year, hybrid_year in USDA_TO_HYBRID_YEAR.items():
            usda_data = usda[usda_year]
            hybrid = result[hybrid_year]

            if "imports" in usda_data:
                assert hybrid.进口量 == usda_data["imports"], (
                    f"{hybrid_year}.进口量: expected USDA={usda_data['imports']}, got={hybrid.进口量}"
                )
            if "exports" in usda_data:
                assert hybrid.出口量 == usda_data["exports"], (
                    f"{hybrid_year}.出口量: expected USDA={usda_data['exports']}, got={hybrid.出口量}"
                )

    def test_2025_and_2026_usda_cattle_override(self):
        """2025/2026 预测年份也有 USDA Cattle 覆盖。"""
        result = get_inputs_with_usda_overrides()
        from backend.src.apps.crawler.cattle_global.infrastructure.services.china_usda_bridge import (
            load_usda_cattle_overrides,
        )

        cattle = load_usda_cattle_overrides()

        # 2025: USDA 年份 key 是 "2025", 硬编码也是 "2025"
        assert result["2025"].期初存栏 == cattle["2025"]["beg_stocks"], (
            f"2025 期初存栏应为 USDA 值 {cattle['2025']['beg_stocks']}"
        )

        # 2026
        assert result["2026"].期初存栏 == cattle["2026"]["beg_stocks"], (
            f"2026 期初存栏应为 USDA 值 {cattle['2026']['beg_stocks']}"
        )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Step 3 (扩展): Formula 标注验证 — china_beef.py
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestFormulaAnnotations:
    """验证 china_beef.py 中 4 段的 formula 标注。"""

    @pytest.fixture(scope="class")
    def table_data(self):
        """构建一次表数据，所有测试共享。"""
        from backend.src.apps.crawler.cattle_global.application.handlers.china_beef_handler import (
            ChinaBeefHandler,
        )

        return ChinaBeefHandler()._build_china_table_data()

    def _find_row(self, table_data, section: str, label: str) -> dict:
        """在指定段中查找指定 label 的行。"""
        for row in table_data[section]:
            if row["label"] == label:
                return row
        raise AssertionError(f"在段 '{section}' 中未找到 label='{label}'")

    def test_section1_beg_stocks_formula_usda(self, table_data):
        """段1 期初存栏 formula = '输入参数(USDA)'。"""
        row = self._find_row(table_data, "theoreticalCycle", "期初存栏")
        assert row["formula"] == "输入参数(USDA)", f"期初存栏 formula: '{row['formula']}'"

    def test_section1_dairy_cow_beg_formula_usda(self, table_data):
        """段1 奶用母牛存栏 formula = '输入参数(USDA)'。"""
        row = self._find_row(table_data, "theoreticalCycle", "其中:奶用母牛存栏")
        assert row["formula"] == "输入参数(USDA)"

    def test_section1_beef_cow_beg_formula_usda(self, table_data):
        """段1 肉用母牛存栏 formula = '输入参数(USDA)'。"""
        row = self._find_row(table_data, "theoreticalCycle", "其中:肉用母牛存栏")
        assert row["formula"] == "输入参数(USDA)"

    def test_section1_fattening_bull_formula_input(self, table_data):
        """段1 育肥公牛存栏 formula = '输入参数'（USDA 无覆盖）。"""
        row = self._find_row(table_data, "theoreticalCycle", "其中:育肥公牛存栏")
        assert row["formula"] == "输入参数", f"育肥公牛存栏 formula: '{row['formula']}'"

    def test_section2_actual_calf_crop_formula_usda(self, table_data):
        """段2 实际新生犊牛量 formula = '输入参数(USDA)'。"""
        row = self._find_row(table_data, "excessCulling", "实际新生犊牛量")
        assert row["formula"] == "输入参数(USDA)"

    def test_section3_loss_formula_usda(self, table_data):
        """段3 损失量 formula = '输入参数(USDA)'。"""
        row = self._find_row(table_data, "endingInventory", "损失量(千头,USDA)")
        assert row["formula"] == "输入参数(USDA)"

    def test_section4_slaughter_formula_usda(self, table_data):
        """段4 总屠宰量(千头) formula = '输入参数(USDA)'。"""
        row = self._find_row(table_data, "supplyDemand", "总屠宰量(千头)")
        assert row["formula"] == "输入参数(USDA)"

    def test_section4_imports_formula_usda(self, table_data):
        """段4 进口量 formula = '输入参数(USDA)'。"""
        row = self._find_row(table_data, "supplyDemand", "进口量")
        assert row["formula"] == "输入参数(USDA)"

    def test_section4_exports_formula_usda(self, table_data):
        """段4 出口量 formula = '输入参数(USDA)'。"""
        row = self._find_row(table_data, "supplyDemand", "出口量")
        assert row["formula"] == "输入参数(USDA)"

    def test_table_data_has_all_four_sections(self, table_data):
        """表数据应包含全部 4 段。"""
        assert "theoreticalCycle" in table_data
        assert "excessCulling" in table_data
        assert "endingInventory" in table_data
        assert "supplyDemand" in table_data
        assert "years" in table_data

    def test_years_list_correct(self, table_data):
        """years 列表应为 2010-2029。"""
        assert table_data["years"] == [
            "2010",
            "2011",
            "2012",
            "2013",
            "2014",
            "2015",
            "2016",
            "2017",
            "2018",
            "2019",
            "2020",
            "2021",
            "2022",
            "2023",
            "2024",
            "2025",
            "2026",
            "2027",
            "2028",
            "2029",
        ]


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Step 4: 回归检查
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestRegressionChecks:
    """回归检查：确保未修改的文件保持原样。"""

    def test_china_beef_calculator_unchanged_structure(self):
        """china_beef_calculator.py 核心结构未被修改。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
            YEARS,
            YearCalculated,
            YearInput,
            calculate_all,
            calculate_year,
        )

        # 验证核心导出存在
        assert YEARS == [
            "2010",
            "2011",
            "2012",
            "2013",
            "2014",
            "2015",
            "2016",
            "2017",
            "2018",
            "2019",
            "2020",
            "2021",
            "2022",
            "2023",
            "2024",
            "2025",
            "2026",
            "2027",
            "2028",
            "2029",
        ]
        assert YearInput is not None
        assert YearCalculated is not None
        assert callable(calculate_year)
        assert callable(calculate_all)

    def test_other_balance_sheet_api_not_affected(self):
        """其他 10 国（非中国）的 balance_sheet.py API 不应受影响。"""
        # 验证 balance_sheet API 可以正常导入
        try:
            from backend.src.apps.crawler.cattle_global.api.balance_sheet import (
                router,
            )

            assert router is not None
        except ImportError as e:
            pytest.fail(f"balance_sheet API 导入失败: {e}")

    def test_calculator_years_constant_unchanged(self):
        """YEARS 常量已被扩展至 20 年。"""
        from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
            YEARS,
        )

        assert len(YEARS) == 20
        assert YEARS[0] == "2010"
        assert YEARS[-1] == "2029"

    def test_base_inputs_all_16_fields_per_year(self):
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
            # 通过 model_dump 获取所有字段
            actual_fields = set(yi.model_dump().keys())
            missing = expected_fields - actual_fields
            extra = actual_fields - expected_fields
            assert not missing, f"BASE_INPUTS[{year_key}] 缺少字段: {missing}"
            assert not extra, f"BASE_INPUTS[{year_key}] 多余字段: {extra}"


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 常量验证
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


class TestConstants:
    """验证常量定义的一致性。"""

    def test_usda_cattle_attr_map_has_six_entries(self):
        """USDA_CATTLE_ATTR_MAP 应有 6 个映射（含 loss=172，不再含内部字段 total_supply/total_distribution）。"""
        assert len(USDA_CATTLE_ATTR_MAP) == 6

    def test_usda_cattle_target_ids_matches_attr_map(self):
        """USDA_CATTLE_TARGET_IDS 应与 USDA_CATTLE_ATTR_MAP 的 key 一致。"""
        assert set(USDA_CATTLE_ATTR_MAP.keys()) == USDA_CATTLE_TARGET_IDS

    def test_cattle_field_map_has_six_entries(self):
        """CATTLE_FIELD_MAP 应有 6 个映射（不含内部字段 total_supply/total_distribution）。"""
        assert len(CATTLE_FIELD_MAP) == 6

    def test_cattle_field_map_keys_match_bridge_output(self):
        """CATTLE_FIELD_MAP 的 key 应与 bridge 输出字段一致。"""
        bridge_output_fields = {"beg_stocks", "dairy_cow_beg", "beef_cow_beg", "calf_crop", "total_slaughter", "loss"}
        assert set(CATTLE_FIELD_MAP.keys()) == bridge_output_fields, (
            f"CATTLE_FIELD_MAP keys: {set(CATTLE_FIELD_MAP.keys())}, expected: {bridge_output_fields}"
        )

    def test_no_total_supply_or_total_distribution_in_attr_map(self):
        """USDA_CATTLE_ATTR_MAP 不应包含 total_supply(attr_178) 和 total_distribution(attr_86)。"""
        assert 178 not in USDA_CATTLE_ATTR_MAP, "USDA_CATTLE_ATTR_MAP 不应包含 attr_id=178 (total_supply)"
        assert 86 not in USDA_CATTLE_ATTR_MAP, "USDA_CATTLE_ATTR_MAP 不应包含 attr_id=86 (total_distribution)"
        # loss 应直接来自 attr_172
        assert 172 in USDA_CATTLE_ATTR_MAP, "USDA_CATTLE_ATTR_MAP 应包含 attr_id=172 (loss)"
        assert USDA_CATTLE_ATTR_MAP[172] == "loss", f"attr_172 应映射到 'loss', 实际: '{USDA_CATTLE_ATTR_MAP[172]}'"

    def test_usda_target_attributes_has_three(self):
        """USDA_TARGET_ATTRIBUTES 应有 3 个（Imports, Exports, Total Domestic Consumption）。"""
        assert len(USDA_TARGET_ATTRIBUTES) == 3
        assert "Imports" in USDA_TARGET_ATTRIBUTES
        assert "Exports" in USDA_TARGET_ATTRIBUTES
        assert "Total Domestic Consumption" in USDA_TARGET_ATTRIBUTES

    def test_attribute_field_map_has_three(self):
        """ATTRIBUTE_FIELD_MAP 应有 3 个映射。"""
        assert len(ATTRIBUTE_FIELD_MAP) == 3
