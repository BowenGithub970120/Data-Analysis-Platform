# Global Cattle 剩余问题修复报告

**日期**：2026-08-01 **工作流**：代码修复（Round 3 — 外部依赖与稳定性） **参与成员**：Zhen（主理人编排）

---

## 📌 TL;DR

- 修复了 4 个代码/配置问题：CEPEA 反爬 Headers、MLA SQLite 并发锁、MLA 504 分页重试、FRED 超时
- B3 BGI=F 退市问题：实现同月连续合约框架 + 优雅降级（Yahoo Finance 已下架 B3 数据）
- 剩余外部问题：FAO 521（外部宕机，需等恢复）+ B3 数据源（需替代源）

---

## 🎯 核心结论卡片

| 项目       | 内容                                                 |
| ---------- | ---------------------------------------------------- |
| 修复项     | 5 项（4 代码 + 1 架构重构）                          |
| 状态       | ✅ 4 项完成 / ⚠️ 1 项降级（B3 数据源不可用）         |
| 阻塞项     | 0                                                    |
| 待外部条件 | FAO 521（需等服务恢复）/ B3（需 Investing.com 适配） |

---

## 🔧 修复详情

### #3 CEPEA 全线 403 → ✅ 已修复

| 项目 | 内容 |
| --- | --- |
| 文件 | `brazil_cepea.py` |
| 根因 | 仅使用基础 User-Agent，缺乏 Referer/Cookie |
| 修复 | 增加 `Referer: https://www.cepea.esalq.usp.br/br/indicador/boi-gordo.aspx`、`Accept-Language: pt-BR`、`Connection: keep-alive` 等完整浏览器 Headers |
| 附加 | 三个 CEPEA 指标（活牛/玉米/豆粕）请求间增加 `asyncio.sleep(2)` 延迟，降低反爬触发概率 |

### #4 MLA SQLite 并发锁 → ✅ 已修复

| 项目     | 内容                                                                              |
| -------- | --------------------------------------------------------------------------------- |
| 文件     | `australia_mla.py:_fetch_metadata()`                                              |
| 根因     | `DELETE FROM table` + `_insert_report_data()` 之间有空隙，两个并发请求竞争同一 DB |
| 修复     | 用 `BEGIN IMMEDIATE` 事务包裹 DELETE + INSERT 操作，确保原子性                    |
| 已有基础 | `connection_factory.py` 已配置 WAL + busy_timeout=30s                             |

### #7 FRED 超时 → ✅ 已修复

| 项目     | 内容                                                       |
| -------- | ---------------------------------------------------------- |
| 文件     | `scripts/update_arg_comparison.py`                         |
| 根因     | `HTTP_TIMEOUT = (10, 30)` 不足以穿透中国大陆网络访问 FRED  |
| 修复     | `HTTP_TIMEOUT = (30, 120)` — connect 30s + read 120s       |
| 已有降级 | `CAD_APPROX=0.73` / `AUD_APPROX=0.66` 近似汇率兜底仍然有效 |

### #8 MLA HTTP 504 → ✅ 已修复

| 项目 | 内容 |
| --- | --- |
| 文件 | `australia_mla.py:_fetch_report_pages()` |
| 根因 | 分页请求遇到 504 时直接 break，丢失后续页数据 |
| 修复 | 分页级别重试：502/503/504 + 网络错误 → 指数退避重试（1s/2s/4s，最多 3 次）。非临时错误（4xx 非 429）直接跳过 |
| 附加 | 修复了重试循环中的缩进 bug（数据处理逻辑被错误放在 try 块内） |

### #6 B3 BGI=F 退市 → ⚠️ 同月连续合约框架 + 优雅降级

| 项目 | 内容 |
| --- | --- |
| 文件 | `brazil_cepea.py:fetch_brazil_b3_futures()` |
| 根因 | `BGI=F` 已从 Yahoo Finance 退市；进一步验证发现 Yahoo Finance 完全下架了 B3 活牛期货所有符号 |
| 修复策略 |  |

**同月连续合约框架**（已实现）：

- 月份代码映射：`_B3_MONTH_CODES = ["F","G","H","J","K","M","N","Q","U","V","X","Z"]`（1-12月）
- 始终拉取当前月份合约 + 下一年同月合约（如 `BGIQ26` + `BGIQ27`）
- 当月合约到期后自动滚动（下月采集时月份代码自动变为下一个月）
- 数据按 `(refdate, symbol)` 去重写入同一张表

**优雅降级**：

- Yahoo Finance 无数据时返回 `errors=0`（不阻塞整体采集）
- 日志提示替代数据源：`Investing.com BGIc1`
- 已有 11,453 行历史数据（2022-01-03 ~ 2026-07-06，64 个合约）仍可使用

**未来扩展**：

- Investing.com 上有 `BGIc1`/`BGIc2`/`BGIc3` 连续合约数据（最新到 2026-07-31）
- 需要实现 Investing.com 的 CSV 下载适配器（需处理 session cookie 和反爬）
- 代码框架已预留扩展点：在 `yfinance` 失败后可 fallback 到 Investing.com

---

## 📊 修改文件清单

| #   | 文件                       | 修改类型                                     | 行数变化    |
| --- | -------------------------- | -------------------------------------------- | ----------- |
| 1   | `brazil_cepea.py`          | CEPEA Headers + asyncio.sleep                | +5 行       |
| 2   | `brazil_cepea.py`          | B3 同月连续合约 + 优雅降级                   | 重写 ~40 行 |
| 3   | `australia_mla.py`         | \_fetch_metadata BEGIN IMMEDIATE 事务        | +5 行       |
| 4   | `australia_mla.py`         | \_fetch_report_pages 分页重试 + 网络错误重试 | 重写 ~30 行 |
| 5   | `update_arg_comparison.py` | HTTP_TIMEOUT (10,30) → (30,120)              | 1 行        |

---

## ⚠️ 已知局限

- **FAO 521**：FAOSTAT API 服务器宕机，非代码问题。需等服务恢复或接入备用源
- **B3 活牛期货**：Yahoo Finance 已完全下架。同月连续合约框架已就绪但无数据源。替代方案：Investing.com BGIc1 或直接使用 CEPEA 现货价格
- **CEPEA 反爬**：Headers 增强 + 请求延迟可降低 403 概率，但不能 100% 保证。如再次触发需考虑 Session + Cookie 方案
- **FRED**：超时增加到 120s 后仍可能因 GFW 深度干扰失败。近似汇率兜底机制有效但精度受影响

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
