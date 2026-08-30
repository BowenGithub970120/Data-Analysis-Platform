# 事故复盘：router_registry 启动报错（article 残留引用）

**日期**：2026-08-29 **工作流**：工作流 3（事故响应） **参与成员**：Cody（代码审查师）/ Rex（SRE 工程师）/ Tessa（测试专家）

---

## 📌 TL;DR（执行摘要）

- 整体结论：**已修复并验证**。根因是 2026-08-20 审计删除 article 孤儿应用包后，`backend/core/router_registry.py:174` 的 `_DDD_ROUTER_MODULES` 仍显式引用其 controllers 模块，导致每次启动刷一条 `No module named 'backend.src.apps.article'` ERROR。
- 严重度分布：🔴严重 0 项 / 🟠高 0 项 / 🟡中 1 项（启动日志 ERROR 噪音）/ 🟢低 2 项（死代码残留、静态守卫缺失）
- 阻塞：**非阻塞** —— import 异常被 `_discover_routers_in_module` 兜底捕获，服务可正常启动，无可用性影响（SEV-4）。
- 已交付：registry 残留引用清除 + ModuleNotFoundError 降级守卫 + 前端死配置清理 + 3 组回归测试（24 用例全绿）。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                |
| ---------- | ------------------------------------------------------------------- |
| 整体评级   | 🟢 通过（已修复并验证）                                             |
| 阻塞项数量 | 0                                                                   |
| 关键行动项 | 4 条（本次完成 3 条，1 条跟进）                                     |
| 建议下一步 | 部署重启验证 + 排期清理 article_management.db 残留注册（P2 跟进项） |

---

## 事故时间线

| 时间 | 事件 |
| --- | --- |
| 2026-08-20 | 审计删除 `backend/src/apps/article/` 孤儿包（commit `26d6d6fa`，删除前已备份，符合铁律） |
| 2026-08-20 之后 | 每次后端启动，`router_registry` 尝试 import 已删除的 `backend.src.apps.article.api.controllers`，刷 1 条 ERROR + 完整堆栈 |
| 2026-08-29 | 用户反馈该启动报错 → 工程保障团队介入：SRE 分诊（SEV-4）、Cody 排查残留清单、Tessa 设计回归测试 |
| 2026-08-29 | 完成修复：删残留引用、降级 ModuleNotFoundError、清理前端死配置；验证 `register_routers` 正常注册 86 routers / 66 modules / 24 domains，无 Failed to import |

## 影响范围

- **可用性**：无影响。`_discover_routers_in_module` 兜底 except → 返回 []，服务正常启动。
- **功能**：article 为孤儿应用，无前端/后端消费者；其 `/api/v1/articles/*` 端点本就无人调用，删除后为路径 404，无影响。
- **日志**：每次启动 1 条 ERROR + 完整堆栈（`exc_info=True`），污染日志与告警系统，可能掩盖真实异常。

## SEV 评级

**SEV-4（低影响 / 日志噪音）** —— 判定依据：不阻断启动、不损害可用性、不涉及数据读写、无用户影响。仅产生周期性错误日志。Rex 分诊结论：P0 无；P1 清理 registry 残留 + 前端死配置；P2 增加"残留引用检查"守卫。

## 根因（5 Why）

| Why | 回答 |
| --- | --- |
| 1. 为什么报错？ | router_registry 启动时 import `backend.src.apps.article.api.controllers` 失败 |
| 2. 为什么 import 这个模块？ | `_DDD_ROUTER_MODULES`（显式注册列表）仍列出该模块 |
| 3. 为什么列表里有它？ | article 应用包已删除，但 registry 列表未同步删除对应条目 |
| 4. 为什么没同步？ | 删除流程（`git rm` 包 + 备份）没有"registry / 注册表残留引用检查"守卫，删包后无人发现残留 |
| 5. 为什么没被发现？ | 异常被兜底吞掉只留 ERROR 日志，服务照常启动，无 CI/测试断言"registry 无 Failed to import" |

## 修复内容（已落地）

| # | 文件:行 | 变更 | 依据 |
| --- | --- | --- | --- |
| 1 | `backend/core/router_registry.py:174` | 删除 `_DDD_ROUTER_MODULES` 中的 article 条目（根因） | Cody 必删项 |
| 2 | `backend/core/router_registry.py:250` | 过时注释"4 个域"→"3 个域"，移除 article 提及 | Cody |
| 3 | `backend/core/router_registry.py:307` | 删除死映射 `"article": "Article"`（模块已删，路径推断不可达） | Cody |
| 4 | `backend/core/router_registry.py:360-364` | `ModuleNotFoundError` 降级 WARNING（仅 import 缺失），其余异常保持 ERROR + exc_info —— 防止同类残留再刷 ERROR 堆栈 | Cody 建议 + Rex P2 守卫 |
| 5 | `src/config/app.config.ts:112` | 删除死配置 `ARTICLES: '/api/v1/articles'`（全前端无引用，已核实） | Rex P1 建议 |

