"""cattle_global 全流程完整审计脚本"""
import sqlite3
import glob
import os
import sys

DATA_DIR = os.path.dirname(os.path.abspath(__file__))

def main():
    print("=" * 80)
    print("cattle_global 全流程完整审计")
    print("=" * 80)

    dbs = [f for f in sorted(glob.glob(os.path.join(DATA_DIR, "*.db")))
           if ".bak" not in f]

    issues = []

    # 1. 源DB 数据完整性
    print("\n### 1. 源DB 数据完整性\n")
    total_rows_all = 0
    for db_path in dbs:
        db = os.path.basename(db_path)
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()]

        db_rows = 0
        empty_tables = []
        fs_count = 0
        for t in tables:
            if t == "fetch_state":
                fs_count = cur.execute(f"SELECT COUNT(*) FROM [{t}]").fetchone()[0]
                continue
            cnt = cur.execute(f"SELECT COUNT(*) FROM [{t}]").fetchone()[0]
            db_rows += cnt
            if cnt == 0:
                empty_tables.append(t)

        total_rows_all += db_rows

        incomplete = 0
        if fs_count > 0:
            incomplete = cur.execute(
                "SELECT COUNT(*) FROM fetch_state WHERE completed=0"
            ).fetchone()[0]

        status = "OK"
        if empty_tables:
            status = f"WARN: {len(empty_tables)} empty tables"
            issues.append(f"{db}: empty tables: {empty_tables}")
        if incomplete > 0:
            status = f"WARN: {incomplete} incomplete fetch_state"
            issues.append(f"{db}: {incomplete} incomplete fetch_state records")

        print(f"  {db:40s} | {len(tables):3d} tables | {db_rows:>10,} rows | fs={fs_count:4d} (incomplete={incomplete}) | {status}")
        conn.close()

    print(f"\n  TOTAL: {total_rows_all:,} rows across {len(dbs)} DBs")

    # 2. 备份文件
    print("\n### 2. 备份文件检查\n")
    bak_files = glob.glob(os.path.join(DATA_DIR, "*.bak*"))
    for f in bak_files:
        size = os.path.getsize(f)
        print(f"  {os.path.basename(f)}: {size/1024:.0f} KB")
    if not bak_files:
        print("  No backup files found")

    # 3. 残留 col_X 列
    print("\n### 3. 残留 col_X 列检查\n")
    found_col_x = False
    for db_path in dbs:
        db = os.path.basename(db_path)
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()]
        for t in tables:
            if t == "fetch_state":
                continue
            cols = [r[1] for r in cur.execute(f"PRAGMA table_info([{t}])").fetchall()]
            col_x = [c for c in cols if c.startswith("col_")]
            if col_x:
                found_col_x = True
                total = cur.execute(f"SELECT COUNT(*) FROM [{t}]").fetchone()[0]
                non_null_cols = []
                for c in col_x:
                    nn = cur.execute(
                        f'SELECT COUNT(*) FROM [{t}] WHERE [{c}] IS NOT NULL AND [{c}] != ""'
                    ).fetchone()[0]
                    if nn > 0:
                        non_null_cols.append(f"{c}({nn}/{total})")
                if non_null_cols:
                    print(f"  {db} -> {t}: {len(col_x)} col_X, non-null: {non_null_cols}")
                    issues.append(f"{db}.{t}: col_X with non-null data: {non_null_cols}")
                else:
                    print(f"  {db} -> {t}: {len(col_x)} col_X (all NULL)")
                    issues.append(f"{db}.{t}: {len(col_x)} all-NULL col_X columns")
        conn.close()
    if not found_col_x:
        print("  No col_X columns found in any table")

    # 4. fetch_state completed=1 but row_count=0
    print("\n### 4. fetch_state 异常记录 (completed=1 but row_count=0)\n")
    found_bad_fs = False
    for db_path in dbs:
        db = os.path.basename(db_path)
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()]
        if "fetch_state" not in tables:
            conn.close()
            continue

        # fetch_state schema varies by DB (MLA uses different columns)
        try:
            fs_records = cur.execute(
                "SELECT dataset, slice_key, completed, row_count FROM fetch_state WHERE completed=1 AND (row_count=0 OR row_count IS NULL)"
            ).fetchall()
            if fs_records:
                found_bad_fs = True
                for ds, sk, comp, rc in fs_records[:10]:
                    print(f"  {db}: {ds}/{sk} completed=1 but row_count={rc}")
                    issues.append(f"{db}: fetch_state {ds}/{sk} completed=1 row_count=0")
        except sqlite3.OperationalError:
            pass  # Different schema (e.g., MLA)
        conn.close()
    if not found_bad_fs:
        print("  No abnormal fetch_state records found")

    # 5. 重复行 (row_hash)
    print("\n### 5. 重复行检查 (row_hash)\n")
    found_dups = False
    for db_path in dbs:
        db = os.path.basename(db_path)
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()]
        for t in tables:
            if t in ("fetch_state", "sqlite_sequence"):
                continue
            cols = [r[1] for r in cur.execute(f"PRAGMA table_info([{t}])").fetchall()]
            if "row_hash" in cols:
                total = cur.execute(f"SELECT COUNT(*) FROM [{t}]").fetchone()[0]
                distinct = cur.execute(f"SELECT COUNT(DISTINCT row_hash) FROM [{t}]").fetchone()[0]
                if total > distinct:
                    found_dups = True
                    dups = total - distinct
                    print(f"  {db}.{t}: {dups} duplicate row_hash ({total} total, {distinct} distinct)")
                    issues.append(f"{db}.{t}: {dups} duplicate row_hash")
        conn.close()
    if not found_dups:
        print("  No duplicate row_hash found")

    # 6. 负数值检查
    print("\n### 6. 异常值检查 (负数)\n")
    found_neg = False
    for db_path in dbs:
        db = os.path.basename(db_path)
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()]
        for t in tables:
            if t in ("fetch_state", "sqlite_sequence"):
                continue
            cols = [(r[1], r[2]) for r in cur.execute(f"PRAGMA table_info([{t}])").fetchall()]
            for col_name, col_type in cols:
                if col_name in ("id", "year", "month", "day"):
                    continue
                if any(k in col_name.lower() for k in
                       ["amount", "value", "price", "weight", "qty", "count", "head", "usd", "brl"]):
                    try:
                        neg = cur.execute(
                            f"SELECT COUNT(*) FROM [{t}] WHERE [{col_name}] < 0"
                        ).fetchone()[0]
                        if neg > 0:
                            found_neg = True
                            print(f"  {db}.{t}.{col_name}: {neg} negative values")
                            issues.append(f"{db}.{t}.{col_name}: {neg} negative values")
                    except Exception:
                        pass
        conn.close()
    if not found_neg:
        print("  No negative values found")

    # 7. 编码问题 (\ufffd)
    print("\n### 7. 编码问题检查 (U+FFFD 替换字符)\n")
    found_encoding = False
    for db_path in dbs:
        db = os.path.basename(db_path)
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()]
        for t in tables:
            if t in ("fetch_state", "sqlite_sequence"):
                continue
            cols = [r[1] for r in cur.execute(f"PRAGMA table_info([{t}])").fetchall()]
            text_cols = [c for c in cols if c not in ("id", "row_hash")]
            for c in text_cols:
                try:
                    cnt = cur.execute(
                        f'SELECT COUNT(*) FROM [{t}] WHERE CAST([{c}] AS TEXT) LIKE "%\ufffd%"'
                    ).fetchone()[0]
                    if cnt > 0:
                        found_encoding = True
                        print(f"  {db}.{t}.{c}: {cnt} rows with replacement char")
                        issues.append(f"{db}.{t}.{c}: {cnt} rows with U+FFFD")
                except Exception:
                    pass
        conn.close()
    if not found_encoding:
        print("  No encoding issues found")

    # 汇总
    print(f"\n\n{'='*80}")
    print(f"### 汇总: 发现 {len(issues)} 个问题")
    print(f"{'='*80}")
    for i, issue in enumerate(issues, 1):
        print(f"  {i}. {issue}")


if __name__ == "__main__":
    main()
