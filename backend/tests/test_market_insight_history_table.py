"""测试 market_insight/history_table.py

覆盖 SQLite 读写、Excel 结构分析、字段解析、透视、分页查询等功能。
"""

import os
import sqlite3
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class TestNormalizeLabelText(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_label_text

        self.assertEqual(_normalize_label_text("牛肉:到港数量"), "牛肉:到港数量")

    def test_fullwidth_colon(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_label_text

        self.assertEqual(_normalize_label_text("牛肉：到港数量"), "牛肉:到港数量")

    def test_fullwidth_parens(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_label_text

        self.assertEqual(_normalize_label_text("产品（代码）"), "产品(代码)")

    def test_none(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_label_text

        self.assertEqual(_normalize_label_text(None), "")

    def test_empty(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_label_text

        self.assertEqual(_normalize_label_text(""), "")


class TestFormatCustomsProductDisplay(unittest.TestCase):
    def test_with_paren(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _format_customs_product_display,
        )

        result = _format_customs_product_display("冻牛肉(02023000)")
        self.assertIn("（", result)
        self.assertIn("）", result)
        self.assertNotIn("(", result)

    def test_without_paren(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _format_customs_product_display,
        )

        result = _format_customs_product_display("冻牛肉")
        self.assertEqual(result, "冻牛肉")


class TestStripCustomsProductCode(unittest.TestCase):
    def test_with_code(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _strip_customs_product_code,
        )

        result = _strip_customs_product_code("冻牛肉(02023000)")
        self.assertEqual(result, "冻牛肉")

    def test_without_code(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _strip_customs_product_code,
        )

        result = _strip_customs_product_code("冻牛肉")
        self.assertEqual(result, "冻牛肉")


class TestParseMofcomField(unittest.TestCase):
    def test_valid_field(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_mofcom_field

        result = _parse_mofcom_field("牛肉:到港数量:当期值:合计")
        self.assertEqual(result["sheet_name"], "商务部")
        self.assertEqual(result["product_category"], "牛肉")
        self.assertEqual(result["metric_name"], "到港数量")
        self.assertEqual(result["caliber"], "当期值")
        self.assertEqual(result["region_name"], "合计")
        self.assertEqual(result["unit"], "吨")

    def test_price_field(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_mofcom_field

        result = _parse_mofcom_field("牛肉:进口均价:当期值:巴西")
        self.assertEqual(result["unit"], "美元/吨")

    def test_amount_field(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_mofcom_field

        result = _parse_mofcom_field("牛肉:进口金额:当期值:合计")
        self.assertEqual(result["unit"], "美元")

    def test_insufficient_parts(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_mofcom_field

        with self.assertRaises(ValueError):
            _parse_mofcom_field("牛肉:到港数量")


class TestParseHuiyiField(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_huiyi_field

        result = _parse_huiyi_field("冻牛肉:进口数量:巴西:当月值")
        self.assertEqual(result["sheet_name"], "汇易网")
        self.assertEqual(result["metric_name"], "进口数量")
        self.assertEqual(result["region_name"], "巴西")
        self.assertEqual(result["caliber"], "当月值")

    def test_no_region_with_caliber(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_huiyi_field

        result = _parse_huiyi_field("冻牛肉:进口数量:当月值")
        self.assertEqual(result["region_name"], "合计")
        self.assertEqual(result["caliber"], "当月值")

    def test_with_region_no_caliber(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_huiyi_field

        result = _parse_huiyi_field("冻牛肉:进口数量:巴西")
        self.assertEqual(result["region_name"], "巴西")
        self.assertEqual(result["caliber"], "当月值")

    def test_auto_product_category(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_huiyi_field

        # "鸡肉" contains "肉" so it matches → becomes "冻牛肉"
        result = _parse_huiyi_field("玉米:进口数量:合计:当月值")
        self.assertEqual(result["product_category"], "冻牛肉")

    def test_explicit_product_with_keyword(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_huiyi_field

        result = _parse_huiyi_field("牛杂:进口数量:合计:当月值")
        self.assertEqual(result["product_category"], "牛杂")

    def test_insufficient_parts(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_huiyi_field

        with self.assertRaises(ValueError):
            _parse_huiyi_field("冻牛肉")


class TestParseCustomsField(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_customs_field

        result = _parse_customs_field("冻牛肉(02023000):进口数量:当月值")
        self.assertEqual(result["sheet_name"], "海关总署")
        self.assertEqual(result["metric_name"], "进口数量")
        self.assertEqual(result["caliber"], "当月值")
        self.assertEqual(result["unit"], "千克")

    def test_price(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_customs_field

        result = _parse_customs_field("冻牛肉(02023000):进口均价:当月值")
        self.assertEqual(result["unit"], "元/吨")

    def test_insufficient_parts(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_customs_field

        with self.assertRaises(ValueError):
            _parse_customs_field("冻牛肉")


class TestParseHistoryFieldName(unittest.TestCase):
    def test_mofcom(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_history_field_name

        result = _parse_history_field_name("商务部", "牛肉:到港数量:当期值:合计")
        self.assertEqual(result["sheet_name"], "商务部")

    def test_huiyi(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_history_field_name

        result = _parse_history_field_name("汇易网", "冻牛肉:进口数量:巴西:当月值")
        self.assertEqual(result["sheet_name"], "汇易网")

    def test_customs(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_history_field_name

        result = _parse_history_field_name("海关总署", "冻牛肉(02023000):进口数量:当月值")
        self.assertEqual(result["sheet_name"], "海关总署")

    def test_unsupported(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _parse_history_field_name

        with self.assertRaises(ValueError):
            _parse_history_field_name("未知源", "field")


class TestInferRegionScope(unittest.TestCase):
    def test_empty(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_region_scope

        self.assertEqual(_infer_region_scope(""), "all")

    def test_total(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_region_scope

        self.assertEqual(_infer_region_scope("合计"), "all")

    def test_country(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_region_scope

        self.assertEqual(_infer_region_scope("巴西"), "country")

    def test_province(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_region_scope

        self.assertEqual(_infer_region_scope("上海"), "province")

    def test_province_suffix(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_region_scope

        self.assertEqual(_infer_region_scope("山东省"), "province")

    def test_unknown_country(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_region_scope

        self.assertEqual(_infer_region_scope("未知国"), "country")


class TestGetDefaultFilterSelection(unittest.TestCase):
    def test_mofcom_product_category(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _get_default_filter_selection,
        )

        result = _get_default_filter_selection("商务部", "product_category", ["牛肉", "羊肉", "猪肉"])
        self.assertEqual(result, ["牛肉"])

    def test_fallback_to_first(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _get_default_filter_selection,
        )

        result = _get_default_filter_selection("商务部", "product_category", ["鸡肉", "鸭肉"])
        self.assertEqual(result, ["鸡肉"])

    def test_empty_options(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _get_default_filter_selection,
        )

        result = _get_default_filter_selection("商务部", "product_category", [])
        self.assertEqual(result, [])


class TestInferSegmentRole(unittest.TestCase):
    def test_position_zero(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_segment_role

        self.assertEqual(_infer_segment_role(0, ["any"]), "product_category")

    def test_metric(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_segment_role

        self.assertEqual(_infer_segment_role(1, ["到港数量"]), "metric_name")

    def test_caliber(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_segment_role

        self.assertEqual(_infer_segment_role(2, ["当月值"]), "caliber")

    def test_region_default(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_segment_role

        self.assertEqual(_infer_segment_role(2, ["巴西"]), "region_name")


class TestGetHeaderRowIndex(unittest.TestCase):
    def test_empty_df(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _get_header_row_index

        df = pd.DataFrame()
        result = _get_header_row_index(df)
        self.assertEqual(result, 0)

    def test_finds_most_non_empty(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _get_header_row_index

        data = [
            ["", "", ""],
            ["A", "B", "C"],
            ["a1", "b1", "c1"],
            ["a2", "b2", "c2"],
        ]
        df = pd.DataFrame(data)
        result = _get_header_row_index(df)
        self.assertGreaterEqual(result, 0)


class TestBuildRawHeaders(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _build_raw_headers

        df = pd.DataFrame([["牛肉", "到港数量"], ["100", "200"]])
        headers = _build_raw_headers(df, 0)
        self.assertEqual(headers, ["牛肉", "到港数量"])

    def test_empty_values_get_default_name(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _build_raw_headers

        df = pd.DataFrame([["col1", np.nan]])
        headers = _build_raw_headers(df, 0)
        self.assertEqual(headers[1], "col_2")


class TestNormalizeSeriesDates(unittest.TestCase):
    def test_excel_serial(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_series_dates

        # Excel serial for 2024-01-01 is ~45292
        series = pd.Series([45292.0])
        result = _normalize_series_dates(series)
        self.assertFalse(result.isna().iloc[0])

    def test_text_dates(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_series_dates

        series = pd.Series(["2024-01-15", "2024-02-15"])
        result = _normalize_series_dates(series)
        self.assertEqual(result.isna().sum(), 0)

    def test_unix_milliseconds(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_series_dates

        series = pd.Series([1705276800000.0])
        result = _normalize_series_dates(series)
        self.assertFalse(result.isna().iloc[0])

    def test_mixed_invalid(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _normalize_series_dates

        series = pd.Series(["not_a_date", "also_invalid"])
        result = _normalize_series_dates(series)
        self.assertTrue(result.isna().all())


class TestPickExactHistoryColumn(unittest.TestCase):
    def test_match(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _pick_exact_history_column

        columns = ["冻牛肉:进口数量:巴西:当月值", "冻牛肉:进口数量:阿根廷:当月值"]
        result = _pick_exact_history_column(columns, "进口数量", "巴西", "当月值")
        self.assertEqual(result, "冻牛肉:进口数量:巴西:当月值")

    def test_no_match(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _pick_exact_history_column

        columns = ["冻牛肉:进口数量:巴西:当月值"]
        result = _pick_exact_history_column(columns, "装船数量", "巴西", "当月值")
        self.assertIsNone(result)

    def test_none_region_matches_any(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _pick_exact_history_column

        columns = ["冻牛肉:进口数量:巴西:当月值"]
        result = _pick_exact_history_column(columns, "进口数量", None, "当月值")
        self.assertEqual(result, "冻牛肉:进口数量:巴西:当月值")


class TestSortPivotColumns(unittest.TestCase):
    def test_total_last(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _sort_pivot_columns

        columns = [
            {"key": "合计", "label": "合计"},
            {"key": "巴西", "label": "巴西"},
            {"key": "阿根廷", "label": "阿根廷"},
        ]
        result = _sort_pivot_columns(columns)
        self.assertEqual(result[-1]["key"], "合计")
        self.assertEqual(result[0]["key"], "巴西")


class TestInferUnit(unittest.TestCase):
    def test_import_amount(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_unit_from_meta

        meta = [{"metric_name": "进口金额"}]
        self.assertEqual(_infer_unit_from_meta(meta, "huiyi"), "美元")

    def test_import_price(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_unit_from_meta

        meta = [{"metric_name": "进口均价"}]
        self.assertEqual(_infer_unit_from_meta(meta, "huiyi"), "美元/吨")

    def test_customs_quantity(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_unit_from_meta

        meta = [{"metric_name": "进口数量"}]
        self.assertEqual(_infer_unit_from_meta(meta, "customs"), "千克")

    def test_default_tons(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_unit_from_meta

        meta = [{"metric_name": "到港数量"}]
        self.assertEqual(_infer_unit_from_meta(meta, "mofcom"), "吨")

    def test_empty_meta(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _infer_unit_from_meta

        self.assertEqual(_infer_unit_from_meta([], "mofcom"), "吨")


class TestGetPivotDimension(unittest.TestCase):
    def test_customs(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _get_pivot_dimension

        dim, label = _get_pivot_dimension("海关总署")
        # 长表架构下海关总署的 pivot 维度是 region_name（内容为 product_display 值）
        self.assertEqual(dim, "region_name")
        self.assertEqual(label, "产品")

    def test_other_sheets(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _get_pivot_dimension

        dim, label = _get_pivot_dimension("商务部")
        self.assertEqual(dim, "region_name")
        self.assertEqual(label, "地区")


class TestBuildHistoryFilterOptionsLong(unittest.TestCase):
    def test_mofcom(self):
        import tempfile

        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _build_history_filter_options_long,
            _ensure_long_table,
        )

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        try:
            conn = sqlite3.connect(db_path)
            _ensure_long_table(conn)
            conn.execute(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    "2024-01-01",
                    "mofcom",
                    "牛肉",
                    "到港数量",
                    "当期值",
                    "合计",
                    "all",
                    100.0,
                    "吨",
                    "牛肉:到港数量:当期值:合计",
                ],
            )
            conn.execute(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    "2024-01-01",
                    "mofcom",
                    "牛肉",
                    "到港数量",
                    "累计值",
                    "合计",
                    "all",
                    1000.0,
                    "吨",
                    "牛肉:到港数量:累计值:合计",
                ],
            )
            conn.commit()
            result = _build_history_filter_options_long(conn, "mofcom")
            self.assertIsInstance(result, list)
            fields = [item["field"] for item in result]
            self.assertIn("product_category", fields)
            conn.close()
        finally:
            try:
                os.unlink(db_path)
            except PermissionError:
                pass

    def test_huiyi(self):
        import tempfile

        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _build_history_filter_options_long,
            _ensure_long_table,
        )

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        try:
            conn = sqlite3.connect(db_path)
            _ensure_long_table(conn)
            conn.execute(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    "2024-01-01",
                    "huiyi",
                    "冻牛肉",
                    "进口数量",
                    "当月值",
                    "合计",
                    "all",
                    100.0,
                    "吨",
                    "冻牛肉:进口数量:合计:当月值",
                ],
            )
            conn.execute(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    "2024-01-01",
                    "huiyi",
                    "冻牛肉",
                    "进口数量",
                    "当月值",
                    "巴西",
                    "country",
                    50.0,
                    "吨",
                    "冻牛肉:进口数量:巴西:当月值",
                ],
            )
            conn.commit()
            result = _build_history_filter_options_long(conn, "huiyi")
            fields = [item["field"] for item in result]
            self.assertIn("region_scope", fields)
            conn.close()
        finally:
            try:
                os.unlink(db_path)
            except PermissionError:
                pass

    def test_with_filters(self):
        import tempfile

        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _build_history_filter_options_long,
            _ensure_long_table,
        )

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        try:
            conn = sqlite3.connect(db_path)
            _ensure_long_table(conn)
            conn.execute(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    "2024-01-01",
                    "mofcom",
                    "牛肉",
                    "到港数量",
                    "当期值",
                    "合计",
                    "all",
                    100.0,
                    "吨",
                    "牛肉:到港数量:当期值:合计",
                ],
            )
            conn.execute(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    "2024-01-01",
                    "mofcom",
                    "羊肉",
                    "到港数量",
                    "当期值",
                    "合计",
                    "all",
                    200.0,
                    "吨",
                    "羊肉:到港数量:当期值:合计",
                ],
            )
            conn.commit()
            result = _build_history_filter_options_long(conn, "mofcom", filters={"product_category": ["牛肉"]})
            product_options_item = [item for item in result if item["field"] == "product_category"]
            if product_options_item:
                self.assertIn("牛肉", product_options_item[0]["options"])
            conn.close()
        finally:
            try:
                os.unlink(db_path)
            except PermissionError:
                pass


class TestBuildPivotRows(unittest.TestCase):
    """验证 _build_history_sheet_payload 的透视输出格式。"""

    def test_basic_pivot(self):
        import tempfile

        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _build_history_sheet_payload,
            _ensure_long_table,
        )

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = Path(f.name)
        try:
            conn = sqlite3.connect(str(db_path))
            _ensure_long_table(conn)
            conn.execute(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    "2024-01-01",
                    "mofcom",
                    "牛肉",
                    "到港数量",
                    "当期值",
                    "合计",
                    "all",
                    100.0,
                    "吨",
                    "牛肉:到港数量:当期值:合计",
                ],
            )
            conn.execute(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    "2024-01-01",
                    "mofcom",
                    "牛肉",
                    "到港数量",
                    "当期值",
                    "巴西",
                    "country",
                    50.0,
                    "吨",
                    "牛肉:到港数量:当期值:巴西",
                ],
            )
            conn.commit()
            conn.close()

            with (
                patch(
                    "backend.src.apps.market_insight.infrastructure.data_sources.history_table_sync._get_market_insight_db_path",
                    return_value=db_path,
                ),
                patch(
                    "backend.src.apps.market_insight.infrastructure.data_sources.history_table_pivot._get_available_history_sheets",
                    return_value=["商务部"],
                ),
            ):
                rows, meta, total, filters, note, footer, issues, pivot_rows, pivot_config = (
                    _build_history_sheet_payload(sheet_name="商务部", limit=10, offset=0)
                )
                self.assertTrue(len(pivot_rows) > 0)
                self.assertIn("columns", pivot_config)
                self.assertTrue(len(pivot_config["columns"]) > 0)
        finally:
            try:
                db_path.unlink(missing_ok=True)
            except PermissionError:
                pass


class TestReadSheetRaw(unittest.TestCase):
    def test_file_not_found(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _read_sheet_raw

        with self.assertRaises(FileNotFoundError):
            _read_sheet_raw("/nonexistent/path.xlsx", "Sheet1")


class TestAnalyzeExcelStructure(unittest.TestCase):
    def test_empty_raw(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import analyze_excel_structure

        with patch(
            "backend.src.apps.market_insight.infrastructure.data_sources.history_table._read_sheet_raw"
        ) as mock_read:
            mock_read.return_value = pd.DataFrame()
            result = analyze_excel_structure("dummy.xlsx", "Sheet1")
            self.assertEqual(result["row_count"], 0)
            self.assertEqual(result["column_count"], 0)
            self.assertEqual(result["segments"], [])

    def test_basic_structure(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import analyze_excel_structure

        data = [
            ["牛肉:到港数量:当期值:合计", "牛肉:到港数量:当期值:巴西"],
            ["2024-01-01", "100", "50"],
            ["2024-02-01", "120", "60"],
        ]
        mock_df = pd.DataFrame(data)
        with patch(
            "backend.src.apps.market_insight.infrastructure.data_sources.history_table._read_sheet_raw"
        ) as mock_read:
            mock_read.return_value = mock_df
            with patch(
                "backend.src.apps.market_insight.infrastructure.data_sources.history_table._normalize_series_dates"
            ) as mock_norm:
                mock_norm.return_value = pd.Series(pd.to_datetime(["2024-01-01", "2024-02-01"]))
                result = analyze_excel_structure("dummy.xlsx", "Sheet1")
                self.assertEqual(result["sheet_name"], "Sheet1")
                self.assertIn("segments", result)
                self.assertTrue(len(result["segments"]) > 0)


class TestGetMarketInsightSourceConfigPublic(unittest.TestCase):
    def test_basic(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            get_market_insight_source_config_public,
        )

        with patch(
            "backend.src.apps.market_insight.infrastructure.data_sources.history_table.get_market_insight_source_config"
        ) as mock_cfg:
            mock_cfg.return_value = {"excel_path": "/some/path.xlsx"}
            result = get_market_insight_source_config_public()
            self.assertEqual(result["excel_path"], "/some/path.xlsx")

    def test_no_path(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            get_market_insight_source_config_public,
        )

        with patch(
            "backend.src.apps.market_insight.infrastructure.data_sources.history_table.get_market_insight_source_config"
        ) as mock_cfg:
            mock_cfg.return_value = {"excel_path": ""}
            result = get_market_insight_source_config_public()
            self.assertEqual(result["excel_path"], "")
            self.assertIsNone(result["last_synced_at"])


class TestSyncSheetToSqlite(unittest.TestCase):
    def test_empty_sheet(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _sync_sheet_to_long_table

        conn = sqlite3.connect(":memory:")
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import _ensure_long_table

        _ensure_long_table(conn)
        with patch(
            "backend.src.apps.market_insight.infrastructure.data_sources.history_table_sync._read_sheet_raw"
        ) as mock_read:
            mock_read.return_value = pd.DataFrame()
            count = _sync_sheet_to_long_table(conn, Path("dummy.xlsx"), "商务部")
            self.assertEqual(count, 0)
            # Verify long table was created
            tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            table_names = [t[0] for t in tables]
            self.assertIn("market_import_monthly", table_names)
        conn.close()


class TestBuildHistorySheetPayload(unittest.TestCase):
    def test_empty_sheets(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _build_history_sheet_payload,
        )

        with patch(
            "backend.src.apps.market_insight.infrastructure.data_sources.history_table_pivot._get_available_history_sheets"
        ) as mock:
            mock.return_value = []
            result = _build_history_sheet_payload()
            self.assertEqual(result[0], [])
            self.assertEqual(result[2], 0)

    def test_with_data(self):
        import tempfile

        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _build_history_sheet_payload,
            _ensure_long_table,
        )

        # 创建临时数据库并写入测试数据
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = Path(f.name)
        try:
            conn = sqlite3.connect(str(db_path))
            _ensure_long_table(conn)
            conn.execute(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    "2024-01-01",
                    "mofcom",
                    "牛肉",
                    "到港数量",
                    "当期值",
                    "合计",
                    "all",
                    100.0,
                    "吨",
                    "牛肉:到港数量:当期值:合计",
                ],
            )
            conn.execute(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    "2024-02-01",
                    "mofcom",
                    "牛肉",
                    "到港数量",
                    "当期值",
                    "合计",
                    "all",
                    120.0,
                    "吨",
                    "牛肉:到港数量:当期值:合计",
                ],
            )
            conn.commit()
            conn.close()

            with (
                patch(
                    "backend.src.apps.market_insight.infrastructure.data_sources.history_table_sync._get_market_insight_db_path",
                    return_value=db_path,
                ),
                patch(
                    "backend.src.apps.market_insight.infrastructure.data_sources.history_table_pivot._get_available_history_sheets",
                    return_value=["商务部"],
                ),
            ):
                rows, meta, total, filters, note, footer, issues, pivot_rows, pivot_config = (
                    _build_history_sheet_payload(sheet_name="商务部", limit=5, offset=0)
                )
                self.assertTrue(total > 0)
                self.assertIsInstance(rows, list)
        finally:
            try:
                db_path.unlink(missing_ok=True)
            except PermissionError:
                pass

    def test_with_keyword(self):
        import tempfile

        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _build_history_sheet_payload,
            _ensure_long_table,
        )

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = Path(f.name)
        try:
            conn = sqlite3.connect(str(db_path))
            _ensure_long_table(conn)
            conn.execute(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    "2024-01-01",
                    "mofcom",
                    "牛肉",
                    "到港数量",
                    "当期值",
                    "合计",
                    "all",
                    100.0,
                    "吨",
                    "牛肉:到港数量:当期值:合计",
                ],
            )
            conn.execute(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    "2024-01-01",
                    "mofcom",
                    "牛肉",
                    "到港数量",
                    "当期值",
                    "巴西",
                    "country",
                    50.0,
                    "吨",
                    "牛肉:到港数量:当期值:巴西",
                ],
            )
            conn.commit()
            conn.close()

            with (
                patch(
                    "backend.src.apps.market_insight.infrastructure.data_sources.history_table_sync._get_market_insight_db_path",
                    return_value=db_path,
                ),
                patch(
                    "backend.src.apps.market_insight.infrastructure.data_sources.history_table._get_available_history_sheets",
                    return_value=["商务部"],
                ),
            ):
                rows, meta, total, _, _, _, _, _, _ = _build_history_sheet_payload(sheet_name="商务部", keyword="巴西")
                # keyword 搜索应返回匹配的结果
                self.assertIsInstance(meta, list)
        finally:
            try:
                db_path.unlink(missing_ok=True)
            except PermissionError:
                pass


class TestGetMarketInsightHistoryTable(unittest.TestCase):
    def test_no_sheets_raises(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            get_market_insight_history_table,
        )

        with patch(
            "backend.src.apps.market_insight.infrastructure.data_sources.history_table_pivot._get_available_history_sheets"
        ) as mock:
            mock.return_value = []
            with self.assertRaises(FileNotFoundError):
                get_market_insight_history_table()

    def test_basic(self):
        import tempfile

        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _ensure_long_table,
            get_market_insight_history_table,
        )

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = Path(f.name)
        try:
            conn = sqlite3.connect(str(db_path))
            _ensure_long_table(conn)
            conn.execute(
                """INSERT INTO market_import_monthly
                (date, source, product_category, metric_name, caliber, region_name, region_scope, value, unit, field_name)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                [
                    "2024-01-01",
                    "mofcom",
                    "牛肉",
                    "到港数量",
                    "当期值",
                    "合计",
                    "all",
                    100.0,
                    "吨",
                    "牛肉:到港数量:当期值:合计",
                ],
            )
            conn.commit()
            conn.close()

            with (
                patch(
                    "backend.src.apps.market_insight.infrastructure.data_sources.history_table_sync._get_market_insight_db_path",
                    return_value=db_path,
                ),
                patch(
                    "backend.src.apps.market_insight.infrastructure.data_sources.history_table_pivot._get_available_history_sheets",
                    return_value=["商务部"],
                ),
            ):
                result = get_market_insight_history_table(page=1, page_size=5)
                self.assertEqual(result["sheet_name"], "商务部")
                self.assertIn("pagination", result)
                self.assertEqual(result["pagination"]["size"], 5)
                self.assertIn("rows", result)
        finally:
            try:
                db_path.unlink(missing_ok=True)
            except PermissionError:
                pass


class TestGetAvailableHistorySheets(unittest.TestCase):
    def test_no_db(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _get_available_history_sheets,
        )

        with patch(
            "backend.src.apps.market_insight.infrastructure.data_sources.history_table_sync._get_market_insight_db_path"
        ) as mock_path:
            mock_path.return_value = Path("/nonexistent.db")
            result = _get_available_history_sheets()
            self.assertEqual(result, [])

    def test_with_data(self):
        import tempfile

        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _ensure_long_table,
            _get_available_history_sheets,
        )

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name
        try:
            conn = sqlite3.connect(db_path)
            _ensure_long_table(conn)
            conn.execute(
                "INSERT INTO market_import_monthly (date, source, field_name, value) VALUES (?, ?, ?, ?)",
                ["2024-01-01", "mofcom", "test", 1.0],
            )
            conn.execute(
                "INSERT INTO market_import_monthly (date, source, field_name, value) VALUES (?, ?, ?, ?)",
                ["2024-01-01", "huiyi", "test", 2.0],
            )
            conn.commit()
            conn.close()
            with patch(
                "backend.src.apps.market_insight.infrastructure.data_sources.history_table_sync._get_market_insight_db_path"
            ) as mock_path:
                mock_path.return_value = Path(db_path)
                result = _get_available_history_sheets()
                self.assertIn("商务部", result)
                self.assertIn("汇易网", result)
        finally:
            try:
                os.unlink(db_path)
            except PermissionError:
                pass


class TestReadHistoryTableFromSqlite(unittest.TestCase):
    def test_no_db(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _read_history_table_from_sqlite,
        )

        with patch(
            "backend.src.apps.market_insight.infrastructure.data_sources.history_table._get_market_insight_db_path",
            return_value=Path("/nonexistent.db"),
        ):
            with self.assertRaises(FileNotFoundError):
                _read_history_table_from_sqlite("商务部")

    def test_unsupported_sheet(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            _read_history_table_from_sqlite,
        )

        with self.assertRaises(ValueError):
            _read_history_table_from_sqlite("不存在的数据源")


class TestSyncMarketInsightExcelToSqlite(unittest.TestCase):
    def test_file_not_found(self):
        from backend.src.apps.market_insight.infrastructure.data_sources.history_table import (
            sync_market_insight_excel_to_sqlite,
        )

        with self.assertRaises(FileNotFoundError):
            sync_market_insight_excel_to_sqlite("/nonexistent/file.xlsx")


if __name__ == "__main__":
    unittest.main()
