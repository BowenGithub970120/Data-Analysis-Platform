# ADR-024 数据血缘（Data Lineage）

**状态:** Accepted **日期:** 2026-08-27

## Context（背景）

审计 #15 明确指出「派生/代理数据冒充原始数据」「加工值冒充原始入库」等问题。要可审计地杜绝此类混淆，必须让每个源的数据血缘（真实上游 → 采集器 → 落库表）可追溯、可查询、可展示。

## Decision（决策）

每个源在 SOURCE_CATALOG 中记录 `lineage: list[str]`（有序步骤），默认由 `real_upstream → owner_collector → owned_tables` 自动生成，可在补编中覆盖。 `infrastructure/lineage.py` 暴露 `get_lineage(source)` / `full_lineage()` 供审计与 UI 使用。

配合 `_SOURCE_META.data_class`（raw / normalized / proxy / derived）：

- `raw`：采集器直接落库的源数据；
- `normalized`：经清洗/标准化后落库（usda/nass/statcan/euro 等）；
- `proxy`：代理/替代指标（如 gee_ndvi_proxy），非实测但非派生；
- `derived`：派生/推算数据，不落源库则不在源目录标注。

派生/代理数据**不得冒充 raw**，前端与下游须按 `data_class` 分级展示与校验。

## Consequences（后果）

- 正面：端到端可追溯；审计可一键列出"哪些表是派生的""哪些源是代理"；
- 负面：lineage 描述随采集链路演进需维护（自动生成已覆盖主路径）。

## Compliance / Enforcement

- 任何新采集链路须在 SOURCE_CATALOG 中可读到其 lineage；
- 下游/前端消费数据时应携带 `data_class` 与来源，禁止将 `proxy`/`derived` 标为 `raw`。

## References

- `backend/src/apps/crawler/cattle_global/infrastructure/lineage.py`
- `backend/src/apps/crawler/cattle_global/infrastructure/repositories/_base_repositories.py`（data_class 定义）
- ADR-022（SOURCE_CATALOG）
