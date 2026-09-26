"""极简 migration runner（**G02 造壳** / ADR-036）。

## 它解决什么问题

架构体检第 9 条（🔴）：**214 处 `CREATE TABLE IF NOT EXISTS` 散在 94 个文件里**，
其中 `fetch_state` 被 24 个 adapter **各建一次**（products 5 处、prices 4 处、wasde_data 2 处、
operation_logs 2 处）。后果不是"代码丑"，而是：

    schema 由「谁先跑谁定」决定 → 全新部署才炸 → 没有迁移历史 → 无法回滚 → 无法回答
    「这个库现在是第几版」

把建表权收归 `migrations/` 是 10 人日 🔴 的活。**本任务（G02）只造壳**：
建目录约定 + 记账表 + runner + 测试库空跑。**业务代码一行不改，照旧 CREATE TABLE。**
所以现在这个 runner 跑起来对生产库是 **no-op**，它的价值在于让后面那 10 人日
可以「一批一个库」地迁移，中途随时停。

## 库键（db key）—— 这里必须消歧，不能只用文件名

**库键 = `data/` 下的相对路径，去掉 `.db` 后缀**：

    data/app/unified.db            → app/unified
    data/cattle_global/unified.db  → cattle_global/unified
    data/cattle_fao.db             → cattle_fao
    data/cattle_global/cattle_fao.db → cattle_global/cattle_fao

为什么不用「文件名」当键：`unified.db`、`cattle_fao.db`、`cattle_korea.db`、`cattle_mexico.db`、
`cattle_paraguay.db` **在多个子目录下同名**（`cattle_paraguay.db` 甚至有 3 份）。
这是已实证的踩坑 —— A06 恢复演练按文件名匹配备份时，出现过跨库假"缺失表"。
按路径镜像既不会撞名，也让 `migrations/` 与 `data/` 一眼对得上。

## 安全姿态（默认 no-op、写入口唯一）

- **默认 dry-run**：不传 `--apply` 只报告将要做什么，绝不写任何库。
- **绝不自动执行**：`bootstrap/` 与 `main.py` 不引用本模块（有测试锁死这点）。
  自动迁移会让「进程起来」变成「schema 被改」，而没人按过按钮。
- **迁移脚本内禁止事务控制语句**（`BEGIN/COMMIT/ROLLBACK/SAVEPOINT/PRAGMA`）：
  事务由 runner 独占，否则"DDL 成功了但记账没写"这种状态会出现。
- **已应用的迁移不可改**：记录校验和，内容一变即报错并拒绝继续（改已应用的迁移 =
  不同环境的 schema 悄悄分叉）。
- **未映射到 `data/` 的目录 = 错误**，不是警告：迁移找不到目标库时静默跳过，
  等于"以为迁移了其实没有"。
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sqlite3
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from backend.src.shared.core.paths import BACKEND_SRC_DIR, DATA_DIR

#: 迁移树根（ADR-033：目录锚点只允许来自 paths.py，不自己推算仓库根）。
MIGRATIONS_ROOT: Path = BACKEND_SRC_DIR / "db" / "migrations"

#: 数据目录下的这些子目录不参与迁移（与 scripts/backup_sqlite.py 的排除集保持一致）。
SKIP_DIR_NAMES = frozenset({"_tmp", "_backups", "backups", "cache", "training_locks", "__pycache__"})

#: 文件名约定：``NNNN_小写名.sql``。
FILENAME_RE = re.compile(r"^(?P<version>\d{4})_(?P<name>[a-z0-9][a-z0-9_]*)\.sql$")

#: 迁移脚本里禁止出现的语句（事务由 runner 独占；PRAGMA 统一是 D02 的独立任务）。
FORBIDDEN_STMT_RE = re.compile(
    r"^\s*(BEGIN|COMMIT|END\s+TRANSACTION|ROLLBACK|SAVEPOINT|RELEASE|PRAGMA)\b",
    re.IGNORECASE | re.MULTILINE,
)

#: 记账表。建在**每个库自己身上**（不是集中一个库）—— 库是独立生命周期。
ACCOUNTING_TABLE = "schema_migrations"
ACCOUNTING_COLUMNS = ("version", "name", "checksum", "applied_at", "duration_ms", "applied_by")

_ACCOUNTING_DDL = f"""
CREATE TABLE IF NOT EXISTS {ACCOUNTING_TABLE} (
    version     TEXT    PRIMARY KEY,
    name        TEXT    NOT NULL,
    checksum    TEXT    NOT NULL,
    applied_at  TEXT    NOT NULL,
    duration_ms INTEGER NOT NULL,
    applied_by  TEXT    NOT NULL DEFAULT ''
);
"""


@dataclass(frozen=True)
class Migration:
    """一个待执行（或已执行）的迁移文件。"""

    version: str
    name: str
    path: Path
    sql: str
    checksum: str

    @property
    def label(self) -> str:
        return f"{self.version}_{self.name}"


@dataclass
class DbPlan:
    """单个库的迁移计划。"""

    db_key: str
    db_path: Path
    migrations: list[Migration] = field(default_factory=list)
    applied: dict[str, str] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)
    created_at: str = ""
    duration_ms: int = 0

    @property
    def pending(self) -> list[Migration]:
        return [m for m in self.migrations if m.version not in self.applied]

    @property
    def changed_after_apply(self) -> list[Migration]:
        """已应用但内容变了 —— 这是错误状态，不是"有更新"。"""
        return [m for m in self.migrations if m.version in self.applied and self.applied[m.version] != m.checksum]

    @property
    def ok(self) -> bool:
        return not self.issues

    @property
    def db_exists(self) -> bool:
        return self.db_path.exists()


def db_key_to_path(db_key: str, data_dir: Path | None = None) -> Path:
    """库键 → 库文件路径（``app/unified`` → ``<data>/app/unified.db``）。"""
    data_dir = data_dir or DATA_DIR
    return data_dir / f"{db_key}.db"


def path_to_db_key(db_path: Path, data_dir: Path | None = None) -> str:
    """库文件路径 → 库键。"""
    data_dir = data_dir or DATA_DIR
    return db_path.relative_to(data_dir).with_suffix("").as_posix()


def checksum_of(sql: str) -> str:
    """迁移内容校验和。

    **按 LF 归一化后再算**：仓库里存的是 LF，Windows 工作区 checkout 出来是 CRLF。
    不归一化的话，一次 checkout 就会让所有已应用迁移"内容变了"，校验和机制会被当成狼来了。
    """
    normalized = sql.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:32]


def _read_sql(p: Path) -> str:
    return p.read_text(encoding="utf-8-sig")


def _is_skipped(rel_parts: tuple[str, ...]) -> bool:
    return any(part in SKIP_DIR_NAMES or part.startswith(".") for part in rel_parts)


def discover(migrations_root: Path | None = None) -> tuple[dict[str, list[Migration]], list[str]]:
    """扫描迁移树。

    Returns:
        ``({db_key: [Migration]}, issues)``。issues 是**全局**问题（文件名不合约定、
        根目录下直接放 .sql、库键撞车等）；单库问题记在 :class:`DbPlan` 上。
    """
    root = migrations_root or MIGRATIONS_ROOT
    issues: list[str] = []
    found: dict[str, list[Migration]] = {}

    if not root.exists():
        return {}, [f"迁移树不存在：{root}"]

    if any(root.glob("*.sql")):
        issues.append(f"迁移文件必须放在以库键命名的子目录下，根目录出现 .sql：{root}")

    for p in sorted(root.rglob("*.sql")):
        rel = p.relative_to(root)
        rel_parts = rel.parts[:-1]
        if _is_skipped(rel_parts):
            continue
        if not rel_parts:
            continue  # 已在上面报过
        db_key = "/".join(rel_parts)
        m = FILENAME_RE.match(p.name)
        if not m:
            issues.append(f"{rel.as_posix()}：文件名不合约定（要求 NNNN_小写名.sql，四位数字版本号）")
            continue
        try:
            sql = _read_sql(p)
        except (OSError, UnicodeDecodeError) as exc:
            issues.append(f"{rel.as_posix()}：读取失败（{exc}）")
            continue
        if not sql.strip():
            issues.append(f"{rel.as_posix()}：空文件")
            continue
        found.setdefault(db_key, []).append(
            Migration(
                version=m.group("version"),
                name=m.group("name"),
                path=p,
                sql=sql,
                checksum=checksum_of(sql),
            )
        )

    for db_key, items in found.items():
        versions: dict[str, int] = {}
        for it in items:
            versions[it.version] = versions.get(it.version, 0) + 1
        dupes = sorted(v for v, n in versions.items() if n > 1)
        if dupes:
            issues.append(f"{db_key}：版本号重复 {dupes}")
    return found, issues


def _validate_script(m: Migration) -> list[str]:
    """脚本级静态检查：拒绝事务控制语句。"""
    hit = FORBIDDEN_STMT_RE.search(m.sql)
    if hit:
        stmt = hit.group(1).upper()
        return [
            f"{m.path.name}：迁移脚本内不得出现 {stmt} —— 事务由 runner 独占，"
            "否则会出现「DDL 已生效但记账没写」的半完成状态"
        ]
    return []


def _connect_readonly(db_path: Path) -> sqlite3.Connection:
    uri = f"file:{db_path.as_posix()}?mode=ro"
    return sqlite3.connect(uri, uri=True, isolation_level=None)


def _read_applied(conn: sqlite3.Connection) -> dict[str, str]:
    has_table = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (ACCOUNTING_TABLE,)
    ).fetchone()
    if not has_table:
        return {}
    cols = {row[1] for row in conn.execute(f"PRAGMA table_info({ACCOUNTING_TABLE})")}
    missing = [c for c in ACCOUNTING_COLUMNS if c not in cols]
    if missing:
        raise RuntimeError(
            f"{ACCOUNTING_TABLE} 表已存在但缺少列 {missing} —— 同名表可能是别的东西，先人工确认再迁移（不猜）"
        )
    return {row[0]: row[1] for row in conn.execute(f"SELECT version, checksum FROM {ACCOUNTING_TABLE}")}


def plan_db(db_key: str, migrations: list[Migration], *, data_dir: Path | None = None) -> DbPlan:
    """生成单个库的计划（**只读**：库不存在或没记账表都不会创建任何东西）。"""
    db_path = db_key_to_path(db_key, data_dir)
    plan = DbPlan(db_key=db_key, db_path=db_path, migrations=sorted(migrations, key=lambda m: m.version))
    for m in plan.migrations:
        plan.issues.extend(_validate_script(m))

    if not db_path.exists():
        plan.issues.append(f"库不存在：{db_path}（迁移无处可施 —— 不自动建库）")
        return plan

    try:
        conn = _connect_readonly(db_path)
        try:
            plan.applied = _read_applied(conn)
        finally:
            conn.close()
    except (sqlite3.Error, RuntimeError) as exc:
        plan.issues.append(f"读取记账表失败：{exc}")
        return plan

    for m in plan.changed_after_apply:
        plan.issues.append(
            f"{m.label}：已应用的迁移内容被修改（校验和不一致）—— 已应用的迁移是不可变的，请新增一个迁移而不是改历史"
        )
    return plan


def _terminated(sql: str) -> str:
    """保证 SQL 以分号结尾。

    ⚠️ 不是洁癖：``executescript`` 会把整段文本喂给 SQLite 的逐句解析器，
    若最后一条语句没有分号，紧跟其后的语句会被解析成**同一条**未完成语句的一部分，
    表现为莫名其妙的 ``near "COMMIT": syntax error``（本模块踩过一次）。
    """
    stripped = sql.rstrip()
    return stripped if stripped.endswith(";") else stripped + ";"


def _apply_one(conn: sqlite3.Connection, m: Migration, applied_by: str) -> int:
    """在一个事务内执行迁移 + 写记账。返回耗时（毫秒）。

    ⚠️ 这里的写法是被 SQLite + Python 的事务语义逼出来的，别按直觉改：

    - ``isolation_level=None`` 关掉 Python 的**隐式** BEGIN（它只覆盖 DML，不覆盖 DDL）。
    - 事务由 runner 用 ``BEGIN IMMEDIATE`` 显式开启（立即拿写锁，而不是等执行到一半才发现冲突）。
    - **脚本里不带 COMMIT**，DDL 与记账 INSERT 落在同一个事务上：要么「表建好且记上账」，
      要么整体回滚 —— 不出现「DDL 生效了但没记账」这种半完成状态。
    - 记账用参数化 INSERT（不拼字符串）。
    - 失败时若事务仍打开则回滚（SQLite 的 DDL 是可回滚的，有测试锁这条）。
    """
    started = datetime.now(timezone.utc)
    t0 = started
    try:
        conn.executescript(f"BEGIN IMMEDIATE;\n{_terminated(m.sql)}\n")
        conn.execute(
            f"INSERT INTO {ACCOUNTING_TABLE} "  # noqa: S608 - 表名是模块常量，值全部参数化
            "(version, name, checksum, applied_at, duration_ms, applied_by) VALUES (?, ?, ?, ?, ?, ?)",
            (m.version, m.name, m.checksum, started.isoformat(timespec="seconds"), 0, applied_by),
        )
        conn.execute("COMMIT")
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise
    if conn.in_transaction:  # 脚本把事务留在了打开状态（不该发生）
        conn.rollback()
        raise RuntimeError(f"{m.label}：迁移执行后事务仍处于打开状态，已回滚")
    return int((datetime.now(timezone.utc) - t0).total_seconds() * 1000)


def apply_db(plan: DbPlan, *, apply: bool, applied_by: str = "") -> DbPlan:
    """执行（或 dry-run）单个库的待应用迁移。

    ``apply=False`` 时**一个字节都不写**（不建记账表、不建库、不执行 SQL）。
    """
    plan.created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    pending = plan.pending
    if not apply or not plan.ok or not pending:
        return plan

    conn = sqlite3.connect(plan.db_path, isolation_level=None, timeout=30)
    try:
        conn.executescript(f"BEGIN IMMEDIATE;\n{_ACCOUNTING_DDL}\nCOMMIT;\n")
        total_ms = 0
        for m in pending:
            ms = _apply_one(conn, m, applied_by)
            total_ms += ms
            plan.applied[m.version] = m.checksum
        plan.duration_ms = total_ms
    finally:
        conn.close()
    return plan


def check_not_auto_wired() -> list[str]:
    """确保没有任何启动路径引用本模块（自动迁移是绝对不允许的）。"""
    bad: list[str] = []
    for p in sorted((BACKEND_SRC_DIR / "bootstrap").rglob("*.py")):
        text = p.read_text(encoding="utf-8", errors="ignore")
        if "migrations.runner" in text or "migration_runner" in text:
            bad.append(str(p))
    main_py = BACKEND_SRC_DIR / "main.py"
    if main_py.exists() and "migrations.runner" in main_py.read_text(encoding="utf-8", errors="ignore"):
        bad.append(str(main_py))
    return bad


def _print_report(plans: list[DbPlan], global_issues: list[str], *, apply: bool) -> None:
    mode = "执行（--apply）" if apply else "空跑（dry-run，不写任何库）"
    print("═" * 72)
    print(f" 迁移{'执行' if apply else '计划'} —— 模式：{mode}")
    print("═" * 72)
    if not plans and not global_issues:
        print(" 迁移树里还没有任何迁移文件（G02 骨架阶段属正常）。")
        print(f" 约定见 {(MIGRATIONS_ROOT / 'README.md').as_posix()}")
        return
    for plan in plans:
        state = "✅" if plan.ok else "❌"
        flag = "" if plan.db_exists else "  ⚠️ 库不存在"
        print(f"\n {state} {plan.db_key}  →  {plan.db_path.name}{flag}")
        print(f"    已应用 {len(plan.applied)}   待应用 {len(plan.pending)}   问题 {len(plan.issues)}")
        for m in plan.pending:
            print(f"      + {m.label}")
        for msg in plan.issues:
            print(f"      ! {msg}")
    for msg in global_issues:
        print(f"\n ❌ {msg}")
    if apply:
        print(f"\n 合计执行耗时 {sum(p.duration_ms for p in plans)} ms")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="极简 SQLite 迁移 runner（默认 dry-run）")
    ap.add_argument("--db", default="", help="只处理某个库键，例如 app/unified；默认全部")
    ap.add_argument("--apply", action="store_true", help="真正执行（不加此参数只空跑）")
    ap.add_argument("--status", action="store_true", help="只看状态（等价于 dry-run，显式表达意图）")
    ap.add_argument("--migrations-root", default="", help="迁移树根（测试用）")
    ap.add_argument("--data-dir", default="", help="数据目录（测试用）")
    args = ap.parse_args(argv)

    migrations_root = Path(args.migrations_root) if args.migrations_root else MIGRATIONS_ROOT
    data_dir = Path(args.data_dir) if args.data_dir else DATA_DIR

    found, global_issues = discover(migrations_root)

    if args.db:
        key = args.db.strip().strip("/")
        if not key or ".." in key or Path(key).is_absolute():
            print(f"❌ 非法库键：{args.db!r}")
            return 2
        if key not in found:
            print(f"❌ 迁移树里没有这个库键的目录：{key}")
            return 2
        found = {key: found[key]}

    plans = [plan_db(k, v, data_dir=data_dir) for k, v in sorted(found.items())]
    wired = check_not_auto_wired()
    for p in wired:
        global_issues.append(f"{p} 引用了 migration runner —— 迁移绝不允许在启动时自动执行")

    if args.apply:
        plans = [apply_db(p, apply=True, applied_by="cli") for p in plans]

    _print_report(plans, global_issues, apply=args.apply)
    if global_issues or any(not p.ok for p in plans):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
