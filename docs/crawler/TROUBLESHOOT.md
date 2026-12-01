# Cattle Global 数据管线 — 问题排查手册

> 版本：2026-12-01本手册配合 `known_issues.py` 使用。**已知问题必须先查登记册，再决定是否需要新开排查。**

## 快速诊断流程

```
1. python -m backend.src.apps.crawler.cattle_global --dry-run  → 快速看哪些源 enabled/disabled
2. python -m backend.src.apps.crawler.cattle_global            → 一键全量（带 known_issues 预检告警）
3. python -m backend.src.apps.crawler.cattle_global.scripts.freshness_scan --no-baseline → 新鲜度扫描
4. python -m backend.src.apps.crawler.cattle_global.infrastructure.known_issues → 打印已知问题摘要
```

## 单独跑某个源（最关键！）

当某个源整体 FAIL 或 600s 超时时，**不要全量重跑**——单独定位：

```bash
# 单独跑阿根廷源（看 MAGyP / IPCVA / MAG 哪个环节卡住了）
python -m backend.src.apps.crawler.cattle_global --sources argentina

# 单独跑 MLA（当前 600s 超时 0 行）
python -m backend.src.apps.crawler.cattle_global --sources australia

# 单独跑气候指数（NOAA 7 张表 0 行）
python -m backend.src.apps.crawler.cattle_global --sources climate

# 单独跑 UK / Canada / NZ / EU Agridata
python -m backend.src.apps.crawler.cattle_global --sources uk
python -m backend.src.apps.crawler.cattle_global --sources canada
python -m backend.src.apps.crawler.cattle_global --sources new_zealand
python -m backend.src.apps.crawler.cattle_global --sources agridata
```

## 凭据获取清单

| 凭据 | 用途 | 状态 | 获取方式 | 配置位置 |
| --- | --- | --- | --- | --- |
| **USDA_API_KEY** | WASDE / MARS / NASS / CFTC / USDM 五源通用 | ❌ 未配置 | [usda.gov/data-api](https://www.usda.gov/data-api) 免费注册 | `.env.local` |
| **Uruguay INAC Power BI embed token** | INAC 6 张表 | ❌ 401 过期 | 登录 INAC 内部平台重新生成 | `uruguay_adapter.py` / `.env.local` |
| **PARAGUAY_SENACSA_DATA_DIR** | Paraguay 屠宰数据 | ❌ 未配置 | SENACSA Google Sheets 需登录，建议本地导出 | `.env.local` |

## 上游漂移识别模式

以下是 2026-12-01 实测过的上游漂移类型——**看到就知道怎么改**：

| 漂移类型 | 示例 | 修复模式 |
| --- | --- | --- |
| **API 强制 https** | IPEA `http://` → `https://` 返回 308 | `BASE_URL` 改 `https://` + httpx `follow_redirects=True` |
| **JSON 字段名变化** | ABS `structures[]` → `structure`（单数） | `data_section.get("structure") or data_section.get("structures")` + list/single 兼容 |
| **下载路径改版** | MAG 老 ASP `/dll/MAG/cne_0031.asp` → 新 `/dll/hacienda1.dll/haciinfo000502` | 扒新首页链接；curl_cffi 带 `impersonate="chrome120"` 验证 |
| **网站整体换架构** | Agrositio 老的 HTML 模板彻底下线 | 换全新 adapter 逻辑（罕见） |
| **API Key 过期** | WASDE 缺 key → circuit breaker OPEN | `.env.local` 补 key |
| **Power BI token 过期** | INAC 所有 PBI 端点 401 | 重新生成 embed token |

## Circuit Breaker 熔断诊断

```
日志关键词: "circuit 'crawler' OPEN"
根因:   连续 N 次请求失败 → 自动熔断 → 后续请求直接跳过
影响:   整组源（USA / SECEX / Investing 等）全部跳过
恢复:   等冷却自然恢复（通常 5-15 分钟）
       或单独跑 --sources <源> 绕过
       或排查上游限流状态
```

## 采集日志里的"假失败"

以下 WARNING 不是代码 bug，**不阻塞主流程**：

| 日志 | 含义 | 要不要修 |
| --- | --- | --- |
| `no data rows parsed (source may not have updated yet)` | 上游当天未发布 / 解析器临时漂移 | 先重跑一次；连续 7 天再查 |
| `Swallowed exception (non-fatal, observability added)` | curl timeout 已捕获 | 一般不用，除非频率高 |
| `database is locked` | 并发写锁竞争 | 正常，后续 run 自恢复 |
| `column 'date' not found in table 'xxx'` | get_last_date 查错了列名 | 查 table schema 后加列名映射 |
| `直连失败; 切换代理重试` | 代理兜底生效 | 正常现象 |

## known_issues.py 使用方法

```python
# 查询某个源的已知问题
from infrastructure.known_issues import issues_by_source
for issue in issues_by_source("brazil"):
    print(issue.issue_key, issue.status)

# 查询需要凭据的问题
from infrastructure.known_issues import issues_needing_credential
for issue in issues_needing_credential():
    print(issue.source_id, issue.credential_hint)

# 采集前预检
from infrastructure.known_issues import check_before_fetch
alerts = check_before_fetch("argentina")
# → 返回 [{issue_key, issue_type, tip, needs_cred, cred_hint, last_verified}, ...]

# 修复后登记
from infrastructure.known_issues import mark_fixed
mark_fixed("IPEA_308_HTTPS_FORCE", "aee520f9")
```

## 采集器超时预算（base_collector.py）

```
_fetch_timeout = 600s（10 分钟） — 每个源独立预算
阿根廷串行链: MAGyP xlsx 下载 + IPCVA HTML + MAG 日频回溯 → 常超时
澳大利亚串行链: ABS + MLA → MLA 偶 600s 超时
WASDE: 独立 collector，并发架构，通常不超时

修复方向:
  a) 拆分成独立子模块（collector 级别拆分）
  b) 提升 _fetch_timeout 到 900s（有风险，可能掩盖真正的 hang）
  c) 给串行链内部加子超时保护（每个 adapter 独立 timeout）
```

## 本地文件数据源（不是断点）

| 数据源   | 表                 | 条件                                   |
| -------- | ------------------ | -------------------------------------- |
| CEPEA    | cepea_precos       | `~/Desktop/CEPEA_*.xls` 放好后自动解析 |
| Paraguay | paraguay_slaughter | 配 `PARAGUAY_SENACSA_DATA_DIR`         |
| KOREA    | 韩国本土           | 配 `KOREA_KREI_DATA_URL` / `_DIR`      |
| MEXICO   | 墨西哥本土         | 配 `MEXICO_SIAP_DATA_DIR`              |

看到"桌面无文件，跳过"时**不要修**——放好文件就好了。
