#!/usr/bin/env bash
# ==============================================================================
# Cattle Global 每日备份脚本（审计 R10 / P1）
# ------------------------------------------------------------------------------
# 行为：
#   1. 备份 data/cattle_global/ 下全部 *.db 到 data/backups/cattle_global/daily/<date>/
#   2. 备份 data/app/global_psd.db
#   3. 使用 sqlite3 VACUUM INTO 在线备份（一致性快照，不打断读写）
#   4. 保留最近 7 天，自动轮转删除更早备份
#
# 用法：
#   bash scripts/backup_cattle_global.sh
#   # cron: 0 2 * * * cd /path/to/project && bash scripts/backup_cattle_global.sh
# ==============================================================================
set -euo pipefail

# 项目根目录（脚本位于 <root>/scripts/）
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

SRC_DIR="$PROJECT_ROOT/data/cattle_global"
SRC_EXTRA_DB="$PROJECT_ROOT/data/app/global_psd.db"
BACKUP_ROOT="$PROJECT_ROOT/data/backups/cattle_global/daily"
DATE="$(date +%Y%m%d_%H%M%S)"
BACKUP_DIR="$BACKUP_ROOT/$DATE"
KEEP_DAYS=7

if [ ! -d "$SRC_DIR" ]; then
  echo "ERROR: source dir not found: $SRC_DIR" >&2
  exit 1
fi

mkdir -p "$BACKUP_DIR"

# 需要备份的 DB 列表（仅 .db，排除 -wal / -shm）
DBS=()
for f in "$SRC_DIR"/*.db; do
  [ -f "$f" ] && DBS+=("$f")
done
[ -f "$SRC_EXTRA_DB" ] && DBS+=("$SRC_EXTRA_DB")

if [ "${#DBS[@]}" -eq 0 ]; then
  echo "WARNING: no *.db files found under $SRC_DIR / $SRC_EXTRA_DB" >&2
  exit 0
fi

# 用 Python sqlite3 在线备份（conn.backup()，WAL 安全、一致性快照）。
# 若环境有 sqlite3 CLI 也可用，但 Python 保证可用。
backup_one_db() {
  local db="$1" dest="$2"
  python - "$db" "$dest" <<'PY'
import sqlite3, sys, os
src, dst = sys.argv[1], sys.argv[2]
s = sqlite3.connect(src)
try:
    d = sqlite3.connect(dst)
    try:
        s.backup(d)
    finally:
        d.close()
finally:
    s.close()
if not os.path.exists(dst) or os.path.getsize(dst) == 0:
    sys.exit(2)
PY
}

FAILED=0
for db in "${DBS[@]}"; do
  name="$(basename "$db" .db)"
  dest="$BACKUP_DIR/${name}_${DATE}.db"
  if backup_one_db "$db" "$dest" 2>/dev/null; then
    echo "OK: $db -> $dest ($(du -h "$dest" | cut -f1))"
  else
    echo "ERROR: backup failed for $db" >&2
    FAILED=1
  fi
done

# 校验全部备份完整性
for b in "$BACKUP_DIR"/*.db; do
  r="$(python - "$b" <<'PY' 2>/dev/null || echo corrupt
import sqlite3, sys
conn = sqlite3.connect(sys.argv[1])
try:
    print(conn.execute("PRAGMA integrity_check;").fetchone()[0])
finally:
    conn.close()
PY
)"
  if [ "$r" != "ok" ]; then
    echo "ERROR: integrity_check failed for $b: $r" >&2
    FAILED=1
  fi
done

# 保留最近 7 天，删除更早备份目录
find "$BACKUP_ROOT" -mindepth 1 -maxdepth 1 -type d -mtime "+$KEEP_DAYS" -exec rm -rf {} \;

echo "=== Backup complete: $BACKUP_DIR ==="
[ "$FAILED" -eq 0 ] || { echo "ERROR: one or more backups failed" >&2; exit 1; }
