"""单表单一数据源铁律的回归防护网（source-isolation guard）。

本文件把工程铁律「cattle_global 的多源表必须单表单一数据源」固化为可自动执行的
回归测试，防止被改回整表 `DELETE FROM <多源表>` 或漏写 source 作用域：

  * 断言 A（schema 校验，单元层，只读 PRAGMA）：8 张多源表都必须带 `source` 列，
    且唯一约束（含 SQLite 自动生成的 `sqlite_autoindex_*`）必须包含 `source` 列。
  * 断言 B（写入逻辑静态 AST 扫描，零库依赖）：扫描 crawler 下所有 .py，禁止任何
    针对多源表的「未限定 source 的 DELETE」（即提及多源表名但不含 `WHERE source=...`）。

CI 集成说明
-----------
* 本测试并入**独立 CI job `isolation-guard`**，并设为仓库的 **required check**；
  该 job 失败将**阻断合并**（status check 不通过）。
* 断言 B 的 AST 扫描**可前置到 pre-commit**：仅针对本次改动文件运行同一扫描逻辑，
  在本地提交前即拦截「整表 DELETE / 漏写 source」的回归。

表与数据源（2026-08-27 政策收紧）
------------------------------
* 原 FAOSTAT 3 国 QCL 替代表（korea_*/mexico_*/paraguay_*，原含 south_africa 现已整体下线）
  已**整体删除**：faostat_adapter.sync_faostat_cattle 等 QCL 写入机制全部移除，
  3 国数据只来自各自真实源（KREI/SENASICA/SENACSA）。
  因此当前**不存在**由 FAOSTAT 承载的多源表，MULTI_SOURCE_TABLES 置空。
* 若未来引入新的多源表（跨数据源共写一张表），应重新登记到 MULTI_SOURCE_TABLES
  并满足三卡口（source 列 / 复合 UNIQUE 含 source / 无 NULL）。
"""

from __future__ import annotations

import ast
import os
import pathlib
import sqlite3
import warnings

import pytest

try:  # 复用既有隔离测试中的 PRAGMA 辅助函数（单一事实来源，避免逻辑漂移）
    from test_faostat_source_isolation import (
        _source_cols,
        _unique_includes_source,
    )
except ImportError:  # 兜底：把同目录加入 sys.path 再试一次
    import sys

    _HERE = pathlib.Path(__file__).resolve().parent
    if str(_HERE) not in sys.path:
        sys.path.insert(0, str(_HERE))
    from test_faostat_source_isolation import (  # noqa: F811
        _source_cols,
        _unique_includes_source,
    )


# --------------------------------------------------------------------------- #
# 配置常量
# --------------------------------------------------------------------------- #
# 2026-08-27：FAOSTAT 4 国 QCL 替代表已删除，当前无 FAOSTAT 承载的多源表。
# 若未来引入新的多源表，在此登记（source 列 / 复合 UNIQUE 含 source / 无 NULL）。
MULTI_SOURCE_TABLES = ()

# 表名前缀 → .db 文件名（按国家前缀推断）
DB_FILES = {
    "korea": "cattle_korea.db",
    "mexico": "cattle_mexico.db",
    "paraguay": "cattle_paraguay.db",
}

# 环境变量名：可用于覆盖 data 根目录（绝对路径或相对仓库根的路径）
DATA_ROOT_ENV = "CATTLE_DATA_ROOT"
# 默认 data 根目录（相对仓库根）：cattle_global 多源表实际位于 data/cattle_global/。
# （此前误写为 backend/data，导致断言 A 永远找不到 db 而 skip，失去真实保护。）
DEFAULT_DATA_ROOT = "data/cattle_global"


# --------------------------------------------------------------------------- #
# 路径解析辅助
# --------------------------------------------------------------------------- #
def _repo_root() -> pathlib.Path:
    """从本文件向上查找包含 backend/ 的目录作为仓库根。

    兼容从仓库内任意 cwd 运行（pytest 默认以仓库根为 rootdir）。
    """
    here = pathlib.Path(__file__).resolve()
    for parent in (here, *here.parents):
        if (parent / "backend").is_dir():
            return parent
    return pathlib.Path.cwd()


