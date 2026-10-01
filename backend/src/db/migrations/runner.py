"""极简 migration runner（**G02 造壳** / ADR-036）。

## 它解决什么问题

架构体检第 9 条（🔴）：**249 处 `CREATE TABLE` 散在 148 个文件里**（G01 盘点结论），
其中 `fetch_state` 被 24 个 adapter **各建一次**。后果不是"代码丑"，而是：

    schema 由「谁先跑谁定」决定 → 全新部署才炸 → 没有迁移历史 → 无法回滚 → 无法回答
    「这个库现在是第几版」

把建表权收归 `migrations/` 是 10 人日 🔴 的活。**本任务（G02）只造壳**：
建目录约定 + 记账表 + runner + 测试库空跑。**业务代码一行不改，照旧 CREATE TABLE。**
所以现在这个 runner 跑起来对生产库是 **no-op**，它的价值在于让后面那 10 人日
可以「一批一个库」地迁移，中途随时停。

## 目标库如何寻址（MUST-09：按路径，禁止 basename）

`--db` 收的是**库文件路径**（相对仓库根或绝对），例如：

    --db data/app/unified.db            ✅
    --db data/cattle_global/unified.db  ✅（与上面是两个不同的目标）
    --db unified                        ❌ 拒绝：同名库在多个子目录存在，basename 有歧义

`data/` 下同名库共 5 组（`unified.db` / `cattle_fao.db` / `cattle_korea.db` /
`cattle_mexico.db` / `cattle_paraguay.db`，其中 paraguay 有 3 份）。
A06 恢复演练按文件名匹配备份时，出现过跨库假"缺失表" —— 那是同一个坑。
路径必须 `resolve()` 后位于 `DATA_DIR` 内且真实存在；`schema_migrations` 里记录
**解析后的绝对路径**，事后可自证"这条迁移打到了哪个库"。

## 目录约定（库键 = `data/` 相对路径去 `.db`）

    migrations/app/unified/0001_x.sql              ← data/app/unified.db
    migrations/cattle_global/unified/0001_x.sql    ← data/cattle_global/unified.db
    migrations/cattle_fao/0001_x.sql               ← data/cattle_fao.db

## 安全姿态（安全审计 MUST-08~17，逐条有测试）

1. **默认 dry-run**，只有 `--apply` 才写；无待应用迁移时连记账表都不建。
2. **绝不自动执行**：`check_not_auto_wired()` + 测试锁死（自动迁移会把"进程起来了"
   变成"schema 被改了"，而没人按过按钮）。
3. **单事务原子性，禁止 `executescript`**：显式 `BEGIN IMMEDIATE` → 逐条 `execute`
   → 写记账 → `COMMIT`，异常 `ROLLBACK`。SQLite 的 DDL 可回滚（有测试证明）。
4. **锁内复检（消 TOCTOU）**：`BEGIN IMMEDIATE` 之后再读一次 `schema_migrations`，
   已应用则跳过。`version` 是主键（唯一）。
5. **文件名严格契约 + 内容不可变**：只认 `NNNN_小写名.sql`；已应用迁移记录 sha256，
   内容一变即拒绝（改历史 = 让环境悄悄分叉）。
6. **语句 denylist**：`PRAGMA` / `VACUUM` / `ATTACH` / `DETACH` / 事务控制语句一律拒绝
   （前两者无法进事务，后两者越界访问他库）。
7. **路径与符号链接防护**：迁移文件必须在迁移树内、不得是符号链接；`--db` 必须在
   `DATA_DIR` 内且存在。
8. **不自动建库**：目标库不存在即报错（建到错的地方比不建更坏）。
9. **并存版本权威护栏**（MUST-14 增补 / §8.3）：写 `schema_migrations` 前检查该库是否已有
   `alembic_version` 或非零 `PRAGMA user_version`，有则**拒绝**（两套版本权威会各说各话，
   比没有迁移框架更难判断"这个库是第几版"）。
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import re
import sqlite3
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from backend.src.shared.core.paths import BACKEND_SRC_DIR, DATA_DIR, PROJECT_ROOT

logger = logging.getLogger(__name__)

#: 迁移树根（ADR-033 / MUST-12：目录锚点只允许来自 paths.py，不自己推算仓库根）。
MIGRATIONS_ROOT: Path = BACKEND_SRC_DIR / "db" / "migrations"

#: 数据目录下的这些子目录不参与迁移（与 scripts/backup_sqlite.py 的排除集保持一致）。
SKIP_DIR_NAMES = frozenset({"_tmp", "_backups", "backups", "cache", "training_locks", "__pycache__"})

#: 文件名约定：``NNNN_小写名.sql``。
FILENAME_RE = re.compile(r"^(?P<version>\d{4})_(?P<name>[a-z0-9][a-z0-9_]*)\.sql$")

#: 迁移脚本里禁止出现的语句（MUST-15）。逐条理由：
#: - BEGIN/COMMIT/ROLLBACK/SAVEPOINT/RELEASE：事务由 runner 独占，否则记账会落到别的事务里
#: - PRAGMA：统一 PRAGMA 是 D02 的独立任务；且部分 PRAGMA 在事务内非法
#: - VACUUM：不能在事务内执行
#: - ATTACH/DETACH：越界访问其它库（迁移只许动目标库）
FORBIDDEN_STMT_RE = re.compile(
    r"^\s*(BEGIN|COMMIT|END\s+TRANSACTION|ROLLBACK|SAVEPOINT|RELEASE|PRAGMA|VACUUM|ATTACH|DETACH)\b",
    re.IGNORECASE | re.MULTILINE,
)

#: 记账表。建在**每个库自己身上**（不是集中一个库）—— 库是独立生命周期，
#: 且这样随库备份/恢复一起走（MUST-14）。
ACCOUNTING_TABLE = "schema_migrations"

#: 记账表列（唯一 DDL 来源，见 MUST-14）。
ACCOUNTING_COLUMNS = ("version", "name", "checksum", "db_path", "applied_at", "duration_ms", "applied_by")

#: 被视为「另一套版本权威」的表名（MUST-14 增补 / §8.3）。发现即拒绝 apply。
#: 加表时请在安全审计文档里留理由 —— 这个清单越短越可信。
FOREIGN_VERSION_TABLES = ("alembic_version",)

_ACCOUNTING_DDL = f"""
CREATE TABLE IF NOT EXISTS {ACCOUNTING_TABLE} (
    version     TEXT    PRIMARY KEY,
    name        TEXT    NOT NULL,
    checksum    TEXT    NOT NULL,
    db_path     TEXT    NOT NULL,
    applied_at  TEXT    NOT NULL,
    duration_ms INTEGER NOT NULL,
    applied_by  TEXT    NOT NULL DEFAULT ''
);
"""


class MigrationError(RuntimeError):
    """迁移无法安全执行（配置/脚本/记账问题），必须人工介入。"""


@dataclass(frozen=True)
class Migration:
    """一个迁移文件。"""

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
    notes: list[str] = field(default_factory=list)
    created_at: str = ""
    duration_ms: int = 0
    skipped: list[str] = field(default_factory=list)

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
    return (data_dir or DATA_DIR) / f"{db_key}.db"


def path_to_db_key(db_path: Path, data_dir: Path | None = None) -> str:
    """库文件路径 → 库键。"""
    return db_path.relative_to(data_dir or DATA_DIR).with_suffix("").as_posix()


def checksum_of(sql: str) -> str:
    """迁移内容校验和（完整 sha256）。

    **按 LF 归一化后再算**：仓库里存的是 LF，Windows 工作区 checkout 出来是 CRLF。
    不归一化的话，一次 checkout 就会让所有已应用迁移"内容变了"，校验和机制会被当成狼来了。
    """
    normalized = sql.replace("\r\n", "\n").replace("\r", "\n")
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _is_only_comments(text: str) -> bool:
    """文本去掉 ``--`` 行注释与 ``/* */`` 块注释后是否已无内容。"""
    without_block = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    without_line = re.sub(r"--[^\n]*", "", without_block)
    return not without_line.strip()


def split_statements(sql: str) -> list[str]:
    """把迁移脚本切成单条语句。

    **为什么不用 `executescript`**（安全审计 MUST-10）：它自行管理事务边界
    （历史上会隐式 COMMIT 掉调用方挂起的事务），而这里要求「DDL 与记账必须在同一个显式事务里」，
    所以必须由我们逐条 `execute`。

    切分用 stdlib 的 :func:`sqlite3.complete_statement` 累积判断，能正确处理
    字符串字面量与注释里的分号。契约（两条都**响亮**，绝不静默）：

    - 末尾有未以 ``;`` 结束的语句 → :class:`MigrationError`（尾随注释不算）。
    - 一行里塞两条语句 → 会被当成一个块，执行时报清楚错误（不会只跑一半）。
    """
    statements: list[str] = []
    buf = ""
    for line in sql.splitlines(keepends=True):
        buf += line
        if buf.strip() and sqlite3.complete_statement(buf):
            statements.append(buf)
            buf = ""
    if buf.strip() and not _is_only_comments(buf):
        raise MigrationError(
            f"脚本末尾有未结束的语句（缺少分号？）：{buf.strip()[:120]!r} —— 迁移必须每条语句以分号结尾"
        )
    return statements


def _statement_semicolon_count(sql: str) -> int:
    """统计 sql 中**顶层**语句终止分号的数量（忽略字符串字面量 / 注释内的分号）。

    用于防御：一条语句块里塞了多条 SQL 时，sqlite3 的 ``execute`` 只会静默执行第一条、
    丢弃其余——属于"静默半完成"的最坏迁移失败。这里在真正执行前显式拦下并响亮报错。
    """
    count = 0
    in_single = in_double = False
    i, n = 0, len(sql)
    while i < n:
        ch = sql[i]
        if in_single:
            if ch == "'":
                in_single = False
            i += 1
            continue
        if in_double:
            if ch == '"':
                in_double = False
            i += 1
            continue
        if ch == "'":
            in_single = True
        elif ch == '"':
            in_double = True
        elif ch == "-":
            if i + 1 < n and sql[i + 1] == "-":
                while i < n and sql[i] != "\n":
                    i += 1
                continue
        elif ch == "/":
            if i + 1 < n and sql[i + 1] == "*":
                i += 2
                while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                    i += 1
                i += 2
                continue
        elif ch == ";":
            count += 1
        i += 1
    return count


def _read_sql(p: Path) -> str:
    return p.read_text(encoding="utf-8-sig")


def _is_skipped(rel_parts: tuple[str, ...]) -> bool:
    return any(part in SKIP_DIR_NAMES or part.startswith(".") for part in rel_parts)


@dataclass
class Discovery:
    """一次迁移树扫描的结果。"""

    migrations: dict[str, list[Migration]] = field(default_factory=dict)
    issues: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def discover(migrations_root: Path | None = None) -> Discovery:
    """扫描迁移树。

    - ``*.sql`` 名字不合约定 → **issue**（可疑的拼写错误，静默忽略会漏掉一个迁移）。
    - 非 ``*.sql`` 的其它文件 → **note/WARN**（不执行、不报错，MUST-13）。
    - 符号链接 → **issue**（MUST-16）。
    """
    root = Path(migrations_root or MIGRATIONS_ROOT)
    result = Discovery()

    if not root.exists():
        result.issues.append(f"迁移树不存在：{root}")
        return result

    if any(root.glob("*.sql")):
        result.issues.append(f"迁移文件必须放在以库键命名的子目录下，根目录出现 .sql：{root}")

    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        rel_parts = rel.parts[:-1]
        if _is_skipped(rel_parts) or not rel_parts:
            continue
        if p.is_dir():
            continue
        if p.is_symlink():
            result.issues.append(f"{rel.as_posix()}：迁移树里不允许符号链接（可能指向库外）")
            continue
        if p.suffix != ".sql":
            result.notes.append(f"忽略非 .sql 文件：{rel.as_posix()}")
            continue

        db_key = "/".join(rel_parts)
        m = FILENAME_RE.match(p.name)
        if not m:
            result.issues.append(f"{rel.as_posix()}：文件名不合约定（要求 NNNN_小写名.sql，四位数字版本号）")
            continue
        try:
            sql = _read_sql(p)
        except (OSError, UnicodeDecodeError) as exc:
            result.issues.append(f"{rel.as_posix()}：读取失败（{exc}）")
            continue
        if not sql.strip():
            result.issues.append(f"{rel.as_posix()}：空文件")
            continue
        result.migrations.setdefault(db_key, []).append(
            Migration(
                version=m.group("version"),
                name=m.group("name"),
                path=p,
                sql=sql,
                checksum=checksum_of(sql),
            )
        )

    for db_key, items in result.migrations.items():
        versions: dict[str, int] = {}
        for it in items:
            versions[it.version] = versions.get(it.version, 0) + 1
        dupes = sorted(v for v, n in versions.items() if n > 1)
        if dupes:
            result.issues.append(f"{db_key}：版本号重复 {dupes}")
    return result


def _validate_script(m: Migration) -> list[str]:
    """脚本级静态检查：事务控制 / PRAGMA / VACUUM / ATTACH / DETACH 一律拒绝。"""
    hit = FORBIDDEN_STMT_RE.search(m.sql)
    if not hit:
        return []
    stmt = hit.group(1).upper()
    return [
        f"{m.path.name}：迁移脚本内不得出现 {stmt} —— "
        "事务由 runner 独占（否则会出现「DDL 已生效但记账没写」的半完成状态）；"
        "PRAGMA/VACUUM 无法安全进事务；ATTACH/DETACH 会越界访问其它库"
    ]


def _foreign_version_authority(conn: sqlite3.Connection) -> list[str]:
    """检测该库是否已有**另一套版本权威**（安全审计 MUST-14 增补 / §8.3）。

    为什么必须拒绝而不是"并存着跑"：两套记账表各说各话之后，「这个库现在是第几版」
    会比**没有**迁移框架时更难判断 —— 这正是本任务要消除的那类问题。
    已实证场景：`data/app/unified.db` 里有一张遗留的 `alembic_version`（旧 Alembic 机制，
    全仓无 `alembic.ini`、无 `alembic/` 目录、无读取者 ⇒ 死表，但表还在）。
    """
    found: list[str] = []
    for table in FOREIGN_VERSION_TABLES:
        hit = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
        if hit:
            found.append(f"{table} 表")
    user_version = conn.execute("PRAGMA user_version").fetchone()[0]
    if user_version:
        found.append(f"PRAGMA user_version={user_version}")
    return found


def _connect_readonly(db_path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True, isolation_level=None)


def _applied_of(conn: sqlite3.Connection) -> dict[str, str]:
    """读记账表（表不存在 → 空；列不齐 → 报错，不猜）。"""
    has_table = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (ACCOUNTING_TABLE,)
    ).fetchone()
    if not has_table:
        return {}
    cols = {row[1] for row in conn.execute(f"PRAGMA table_info({ACCOUNTING_TABLE})")}
    missing = [c for c in ACCOUNTING_COLUMNS if c not in cols]
    if missing:
        raise MigrationError(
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
            plan.applied = _applied_of(conn)
            foreign = _foreign_version_authority(conn)
        finally:
            conn.close()
    except (sqlite3.Error, MigrationError) as exc:
        plan.issues.append(f"读取记账表失败：{exc}")
        return plan

    if foreign:
        plan.issues.append(
            f"检测到并存的版本权威：{'、'.join(foreign)} —— 拒绝写入 {ACCOUNTING_TABLE}"
            "（两套版本权威会各说各话，比没有迁移框架更难判断'这个库是第几版'）。"
            "处置流程见任务 G02.5 / 安全审计 §8.3；处置前该库不纳入迁移。"
        )

    for m in plan.changed_after_apply:
        plan.issues.append(
            f"{m.label}：已应用的迁移内容被修改（校验和不一致）—— 已应用的迁移是不可变的，请新增一个迁移而不是改历史"
        )
    return plan


def _apply_one(conn: sqlite3.Connection, m: Migration, db_path: Path, applied_by: str) -> int:
    """在一个事务内执行一条迁移 + 写记账。返回耗时（毫秒）；返回 -1 表示锁内复检判定"已应用"。

    ⚠️ 这里的写法是被 SQLite + Python 的事务语义逼出来的，别按直觉改：

    - ``isolation_level=None`` 关掉 Python 的**隐式** BEGIN（它只覆盖 DML，不覆盖 DDL）。
    - 事务由 ``BEGIN IMMEDIATE`` 显式开启（立即拿写锁，而不是执行到一半才发现冲突）。
    - **锁内复检**（MUST-11）：拿到写锁后再读一次记账表，已应用则跳过 —— 消掉
      "计划时未应用、执行时已被应用"的 TOCTOU 窗口。
    - 逐条 ``execute`` 而不用 ``executescript``（MUST-10）：记账 INSERT 必须在同一事务内。
    - 失败时若事务仍打开则回滚（SQLite 的 DDL 是可回滚的，有测试锁这条）。
    """
    started = datetime.now(timezone.utc)
    t0 = started
    try:
        conn.execute("BEGIN IMMEDIATE")
        if m.version in _applied_of(conn):
            conn.execute("COMMIT")
            logger.info("[migrate] 跳过（锁内复检发现已应用）：%s -> %s", m.label, db_path)
            return -1
        for stmt in split_statements(m.sql):
            semicolons = _statement_semicolon_count(stmt)
            if semicolons > 1:
                # 一行里塞了多条语句 → 切分器把它们当成了一个块。宁可报清楚的错，
                # 也不要只执行一半（静默半完成是迁移最坏的失败方式）。sqlite3 的 execute
                # 本身不会为这种块报错（只跑第一条、丢弃其余），故在此显式拦截。
                raise MigrationError(
                    f"{m.label}：一条语句块里出现了多条 SQL（检测到 {semicolons} 个分号）—— "
                    f"迁移文件请每条语句单独成行、以分号结尾"
                )
            try:
                conn.execute(stmt)
            except sqlite3.ProgrammingError as exc:
                # 一行里塞了多条语句 → 切分器把它们当成了一个块。宁可报清楚的错，
                # 也不要只执行一半（静默半完成是迁移最坏的失败方式）。
                raise MigrationError(
                    f"{m.label}：一条语句块里出现了多条 SQL（{exc}）—— 迁移文件请每条语句单独成行、以分号结尾"
                ) from exc
        conn.execute(
            f"INSERT INTO {ACCOUNTING_TABLE} "  # noqa: S608 - 表名是模块常量，值全部参数化
            "(version, name, checksum, db_path, applied_at, duration_ms, applied_by) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (m.version, m.name, m.checksum, str(db_path), started.isoformat(timespec="seconds"), 0, applied_by),
        )
        conn.execute("COMMIT")
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise
    if conn.in_transaction:  # 不该发生（脚本内已禁事务控制语句）
        conn.rollback()
        raise MigrationError(f"{m.label}：迁移执行后事务仍处于打开状态，已回滚")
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
        # 纵深防御（MUST-14 增补）：plan_db 已经拦过，这里在**写任何东西之前**再查一次 ——
        # 拿到连接的那一瞬库可能已经变了（并发/人工操作），而并存版本权威一旦写入就不可逆。
        foreign = _foreign_version_authority(conn)
        if foreign:
            raise MigrationError(
                f"{plan.db_key}：检测到并存的版本权威 {'、'.join(foreign)} —— 拒绝写入 "
                f"{ACCOUNTING_TABLE}（处置见任务 G02.5 / 安全审计 §8.3）。未写入任何内容。"
            )
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(_ACCOUNTING_DDL)
        conn.execute("COMMIT")
        total_ms = 0
        for m in pending:
            ms = _apply_one(conn, m, plan.db_path, applied_by)
            if ms < 0:
                plan.skipped.append(m.label)
                continue
            total_ms += ms
            plan.applied[m.version] = m.checksum
            logger.info("[migrate] 已应用 %s -> %s（%d ms）", m.label, plan.db_path, ms)
        plan.duration_ms = total_ms
    finally:
        conn.close()
    return plan


def baseline_db(plan: DbPlan, *, apply: bool, applied_by: str = "baseline") -> DbPlan:
    """把待应用迁移**记账为已应用**，但**不执行任何迁移 SQL**（存量库的基线 stamp）。

    为什么必须有它：G04 的迁移是从**实库**捕获的（如 `app/base_data` 的 0001），
    而实库里这些表**早就存在** —— 对它 `--apply` 必然 "table already exists"。
    存量库需要的不是"执行"，而是"记账"：承认它已经处于 0001 状态。

    ⚠️ 语义（务必理解再用）：
    - **不校验**库的真实 schema 是否等于迁移内容 —— "这个库确实处于该状态"是**人的判断**，
      脚本只负责把人的判断记下来。所以 `--baseline` 前必须先做 schema 比对
      （对空库 apply 后逐项对照实库，G04 第 1 批的验收就是这么做的）。
    - 记账与 DDL 一样进事务、同样被版本权威护栏拦截、同样默认 dry-run（不传 `--baseline` 不写）。
    - `applied_by='baseline'`：事后能从记账里区分"真执行过"与"基线标记"。
    """
    plan.created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    pending = plan.pending
    if not apply or not plan.ok or not pending:
        return plan

    conn = sqlite3.connect(plan.db_path, isolation_level=None, timeout=30)
    try:
        foreign = _foreign_version_authority(conn)
        if foreign:
            raise MigrationError(
                f"{plan.db_key}：检测到并存的版本权威 {'、'.join(foreign)} —— 拒绝基线记账"
                "（处置见任务 G02.5 / 安全审计 §8.3）。未写入任何内容。"
            )
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(_ACCOUNTING_DDL)
        conn.execute("COMMIT")
        for m in pending:
            conn.execute("BEGIN IMMEDIATE")
            already = conn.execute(
                f"SELECT 1 FROM {ACCOUNTING_TABLE} WHERE version=?",
                (m.version,),  # noqa: S608 - 表名是常量，值参数化
            ).fetchone()
            if already:
                conn.execute("COMMIT")
                plan.skipped.append(m.label)
                continue
            conn.execute(
                f"INSERT INTO {ACCOUNTING_TABLE} "  # noqa: S608 - 同上
                "(version, name, checksum, db_path, applied_at, duration_ms, applied_by) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    m.version,
                    m.name,
                    m.checksum,
                    str(plan.db_path),
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    0,
                    applied_by,
                ),
            )
            conn.execute("COMMIT")
            plan.applied[m.version] = m.checksum
            logger.info("[migrate] 已基线记账（未执行 SQL）%s -> %s", m.label, plan.db_path)
    finally:
        conn.close()
    return plan


def check_not_auto_wired() -> list[str]:
    """确保没有任何启动路径引用本模块（自动迁移是绝对不允许的，MUST-08）。"""
    bad: list[str] = []
    candidates = list((BACKEND_SRC_DIR / "bootstrap").rglob("*.py")) + [BACKEND_SRC_DIR / "main.py"]
    for p in sorted(candidates):
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        if "migrations.runner" in text or "migration_runner" in text:
            bad.append(str(p))
    return bad


def normalize_db_arg(arg: str, *, data_dir: Path | None = None) -> str:
    """把 ``--db`` 参数校验成库键（MUST-09：按路径，禁止 basename）。

    接受：相对仓库根的路径、绝对路径。**拒绝**仅有文件名（同名库有 5 组，有歧义）。
    """
    data_dir = (data_dir or DATA_DIR).resolve()
    raw = arg.strip().strip('"')
    if not raw:
        raise MigrationError("--db 不允许为空")
    if "/" not in raw and "\\" not in raw:
        raise MigrationError(
            f"--db 必须是库文件路径（如 data/app/unified.db），不接受仅有文件名：{raw!r}。"
            f"原因：data/ 下有 5 组同名库（unified/cattle_fao/cattle_korea/cattle_mexico/"
            f"cattle_paraguay），只给文件名无法判断打哪个库"
        )
    p = Path(raw)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    p = p.resolve()
    if not p.is_relative_to(data_dir):
        raise MigrationError(f"--db 指向的库不在 {data_dir} 内：{p}")
    if p.suffix.lower() != ".db":
        raise MigrationError(f"--db 必须是 .db 文件：{p}")
    if not p.exists():
        raise MigrationError(f"--db 指向的库不存在：{p}")
    return path_to_db_key(p, data_dir)


def _print_report(plans: list[DbPlan], discovery: Discovery, *, apply: bool) -> None:
    mode = "执行（--apply）" if apply else "空跑（dry-run，不写任何库）"
    print("═" * 72)
    print(f" 迁移{'执行' if apply else '计划'} —— 模式：{mode}")
    print("═" * 72)
    for note in discovery.notes:
        print(f" · {note}")
    if not plans and not discovery.issues:
        print(" 迁移树里还没有任何迁移文件（G02 骨架阶段属正常）。")
        print(f" 约定见 {(MIGRATIONS_ROOT / 'README.md').as_posix()}")
        return
    total_pending = total_applied = total_skipped = 0
    for plan in plans:
        state = "✅" if plan.ok else "❌"
        flag = "" if plan.db_exists else "  ⚠️ 库不存在"
        total_pending += len(plan.pending)
        total_applied += len(plan.applied)
        total_skipped += len(plan.skipped)
        print(f"\n {state} {plan.db_key}  →  {plan.db_path}{flag}")
        print(f"    已应用 {len(plan.applied)}   待应用 {len(plan.pending)}   问题 {len(plan.issues)}")
        for m in plan.pending:
            print(f"      + {m.label}")
        for label in plan.skipped:
            print(f"      = 跳过（已应用）{label}")
        for msg in plan.issues:
            print(f"      ! {msg}")
    for msg in discovery.issues:
        print(f"\n ❌ {msg}")
    print(
        f"\n 合计：库 {len(plans)}   已应用 {total_applied}   待应用 {total_pending}   "
        f"跳过 {total_skipped}   执行耗时 {sum(p.duration_ms for p in plans)} ms"
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="极简 SQLite 迁移 runner（默认 dry-run）")
    ap.add_argument("--db", default="", help="目标库文件路径，如 data/app/unified.db；默认全部")
    ap.add_argument("--apply", action="store_true", help="真正执行（不加此参数只空跑）")
    ap.add_argument(
        "--baseline",
        action="store_true",
        help="基线记账：把待应用迁移记为已应用但【不执行任何 SQL】（存量库用；必须配合 --db）",
    )
    ap.add_argument("--status", action="store_true", help="只看状态（等价于 dry-run，显式表达意图）")
    ap.add_argument("--migrations-root", default="", help="迁移树根（测试用）")
    ap.add_argument("--data-dir", default="", help="数据目录（测试用）")
    args = ap.parse_args(argv)

    if args.apply and args.baseline:
        print("❌ --apply 与 --baseline 互斥：一个是执行 SQL，一个是只记账不执行 —— 不能同时要")
        return 2
    if args.baseline and not args.db:
        print("❌ --baseline 必须配合 --db 指定唯一目标库（对'所有库'基线记账太危险）")
        return 2

    logging.basicConfig(level=logging.INFO, format="%(message)s")

    migrations_root = Path(args.migrations_root) if args.migrations_root else MIGRATIONS_ROOT
    data_dir = Path(args.data_dir) if args.data_dir else DATA_DIR

    discovery = discover(migrations_root)
    for p in check_not_auto_wired():
        discovery.issues.append(f"{p} 引用了 migration runner —— 迁移绝不允许在启动时自动执行")

    found = discovery.migrations
    if args.db:
        try:
            key = normalize_db_arg(args.db, data_dir=data_dir)
        except MigrationError as exc:
            print(f"❌ {exc}")
            return 2
        if key not in found:
            print(f"❌ 迁移树里没有这个库的目录：{key}")
            return 2
        found = {key: found[key]}

    plans = [plan_db(k, v, data_dir=data_dir) for k, v in sorted(found.items())]
    write_mode = args.apply or args.baseline
    if write_mode:
        # 逐库兜住异常（QA 复核 F-02）：`--apply` 面向的正是"一批一个库"的 G04，
        # 一个坏库不该以 traceback 打断整批、并且让人看不出"哪些库已经执行了"。
        # 库级原子性由 _apply_one 保证（失败整体回滚），这里只负责**把失败变成报告**。
        applied: list[DbPlan] = []
        for plan in plans:
            try:
                if args.baseline:
                    applied.append(baseline_db(plan, apply=True, applied_by="baseline"))
                else:
                    applied.append(apply_db(plan, apply=True, applied_by="cli"))
            except Exception as exc:  # noqa: BLE001 - 逐库容错，失败必须变成报告而不是中止
                logger.error("[migrate] %s 执行失败：%s: %s", plan.db_key, type(exc).__name__, exc)
                plan.issues.append(f"执行失败（已回滚）：{type(exc).__name__}: {exc}")
                applied.append(plan)
        plans = applied

    _print_report(plans, discovery, apply=write_mode)
    if discovery.issues or any(not p.ok for p in plans):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
