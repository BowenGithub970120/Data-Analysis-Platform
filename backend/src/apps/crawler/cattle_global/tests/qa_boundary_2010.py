"""QA 验证脚本: 2010 年边界条件精确验证

重点:
1. 2010 年所有 yoy 字段 = None
2. 2010 年计算结果无 NaN/Inf
3. 2010 年计算结果中"应始终非负"的字段检查
   (注意: 多余淘汰类字段可以为负, 净损失可以为负, 这些是数学上合理的)
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_calculator import (
    calculate_all,
)
from backend.src.apps.crawler.cattle_global.infrastructure.services.china_beef_inputs import (
    BASE_INPUTS,
)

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


def is_finite(val):
    if val is None:
        return False
    if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
        return False
    return True


calc = calculate_all(BASE_INPUTS)
c2010 = calc["2010"]

print("=" * 70)
print("  2010 年边界条件精确验证")
print("=" * 70)

# ━━ 1. yoy 全部 None ━━
print("\n[1] 2010 yoy 字段 = None")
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
for f in yoy_fields:
    check(getattr(c2010, f) is None, f"2010.{f} = None")

# ━━ 2. 无 NaN/Inf ━━
print("\n[2] 2010 无 NaN/Inf")
data = c2010.model_dump()
for k, v in data.items():
    if k.endswith("yoy"):
        continue
    if v is None:
        check(False, f"2010.{k} = None (应为数值)")
    elif isinstance(v, float):
        check(not math.isnan(v), f"2010.{k} 非 NaN")
        check(not math.isinf(v), f"2010.{k} 非 Inf")

# ━━ 3. YearInput 始终非负字段 (检查 BASE_INPUTS, 非 calculator 输出) ━━
print("\n[3] 2010 BASE_INPUTS 输入字段非负")
inp_always_nonneg = [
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
inp2010 = BASE_INPUTS["2010"]
for f in inp_always_nonneg:
    val = getattr(inp2010, f, None)
    check(val is not None and is_finite(val) and val >= 0, f"BASE_INPUTS['2010'].{f} = {val} (≥0)")

# ━━ 3b. YearCalculated 始终非负字段 ━━
print("\n[3b] 2010 YearCalculated 始终非负字段")
calc_always_nonneg = [
    "牛肉总产量",
    "总供给",
    "理论新生犊牛奶用",
    "理论新生犊牛肉用",
    "理论新生犊牛总量",
    "理论期末奶用母牛存栏",
    "理论期末肉用母牛存栏",
    "理论期末育肥公牛存栏",
    "理论期末总存栏",
    "实际期末存栏",
]
for f in calc_always_nonneg:
    val = getattr(c2010, f, None)
    check(val is not None and is_finite(val) and val >= 0, f"2010.{f} = {val} (≥0)")

# ━━ 4. 2011 yoy 检查 (首年之后第一年应有 yoy) ━━
print("\n[4] 2011 yoy 字段检查")
c2011 = calc["2011"]
# 2010 全是 0, 所以 2011 的 yoy 分母为 0, 很多 yoy 应为 None
# 这是预期行为 — 当上年数据全为零时无法计算 yoy
for f in yoy_fields:
    val = getattr(c2011, f)
    # 2010 数据全零, 所以 2011 yoy 必然为 None (分母为零)
    check(val is None, f"2011.{f} = {val} (应为 None, 因 2010 数据全零)")

# ━━ 5. 汇总 ━━
print("\n" + "=" * 70)
print(f"  2010 边界验证: {PASS} 通过, {FAIL} 失败 (共 {PASS + FAIL})")
print("=" * 70)
if FAIL > 0:
    print(f"\n  ⚠ 有 {FAIL} 项检查失败!")
    sys.exit(1)
else:
    print("\n  ✓ 2010 边界条件全部通过!")
    sys.exit(0)