**审查意见修正（重要）**：Cody 建议同步删除 `core/permissions.py:183-263` 的 9 条 `article:*` 权限码，但主理人核验发现 **6 条仍被活跃代码引用**（`src/apps/crawler/api/controllers.py:161/179/205` 使用 `article:article:add/edit/delete`；`src/apps/crm/api/controllers.py:379/410/435` 使用 `article:category:add/edit/delete`）。若删除将导致 `require_perm` 运行时解析失败。**未删除，保持原样** —— 成员结论经核验后修正采信。

## 验证结果

1. **启动验证**：`python -c "from backend.core.router_registry import register_routers; from fastapi import FastAPI; app=FastAPI(); register_routers(app)"` → 无任何 "Failed to import" ERROR，正常输出 `Registered 86 routers from 66 modules (24 domains)`。
2. **残留扫描**：源码中 `src.apps.article` 仅剩 `htmlcov/` 生成的旧覆盖率报告（生成物，非源码，重新跑覆盖率即更新）。
3. **回归测试**：新增 `backend/tests/test_router_registry_discovery.py`，**24 用例全部通过**（112s）：
   - 用例 A：残留模块存在时 `register_routers` 不抛异常、路由数不变、无 ERROR、恰有 1 条 WARNING 指明模块名；
   - 用例 B（parametrized ×2）：`ModuleNotFoundError` → WARNING / 返回 []；`RuntimeError` → ERROR / 返回 []；
   - 用例 C（parametrized ×21）：静态守卫 —— `_DDD_ROUTER_MODULES` 中每个模块必须可导入（防删包漏 registry 复发）。

## 预防措施

- ✅ **运行时守卫**：ModuleNotFoundError 降级 WARNING，残留引用不再刷 ERROR 堆栈（已落地）。
- ✅ **静态守卫测试**：`_DDD_ROUTER_MODULES` 逐模块可导入断言，下次删应用漏清理 registry 时 CI 直接点名失败模块（已落地）。
- ⏳ **数据库残留清理**（P2 跟进）：`db/db_init.py:39`、`core/config.py:237-238`（DB_PATH_ARTICLE）、`db/migrate_to_pg.py:65` 仍注册 `article_management.db`；删除需同步改 `tests/test_config.py:102`、`tests/test_config_extended.py:226-229`，建议排期处理。
- ⏳ **删除 SOP 沉淀**：建议把"registry / source_catalog / 前端 API_PREFIX 残留引用检查"加入应用删除清单（本次即通过该思路补齐）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 重启后端进程验证启动日志干净（改码后须手动重启，reload 依赖 APP_ENV=development） | 开发 | P0 | 立即 |
| 2 | 提交本次变更（router_registry.py + app.config.ts + 新测试文件） | 开发 | P1 | 当日 |
| 3 | 排期清理 article_management.db 残留注册（db_init / config / migrate_to_pg + 同步 2 个测试文件） | 开发 | P2 | 下个迭代 |
| 4 | 将"registry / 注册表残留引用检查"纳入应用删除 SOP | 开发 | P2 | 下个迭代 |

---

## ⚠️ 待完善 / 已知局限

- `htmlcov/` 旧覆盖率报告仍显示 article 残留行（生成物，重跑覆盖率即覆盖；如无需保留可清理，删除前按铁律备份）。
- 本次未修改 `core/permissions.py`（9 条 `article:*` 权限码保留，因 crawler/crm 应用仍在使用）—— 若未来 crawler/crm 的 article 管理端点下线，再一并清理。
- Docu（技术文档师）未参与本次 SEV-4 小事故复盘（按灵活适配原则精简团队）。
- 工作区存在其他未提交的历史改动（australia_mla / mars_adapter / test_data_integrity 等），与本次事故无关，提交时请按文件分开。

---

## 📚 数据来源 & 成员产出索引

- **Rex（SRE 工程师）**：SEV-4 分诊、影响范围、处置优先级、验证命令、回滚评估（git `26d6d6fa` 可还原 article 包）。
- **Cody（代码审查师）**：router_registry.py 3 处修复清单（:174 / :250 / :307）+ 可选清理项（permissions / db 注册）+ 防御改进建议。
- **Tessa（测试专家）**：回归测试方案（2 用例 + 静态守卫 + caplog 注意点），已按方案实现 `test_router_registry_discovery.py`。
- **主理人核验**：permissions 权限码实际引用核验（crawler/crm 6 处）、前端 ARTICLES 死配置引用核验、diff 与测试结果复核。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
