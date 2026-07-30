#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
一次性迁移脚本：将 cattle_argentina.db 中重建好的 _v2 对比表，
按"每个数据库只存本国来源数据"的原则，拆分迁入 7 个目标国家库。

源表（在 cattle_argentina.db 中）：
  - magyp_mercosur_price_v2      (138 行, 2015-01~2026-06)  MERCOSUR 跨国对比
  - magyp_international_price_v2 (139 行, 2015-01~2026-07)  国际对比

目标（表名与列名严格遵循契约，前端将依赖这些表名）：
  - cattle_argentina.db -> magyp_mercosur_price        : period, Argentina
  - cattle_brazil.db     -> magyp_mercosur_price        : period, Brasil - SP (San Pablo), Brasil - MT (Rondonópolis), Brasil - MS (Três Lagoas)
  - cattle_uruguay.db    -> magyp_mercosur_price        : period, Uruguay
  - cattle_paraguay.db   -> magyp_mercosur_price        : period, Paraguay
  - cattle_usa.db        -> magyp_international_price   : period, EE.UU / Novillo Choice, EE.UU / Vaquillona Choice
  - cattle_canada.db     -> magyp_international_price   : period, Canadá / Novillo, Canadá / Vaquillona
  - cattle_mla.db        -> magyp_international_price   : period, Australia / Novillo (1), Australia / Novillo (2)

约定：
  - period 列：YYYY-MM 字符串，直接从 _v2 复制
  - 数值列：REAL，NULL 保留为 NULL
  - 列名逐字一致（含空格、重音 á/ô、括号、序号 (1)/(2)），不 snake_case 化
  - 参数化 SQL，避免注入
  - 不接 collector 调度，仅一次性迁移

关于 cattle_argentina.db 原有 magyp_mercosur_price（132 行旧冻结表）：
  原表名与本次目标表名冲突。为同时满足"前端依赖 magyp_mercosur_price 只含阿根廷列"
  与"旧表数据不删除（待前端验证后再清理）"两个约束，本脚本将该旧表
  RENAME 为 magyp_mercosur_price_old（数据保留，仅改名），再重建只含阿根廷列的
  magyp_mercosur_price。_v2 源表保持不动。