def _data_root() -> pathlib.Path:
    """解析 data 根目录：环境变量优先，默认 'backend/data'（相对仓库根）。"""
    raw = os.environ.get(DATA_ROOT_ENV, DEFAULT_DATA_ROOT)
    p = pathlib.Path(raw)
    if not p.is_absolute():
        p = _repo_root() / p
    return p


def _db_file_for_table(table: str) -> str:
    """按表名前缀推断其所属 .db 文件名。"""
    for prefix, db in DB_FILES.items():
        if table == prefix or table.startswith(prefix + "_"):
            return db
    raise KeyError(f"无 DB_FILES 映射：表 {table!r}")


# --------------------------------------------------------------------------- #
# 断言 A · schema 校验（单元层，只读 PRAGMA）
# --------------------------------------------------------------------------- #
def test_multi_source_tables_have_source_and_unique(conn=None, data_root=None):
    """断言 A：8 张多源表都带 `source` 列且唯一约束包含 `source`。

    * 逐表定位 backend/data/<db>；缺失则 warnings.warn 并跳过该表（整轮无表可查则 skip）。
    * data 根目录可由环境变量 CATTLE_DATA_ROOT 或参数 data_root 传入，默认 'backend/data'。
    * conn 可选注入（DI）：传入时直接复用该连接，跳过 .db 定位（用于单库/内存库测试）。
    """
    root = pathlib.Path(data_root) if data_root else _data_root()
    checked = 0

    for table in MULTI_SOURCE_TABLES:
        # —— 解析该表对应的 .db 路径 —— #
        try:
            db_rel = _db_file_for_table(table)
        except KeyError as exc:
            warnings.warn(str(exc))
            continue

        if conn is None:
            db_path = root / db_rel
            if not db_path.exists():
                warnings.warn(f"跳过 {table}: 未找到 db 文件 {db_path}")
                continue
            own_conn = sqlite3.connect(str(db_path))
        else:
            own_conn = conn

        try:
            cols = _source_cols(own_conn, table)
            assert "source" in cols, f"{table} 缺少名为 'source' 的列（隔离铁律要求）；现有列: {cols}"
            assert _unique_includes_source(own_conn, table), (
                f"{table} 的唯一约束（含自动索引）未包含 source 列，无法保证单表单一数据源"
            )
        finally:
            if conn is None:
                own_conn.close()
        checked += 1

    if checked == 0:
        pytest.skip(f"未找到任何多源表 .db（data 根目录={root}），schema 断言暂跳过")


# --------------------------------------------------------------------------- #
# 断言 B · 写入逻辑静态 AST 扫描（零库依赖）
# --------------------------------------------------------------------------- #
def _call_name(func) -> str | None:
    """提取调用表达式的函数名（支持 func() 与 obj.method()）。"""
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


