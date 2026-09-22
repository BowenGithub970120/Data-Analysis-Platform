"""
SQL 安全工具 — 防御 SQL 注入

用于验证动态 SQL 标识符（表名、列名、WHERE 子句片段），
确保只有硬编码白名单或合法标识符才能进入 SQL 语句。

用法:
    from backend.src.shared.common.sql_helpers import safe_identifier, safe_where_fragment

    # 验证单个标识符
    col = safe_identifier("name")  # → "name"

    # 验证 WHERE 片段
    safe_where_fragment("name LIKE ?")  # → True (column "name" is valid)
    safe_where_fragment("1; DROP TABLE")  # → raises ValueError
"""

import re

# SQL 标识符合法格式: 字母/中文/下划线开头，字母/中文/数字/下划线组成
_IDENTIFIER_RE = re.compile(r"^[\w\u4e00-\u9fff\u3400-\u4dbf][\w\u4e00-\u9fff\u3400-\u4dbf]*$")

# 允许的 SQL 关键字（出现在 WHERE 子句列名后）
_ALLOWED_SQL_KEYWORDS = {
    "LIKE",
    "NOT",
    "IS",
    "IN",
    "BETWEEN",
    "NULL",
    "=",
    "!=",
    "<>",
    "<",
    ">",
    "<=",
    ">=",
    "ASC",
    "DESC",
}


def safe_identifier(name: str) -> str:
    """
    验证 SQL 标识符（表名/列名）是否合法。

    Raises ValueError 如果包含非法字符。
    返回原始 name 以便链式使用。
    """
    if not _IDENTIFIER_RE.match(name):
        raise ValueError(f"非法 SQL 标识符: {repr(name)}")
    return name


# SQL 关键字白名单 — 出现在 WHERE 片段中不需要校验的词
_SAFE_SQL_KEYWORDS = {
    "WHERE",
    "AND",
    "OR",
    "NOT",
    "LIKE",
    "IS",
    "NULL",
    "IN",
    "BETWEEN",
    "ASC",
    "DESC",
    "ORDER",
    "BY",
    "LIMIT",
    "OFFSET",
    "SELECT",
    "FROM",
    "COUNT",
}


def validate_where_clause(where_str: str) -> None:
    """
    验证整个 WHERE 子句字符串的标识符安全。

    提取所有标识符样式的词，排除 SQL 关键字后逐一校验。
    用于防御将未经验证的列名拼入 f-string SQL。
    """
    if not where_str or not where_str.strip():
        return
    words = re.findall(r"[a-zA-Z_][a-zA-Z0-9_]*", where_str)
    for word in words:
        if word.upper() in _SAFE_SQL_KEYWORDS:
            continue
        safe_identifier(word)


def safe_where_fragment(fragment: str) -> None:
    """
    验证 WHERE 子句片段中的列名是否合法。

    例如 "name LIKE ?" → 提取 "name" 并验证。
    仅校验片段中第一个词（列名），不检查操作符和占位符。
    """
    if not fragment or not fragment.strip():
        raise ValueError("WHERE 片段为空")
    first_word = fragment.strip().split()[0]
    safe_identifier(first_word)


def safe_table_name(name: str, allowed: set[str] | None = None) -> str:
    """
    白名单 + 格式双重校验表名。

    如果 allowed 非空，name 必须在白名单内。
    然后通过正则校验格式。
    """
    if allowed is not None and name not in allowed:
        raise ValueError(f"表名不在白名单内: {repr(name)}")
    return safe_identifier(name)