"""

import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DB = os.path.join(BASE, "data", "cattle_global", "cattle_argentina.db")

# (目标库文件名, 目标表名, 源 _v2 表名, 目标列名列表)
TARGETS = [
    # MERCOSUR 对比 -> magyp_mercosur_price
    ("cattle_argentina.db", "magyp_mercosur_price", "magyp_mercosur_price_v2",
     ["Argentina"]),
    ("cattle_brazil.db", "magyp_mercosur_price", "magyp_mercosur_price_v2",
     ["Brasil - SP (San Pablo)", "Brasil - MT (Rondonópolis)", "Brasil - MS (Três Lagoas)"]),
    ("cattle_uruguay.db", "magyp_mercosur_price", "magyp_mercosur_price_v2",
     ["Uruguay"]),
    ("cattle_paraguay.db", "magyp_mercosur_price", "magyp_mercosur_price_v2",
     ["Paraguay"]),
    # 国际对比 -> magyp_international_price
    ("cattle_usa.db", "magyp_international_price", "magyp_international_price_v2",
     ["EE.UU / Novillo Choice", "EE.UU / Vaquillona Choice"]),
    ("cattle_canada.db", "magyp_international_price", "magyp_international_price_v2",
     ["Canadá / Novillo", "Canadá / Vaquillona"]),
    ("cattle_mla.db", "magyp_international_price", "magyp_international_price_v2",
     ["Australia / Novillo (1)", "Australia / Novillo (2)"]),
]

# Argentina 库里需要保留的旧表（改名而非删除）
ARG_OLD_TABLE = "magyp_mercosur_price"
ARG_OLD_BACKUP = "magyp_mercosur_price_old"


def q(ident: str) -> str:
    """用双引号安全引用 SQLite 标识符（表名/列名）。"""
    return '"' + ident.replace('"', '""') + '"'


def migrate_one(src_con, tgt_db_path, tgt_table, src_table, cols):
    # 读取源数据
    src_cur = src_con.cursor()
    select_cols = ["period"] + list(cols)
    select_sql = "SELECT " + ", ".join(q(c) for c in select_cols) + \
                 " FROM " + q(src_table) + " ORDER BY period"
    src_cur.execute(select_sql)
    rows = src_cur.fetchall()

    # 打开目标库（如不存在则创建）
    tgt_con = sqlite3.connect(tgt_db_path)
    tgt_cur = tgt_con.cursor()

    # Argentina 库特殊处理：旧 magyp_mercosur_price 改名备份，避免数据丢失
    if os.path.basename(tgt_db_path) == "cattle_argentina.db" and tgt_table == ARG_OLD_TABLE:
        tgt_cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        existing = {r[0] for r in tgt_cur.fetchall()}
        if ARG_OLD_TABLE in existing and ARG_OLD_BACKUP not in existing:
            # 把 132 行旧冻结表改名为 _old 备份
            tgt_cur.execute(f"ALTER TABLE {q(ARG_OLD_TABLE)} RENAME TO {q(ARG_OLD_BACKUP)}")
            tgt_con.commit()
            print(f"  [backup] {ARG_OLD_TABLE} -> {ARG_OLD_BACKUP} (old 132-row frozen table preserved)")

    # 按约束 4：同名表 DROP 后重建，得到干净的只含本国列的单表
    tgt_cur.execute(f"DROP TABLE IF EXISTS {q(tgt_table)}")
    col_defs = ", ".join(q(c) + " REAL" for c in cols)
    create_sql = f"CREATE TABLE {q(tgt_table)} (period TEXT, {col_defs})"
    tgt_cur.execute(create_sql)

    # 参数化批量插入
    placeholders = ", ".join("?" for _ in select_cols)
    insert_sql = "INSERT INTO " + q(tgt_table) + " (" + ", ".join(q(c) for c in select_cols) + \
                 ") VALUES (" + placeholders + ")"
    tgt_cur.executemany(insert_sql, rows)
    tgt_con.commit()

    # 行数 & 列名校验
    tgt_cur.execute(f"SELECT COUNT(*) FROM {q(tgt_table)}")
    n = tgt_cur.fetchone()[0]
    tgt_cur.execute(f"PRAGMA table_info({q(tgt_table)})")
    actual_cols = [r[1] for r in tgt_cur.fetchall()]
    tgt_con.close()
    return n, actual_cols, rows


def verify(tgt_db_path, tgt_table, expected_cols):
    con = sqlite3.connect(tgt_db_path)
    cur = con.cursor()
    cur.execute(f"PRAGMA table_info({q(tgt_table)})")
    actual_cols = [r[1] for r in cur.fetchall()]
    col_ok = actual_cols == ["period"] + list(expected_cols)

    cur.execute(f"SELECT COUNT(*) FROM {q(tgt_table)}")
    n = cur.fetchone()[0]

    # 非 NULL 计数
    non_null = {}
    for c in expected_cols:
        cur.execute(f"SELECT COUNT({q(c)}) FROM {q(tgt_table)}")  # COUNT(col) 忽略 NULL
        non_null[c] = cur.fetchone()[0]

    # 样例行：2015-01 与最新月
    samples = {}
    for label, order in (("first", "ASC"), ("last", "DESC")):
        cur.execute(f"SELECT period, {', '.join(q(c) for c in expected_cols)} "
                    f"FROM {q(tgt_table)} ORDER BY period {order} LIMIT 1")
        r = cur.fetchone()
        samples[label] = r

    con.close()
    return {"cols_ok": col_ok, "actual_cols": actual_cols, "rows": n,
            "non_null": non_null, "samples": samples}


def main():
    assert os.path.exists(SRC_DB), f"源库不存在: {SRC_DB}"
    src_con = sqlite3.connect(SRC_DB)
    print(f"源库: {SRC_DB}\n")

    report = []
    for db, table, src, cols in TARGETS:
        tgt_path = os.path.join(BASE, "data", "cattle_global", db)
        print(f"==> 目标库 {db} / 表 {table}")
        n, actual_cols, _ = migrate_one(src_con, tgt_path, table, src, cols)
        v = verify(tgt_path, table, cols)
        print(f"    行数={n}  列名逐字一致={v['cols_ok']}")
        if not v["cols_ok"]:
            print(f"    !! 列名偏差! 实际={actual_cols}")
        # 非 NULL 计数
        print("    非NULL: " + ", ".join(f"{k}={val}" for k, val in v["non_null"].items()))
        print(f"    样例行 first={v['samples']['first']}")
        print(f"    样例行 last ={v['samples']['last']}")
        report.append((db, table, n, v))

    src_con.close()
    print("\n==== 列名偏差汇总 ====")
    any_dev = False
    for db, table, n, v in report:
        status = "OK" if v["cols_ok"] else "MISMATCH"
        if not v["cols_ok"]:
            any_dev = True
        print(f"  {db}/{table}: {status}")
    print("无列名偏差" if not any_dev else "发现列名偏差，需修正!")
    print("\n完成。")


if __name__ == "__main__":
    main()