class _DeleteVisitor(ast.NodeVisitor):
    """收集源码中与 DELETE 相关的候选片段（行号 + 文本）。

    收集三类节点：
      1. 字面量字符串中含 'DELETE FROM' 的 ast.Constant（含 f-string 的 SQL 片段）；
      2. ast.Delete（Python `del` 语句，源码片段作辅助检查）；
      3. 调用名含 'delete' 的 ast.Call（其源码片段可能内嵌 SQL）。
    文档字符串（模块/函数/类首行 str 常量）被排除，避免文档示例误报。
    """

    def __init__(self, source: str):
        self.source = source
        self.candidates: list[tuple[int, str]] = []
        self._docstring_lines: set[int] = set()

    # —— 文档字符串排除 —— #
    def visit_Module(self, node):
        self._mark_docstring(node.body)
        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        self._mark_docstring(node.body)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node):
        self._mark_docstring(node.body)
        self.generic_visit(node)

    def visit_ClassDef(self, node):
        self._mark_docstring(node.body)
        self.generic_visit(node)

    def _mark_docstring(self, body):
        if (
            body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            self._docstring_lines.add(body[0].value.lineno)

    # —— 字符串字面量 —— #
    def visit_Constant(self, node):
        if isinstance(node.value, str):
            if node.lineno not in self._docstring_lines and "DELETE FROM" in node.value.upper():
                self.candidates.append((node.lineno, node.value))
        self.generic_visit(node)

    # —— Python del 语句 —— #
    def visit_Delete(self, node):
        seg = ast.get_source_segment(self.source, node)
        if seg:
            self.candidates.append((node.lineno, seg))
        self.generic_visit(node)

    # —— 调用名含 delete —— #
    def visit_Call(self, node):
        name = _call_name(node.func)
        if name and "delete" in name.lower():
            seg = ast.get_source_segment(self.source, node)
            if seg:
                self.candidates.append((node.lineno, seg))
        self.generic_visit(node)


def _is_unscoped_delete(text: str, table: str) -> bool:
    """判断一段文本是否为「针对多源表且未限定 source 的 DELETE」。

    违规条件（同时满足）：
      * 文本包含 'DELETE FROM' 且以 DELETE FROM 起始（过滤日志/散文等非 SQL 提及）；
      * 文本提及该多源表名（大小写不敏感）；
      * 文本不含 'WHERE source='（大小写不敏感；'source=?' 参数化形式亦视为已限定）。
    """
    t = text.strip()
    if "DELETE FROM" not in t.upper():
        return False
    if not t.upper().startswith("DELETE FROM"):
        return False
    if table not in t.lower():
        return False
    if "where source" in t.lower():
        return False
    return True


def test_no_unscoped_delete_on_multi_source_tables():
    """断言 B：扫描 crawler 下所有 .py，禁止多源表出现未限定 source 的 DELETE。

    通过示例（不应触发）：
      * base_collector._clean_source_table：``DELETE FROM "<表>" WHERE source = ?``
    （注：faostat_adapter.sync_faostat_cattle 已于 2026-08-27 移除，不再作为示例。）
    回归示例（必须触发）：
      * ``DELETE FROM korea_inventory``（整表 DELETE）
      * ``DELETE FROM mexico_slaughter WHERE id = ?``（按 id 限定而非 source）

    扫描路径基于仓库根；backend/src 不存在则 skip（零库依赖）。
    """
    crawler_root = _repo_root() / "backend" / "src" / "apps" / "crawler"
    if not crawler_root.is_dir():
        pytest.skip(f"跳过 AST 扫描：未找到 {crawler_root}")

    violations: list[str] = []
    unparsable: list[str] = []
    for py_file in sorted(crawler_root.rglob("*.py")):
        try:
            # 用 utf-8-sig 而非 utf-8：带 UTF-8 BOM 的文件在 utf-8 下会让
            # ast.parse 抛 "invalid non-printable character U+FEFF"，
            # 若此时只是 warn+continue，**本门禁的覆盖率就会被文件编码悄悄削弱**
            # （2026-09-24 实测：crawler 下 311 个 .py 有 49 个带 BOM，覆盖仅 84%）。
            # 已在同一批次清掉全部 BOM；此处保留 utf-8-sig 作为防御性写法。
            source = py_file.read_text(encoding="utf-8-sig")
            tree = ast.parse(source)
        except (SyntaxError, UnicodeDecodeError) as exc:
            # ⚠️ 不允许静默跳过：漏检必须显式失败，否则「绿灯」的含义会随编码漂移。
            unparsable.append(f"{py_file.relative_to(crawler_root)}: {exc}")
            continue

        visitor = _DeleteVisitor(source)
        visitor.visit(tree)

        for lineno, text in visitor.candidates:
            for table in MULTI_SOURCE_TABLES:
                if _is_unscoped_delete(text, table):
                    violations.append(f"{py_file}:{lineno} 多源表 {table} 的 DELETE 未限定 source")

    assert not unparsable, "以下文件无法 AST 解析，门禁覆盖被削弱——请修掉编码/语法问题，不要靠跳过绕过：\n" + "\n".join(
        f"  {x}" for x in unparsable
    )

    if violations:
        raise AssertionError("发现未限定 source 的 DELETE（违反单表单一数据源铁律）：\n" + "\n".join(violations))
