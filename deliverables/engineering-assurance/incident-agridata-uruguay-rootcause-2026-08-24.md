# 深度排查报告：agridata / uruguay 失败根因（用户质疑"之前能拿到"）

**日期**：2026-08-24 **工作流**：工作流 3（事故响应·深度排查） **参与成员**：Rex（SRE 现场验证）/ Cody（代码审查+修复）/ Zhen（主理人·编排汇编）

---

## 📌 TL;DR（执行摘要）

- **用户质疑完全正确**：agridata 与 uruguay **均非外部源站故障**——现场直连测试证明两个源站在线、可响应、可返回完整数据。之前判定"外部不可达"是**误判**，真根因是**本地代码过时**。
- **agridata 真根因**：adapter 传非法参数 `categories=liveAnimals,carcasses`（EU API 合法值是牛肉类别名如 Bulls/Cows）→ 服务端恒定 500 `"One or more carcass category has a mismatch"`；另有硬编码 `endDate=01/07/2026` 把数据截断在 7 月初（API 实际已发布到 8 月中旬）。**修复：去 categories + endDate 动态化，实跑插入 5224 行（含 week33 新数据）**。
- **uruguay 真根因**：INAC 官网 2026 改版，旧版 Playwright selector（`#tabs-expo-*`/`#tabs-faena-*`）全部失效 → 6 EXPO 面板 × 2 次重试 × 60s = 720s > 600s 总预算 → 整体超时，连可用的周度 xlsx 直链（实测可下载 1128 行、最新 08-15）都执行不到。**修复：周度直链优先 + 改版检测自动跳过失效面板 + 连续失败快速放弃，端到端 29s 完成、插入 33595 行**。
- **阻塞 / 非阻塞**：两个源修复完成并已提交（commit `369465c4`）；无阻塞项。

---

## 🎯 核心结论卡片

| 项目     | 内容                                                  |
| -------- | ----------------------------------------------------- |
| 整体评级 | 🟢 通过（两源真根因修复 + 实跑验证）                  |
| 误判纠正 | "外部不可达"→ 实为"本地代码过时"（用户质疑成立）      |
| agridata | 去 categories + endDate 动态化 → 实跑插入 **5224 行** |
| uruguay  | 周度直链优先 + 改版检测 → 29s 完成、插入 **33595 行** |
| git 提交 | `369465c4`（2 文件，+218/-150）                       |

---

## 🔍 现场验证证据（Rex）

| 验证项 | 命令/现象 | 结果 |
| --- | --- | --- |
| agridata 直连（无 categories） | curl `api.tech.ec.europa.eu/agrifood/api/beef/prices` | ✅ HTTP 200，返回真实数据（奥地利 week33） |
| agridata 带 categories | `categories=liveAnimals,carcasses` | ❌ HTTP 500 恒定复现，body：`"One or more carcass category has a mismatch."` |
| agridata 经代理 | 同款 aiohttp 走代理 | 同样 500（与代理/UA/headers 无关，纯参数问题） |
| uruguay 官网 | curl `www.inac.uy/inac/diae/expo.html` | ✅ HTTP 200（~1.4s，23KB） |
| uruguay 周度直链 | curl `evolucion-semanal-de-faena.xlsx` | ✅ HTTP 200（287KB 完整，1136 行，Bovinos/Ovinos 双 sheet） |
| uruguay selector | grep 页面 `#tabs-expo-*` | ❌ **页面中不存在**（INAC 已改版为 queryform-panel 结构） |
| 代理 17891 → inac.uy | 多轮 curl | ⚠️ 约 40% 失败、间歇连接重置（次要加剧因素） |

## 🔍 超时账（为什么 uruguay 600s 超时）

- 旧逻辑：6 EXPO 面板 + 7 FAENA 面板 = 13 面板 × `_click_panel`（60s wait × 2 次重试 = 120s/面板）= **1560s 理论最坏**，远超 fetch-all 的 600s 总预算 → 整体被 `asyncio.wait_for` 掐断。
- 且面板 selector 已失效 → 每个面板空等 120s → 即使只跑 EXPO 6 面板也已 720s > 600s。
- **周度 xlsx 直链（无需 Playwright）被放在面板抓取之后** → 永远执行不到。

## 🔧 修复明细（Cody）

| 文件 | 修复 |
| --- | --- |
| `agridata_adapter.py` | ① 移除 `extra_params_fn=self._beef_extra_params`（不再传 categories，避免 500）；② `endDate` 硬编码 `01/07/2026` → `datetime.now().strftime("%d/%m/%Y")`（消除数据截断） |
| `uruguay_adapter.py` | ① **周度 xlsx 直链优先执行**（不再依赖 Playwright）；② 新增 `_has_legacy_panel_ui()` 改版检测——selector 不存在则整组跳过（不再空等）；③ 面板连续失败 ≥2 个提前放弃整组；④ `_download_xlsx` 超时 600→60s；⑤ `_click_panel` 超时回落 30s；⑥ Playwright 不可用时降级（直链仍可用） |

## 🧪 实跑验证（主理人复核）

| 源 | 修复前 | 修复后实跑 |
| --- | --- | --- |
| agridata beef | HTTP 500（重试 5 次失败） | ✅ **插入 5224 行**（含 week33 新数据，errors=0） |
| uruguay 周度 | 600s 超时（面板空等） | ✅ **插入 33595 行**（bovinos 1128 + ovinos 1128 + dressing 31339） |

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 重启后端（加载 agridata/uruguay 修复），下次 fetch-all 自然验证两源 SUCCESS | SRE/后端 | P1 | 下次触发 |
| 2 | follow-up：探明新版 INAC 纯 HTTP 通道（Rex 已发现），彻底去掉 Playwright 依赖 | 后端开发 | P2 | 后续迭代 |
| 3 | 数据治理遗留（mars/us_drought 元数据、ers_livestock_outlook）为审计会话产出，确认是否一并提交 | 主理人 | P2 | 待用户确认 |

## ⚠️ 待完善 / 已知局限

- EU API 探测中出现过间歇性 "SUSPENDED" 状态（外部限流疑似），属低频外部因素，非本次根因。
- 本地依赖代理 17891（VPN）对 inac.uy 约 40% 失败，周度直链建议直连（已修复路径不依赖代理）。
- 本次修复未覆盖新版 INAC 面板的完整适配（选择跳过而非重写 selector），月频/年频表暂依赖旧通道，建议 follow-up 用纯 HTTP 通道补齐。

## 📚 数据来源 & 成员产出索引

- **Rex（SRE）**：现场验证证据表（直连/代理/UA/selector 全套对比）、超时账计算、新版 INAC 纯 HTTP 通道发现。
- **Cody（代码审查师）**：两源代码审查根因定位 + 最小修复（2 文件）；py_compile/ruff/端到端验证。
- **主理人（Zhen）**：触发用户质疑复核、实跑验证（agridata 5224 行 / uruguay 33595 行）、提交 `369465c4`、汇编报告。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
