# ADR-007: SQLite 统一数据库

| 字段 | 值 |
| --- | --- |
| **Status** | Implemented (was: Partially Implemented) |
| **Actual Status** | Implemented — unified.db 为主库的多库架构（unified.db + shipping_freight.db + cattle_global 18DB + 21业务DB） |
| **Date** | 2026-05-18 |
| **Deciders** | GStack Team |
| **Tags** | database, sqlite, deployment, data-integrity |

## Context

GStack 后端使用 SQLite 作为数据库。在 v1.0 开发过程中，各模块独立创建数据库文件，导致同时存在 **21 个活跃业务数据库**：

```
database/
├── data/
│   ├── backtest.db          # 回测数据
│   ├── backtest_results.db  # 回测结果
│   ├── market_data.db       # 行情数据
│   ├── trading.db           # 交易数据
│   ├── trading_signals.db   # 交易信号
│   ├── strategies.db        # 策略定义
│   ├── monitor.db           # 监控数据
│   ├── ... (14 more)
```

问题：

1. **数据孤岛** — 跨域查询（如"某策略的回测结果 + 交易信号"）需要跨库 JOIN，SQLite 不支持
2. **运维复杂** — 备份需处理 21 个文件，任何一个遗漏都可能导致数据不一致
3. **事务隔离** — 跨库操作无法保证原子性，部分失败后难以恢复
4. **磁盘碎片** — 每个 SQLite 文件有独立的 page cache 和 WAL 文件，I/O 效率低
5. **连接池压力** — 每个数据库文件需要独立的连接，连接数 = 模块数 × 并发量

### 考虑的方案

| 方案 | 优势 | 劣势 |
| --- | --- | --- |
| **维持多库** | 模块隔离天然 | 数据孤岛、运维复杂、无跨域事务 |
| **统一 SQLite** | 部署简单、跨域 JOIN、统一备份 | 并发写入瓶颈、单文件故障影响全局 |
| **迁移 PostgreSQL** | 企业级并发、MVCC | 引入运维依赖、本地开发体验变重、与 Supabase 自托管重叠 |

## Decision

采用 **统一 SQLite 数据库**，路径为 `database/data/unified.db`，所有业务表共享同一库。

### 数据库设计

```
database/
└── data/
    └── unified.db           # 统一数据库（唯一业务库）
        ├── backtest_jobs        # 回测任务表
        ├── backtest_results     # 回测结果表
        ├── backtest_factors     # 因子数据表
        ├── market_data_kline    # K线数据表
        ├── market_symbols       # 标的元数据表
        ├── trading_orders       # 订单表
        ├── trading_signals      # 信号表
        ├── trading_positions    # 持仓表
        ├── strategies           # 策略表
        ├── strategy_params      # 策略参数表
        ├── monitor_alerts       # 告警表
        ├── monitor_metrics      # 指标表
        └── ... (其他业务表)
```

### 并发写入方案 — WAL 模式

SQLite 在默认 journal 模式下只支持单写者，切换到 **WAL (Write-Ahead Logging)** 模式：

```python
# SQLAlchemy engine 配置
engine = create_engine(
    "sqlite:///database/data/unified.db",
    connect_args={
        "check_same_thread": False,  # 允许跨线程
    },
    execution_options={
        "isolation_level": "READ COMMITTED"
    }
)

# 启用 WAL 模式
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")        # WAL 模式
    cursor.execute("PRAGMA synchronous=NORMAL")       # 平衡性能和安全
    cursor.execute("PRAGMA busy_timeout=5000")        # 写冲突等待 5s
    cursor.execute("PRAGMA cache_size=-64000")         # 64MB 缓存
    cursor.execute("PRAGMA foreign_keys=ON")           # 启用外键约束
    cursor.close()
```

WAL 模式优势：

- **读写并发** — 读操作不阻塞写操作，写操作不阻塞读操作
- **性能提升** — 写操作顺序写入 WAL 文件，减少随机 I/O
- **更好的崩溃恢复** — WAL 文件可用于自动恢复

### 表命名约定

- 前缀按域：`backtest_`、`market_`、`trading_`、`monitor_`、`strategy_`
- 避免命名冲突（不同域可能都有 `created_at`，但表前缀隔离）
- 外键跨域引用需显式声明（如 `trading_signals.strategy_id → strategies.id`）

## Consequences

### 正面

- **跨域 JOIN 可行** — "某策略的所有回测结果及其交易信号" 一次查询完成
- **统一备份** — 一个文件，一个备份策略，数据一致性有保障
- **原子事务** — 跨表操作可在同一事务中完成（如创建回测 + 写入初始状态）
- **连接管理简化** — 单一连接池，减少资源占用
- **部署简单** — 单文件复制即完成数据库迁移

### 负面

- **并发写入瓶颈** — WAL 模式仍只允许一个写者，高并发写入场景会成为瓶颈
- **单点故障** — unified.db 损坏影响所有业务，无模块级隔离
- **文件体积增长** — 所有业务数据在一个文件中，删除数据后 VACUUM 需要全库锁
- **迁移成本** — 需要将 21 个库的数据和 schema 合并到统一库

### 缓解措施

- **WAL + busy_timeout** — 设置 5s 写等待，避免并发写入立即报错
- **定期备份** — 使用 `sqlite3 .backup` 命令在线备份，不锁库
- **VACUUM 策略** — 低峰期执行 `PRAGMA incremental_vacuum`，避免全库锁
- **表空间隔离** — 虽然物理同一库，但通过 schema 前缀 + 外键约束保持逻辑隔离
- **v2.0 迁移路径** — 如果并发写入成为瓶颈，可迁移至 PostgreSQL（Supabase 自托管天然支持）
- **监控** — 监控 `PRAGMA wal_checkpoint` 频率和 WAL 文件大小，预警性能问题

### 2026-07-26 Status Update

- **Implemented**: `database/data/unified.db` 已作为主业务库运行，承载 backtest/paper_trade/alert/sktime/insight 等核心业务表
- **多库架构现状**: unified.db 为主库 + 21 个独立业务DB + shipping_freight.db（海运运价）+ cattle_global 18DB（全球牛肉数据）
- **Alembic 迁移框架**: 已于 Phase 8 集成，DatabaseRegistry 统一管理所有数据库连接
- **Phase 8 数据整合**: SQLAlchemy 2.0 + Alembic + TimescaleDB + DatabaseRegistry 全面就绪
- **架构结论**: 从"部分实施"升级为"已实施"——unified.db 已承担主库角色，其余独立库按业务域合理保留（如 cattle_global 因数据隔离需求保留 18 个独立 DB）
