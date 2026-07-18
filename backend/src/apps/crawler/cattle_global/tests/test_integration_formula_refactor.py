"""中国牛肉供需平衡表 — 公式化重构 集成验证脚本。

全链路数据一致性校验，覆盖 6 个约束：
  - 约束1: 非负性检查
  - 约束2: 恒等式验证
  - 约束3: 供需缺口yoy 合理性
  - 约束4: 预测期链式推导
  - 约束5: 淘汰比率一致性
  - 约束6: API JSON 结构验证

用法:
    python backend/src/apps/crawler/cattle_global/tests/test_integration_formula_refactor.py
    或
    python -m pytest backend/src/apps/crawler/cattle_global/tests/test_integration_formula_refactor.py -v
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

# 确保项目根在 sys.path 中
# 从 tests/ 目录往上 7 级到项目根 (Data-analysis/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 导入被测模块
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
    YEARS,
    calculate_all,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_config import (
    FORECAST_GROWTH_RATES,
    THEORETICAL_CULL_RATES,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_inputs import (
    get_inputs_with_usda_overrides,
)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 工具函数
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

TOLERANCE = 0.01


def is_nan(value: float) -> bool:
    """检查值是否为 NaN。"""
    return math.isnan(value) if isinstance(value, float) else False


def approx_eq(a: float, b: float, tol: float = TOLERANCE) -> bool:
    """检查两个 float 值是否在容差范围内相等。"""
    if a is None or b is None:
        return False
    if is_nan(a) or is_nan(b):
        return False
    return abs(a - b) < tol


def year_label(year: str) -> str:
    """去掉年份 E 后缀用于显示。"""
    return year.rstrip("E")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 主验证逻辑
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


def run_all_checks():
    """运行所有 6 个约束检查，返回 (passed, failed) 计数和详细报告。"""
    results: list[dict] = []
    total_passed = 0
    total_failed = 0

    # 获取完整数据
    print("=" * 70)
    print("  中国牛肉供需平衡表 — 公式化重构集成验证")
    print("=" * 70)

    print("\n[Phase 0] 加载混合数据源 + 全量计算...")
    inputs = get_inputs_with_usda_overrides()
    calc = calculate_all(inputs)
    print(f"  ✓ 加载 {len(inputs)} 个年度输入，{len(calc)} 个年度计算结果")

    # ━━━ 约束 1: 非负性检查 ━━━
    print("\n" + "─" * 70)
    print("  约束 1 — 非负性检查")
    print("─" * 70)

    nonneg_fields = [
        "期初存栏",
        "期初奶用母牛存栏",
        "期初肉用母牛存栏",
        "期初育肥公牛存栏",
        "实际新生犊牛量",
        "损失量",
        "总屠宰量千头",
        "胴体重",
        "进口量",
        "出口量",
        "国内消费量",
    ]
    # 计算字段也要检查非负性
    calc_nonneg_fields = ["牛肉总产量"]

    c1_failures = []
    for year in YEARS:
        inp = inputs[year]
        for field in nonneg_fields:
            val = getattr(inp, field, None)
            if val is not None and val < 0:
                c1_failures.append(f"  ✗ {year}.{field} = {val} < 0")

    for year in YEARS:
        c = calc[year]
        for field in calc_nonneg_fields:
            val = getattr(c, field, None)
            if val is not None and val < 0:
                c1_failures.append(f"  ✗ {year}.{field} (calc) = {val} < 0")

    if c1_failures:
        for f in c1_failures:
            print(f)
        print(f"  ✗ 约束 1 失败: {len(c1_failures)} 个非负性违规")
        total_failed += 1
        results.append({"constraint": 1, "passed": False, "failures": c1_failures})
    else:
        print(f"  ✓ 所有 {len(nonneg_fields) + len(calc_nonneg_fields)} 个字段在所有年份均 >= 0")
        total_passed += 1
        results.append({"constraint": 1, "passed": True, "failures": []})

    # ━━━ 约束 2: 恒等式验证 ━━━
    print("\n" + "─" * 70)
    print("  约束 2 — 恒等式验证")
    print("─" * 70)

    c2_failures = []

    # 2a: 期初育肥公牛 = 期初总存栏 - 奶用母牛期初 - 肉用母牛期初
    print("  2a. 期初育肥公牛 = 期初存栏 - 奶用母牛 - 肉用母牛")
    for year in YEARS:
        inp = inputs[year]
        expected = inp.期初存栏 - inp.期初奶用母牛存栏 - inp.期初肉用母牛存栏
        actual = inp.期初育肥公牛存栏
        if not approx_eq(actual, expected):
            c2_failures.append(f"  ✗ {year}: 期初育肥公牛={actual}, 期初存栏-奶用-肉用={expected}")
    if c2_failures:
        for f in c2_failures:
            print(f)
    else:
        print(f"  ✓ 所有 {len(YEARS)} 个年份通过")

    # 2b: 期末奶用母牛(N) = 期初奶用母牛(N+1)
    print("  2b. 期末奶用母牛(年份N) = 期初奶用母牛(年份N+1)")
    c2b_failures = []
    for i in range(len(YEARS) - 1):
        year_n = YEARS[i]
        year_n1 = YEARS[i + 1]
        ending_dairy = inputs[year_n].实际期末奶用母牛存栏
        beg_dairy_n1 = inputs[year_n1].期初奶用母牛存栏
        if not approx_eq(ending_dairy, beg_dairy_n1):
            c2b_failures.append(f"  ✗ {year_n}→{year_n1}: 期末奶用={ending_dairy}, 期初奶用(N+1)={beg_dairy_n1}")
    if c2b_failures:
        c2_failures.extend(c2b_failures)
        for f in c2b_failures:
            print(f)
    else:
        print(f"  ✓ 所有 {len(YEARS) - 1} 个跨年转移通过 (2021→2028)")

    # 2c: 期末肉用母牛(N) = 期初肉用母牛(N+1)
    print("  2c. 期末肉用母牛(年份N) = 期初肉用母牛(年份N+1)")
    c2c_failures = []
    for i in range(len(YEARS) - 1):
        year_n = YEARS[i]
        year_n1 = YEARS[i + 1]
        ending_beef = inputs[year_n].实际期末肉用母牛存栏
        beg_beef_n1 = inputs[year_n1].期初肉用母牛存栏
        if not approx_eq(ending_beef, beg_beef_n1):
            c2c_failures.append(f"  ✗ {year_n}→{year_n1}: 期末肉用={ending_beef}, 期初肉用(N+1)={beg_beef_n1}")
    if c2c_failures:
        c2_failures.extend(c2c_failures)
        for f in c2c_failures:
            print(f)
    else:
        print(f"  ✓ 所有 {len(YEARS) - 1} 个跨年转移通过 (2021→2028)")

    # 2d: 期末育肥公牛(N) = 期初育肥公牛(N+1)
    print("  2d. 期末育肥公牛(年份N) = 期初育肥公牛(年份N+1)")
    c2d_failures = []
    for i in range(len(YEARS) - 1):
        year_n = YEARS[i]
        year_n1 = YEARS[i + 1]
        ending_fat = inputs[year_n].实际期末育肥公牛存栏
        beg_fat_n1 = inputs[year_n1].期初育肥公牛存栏
        if not approx_eq(ending_fat, beg_fat_n1):
            c2d_failures.append(f"  ✗ {year_n}→{year_n1}: 期末育肥公牛={ending_fat}, 期初育肥公牛(N+1)={beg_fat_n1}")
    if c2d_failures:
        c2_failures.extend(c2d_failures)
        for f in c2d_failures:
            print(f)
    else:
        print(f"  ✓ 所有 {len(YEARS) - 1} 个跨年转移通过 (2021→2028)")

    # 2e: 供需缺口 = 牛肉总产量 + 进口量 - 出口量 - 国内消费量
    print("  2e. 供需缺口 = 牛肉总产量 + 进口量 - 出口量 - 国内消费量")
    c2e_failures = []
    for year in YEARS:
        inp = inputs[year]
        c = calc[year]
        expected_gap = c.牛肉总产量 + inp.进口量 - inp.出口量 - inp.国内消费量
        actual_gap = c.供需缺口
        if not approx_eq(actual_gap, expected_gap):
            c2e_failures.append(f"  ✗ {year}: 供需缺口={actual_gap:.4f}, 产量+进口-出口-消费={expected_gap:.4f}")
    if c2e_failures:
        c2_failures.extend(c2e_failures)
        for f in c2e_failures:
            print(f)
    else:
        print(f"  ✓ 所有 {len(YEARS)} 个年份通过")

    if c2_failures:
        print(f"\n  ✗ 约束 2 失败: {len(c2_failures)} 个恒等式违规")
        total_failed += 1
        results.append({"constraint": 2, "passed": False, "failures": c2_failures})
    else:
        print("\n  ✓ 约束 2 全部通过")
        total_passed += 1
        results.append({"constraint": 2, "passed": True, "failures": []})

    # ━━━ 约束 3: 供需缺口yoy 合理性 ━━━
    print("\n" + "─" * 70)
    print("  约束 3 — 供需缺口yoy 合理性")
    print("─" * 70)

    c3_failures = []

    # 3a: 2010 供需缺口yoy = 0 (无上年)
    if calc["2010"].供需缺口yoy is not None and abs(calc["2010"].供需缺口yoy) > TOLERANCE:
        c3_failures.append(f"  ✗ 2010 供需缺口yoy={calc['2010'].供需缺口yoy}, 应为 0/None")
    else:
        print(f"  ✓ 2010 供需缺口yoy = {calc['2010'].供需缺口yoy} (无上年)")

    # 3b: 2011-2029 供需缺口yoy 不是 NaN 或 None
    for year in YEARS:
        if year == "2010":
            continue
        yoy_val = calc[year].供需缺口yoy
        if yoy_val is None:
            c3_failures.append(f"  ✗ {year} 供需缺口yoy = None")
        elif is_nan(yoy_val):
            c3_failures.append(f"  ✗ {year} 供需缺口yoy = NaN")
        else:
            # 3c: 供需缺口yoy 公式验证
            prev_gap = calc[YEARS[YEARS.index(year) - 1]].供需缺口
            if prev_gap != 0:
                expected_yoy = (calc[year].供需缺口 - prev_gap) / prev_gap
                if not approx_eq(yoy_val, expected_yoy):
                    c3_failures.append(f"  ✗ {year} 供需缺口yoy={yoy_val:.6f}, 公式值={expected_yoy:.6f}")

    if c3_failures:
        for f in c3_failures:
            print(f)
        print(f"\n  ✗ 约束 3 失败: {len(c3_failures)} 个违规")
        total_failed += 1
        results.append({"constraint": 3, "passed": False, "failures": c3_failures})
    else:
        print("  ✓ 所有供需缺口yoy 检查通过")
        total_passed += 1
        results.append({"constraint": 3, "passed": True, "failures": []})

    # ━━━ 约束 4: 预测期链式推导 ━━━
    print("\n" + "─" * 70)
    print("  约束 4 — 预测期链式推导 (2027-2029)")
    print("─" * 70)

    c4_failures = []

    # 找到 USDA 2026 的实际值作为基准
    # inputs["2026"] 已被 USDA 覆盖，所以直接用它
    base_2026 = inputs["2026"]

    # 链式推导期望:
    # 2027 字段 = 2026 字段 × (1 + growth_rate_2027)
    # 2028 字段 = 2027 字段 × (1 + growth_rate_2028)
    # 2029 字段 = 2028 字段 × (1 + growth_rate_2029)
    forecast_fields = [
        "beg_stocks",
        "dairy_cow_beg",
        "beef_cow_beg",
        "calf_crop",
        "total_slaughter",
        "carcass_weight",
        "loss",
    ]

    field_cn_map = {
        "beg_stocks": "期初存栏",
        "dairy_cow_beg": "期初奶用母牛存栏",
        "beef_cow_beg": "期初肉用母牛存栏",
        "calf_crop": "实际新生犊牛量",
        "total_slaughter": "总屠宰量千头",
        "carcass_weight": "胴体重",
        "loss": "损失量",
    }

    # 2027: 基于 2026
    prev = base_2026
    prev_label = "2026"
    for fy in ["2027", "2028", "2029"]:
        growth_year = fy  # 纯数字年份如 "2027"
        curr = inputs[fy]
        for usda_key in forecast_fields:
            cn_field = field_cn_map[usda_key]
            rate = FORECAST_GROWTH_RATES[usda_key].get(growth_year, 0.0)
            prev_val = getattr(prev, cn_field)
            expected = prev_val * (1.0 + rate)
            actual = getattr(curr, cn_field)
            if not approx_eq(actual, expected):
                c4_failures.append(
                    f"  ✗ {fy}.{cn_field}: actual={actual:.4f}, "
                    f"expected={prev_label}.{cn_field} × (1+{rate}) = {expected:.4f}"
                )
        prev = curr
        prev_label = fy

    if c4_failures:
        for f in c4_failures:
            print(f)
        print(f"\n  ✗ 约束 4 失败: {len(c4_failures)} 个链式推导违规")
        total_failed += 1
        results.append({"constraint": 4, "passed": False, "failures": c4_failures})
    else:
        print(f"  ✓ 所有 {len(forecast_fields)} 个字段 × 3 个预测年份 链式推导通过")
        total_passed += 1
        results.append({"constraint": 4, "passed": True, "failures": []})

    # ━━━ 约束 5: 淘汰比率一致性 ━━━
    print("\n" + "─" * 70)
    print("  约束 5 — 淘汰比率一致性 (calculator vs config)")
    print("─" * 70)

    c5_failures = []

    # 验证 calculator 中使用的 6 个比率与 THEORETICAL_CULL_RATES 一致
    # THEORETICAL_CULL_RATES 为逐年嵌套 dict，取 2021 年值验证
    test_year = "2021"
    expected_ratios = {
        "CALF_RATE": 0.55,
        "NORMAL_CULL_RATE": 0.10,
        "HEIFER_RATE": 0.50,
        "BULL_RATE": 0.50,
        "DAIRY_CULL_RATE": 0.20,
        "BEEF_CULL_RATE": 0.25,
        "FATTENING_OUT_RATE": 0.65,
    }

    for key, expected_val in expected_ratios.items():
        actual_val = THEORETICAL_CULL_RATES.get(key, {}).get(test_year)
        if actual_val != expected_val:
            c5_failures.append(
                f"  ✗ THEORETICAL_CULL_RATES['{key}']['{test_year}'] = {actual_val}, expected = {expected_val}"
            )
        else:
            print(f"  ✓ THEORETICAL_CULL_RATES['{key}']['{test_year}'] = {actual_val}")

    # 通过实际计算验证比率被正确使用
    # 使用 2021 年数据验证
    inp_2021 = inputs["2021"]
    c_2021 = calc["2021"]

    # 理论新生犊牛奶用 = 期初奶用母牛存栏 × CALF_RATE
    expected_calf_dairy = inp_2021.期初奶用母牛存栏 * THEORETICAL_CULL_RATES["CALF_RATE"][test_year]
    if not approx_eq(c_2021.理论新生犊牛奶用, expected_calf_dairy):
        c5_failures.append(f"  ✗ 理论新生犊牛奶用={c_2021.理论新生犊牛奶用}, 公式值={expected_calf_dairy}")
    else:
        print(f"  ✓ 理论新生犊牛奶用 = 奶用母牛 × CALF_RATE = {c_2021.理论新生犊牛奶用}")

    # 理论奶用母牛淘汰 = 期初奶用母牛存栏 × DAIRY_CULL_RATE
    expected_dairy_cull = inp_2021.期初奶用母牛存栏 * THEORETICAL_CULL_RATES["DAIRY_CULL_RATE"][test_year]
    if not approx_eq(c_2021.理论奶用母牛淘汰, expected_dairy_cull):
        c5_failures.append(f"  ✗ 理论奶用母牛淘汰={c_2021.理论奶用母牛淘汰}, 公式值={expected_dairy_cull}")
    else:
        print(f"  ✓ 理论奶用母牛淘汰 = 奶用母牛 × DAIRY_CULL_RATE = {c_2021.理论奶用母牛淘汰}")

    # 理论肉用母牛淘汰 = 期初肉用母牛存栏 × BEEF_CULL_RATE
    expected_beef_cull = inp_2021.期初肉用母牛存栏 * THEORETICAL_CULL_RATES["BEEF_CULL_RATE"][test_year]
    if not approx_eq(c_2021.理论肉用母牛淘汰, expected_beef_cull):
        c5_failures.append(f"  ✗ 理论肉用母牛淘汰={c_2021.理论肉用母牛淘汰}, 公式值={expected_beef_cull}")
    else:
        print(f"  ✓ 理论肉用母牛淘汰 = 肉用母牛 × BEEF_CULL_RATE = {c_2021.理论肉用母牛淘汰}")

    # 理论育肥公牛出栏 = 期初育肥公牛存栏 × FATTENING_OUT_RATE
    expected_fat_out = inp_2021.期初育肥公牛存栏 * THEORETICAL_CULL_RATES["FATTENING_OUT_RATE"][test_year]
    if not approx_eq(c_2021.理论育肥公牛出栏, expected_fat_out):
        c5_failures.append(f"  ✗ 理论育肥公牛出栏={c_2021.理论育肥公牛出栏}, 公式值={expected_fat_out}")
    else:
        print(f"  ✓ 理论育肥公牛出栏 = 育肥公牛 × FATTENING_OUT_RATE = {c_2021.理论育肥公牛出栏}")

    if c5_failures:
        print(f"\n  ✗ 约束 5 失败: {len(c5_failures)} 个比率不一致")
        total_failed += 1
        results.append({"constraint": 5, "passed": False, "failures": c5_failures})
    else:
        print("\n  ✓ 约束 5 全部通过")
        total_passed += 1
        results.append({"constraint": 5, "passed": True, "failures": []})

    # ━━━ 约束 6: API JSON 结构验证 ━━━
    print("\n" + "─" * 70)
    print("  约束 6 — API JSON 结构验证")
    print("─" * 70)

    c6_failures = []

    from backend.src.apps.crawler.cattle_global.application.handlers.china_beef_handler import (
        ChinaBeefHandler,
    )

    table_data = ChinaBeefHandler()._build_china_table_data()

    # 6a: 供需缺口行 isCalculated=true, formula 包含 "牛肉总产量"
    found_gap_row = None
    for row in table_data["supplyDemand"]:
        if row["label"] == "供需缺口":
            found_gap_row = row
            break
    if found_gap_row is None:
        c6_failures.append("  ✗ supplyDemand 段中未找到 '供需缺口' 行")
    else:
        if found_gap_row["isCalculated"] is not True:
            c6_failures.append(f"  ✗ 供需缺口 isCalculated={found_gap_row['isCalculated']}")
        if "牛肉总产量" not in found_gap_row["formula"]:
            c6_failures.append(f"  ✗ 供需缺口 formula='{found_gap_row['formula']}' 不包含 '牛肉总产量'")
        print(f"  ✓ 供需缺口: isCalculated={found_gap_row['isCalculated']}, formula='{found_gap_row['formula']}'")

    # 6b: 供需缺口yoy 行 isCalculated=true, isPercent=true
    found_gap_yoy_row = None
    for row in table_data["supplyDemand"]:
        if row["label"] == "供需缺口yoy":
            found_gap_yoy_row = row
            break
    if found_gap_yoy_row is None:
        c6_failures.append("  ✗ supplyDemand 段中未找到 '供需缺口yoy' 行")
    else:
        if found_gap_yoy_row["isCalculated"] is not True:
            c6_failures.append(f"  ✗ 供需缺口yoy isCalculated={found_gap_yoy_row['isCalculated']}")
        if found_gap_yoy_row["isPercent"] is not True:
            c6_failures.append(f"  ✗ 供需缺口yoy isPercent={found_gap_yoy_row['isPercent']}")
        print(
            f"  ✓ 供需缺口yoy: isCalculated={found_gap_yoy_row['isCalculated']}, "
            f"isPercent={found_gap_yoy_row['isPercent']}"
        )

    # 6c: 净损失行 label="净损失", formula 包含 "胴体重"
    found_net_loss_row = None
    for row in table_data["endingInventory"]:
        if row["label"] == "净损失":
            found_net_loss_row = row
            break
    if found_net_loss_row is None:
        c6_failures.append("  ✗ endingInventory 段中未找到 '净损失' 行")
    else:
        if found_net_loss_row["isCalculated"] is not True:
            c6_failures.append(f"  ✗ 净损失 isCalculated={found_net_loss_row['isCalculated']}")
        if "胴体重" not in found_net_loss_row["formula"]:
            c6_failures.append(f"  ✗ 净损失 formula='{found_net_loss_row['formula']}' 不包含 '胴体重'")
        print(f"  ✓ 净损失: label='{found_net_loss_row['label']}', formula='{found_net_loss_row['formula']}'")

    # 6d: 所有年份 data 数组长度 = 20
    all_sections = ["theoreticalCycle", "excessCulling", "endingInventory", "supplyDemand"]
    for section in all_sections:
        for row in table_data[section]:
            if len(row["data"]) != 20:
                c6_failures.append(f"  ✗ {section}.{row['label']} data 长度={len(row['data'])}, 应为 20")
    if not any("data 长度" in f for f in c6_failures):
        print("  ✓ 所有行 data 数组长度 = 20")

    # 6e: 无 NaN 或 None 值出现在 data 中
    nan_none_failures = []
    for section in all_sections:
        for row in table_data[section]:
            for year, val in row["data"].items():
                if val is None:
                    nan_none_failures.append(f"  ✗ {section}.{row['label']}[{year}] = None")
                elif is_nan(val):
                    nan_none_failures.append(f"  ✗ {section}.{row['label']}[{year}] = NaN")
    if nan_none_failures:
        c6_failures.extend(nan_none_failures)
        for f in nan_none_failures:
            print(f)
    else:
        print("  ✓ 所有 data 值无 NaN 或 None")

    # 6f: years 列表正确
    if table_data.get("years") == YEARS:
        print(f"  ✓ years 列表正确: {table_data['years']}")
    else:
        c6_failures.append(f"  ✗ years={table_data.get('years')}, expected={YEARS}")

    # 6g: 四个段都存在
    for section in all_sections:
        if section not in table_data:
            c6_failures.append(f"  ✗ 缺少段 '{section}'")
    if not any("缺少段" in f for f in c6_failures):
        print("  ✓ 4 个段全部存在")

    if c6_failures:
        print(f"\n  ✗ 约束 6 失败: {len(c6_failures)} 个违规")
        total_failed += 1
        results.append({"constraint": 6, "passed": False, "failures": c6_failures})
    else:
        print("\n  ✓ 约束 6 全部通过")
        total_passed += 1
        results.append({"constraint": 6, "passed": True, "failures": []})

    # ━━━ 汇总报告 ━━━
    print("\n" + "=" * 70)
    print("  验证汇总")
    print("=" * 70)

    for r in results:
        status = "✓ PASS" if r["passed"] else "✗ FAIL"
        print(f"  约束 {r['constraint']}: {status}")
        if not r["passed"] and r["failures"]:
            for f in r["failures"][:5]:  # 最多显示 5 条
                print(f"    {f}")
            if len(r["failures"]) > 5:
                print(f"    ... 还有 {len(r['failures']) - 5} 条失败")

    print(f"\n  总计: {total_passed} 通过, {total_failed} 失败 (共 {total_passed + total_failed} 个约束)")

    if total_failed == 0:
        print("\n  🎉 所有约束检查通过！")
    else:
        print(f"\n  ⚠ 有 {total_failed} 个约束未通过，请检查上述失败详情。")

    return total_passed, total_failed, results


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 入口
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

if __name__ == "__main__":
    passed, failed, _results = run_all_checks()
    sys.exit(0 if failed == 0 else 1)
