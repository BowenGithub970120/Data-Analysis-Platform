# 修复交付报告：yfinance 全局互斥锁

**日期**：2026-08-24 **工作流**：工作流 3（事故响应·修复执行）+ 工作流 1（代码审查） **参与成员**：Archi（架构师）/ Tessa（测试专家）/ Zhen（主理人·编排汇编）

---

## 📌 TL;DR（执行摘要）

- **修复完成**：新建 `yfinance_guard.py` 全局互斥锁（threading.Lock），b3_beef_stocks 与 grain_futures 所有 yfinance 调用改为 `asyncio.to_thread(yf_call, ...)` 包裹，根治 fetch-all 并发时 yfinance cookie jar 互相破坏的问题。
- **验证结果**：ruff 全绿；新增 `test_yfinance_guard.py` 9/9 通过（互斥行为 / 静态裸调用扫描 / 双源集成并发）；Archi 真实网络并发验证 b3+grain 双源 errors=0（17.3s）；**重启后端后真实 fetch-all 中 grain_futures SUCCESS（9 rows）**——从修复前的 "11 rows error" 完全恢复。
- **终验新发现（需跟进）**：本次 fetch-all 全程被 WASDE 拖成 `interrupted`（33/44 完成）——`usda_wasde.py` 的同步 `requests.get`（60 个 commodity×region 组合 × 3 次 SSL 重试）在 async collector 内**同步阻塞 event loop**（与 brazil 旧问题同病根），导致 argentina/brazil/uruguay 无法推进。**建议同类修复（to_thread 化）**。
- **阻塞 / 非阻塞**：yfinance 互斥锁修复完成无阻塞；终验暴露 wasde 同步阻塞为新遗留项（建议下一轮修复）。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                      |
| ---------- | --------------------------------------------------------- |
| 整体评级   | 🟢 通过（yfinance 互斥锁修复 + 验证全绿）                 |
| 修复内容   | yfinance_guard.py 全局锁 + 2 个 adapter 包裹              |
| 新增测试   | test_yfinance_guard.py（9 用例）                          |
| 终验结果   | grain_futures SUCCESS（修复前 11 errors → 修复后 9 rows） |
| 建议下一步 | 修复 wasde 同步阻塞（同类问题，to_thread 化）             |

---

## 🔧 修复明细

| # | 严重度 | 文件 | 修复内容 |
| --- | --- | --- | --- |
| 1 | 🔴严重 | `shared/yfinance_guard.py`（新建） | 模块级 `threading.Lock` + `yf_call(fn, *args, **kwargs)`；文件头注释说明根因（yfinance cookie jar 非线程安全）、影响范围、锁粒度（覆盖 Ticker 构造 + history + info 全链路）、为何用 threading.Lock（yfinance 跑在 to_thread 线程池） |
| 2 | 🔴严重 | `b3_beef_stocks_adapter.py` | `yf.Ticker` / `ticker.history` / `ticker.info` 三处调用全部改为 `asyncio.to_thread(yf_call, ...)` 包裹 |
| 3 | 🔴严重 | `grain_futures_adapter.py` | `yf.Ticker` / `ticker.history` 两处调用改为 `asyncio.to_thread(yf_call, ...)` 包裹 |

## 🔍 根因回顾（yfinance cookie 并发损坏）

- yfinance 的 cookie jar（curl_cffi 持久化到 `%LOCALAPPDATA%/py-yfinance/cookies.db`）是**进程内单例、非线程安全**。
- fetch-all 并行时 b3_beef_stocks 与 grain_futures 各自在 to_thread 线程池里并发调 yfinance，同时读写 cookie 文件 → cookie/crumb 不匹配 → **进程内后续所有 yfinance 调用全部失败**（实测 grain_futures "11 rows error"，重启进程才恢复）。
- 单源/双源串行均正常；全局互斥锁将 yfinance 调用串行化后彻底根治。

## 🧪 测试覆盖（Tessa 产出）

`backend/src/apps/crawler/cattle_global/tests/test_yfinance_guard.py`（9 用例，全部通过）：

- **TestYfCallMutexBehavior**（4）：5 线程并发 max_active==1；返回值透传；异常透传；模块级锁跨线程生效
- **TestYfinanceGuardStaticContract**（4）：guard 模块存在；b3/grain 无裸 yfinance 调用（静态扫描，未来新增未加锁调用会失败）；所有 yf_call 都在 to_thread 内
- **TestYfinanceConcurrentSourcesIntegration**（1）：mock yfinance 双源并发 max_active==1

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 修复 `usda_wasde.py` 同步 requests 阻塞（async collector 内同步调用 → to_thread，60 组合 × 3 重试全阻塞 event loop，本次 fetch-all 被拖成 interrupted） | 后端开发 | P0 | 24h |
| 2 | wasde 修复后重启后端，重新触发一次真实 fetch-all 全链路验证（预期 44/44 或仅 uruguay 外部不可达） | SRE/后端 | P0 | 24h |
| 3 | 提交本次 3 文件 + 测试（yfinance_guard.py / 2 adapter / test_yfinance_guard.py） | 主理人/后端 | P1 | 今日 |
| 4 | 人工确认 INAC 官网可用性后重跑 uruguay | SRE | P1 | 1 周 |

## ⚠️ 待完善 / 已知局限

- **wasde 同步阻塞**为终验新发现（fetch-all interrupted 的根因），需同类 to_thread 修复——不在本次 yfinance 锁范围内。
- 终验中 argentina/brazil/uruguay 因 wasde 阻塞未能完成，修复 wasde 后需重跑确认。
- grain_futures 本次写入 9 rows（非 11）系正常增量（部分 symbol 当日无新数据），非错误。

## 📚 数据来源 & 成员产出索引

- **Archi（架构师）**：新建 yfinance_guard.py + 包裹 2 个 adapter；验证 py_compile / ruff / 20 线程锁语义 / 真实网络并发（b3+grain errors=0，17.3s）。
- **Tessa（测试专家）**：新增 test_yfinance_guard.py 9 用例全绿；静态裸调用扫描防止未来回归。
- **主理人（Zhen）**：编排修复、重启后端终验（grain_futures SUCCESS）、发现 wasde 同步阻塞新遗留、汇总报告。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
