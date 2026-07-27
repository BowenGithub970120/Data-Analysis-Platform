import logging

logger = logging.getLogger(__name__)

"""
批量生成 Alpha101/191 因子 .py 文件

为 alpha011-191 生成 FactorBase 子类实现文件，每个文件：
- 元数据头注释（name/label/category/description/formula/code_type/implemented）
- FactorBase 子类，compute() 调用 FormulaEngine.eval() 执行公式
- 含三元运算符（? :）的公式转为 IF() 调用
- 含 || 的公式转为 np.logical_or() 调用
"""

import os
import re
import sys

# 确保项目根目录在 path 中
# __file__ = backend/factors/generate_alpha_factors.py → 往上两级 = 项目根目录
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from backend.src.apps.market_data.infrastructure.easyxt.core.alpha_factors.factor_metadata import ALL_FACTORS_METADATA

# ── 已有 .py 文件的因子（alpha001-010），不覆盖 ──
EXISTING = {
    "alpha001",
    "alpha002",
    "alpha003",
    "alpha004",
    "alpha005",
    "alpha006",
    "alpha007",
    "alpha008",
    "alpha009",
    "alpha010",
}


def _find_matching_paren(s: str, start: int) -> int | None:
    """从 start 位置的 '(' 找到对应的 ')'，返回其索引"""
    if s[start] != "(":
        return None
    depth = 0
    for i in range(start, len(s)):
        if s[i] == "(":
            depth += 1
        elif s[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    return None


def _split_ternary_branches(s: str) -> tuple[str, str, str] | None:
    """
    将括号内的三元表达式拆分为 (condition, true_branch, false_branch)。
    输入 s 不含最外层括号。
    返回 None 如果不是三元表达式。
    """
    # 找最外层的 ? （不在括号内的）
    depth = 0
    q_pos = None
    for i, ch in enumerate(s):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "?" and depth == 0:
            q_pos = i
            break

    if q_pos is None:
        return None

    condition = s[:q_pos].strip()

    # 找与 ? 配对的 : （不在括号内的，depth=0）
    depth = 0
    c_pos = None
    for i in range(q_pos + 1, len(s)):
        ch = s[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == ":" and depth == 0:
            c_pos = i
            break

    if c_pos is None:
        return None

    true_branch = s[q_pos + 1 : c_pos].strip()
    false_branch = s[c_pos + 1 :].strip()

    return condition, true_branch, false_branch


def convert_ternary_to_if(formula: str) -> str:
    """将 WorldQuant 三元运算符 (cond ? a : b) 转为 IF(cond, a, b)（递归处理嵌套）"""
    changed = True
    max_iter = 50
    while changed and max_iter > 0:
        max_iter -= 1
        changed = False

        # 找最内层可处理的三元组：优先处理没有嵌套括号的三元
        # 先尝试简单正则匹配（无括号的三元）
        simple_pattern = r"\(([^()?]*?)\s*\?\s*([^()?]*?)\s*:\s*([^()?]*?)\)"
        new_formula = re.sub(simple_pattern, r"IF(\1, \2, \3)", formula)
        if new_formula != formula:
            changed = True
            formula = new_formula
            continue

        # 简单正则不行，用括号平衡方式找三元
        # 搜索 ? : 模式，从最内层开始
        i = 0
        while i < len(formula):
            if formula[i] == "(":
                j = _find_matching_paren(formula, i)
                if j is not None:
                    inner = formula[i + 1 : j]
                    branches = _split_ternary_branches(inner)
                    if branches is not None:
                        cond, true_b, false_b = branches
                        replacement = f"IF({cond}, {true_b}, {false_b})"
                        formula = formula[:i] + replacement + formula[j + 1 :]
                        changed = True
                        break  # 重新开始扫描
            i += 1

    return formula


def convert_or_operator(formula: str) -> str:
    """将 || 转为 +（逻辑或的布尔加法，因为 a||b 等价于 a+b 当 a,b ∈ {0,1}）

    更安全的做法：将 (a || b) 转为 np.logical_or(a, b)
    但 || 可能不在括号内，所以先包裹再转换。
    """
    # 简单策略：直接替换 || 为 np.logical_or 的中缀形式
    # WorldQuant 的 || 就是逻辑或，在 FormulaEngine 中用 + 代替最安全（布尔+布尔=逻辑或）
    # 因为 FormulaEngine 的 namespace 中没有 || 运算符
    # 但我们用更明确的方式：将 a || b 替换为 (np.logical_or(a, b))
    # 使用正则逐步替换

    while "||" in formula:
        # 找最内层的 ||
        # 向左右各找一个完整的操作数
        idx = formula.index("||")

        # 向左找操作数起始
        left_end = idx - 1
        while left_end >= 0 and formula[left_end] == " ":
            left_end -= 1

        if left_end >= 0 and formula[left_end] == ")":
            # 找匹配的左括号
            d = 0
            left_start = left_end
            for k in range(left_end, -1, -1):
                if formula[k] == ")":
                    d += 1
                elif formula[k] == "(":
                    d -= 1
                    if d == 0:
                        left_start = k
                        break
        else:
            # 向左到操作符或开头
            left_start = left_end
            while left_start > 0 and formula[left_start - 1] not in " (+-*/,<>!=&|:":
                left_start -= 1

        # 向右找操作数结束
        right_start = idx + 2
        while right_start < len(formula) and formula[right_start] == " ":
            right_start += 1

        if right_start < len(formula) and formula[right_start] == "(":
            d = 0
            right_end = right_start
            for k in range(right_start, len(formula)):
                if formula[k] == "(":
                    d += 1
                elif formula[k] == ")":
                    d -= 1
                    if d == 0:
                        right_end = k
                        break
        else:
            right_end = right_start
            while right_end + 1 < len(formula) and formula[right_end + 1] not in " (+-*/,<>!=&|:?)":
                right_end += 1

        left_expr = formula[left_start:idx].strip()
        right_expr = formula[idx + 2 : right_end + 1].strip()
        replacement = f"np.logical_or({left_expr}, {right_expr})"
        formula = formula[:left_start] + replacement + formula[right_end + 1 :]

    return formula


def convert_or_func(formula: str) -> str:
    """将 or(a, b) 函数调用转为 np.logical_or(a, b)"""
    return re.sub(r"\bor\s*\(", "np.logical_or(", formula, flags=re.IGNORECASE)


def sanitize_formula(formula: str) -> str:
    """清洗公式，使其兼容 Python/FormulaEngine"""
    f = formula.strip()

    # 处理元数据中混入 Python 代码的情况（如 alpha180）
    # 公式一般以 ) 结尾，如果后面跟着非括号字符，截断
    # 找到第一个完整括号匹配后的位置
    depth = 0
    cut_pos = None
    for i, ch in enumerate(f):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                cut_pos = i + 1
                break
    if cut_pos is not None and cut_pos < len(f):
        rest = f[cut_pos:].strip()
        # 如果剩余部分不像公式，截断
        if rest and not rest.startswith(("+", "-", "*", "/", ")", " ")):
            # 检查是否还有更多公式内容
            # 如果剩余部分含 cond=, part=, self. 等 Python 代码标记，截断
            if any(marker in rest for marker in ["cond ", "cond=", "part ", "part=", "self.", "loc["]):
                f = f[:cut_pos]

    # 1. 先处理 || 运算符（必须在三元转换前，因为 || 可能在三元内部）
    f = convert_or_operator(f)
    # 2. 处理 or() 函数调用
    f = convert_or_func(f)
    # 3. 处理三元运算符
    f = convert_ternary_to_if(f)
    return f


def make_class_name(factor_name: str) -> str:
    """alpha011 → Alpha011Factor"""
    return f"{factor_name[0].upper()}{factor_name[1:]}Factor"


def generate_factor_file(factor_name: str, info: dict, dest_dir: str) -> str:
    """生成单个因子 .py 文件内容并写入"""
    raw_formula = info.get("formula", "")
    python_formula = sanitize_formula(raw_formula)
    label = info.get("name", factor_name).replace('"', '\\"')
    category = info.get("category", "mixed").replace('"', '\\"')
    description = info.get("description", info.get("logic", "")).replace('"', '\\"')
    class_name = make_class_name(factor_name)

    # 转义 python_formula 中的引号
    safe_python_formula = python_formula.replace("\\", "\\\\").replace('"', '\\"')

    # 元数据中的 formula 字段保留原始公式（供展示）
    # python_formula 是实际执行的版本
    content = f'''# name: {factor_name}
# label: {label}
# category: {category}
# description: {description}
# formula: {raw_formula}
# code_type: Python
# implemented: true

"""{label}: {description}"""

import numpy as np
import pandas as pd

from backend.src.apps.strategies.infrastructure.factor_engine.generate import FactorBase
from backend.src.apps.strategies.infrastructure.factor_engine.generate.formula_engine import FormulaEngine


class {class_name}(FactorBase):
    name = "{factor_name}"
    description = "{description}"
    category = "{category}"

    _engine = None

    @classmethod
    def _get_engine(cls):
        if cls._engine is None:
            cls._engine = FormulaEngine()
        return cls._engine

    def compute(self, df: pd.DataFrame) -> pd.Series:
        engine = self._get_engine()
        return engine.eval(df, "{safe_python_formula}", factor_name="{factor_name}")
'''

    filepath = os.path.join(dest_dir, f"{factor_name}.py")
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)
    return filepath


def main():
    factors_dir = os.path.dirname(os.path.abspath(__file__))
    alpha101_dir = os.path.join(factors_dir, "alpha101")
    alpha191_dir = os.path.join(factors_dir, "alpha191")

    os.makedirs(alpha101_dir, exist_ok=True)
    os.makedirs(alpha191_dir, exist_ok=True)

    generated = 0
    skipped = 0
    errors = []

    for factor_name, info in sorted(ALL_FACTORS_METADATA.items()):
        if factor_name in EXISTING:
            skipped += 1
            continue

        # 判断归属目录
        num = int(factor_name.replace("alpha", "")) if factor_name.startswith("alpha") else 0
        dest_dir = alpha191_dir if num > 101 else alpha101_dir

        try:
            filepath = generate_factor_file(factor_name, info, dest_dir)  # noqa: F841
            generated += 1
        except Exception as e:
            errors.append(f"{factor_name}: {e}")

    logger.info(f"生成: {generated} 个")
    logger.info(f"跳过(已有): {skipped} 个")
    logger.warning(f"错误: {len(errors)} 个")
    for err in errors:
        logger.info(f"  {err}")

    # 验证：检查含三元/|| 的因子转换结果
    logger.info("\n=== 验证三元/|| 转换 ===")
    ternary_factors = [
        "alpha001",
        "alpha007",
        "alpha009",
        "alpha010",
        "alpha021",
        "alpha023",
        "alpha024",
        "alpha027",
        "alpha046",
        "alpha049",
        "alpha051",
        "alpha059",
        "alpha069",
        "alpha093",
        "alpha160",
        "alpha164",
        "alpha167",
        "alpha172",
        "alpha174",
        "alpha180",
        "alpha186",
        "alpha187",
    ]
    for fn in ternary_factors:
        info = ALL_FACTORS_METADATA.get(fn)
        if info:
            raw = info.get("formula", "")
            converted = sanitize_formula(raw)
            has_ternary = "?" in converted
            has_pipe = "||" in converted
            status = "[FAIL]" if (has_ternary or has_pipe) else "[OK]"
            if has_ternary or has_pipe:
                logger.info(f"  {status} {fn}: still has {'?' if has_ternary else '||'} → {converted[:80]}")
            else:
                logger.info(f"  {status} {fn}: OK")


if __name__ == "__main__":
    main()
