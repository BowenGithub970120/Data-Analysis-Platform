# migrations/ —— 唯一允许建表的地方（ADR-036）

> 这是 **G02 造壳** 的产物：目录约定 + 记账表 + runner + 测试库空跑。 **业务代码一行没改**（214 处 `CREATE TABLE IF NOT EXISTS` 还在原地），所以现在跑 runner 对生产库是 no-op。它的价值在于让后面那 10 人日 🔴 可以「一批一个库」地迁，中途随时停。

## 目录约定

```
backend/src/db/migrations/
├── README.md                 ← 本文件
├── __init__.py
├── runner.py                 ← runner 实现（含 schema_migrations 记账表 DDL）
└── <库键>/                    ← 一个库一个目录（懒创建，现在还没有）
    ├── 0001_<小写名>.sql
    └── 0002_<小写名>.sql
```

### 库键 = `data/` 下的相对路径去掉 `.db`

| 库文件 | 库键 | 迁移目录 |
| --- | --- | --- |
| `data/app/unified.db` | `app/unified` | `migrations/app/unified/` |
| `data/cattle_global/unified.db` | `cattle_global/unified` | `migrations/cattle_global/unified/` |
| `data/cattle_fao.db` | `cattle_fao` | `migrations/cattle_fao/` |
| `data/cattle_global/cattle_fao.db` | `cattle_global/cattle_fao` | `migrations/cattle_global/cattle_fao/` |

**为什么不用文件名当键**：`unified.db` / `cattle_fao.db` / `cattle_korea.db` / `cattle_mexico.db` / `cattle_paraguay.db` 在多个子目录下同名（`cattle_paraguay.db` 有 3 份）。这是已实证的坑 —— 恢复演练按文件名匹配时出现过跨库假"缺失表"。按路径镜像既不会撞名，也让 `migrations/` 与 `data/` 一眼对得上。

## 怎么加一个迁移

1. 在对应库键目录下新建 `NNNN_小写名.sql`（`NNNN` 四位、从 `0001` 起、**只增不改**）。
2. 只写 DDL/DML，**不要写 `BEGIN` / `COMMIT` / `ROLLBACK` / `SAVEPOINT` / `PRAGMA`** —— 事务由 runner 独占，否则会出现「DDL 生效了但没记账」的半完成状态。runner 会直接拒绝。
3. 跑空跑看计划（**默认不写任何库**）：
   ```bash
   python backend/scripts/migrate.py --status           # 只读状态
   python backend/scripts/migrate.py                    # 空跑，显示将要执行什么
   python backend/scripts/migrate.py --apply --db app/unified   # 真正执行（唯一的写入口）
   ```
4. **已应用的迁移不可修改**：内容一变校验和就不一致，runner 会报错拒绝继续。要改就新增一个迁移 —— 改历史等于让不同环境的 schema 悄悄分叉。

## 安全姿态（6 条硬约束）

| # | 约束 | 为什么 |
| --- | --- | --- |
| 1 | 默认 dry-run，只有 `--apply` 才写 | 手滑的代价是 schema 变更，不是日志 |
| 2 | **绝不在启动时自动执行**（`check_not_auto_wired` + 测试） | 自动迁移会让「进程起来了」变成「schema 被改了」，而没人按过按钮 |
| 3 | 脚本内禁事务控制语句 | 记账与 DDL 必须同事务（SQLite 的 DDL 可回滚） |
| 4 | 校验和锁定已应用迁移 | 防止改历史导致环境分叉 |
| 5 | 库键必须映射到 `data/` 下真实存在的库；**不自动建库** | 建到错的地方比不建更坏 |
| 6 | 目录名含 `..` / 绝对路径 / 未映射 → 报错退出 | CLI 接受用户输入的 `--db`，必须做包含性校验 |

## 它在整个链条里的位置

```
埋指标(C03 ✅) → 连接模型(D01 ✅ 开关 / D03-D04) → 执行器/子进程(E) → DDL 收口(G ← 本目录) → UoW(H) → 三进程(J)
```

- **G02（本任务）**：骨架。业务代码照旧建表，谁先跑谁定 schema。
- **G03**：双写开关期 —— 业务的 `CREATE TABLE` 保留，`assert_schema_version` 只 warn。
- **G04×N**：按库分批真正迁走建表点，每批 1.0 人日 🟡，中途可停。
- **终态**：业务代码禁 DDL，`backend_gate.py` 的 DDL 规则 0 容忍、不走基线。
