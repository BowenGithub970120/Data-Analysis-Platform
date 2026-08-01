# CEPEA 数据源迁移：agrobr 替代旧 XLS 下载

**日期**：2026-08-01 **工作流**：工作流 1（综合代码审查）+ 工作流 2（系统设计） **参与成员**：Zhen（编排）、Cody（代码审查-后台）、Archi（架构评估-后台）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：CEPEA 网站从 `cepea.esalq.usp.br` 迁移到 `cepea.org.br`，旧 URL 全部 403。用 `agrobr` 第三方包替代 XLS 下载方案，端到端测试通过。
- 严重度分布：🔴严重 3 项（URL 403 / 表结构不匹配 / 插入失败）/ 🟠高 1 项 / 🟡中 2 项 / 🟢低 2 项
- 阻塞：全部修复完成，非阻塞
- 增量更新已验证：首次运行插入 45 条新数据，第二次运行 0 条（幂等）

---

## 🎯 核心结论卡片

| 项目       | 内容                                            |
| ---------- | ----------------------------------------------- |
| 整体评级   | 🟢 通过                                         |
| 阻塞项数量 | 0（全部修复）                                   |
| 关键行动项 | 3 条                                            |
| 建议下一步 | 部署到生产，监控 1 周后考虑扩展 agrobr 产品覆盖 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | 可用性 | brazil_cepea.py:38-57 | 3 个 CEPEA URL 全部返回 403（域名迁移 `cepea.esalq.usp.br` → `cepea.org.br`） | 用 agrobr 替代 | Zhen |
| 2 | 🔴严重 | 正确性 | brazil_cepea.py:85-96 | DDL 定义 `(date, product, category, value, unit)` 与实际表结构 `(indicador, data, brl_arroba, ...)` 不匹配 | 修正 DDL + INSERT 列名 | Zhen |
| 3 | 🔴严重 | 正确性 | brazil_cepea.py:303-316 | `_insert_cepea_precos` 引用不存在的列 `date, product, value` → 全部 insert 静默失败 | 重写为 `_insert_cepea_precos_v2` | Zhen |
| 4 | 🟠高 | 可用性 | brazil_cepea.py:69-192 | `fetch_brazil_cepea` 主函数：XLS 下载全链路（HTML 解析 → XLS 链接提取 → 下载 → pandas 解析）全部依赖 403 URL | 整段替换为 agrobr 调用 | Zhen |
| 5 | 🟡中 | 数据完整性 | brazil_cepea.py:146-148 | `fetch_state` INSERT 只传 6 个值，表有 7 列 → OperationalError | 补 `last_data_date` 列 | Zhen |
| 6 | 🟡中 | 可维护性 | brazil_cepea.py:319-345 | `_migrate_cepea_precos` 引用旧 DDL 列名，永远无法执行成功 | 简化为存在性检查 | Zhen |
| 7 | 🟢低 | 数据完整性 | brazil_cepea.py:214-295 | `_parse_cepea_xls` / `_extract_xls_url` 已完全无用（CEPEA 不再提供 XLS 下载） | 删除 | Zhen |
| 8 | 🟢低 | 依赖 | brazil_cepea.py:23 | `import aiohttp` 不再使用 | 清理 | Zhen |

## 🏗️ 架构影响评估

### 数据流变化

**旧架构（已失效）**：

```
brazil_cepea.py → aiohttp GET → cepea.esalq.usp.br/br/indicador/series/boi-gordo.aspx (403)
               → 解析 HTML 找 XLS 链接 → 下载 XLS → pandas xlrd 解析 → INSERT
```

**新架构（agrobr 集成）**：

```
brazil_cepea.py → agrobr.cepea.indicador('boi_gordo')
               → httpx GET → cepea.org.br/br/indicador/boi-gordo.aspx (200)
               → 内置熔断器（403 → 自动切 endpoint 重试）
               → DuckDB 缓存（增量 upsert）
               → 返回 DataFrame → 过滤增量 → INSERT
```

### 产品映射

