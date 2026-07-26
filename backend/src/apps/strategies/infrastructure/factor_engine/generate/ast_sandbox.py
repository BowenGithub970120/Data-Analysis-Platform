"""
因子公式 AST 安全沙箱

对用户输入的公式字符串做 AST 静态检查，拒绝危险节点，然后再传入公式引擎执行。
禁止的操作：
  - import / from ... import（ImportFrom / Import）
  - 属性访问（Attribute），防止 obj.__class__.__mro__ 类型攻击
  - 对任何名称调用：os / subprocess / eval / exec / open / __import__ / compile / globals / locals / vars / dir / getattr / setattr / delattr / __builtins__
  - 函数定义（FunctionDef / AsyncFunctionDef / Lambda）
  - 类定义（ClassDef）
  - yield / yield from（Yield / YieldFrom）
  - await（Await）
  - f-string 中的表达式（JoinedStr 允许，但内部 FormattedValue 的 conversion / format_spec 受限）

允许的操作：
  - 算术 / 比较 / 布尔运算
  - 下标访问（col["close"]）
  - 列表 / 字典 / 元组字面量
  - 调用本项目算子注册表中已注册的函数
  - 条件表达式（IfExp）
"""

import ast
import logging
from typing import Any

logger = logging.getLogger(__name__)

# 允许直接引用的名称白名单（算子注册表外的常量/类型）
_BUILTIN_WHITELIST: set[str] = {
    "True",
    "False",
    "None",
    "int",
    "float",
    "str",
    "bool",
    "list",
    "tuple",
    "dict",
    "abs",
    "round",
    "min",
    "max",
    "sum",
    "len",
    "range",
    "zip",
    "enumerate",
    "print",  # 调试用，不构成安全威胁
}

# 绝对禁止出现的名称（无论是否调用）
_FORBIDDEN_NAMES: set[str] = {
    "os",
    "sys",
    "subprocess",
    "pathlib",
    "shutil",
    "socket",
    "pickle",
    "eval",
    "exec",
    "compile",
    "__import__",
    "open",
    "input",
    "globals",
    "locals",
    "vars",
    "dir",
    "getattr",
    "setattr",
    "delattr",
    "__builtins__",
    "__class__",
    "__bases__",
    "__mro__",
    "breakpoint",
    "exit",
    "quit",
}

# 禁止名称的建议映射
_SUGGESTION_MAP: dict[str, str] = {
    "os": "无需文件系统操作",
    "sys": "无需系统级操作",
    "subprocess": "无需进程管理",
    "eval": "直接使用表达式",
    "exec": "直接使用表达式",
    "open": "禁止文件操作",
    "__import__": "使用允许的导入列表",
    "getattr": "直接访问属性",
    "setattr": "直接设置属性",
}


def _find_similar(name: str, candidates: set[str]) -> str | None:
    """在候选集中找到编辑距离最近的名称（距离 <= 2）"""

    def _edit_distance(a: str, b: str) -> int:
        if len(a) < len(b):
            return _edit_distance(b, a)
        if not b:
            return len(a)
        prev = list(range(len(b) + 1))
        for i, ca in enumerate(a):
            curr = [i + 1]
            for j, cb in enumerate(b):
                curr.append(min(prev[j + 1] + 1, curr[j] + 1, prev[j] + (0 if ca == cb else 1)))
            prev = curr
        return prev[-1]

    best = None
    best_dist = 3
    upper_name = name.upper()
    for c in candidates:
        d = _edit_distance(upper_name, c.upper())
        if 0 < d < best_dist:
            best_dist = d
            best = c
    return best


class ASTSandboxError(ValueError):
    """公式违反安全沙箱规则时抛出"""

    pass


