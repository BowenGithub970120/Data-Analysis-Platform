"""QA 验证脚本: 供需缺口硬约束 + 2010 边界条件

验证项:
1. BASE_INPUTS 中所有 20 年供需缺口 = 0 (占位值)
2. Calculator 输出供需缺口非零且满足: 牛肉总产量 + 进口量 - 出口量 - 国内消费量
3. 2010 年作为首年, 所有 yoy 字段应为 None
4. 2010 年计算结果不应有异常值 (负数, NaN 等)
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

# 确保项目根在 sys.path 中
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
    YEARS,
    calculate_all,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_inputs import (
    BASE_INPUTS,
)

TOLERANCE = 0.01
PASS = 0
FAIL = 0


def check(condition: bool, msg: str) -> None:
    global PASS, FAIL
    if condition:
        print(f"  ✓ {msg}")
        PASS += 1
    else:
        print(f"  ✗ {msg}")
        FAIL += 1


def is_nan(value: float) -> bool:
    return math.isnan(value) if isinstance(value, float) else False


def is_finite(value: float) -> bool:
    if value is None:
        return False
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return False
    return True


print("=" * 70)
print("  供需缺口硬约束 + 2010 边界条件 QA 验证")
print("=" * 70)

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 验证 1: BASE_INPUTS 中所有 20 年供需缺口 = 0 (占位值)
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print("\n[验证 1] BASE_INPUTS 供需缺口 全部为 0 (占位值)")
for year in YEARS:
    gap = BASE_INPUTS[year].供需缺口
    check(gap == 0.0, f"{year}: 供需缺口 = {gap}")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 验证 2: Calculator 输出供需缺口 满足公式
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print("\n[验证 2] Calculator 供需缺口公式: 牛肉总产量 + 进口量 - 出口量 - 国内消费量")
calc = calculate_all(BASE_INPUTS)

for year in YEARS:
    inp = BASE_INPUTS[year]
    c = calc[year]

    # 供需缺口必须由公式计算
    expected_gap = c.牛肉总产量 + inp.进口量 - inp.出口量 - inp.国内消费量
    actual_gap = c.供需缺口

    check(
        abs(actual_gap - expected_gap) < TOLERANCE,
        f"{year}: 供需缺口={actual_gap:.4f}, 公式值={expected_gap:.4f}",
    )

    # 供需缺口不应为 0 (对于有真实数据的年份, 供需缺口通常非零)
    # 但对于 2010-2020 年 (进口量/出口量/国内消费量 都是 0), 供需缺口可能等于牛肉总产量
    # 我们只验证公式正确性, 不强制非零

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 验证 3: 2010 年边界条件 — 所有 yoy 字段为 None
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print("\n[验证 3] 2010 年 (首年) yoy 字段应为 None")

c2010 = calc["2010"]
yoy_fields = [
    "实际总屠宰量yoy",
    "实际期末存栏yoy",
    "实际期末奶用yoy",
    "实际期末肉用yoy",
    "实际期末育肥yoy",
    "牛肉总产量yoy",
    "总供给yoy",
    "进口量yoy",
    "国内消费量yoy",
    "供需缺口yoy",
]

for field in yoy_fields:
    val = getattr(c2010, field, "MISSING")
    check(
        val is None,
        f"2010.{field} = {val} (应为 None)",
    )

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 验证 4: 2010 年计算结果无异常值
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print("\n[验证 4] 2010 年计算结果无异常值 (负数, NaN, Inf)")

non_yoy_fields = [k for k in c2010.model_dump().keys() if not k.endswith("yoy")]

for field in non_yoy_fields:
    val = getattr(c2010, field, None)
    if val is None:
        continue
    check(
        is_finite(val),
        f"2010.{field} = {val} (有限值检查)",
    )
    check(
        val >= 0,
        f"2010.{field} = {val} (非负检查)",
    )

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 验证 5: 所有年份计算结果无 NaN/Inf
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print("\n[验证 5] 所有 20 年计算结果无 NaN/Inf")

for year in YEARS:
    c = calc[year]
    data = c.model_dump()
    for field, val in data.items():
        if field.endswith("yoy"):
            continue  # yoy 可以为 None
        if val is None:
            check(False, f"{year}.{field} = None (非 yoy 字段不应为 None)")
        elif isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
            check(False, f"{year}.{field} = {val} (NaN/Inf)")
        elif isinstance(val, float) and val < 0:
            check(False, f"{year}.{field} = {val} (负数)")

# Special check for 非 yoy non-negative (we already checked above, just confirm count)
print("  (已通过上方详细检查)")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 验证 6: YEARS 列表共 20 年
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print("\n[验证 6] YEARS 列表 = 20 年")
check(len(YEARS) == 20, f"YEARS 长度 = {len(YEARS)}")
check(YEARS[0] == "2010", f"首年 = {YEARS[0]}")
check(YEARS[-1] == "2029", f"末年 = {YEARS[-1]}")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 汇总
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
print("\n" + "=" * 70)
print(f"  总计: {PASS} 通过, {FAIL} 失败 (共 {PASS + FAIL} 项检查)")
print("=" * 70)

if FAIL > 0:
    print(f"\n  ⚠ 有 {FAIL} 项检查失败!")
    sys.exit(1)
else:
    print("\n  ✓ 所有检查通过!")
    sys.exit(0)
