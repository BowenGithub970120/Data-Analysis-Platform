# 爬虫注册表并发遍历崩溃 — 代码审查与修复报告

**日期**：2026-08-03 **工作流**：工作流 1（全面代码审查）+ Bug 修复实施 **参与成员**：Cody（code-reviewer）、Zhen（主理人编排）、实施 agent（impl-crawler-registry）

---

## 📌 TL;DR（执行摘要）

- 整体结论：后端 `CRAWLER_REGISTRY` 全局注册表在并发请求下因惰性导入新爬虫模块导致 `RuntimeError: dictionary changed size during iteration`，已用「加锁 + 线程安全快照」最小化修复，线程安全正确。
- 严重度分布：🔴严重 0 项 / 🟠高 0 项 / 🟡中 3 项 / 🟢低 0 项
- 阻塞 / 非阻塞：无阻塞项。审查结论「有条件通过」，非阻塞项为可维护性改进（清理 F401 已完成）。
- 验证：`py_compile` 三文件通过；全局 grep 确认无遗漏的不受保护遍历点。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                          |
| ---------- | ------------------------------------------------------------- |
| 整体评级   | 🟢 通过（清理后）                                             |
| 阻塞项数量 | 0                                                             |
| 关键行动项 | 3 条                                                          |
| 建议下一步 | 启动期 eager import 整个 miniapp 包，消除硬编码双点导入脆弱性 |

---

## 🔍 审查发现（按严重度排序，含修复状态）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 状态 |
| --- | --- | --- | --- | --- | --- |
| 1 | 🔴(根因已修) | 正确性/并发 | `services.py:421` / `controllers_process.py:356` | `for ... in CRAWLER_REGISTRY.values()/.items()` 在并发惰性导入时字典 resize → RuntimeError | ✅ 改用加锁快照 |
| 2 | 🟡(已修) | 可维护性/Lint | `services.py:418` / `controllers_process.py:353` | 清理后 `CRAWLER_REGISTRY` 导入未使用（F401） | ✅ 已移除 |
| 3 | 🟡 | 可维护性 | `services.py:415-416` / `controllers_process.py:351-352` | 爬虫模块集合（abagui+cokuai）在两处硬编码显式 import，新增爬虫易漏 | 建议启动期自动发现 |
| 4 | 🟡 | 契约 | `base_crawler.py` | 缺"遍历注册表一律走快照"全局契约注释 | 建议补充 |

---

## 🏗️ 架构影响评估

### 根因

`backend/crawlers/miniapp/base_crawler.py` 的 `CRAWLER_REGISTRY` 是模块级全局 dict，子类在**模块导入时**经 `__init_subclass__` 自动注册。FastAPI 线程池处理同步请求，并发请求触发另一爬虫模块（如 cokuai）惰性导入 → 向同一 dict 写新键 → 另一线程正在进行的遍历抛 `RuntimeError: dictionary changed size during iteration`。

### 修复方案（最小化、线程安全）

1. `base_crawler.py` 新增模块级 `_REGISTRY_LOCK = threading.Lock()`
2. `__init_subclass__` 加锁写入注册表
3. 新增两个快照函数，在持锁期间 `list()` 复制：
   - `snapshot_registry() -> list[type]`
   - `snapshot_registry_items() -> list[tuple[str, type]]`
4. `services.py:421` 改 `for crawler_cls in snapshot_registry()`
5. `controllers_process.py:356` 改 `for miniapp_id, crawler_cls in snapshot_registry_items()`
6. 两处补 `import backend.crawlers.miniapp.cokuai_crawler` 确保统计完整性（否则快照只含 abagui，漏 cokuai）

### 线程安全论证

注册与快照共用同一把非可重入锁，二者互斥，无嵌套获取、无锁顺序反转 → 无死锁；快照在持锁期间复制，复制过程不会遇 dict resize。CPython GIL 下 `.get()`（scheduler）为原子操作，无需改。

---

## 🧪 验证结果

- `python -m py_compile` 对 `base_crawler.py` / `services.py` / `controllers_process.py`：退出码 0，无语法错误
- 全局 grep `CRAWLER_REGISTRY\.(values|items|keys)\(\)`：仅命中 `base_crawler.py` 内两个受锁保护的快照函数
- `scheduler.py:728/737` 仅用 `.get()` 与 import，非遍历，无需改

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 在 `miniapp/__init__.py` 或应用启动钩子 eager import 全部 `*_crawler` 模块，消除硬编码双点导入脆弱性 | 开发 | P2 | 下迭代 |
| 2 | 在 `base_crawler.py` 补充线程安全契约注释：「遍历注册表一律走快照函数」 | 开发 | P2 | 下迭代 |
| 3 | 加并发回归测试：多线程并发调用 `_get_wechat_miniapp_stats` + 另一线程 import 新爬虫，断言不抛 RuntimeError 且快照含全部已注册爬虫 | Tessa/开发 | P2 | 下迭代 |

---

## ⚠️ 待完善 / 已知局限

- 当前仅 abagui + cokuai 两个小程序爬虫，硬编码双点 import 正确；新增第三个爬虫时必须同步改 services/controllers 两处，否则静默漏统计（无报错）。行动项 1 可根除该脆弱性。

---

## 📚 数据来源 & 成员产出索引

- 实施 agent（impl-crawler-registry）原始产出：3 文件改动 + py_compile + grep 遍历点清单
- Cody（代码审查师）二审产出：有条件通过，指出 F401 未使用导入（已清理）+ 2 个后续改进项
- 原始报错日志：`services.py:421` RuntimeError dictionary changed size during iteration

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