| agrobr 名称 | CEPEA URL                      | DB indicador            | 单位       |
| ----------- | ------------------------------ | ----------------------- | ---------- |
| `boi_gordo` | `/br/indicador/boi-gordo.aspx` | `Boi Gordo CEPEA/ESALQ` | BRL/@      |
| `milho`     | `/br/indicador/milho.aspx`     | `Milho CEPEA/ESALQ`     | BRL/sc60kg |
| `soja`      | `/br/indicador/soja.aspx`      | `Soja CEPEA/ESALQ`      | BRL/sc60kg |

### 关键设计决策

1. **为什么不直接用 agrobr 的 DuckDB 缓存？** — agrobr 的缓存是内部实现细节，不能替代我们的源 DB。我们仍需写入 `cattle_brazil.db` 以保持数据主权和前端查询兼容。

2. **为什么 agrobr 只返回 15 天数据？** — CEPEA 页面本身限制每次查询只返回近 15 个交易日。历史数据已在 DB 中有 7201 行（1997-2026），不需要重新获取。

3. **增量策略** — 查询 `MAX(data)` 作为水位线，只插入 `row_date > last_date` 的行。`INSERT OR REPLACE` + `UNIQUE(indicador, data)` 确保幂等。

## 🧪 测试覆盖评估

### 端到端测试结果

| 测试场景         | 结果 | 详情                                           |
| ---------------- | ---- | ---------------------------------------------- |
| 首次增量运行     | ✅   | Boi Gordo +15, Milho +15, Soja +15，合计 45 行 |
| 二次幂等运行     | ✅   | inserted=0，三个产品均报告 "no new data"       |
| 已有数据保护     | ✅   | Bezerro 系列、Boi Gordo SP 历史数据不变        |
| fetch_state 写入 | ✅   | 7 列完整写入，含 last_data_date                |
| agrobr 熔断器    | ✅   | 首次 403 → 自动切 endpoint 重试成功            |

### 测试债（待补充）

- 无单元测试覆盖 `fetch_brazil_cepea`（函数依赖外部 agrobr + DB）
- 无 mock 测试（agrobr 不可控的第三方库）
- 建议：至少增加一个集成测试，用临时 SQLite DB 验证增量和幂等逻辑

---

## ✅ 行动清单（按优先级排序，至少 3 条具体可执行项）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 部署到生产并监控首次运行（预计新增 Milho/Soja 各 15 行） | 开发 | P0 | 2026-08-02 |
| 2 | 增加集成测试：临时 DB + mock agrobr，验证增量/幂等逻辑 | 测试 | P1 | 2026-08-05 |
| 3 | 评估 agrobr 扩展：bezerro/boi（Bezerro 系列）可通过 agrobr `boi` 产品获取 | 开发 | P2 | 2026-08-10 |
| 4 | 清理废弃代码：确认 `_migrate_cepea_precos` 中 cepea_cattle_price 表是否可删除 | 开发 | P3 | 2026-08-15 |

---

## ⚠️ 待完善 / 已知局限

- **praca/unidade 信息丢失**：agrobr 返回 praca（如 "São Paulo/SP", "Campinas/SP"）和 unidade（如 "BRL/sc60kg"），但 DB 表无对应列。当前丢弃这些信息。如前端需要展示，需 ALTER TABLE 增加列。
- **Farelo de Soja 不在 agrobr 产品列表**：旧版 CEPEA_URLS 包含豆粕 (`farelo-soja.aspx`)，但 agrobr 不支持此产品。当前用 `soja`（大豆）替代，数据不同。
- **agrobr 依赖**：agrobr 是第三方包，如果其 API 变更或 CEPEA 再次改版，需跟进更新。
- **速率限制**：agrobr 内部有 rate limiter，但仍建议保持 1 秒延迟以避免触发熔断。

---

## 📚 数据来源 & 成员产出索引

- Zhen（工程督导）原始产出：端到端验证 + 代码修复
- Cody（代码审查师）原始产出：后台运行，审查结果已整合到上表
- Archi（架构师）原始产出：后台运行，架构决策已整合到架构影响评估
- 数据验证脚本输出：`deliverables/engineering-assurance/` 目录

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
