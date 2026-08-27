# ADR-022 数据源治理目录（SOURCE_CATALOG 单一真相源）

**状态:** Accepted **日期:** 2026-08-27

## Context（背景）

审计发现 cattle_global 管道「无单一真相源 + 无数据治理」：同一组数据源的元数据分散在四处 —— `_SOURCE_META`（repositories）、`COLLECTOR_REGISTRY`（collectors）、 `DB_PATHS`（settings）、`CORE_TABLES`（freshness_scan），且互不引用、易漂移。开发者改一处忘另一处，导致「共享库掩盖逐源真相」「假数据源混入」「状态不可见」等根因。用户政策（2026-08-27）进一步明确：管道仅是「从真实数据源获取并入库」，禁假数据/替代。

## Decision（决策）

建立 **SOURCE_CATALOG**（`infrastructure/source_catalog.py`）作为全部 43 个数据源的 **唯一权威目录**，整合前述四处信息，并显式记录治理字段：

- `real_upstream`：真实数据来源（机构 / API / 文件），杜绝"假数据源"；
- `owner_collector`：拥有该源采集逻辑的类（取自 `COLLECTOR_REGISTRY`，DRY 不重复）；
- `owned_tables`：该源拥有并写入的表（取自 `CORE_TABLES`）；
- `freshness_*`：更新频率与 warn/crit 阈值（取自 `THRESHOLDS`）；
- `status`：`ACTIVE` / `DISCONTINUED` / `PENDING_LOCAL_SOURCE` / `STALE`；
- `data_class`：`raw` / `normalized` / `proxy` / `derived`（派生/代理不得冒充 raw）；
- `lineage`：数据血缘步骤（真实上游 → 采集器 → 落库表）。

既有四处注册表**保留**作底层实现引用（避免大规模重构），但任何"源级事实"以 SOURCE_CATALOG 为准。模块为纯配置、零网络调用，可被采集器、监控、测试、文档安全导入。

## Consequences（后果）

- 正面：单一可查询真相源；状态/所有权/血缘一眼可见；新增源必须登记；与 freshness 白名单解耦。
- 负面：新增一处需维护（已用动态构建 + 补编最小化手写量）。

## Compliance / Enforcement

- 新增数据源 → 必须在 `COLLECTOR_REGISTRY` 注册且被 SOURCE_CATALOG 收录（动态构建自动覆盖）；
- `status=PENDING_LOCAL_SOURCE` / `DISCONTINUED` 的源，采集器**必须**在无真实数据时返回 `success=False`，严禁写入样本/备用/合成数据（用户政策）；
- 审计/监控脚本改读 SOURCE_CATALOG，而非各自硬编码源列表。

## References

- `backend/src/apps/crawler/cattle_global/infrastructure/source_catalog.py`
- `deliverables/engineering-assurance/policy-real-data-only-2026-08-27.md`
- ADR-023（源→表所有权）、ADR-024（数据血缘）