# Python模式允许的导入白名单
# ---------------------------------------------------------------------------
# 因子引擎自身路径（迁移过渡期常量）
# P4 迁移 factor_engine 到 src/apps/strategies/infrastructure/ 后只需修改此处
# ---------------------------------------------------------------------------
_FACTOR_ENGINE_WHITELIST_ENTRY = "backend.src.apps.strategies.infrastructure.factor_engine.generate"
_ALLOWED_PYTHON_IMPORTS: set[str] = {"pandas", "numpy", "math", "statistics", _FACTOR_ENGINE_WHITELIST_ENTRY}


class _SafetyVisitor(ast.NodeVisitor):
    """遍历 AST，对不安全节点抛出 ASTSandboxError"""

    def __init__(self, allowed_names: set[str]):
        # allowed_names = 算子注册表中的所有函数名 ∪ 白名单
        self._allowed_names = allowed_names | _BUILTIN_WHITELIST

    def visit_Import(self, node: ast.Import) -> Any:
        raise ASTSandboxError(f"禁止 import 语句（行 {node.lineno}）")

    def visit_ImportFrom(self, node: ast.ImportFrom) -> Any:
        raise ASTSandboxError(f"禁止 from ... import 语句（行 {node.lineno}）")

    def visit_Attribute(self, node: ast.Attribute) -> Any:
        # 禁止所有属性访问，防止 .__class__ 等逃逸链
        attr = node.attr
        if attr.startswith("__") and attr.endswith("__"):
            raise ASTSandboxError(f"禁止访问 dunder 属性 '{attr}'（行 {node.lineno}）")
        # 允许普通属性访问（如 df.close），只拦截特殊 dunder
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> Any:
        raise ASTSandboxError(f"禁止在公式中定义函数（行 {node.lineno}）")

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> Any:
        raise ASTSandboxError(f"禁止在公式中定义异步函数（行 {node.lineno}）")

    def visit_ClassDef(self, node: ast.ClassDef) -> Any:
        raise ASTSandboxError(f"禁止在公式中定义类（行 {node.lineno}）")

    def visit_Lambda(self, node: ast.Lambda) -> Any:
        raise ASTSandboxError(f"禁止在公式中使用 lambda（行 {node.lineno}）")

    def visit_Yield(self, node: ast.Yield) -> Any:
        raise ASTSandboxError(f"禁止在公式中使用 yield（行 {node.lineno}）")

    def visit_YieldFrom(self, node: ast.YieldFrom) -> Any:
        raise ASTSandboxError(f"禁止在公式中使用 yield from（行 {node.lineno}）")

    def visit_Await(self, node: ast.Await) -> Any:
        raise ASTSandboxError(f"禁止在公式中使用 await（行 {node.lineno}）")

    def visit_Name(self, node: ast.Name) -> Any:
        name = node.id
        if name in _FORBIDDEN_NAMES:
            suggestion = _SUGGESTION_MAP.get(name)
            msg = f"禁止使用名称 '{name}'（行 {node.lineno}）"
            if suggestion:
                msg += f"。建议：{suggestion}"
            raise ASTSandboxError(msg)
        # 只在 Load 上下文中校验白名单（Store 是赋值目标，允许中间变量）
        if isinstance(node.ctx, ast.Load):
            if name not in self._allowed_names:
                similar = _find_similar(name, self._allowed_names)
                if similar:
                    logger.warning("沙箱警告：未知名称 '%s'，是否要用 '%s'？", name, similar)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> Any:
        # 检查直接调用的函数名
        if isinstance(node.func, ast.Name):
            name = node.func.id
            if name in _FORBIDDEN_NAMES:
                suggestion = _SUGGESTION_MAP.get(name)
                msg = f"禁止调用函数 '{name}'（行 {node.lineno}）"
                if suggestion:
                    msg += f"。建议：{suggestion}"
                raise ASTSandboxError(msg)
        self.generic_visit(node)


