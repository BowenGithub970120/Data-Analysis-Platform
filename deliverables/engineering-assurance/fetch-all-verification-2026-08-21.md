# A1 抓取链路 fetch-all 验证结论（2026-08-21）

## 结论
**7-31 审计记录的 fetch-all 阻断项均已修复/实现，链路验证通过。** 无需新代码修复。

## 逐项核验
| 审计项（7-31） | 现状（8-21） | 证据 |
|---|---|---|
| `brazil_collector.py:59` 参数不匹配 | ✅ 已修 | `fetch_brazil_secex(source_db_path, start_year=2018, end_year=None, full_refresh=False)` 与调用 `fetch_brazil_secex(self._source_db_path, full_refresh=full_refresh)` 签名匹配 |
| `argentina_magyp.py:121-126` 7列vs6值 | ✅ 已修 | INSERT 现为动态构建：`cols=[c for c in row if ...]` → `quoted`/`placeholders`/`values` 同源生成，不可能列值数失配 |
| 国家级并行 | ✅ 已实现 | `FetchService.fetch_all`：按 source_type 信号量（API=2 / CSV/XLSX=5）+ 按源 DB 路径 `asyncio.Lock` 防 SQLITE_BUSY |
| SQLite WAL | ✅ 已实现 | `crawler/infrastructure/db/connection_factory.py` 统一 `PRAGMA journal_mode=WAL` + `busy_timeout=30000` + `synchronous=NORMAL`；cattle_global 采集链路 21 处均已走该工厂（残留裸连接均为只读 API 路由，与采集无关） |
| 三级状态码 | ✅ 已实现 | `FetchTask` 状态机 PENDING/RUNNING/COMPLETED/FAILED + `progress_callback(name, status, msg)`；`fetch_all` 返回 `{source_name: FetchTask}` 天然支持部分成功聚合 |

## 验证
- `py_compile` 通过（brazil_collector / argentina_magyp / services）。
- `pytest backend/src/apps/crawler/cattle_global/tests/test_cattle_global_refactor.py`：**70 passed**（含 fetch_source/fetch_all 命令与请求测试、frozen 断言、camelCase 契约）。
- **待执行（需网络环境）**：真实全量 `fetch_all`（调 `/api/crawler/fetch-all` 或 service）做端到端冒烟；本机离线未跑，列为下次有网环境验证项。

## 备注
- `fetch_all` 会拉取全部启用源（真实网络 + API key），单次 5-15 分钟；建议在采集任务窗口执行，失败源已按源隔离（单源失败不阻断其他源）。
