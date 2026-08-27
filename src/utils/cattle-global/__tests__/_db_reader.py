"""
DB row reader for gap-extractors runtime tests.

Usage (invoked from the vitest test via child_process):
    python _db_reader.py <db_path> <table> [col1,col2,...]

Emits a JSON array of row dicts (one object per table row) to stdout.
Only stdlib (sqlite3 / json) is used, so it runs with the bundled python
interpreter regardless of node_modules state.
"""

import json
import sqlite3
import sys


def main() -> None:
    if len(sys.argv) < 3:
        sys.stderr.write("usage: _db_reader.py <db_path> <table> [cols_csv]\n")
        sys.exit(2)

    db_path = sys.argv[1]
    table = sys.argv[2]
    cols = sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] else None

    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    if cols:
        sql = f"SELECT {cols} FROM {table}"
    else:
        sql = f"SELECT * FROM {table}"

    cur.execute(sql)
    rows = [dict(r) for r in cur.fetchall()]
    con.close()

    sys.stdout.write(json.dumps(rows, ensure_ascii=False))


if __name__ == "__main__":
    main()