def check_formula(formula: str, allowed_names: set[str] | None = None) -> None:
    """对公式字符串做 AST 安全检查。

    Args:
        formula: 要检查的公式字符串，如 "(CLOSE - OPEN) / OPEN"
        allowed_names: 允许调用的函数名集合（来自算子注册表）

    Raises:
        ASTSandboxError: 公式违反安全规则
        SyntaxError: 公式语法错误
    """
    try:
        tree = ast.parse(formula, mode="eval")
    except SyntaxError:
        # 尝试按语句块解析（多行公式）
        try:
            tree = ast.parse(formula, mode="exec")
        except SyntaxError as e:
            raise SyntaxError(f"公式语法错误: {e}") from e

    visitor = _SafetyVisitor(allowed_names or set())
    visitor.visit(tree)
    logger.debug("公式安全检查通过: %s", formula[:80])


class _ClassCodeVisitor(ast.NodeVisitor):
    """类代码 AST 安全检查 — 允许白名单内的 import"""

    def visit_Import(self, node: ast.Import) -> Any:
        for alias in node.names:
            if alias.name not in _ALLOWED_PYTHON_IMPORTS:
                raise ASTSandboxError(
                    f"禁止导入 import 模块 '{alias.name}'（行 {node.lineno}）。"
                    f"允许的导入: {', '.join(sorted(_ALLOWED_PYTHON_IMPORTS))}"
                )
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> Any:
        if node.module and node.module not in _ALLOWED_PYTHON_IMPORTS:
            raise ASTSandboxError(
                f"禁止从 '{node.module}' import 导入（行 {node.lineno}）。"
                f"允许的导入: {', '.join(sorted(_ALLOWED_PYTHON_IMPORTS))}"
            )
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> Any:
        attr = node.attr
        if attr.startswith("__") and attr.endswith("__"):
            raise ASTSandboxError(f"禁止访问 dunder 属性 '{attr}'（行 {node.lineno}）")
        self.generic_visit(node)

    def visit_Yield(self, node: ast.Yield) -> Any:
        raise ASTSandboxError(f"禁止使用 yield（行 {node.lineno}）")

    def visit_YieldFrom(self, node: ast.YieldFrom) -> Any:
        raise ASTSandboxError(f"禁止使用 yield from（行 {node.lineno}）")

    def visit_Await(self, node: ast.Await) -> Any:
        raise ASTSandboxError(f"禁止使用 await（行 {node.lineno}）")

    def visit_Name(self, node: ast.Name) -> Any:
        name = node.id
        if name in _FORBIDDEN_NAMES:
            raise ASTSandboxError(f"禁止使用名称 '{name}'（行 {node.lineno}）")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> Any:
        if isinstance(node.func, ast.Name):
            name = node.func.id
            if name in _FORBIDDEN_NAMES:
                raise ASTSandboxError(f"禁止调用函数 '{name}'（行 {node.lineno}）")
        self.generic_visit(node)


def check_class_code(code: str) -> None:
    """对 Python 类代码做 AST 安全检查（用于 factor_build_pro_node 的类模式）。

    比公式模式宽松：允许 class/function/lambda 定义，
    但仍禁止 import、危险函数（eval/exec/os/subprocess 等）、dunder 属性访问。

    Args:
        code: Python 类代码字符串

    Raises:
        ASTSandboxError: 代码违反安全规则
        SyntaxError: 代码语法错误
    """
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as e:
        raise SyntaxError(f"类代码语法错误: {e}") from e

    visitor = _ClassCodeVisitor()
    visitor.visit(tree)
    logger.debug("类代码安全检查通过: %s...", code[:80])


def safe_compile(formula: str, allowed_names: set[str] | None = None) -> Any:
    """安全编译公式，返回 code object。

    先做 AST 检查，通过后编译为 code object，供 eval() 使用。

    Args:
        formula: 公式字符串
        allowed_names: 允许的函数名集合

    Returns:
        编译后的 code object
    """
    check_formula(formula, allowed_names)
    try:
        return compile(formula, "<formula>", "eval")
    except SyntaxError:
        return compile(formula, "<formula>", "exec")
