"""创建融合所需的 9 张数据库表"""

import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "database", "data", "unified.db")
SQL_FILE = os.path.join(os.path.dirname(__file__), "create_fusion_tables.sql")

db = sqlite3.connect(DB_PATH)
with open(SQL_FILE, encoding="utf-8") as f:
    sql = f.read()

# 过滤注释，按分号拆分
statements = []
for line in sql.split("\n"):
    stripped = line.strip()
    if stripped and not stripped.startswith("--"):
        statements.append(line)

clean = " ".join(statements)
for stmt in clean.split(";"):
    stmt = stmt.strip()
    if stmt:
        try:
            db.execute(stmt)
        except sqlite3.OperationalError as e:
            # 索引错误可忽略（表不存在/索引已存在）
            if "no such table" in str(e) or "already exists" in str(e):
                continue
            print(f"ERR: {e}")
            print(f"  SQL: {stmt[:100]}")

db.commit()

need = [
    "quant_workflow",
    "quant_workflow_run",
    "quant_workflow_node_output",
    "quant_experiment",
    "quant_experiment_result",
    "quant_exchange_account",
    "quant_notification_config",
    "quant_strategy_notification",
    "quant_signal_log",
]
existing = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
for t in need:
    print(f"{'[OK]' if t in existing else '[BLOCKER]'} {t}")
db.close()
