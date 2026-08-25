# cattle_global 三阶段收口报告（FAO 灌数 / GRACE 接入 / 代码层遗留）

**日期**：2026-08-25 **工作流**：工作流 1（修复 + 验证闭环） **参与成员**：Cody（代码审查师，执行）；主理人甄宇航（编排 + 独立数据级验收）

---

## 📌 TL;DR（执行摘要）

- 三阶段全部完成并验收：**FAO Trade 灌数（12,814 行/241 国）→ GRACE 接入（2,032 行/8 牧区）→ 代码层遗留 7 项闭环**。
- 过程中 2 次被主理人抽查打回并纠正：①Item 1 原方案会误删 58 行真实数据（名称变体配对修正为 944/17/27）；②Item 2 全表 ×1000 引入"国家值 > 全出口总额"数学错误（回滚后查明根因=旧 `_num` **选择性缩水**，≥1000 行才缩水，重设计为基于官方 serie 真值的方案 A+B）。
- 严重度分布（本次处理）：🔴 5 / 🟠 3 全部修复闭环；当前无未修复缺陷。
- 阻塞 / 非阻塞：**无阻塞**；遗留项（非阻塞）见行动清单。

---

## 🎯 核心结论卡片

| 项目       | 内容                               |
| ---------- | ---------------------------------- |
| 整体评级   | 🟢 通过（可提交）                  |
| 阻塞项数量 | 0                                  |
| 关键行动项 | 4 条（commit + 3 遗留）            |
| 建议下一步 | 用户 commit 全部改动；例行调度验证 |

---

## ✅ 第一步：FAO Trade 全量灌数（已验收）

| 验证项         | 结果                                                              |
| -------------- | ----------------------------------------------------------------- |
| 落库           | `cattle_fao.db.faostat_trade`：**12,814 行 / 241 国 / 1961-2024** |
| source         | 100% 'FAOSTAT'，0 污染                                            |
| 重复 / 幂等    | 0 组（UNIQUE(country_code,date,source)，可重复跑）                |
| 中国(156) 2024 | 进口 3,590,018 t / 出口 14,772 t ✓                                |
| 印度(356) 2024 | 进口 18 t / 出口 1,120,403 t ✓                                    |
| 备份           | `_backups_faostat_trade_2026-08-25/`（行数 MATCH）                |

**根因（比预想深一层）**：M49 列值带前导撇号（`'004`）→ 旧代码 `isdigit()` 恒 False → 仅 18 个手工映射国家落库（996 行）。修复：strip 前导撇号 + **流式读取** 2.4GB CSV（内存风险消除）+ 保留小写 Element 归一化；落库位置按归属规范统一 `cattle_fao.db`。

## ✅ 第二步：GRACE 数据接入（已验收）

| 验证项             | 结果                                                          |
| ------------------ | ------------------------------------------------------------- |
| 落库               | `cattle_climate.db.grace_tws`：**2,032 行 / 8 牧区 × 254 月** |
| 日期 / 值域        | 2002-04 ~ 2026-03；min -40.6 / max +35.9 cm（物理合理）       |
| source             | 100% `GRACE_GSFC`（不冒充 JPL）                               |
| 重复 (region,date) | 0                                                             |
| 备份               | `_backups_grace_2026-08-25/`（43 表行数 MATCH）               |

**数据源决策**：JPL 需 Earthdata 凭证（环境无）→ 用户拍板 **NASA GSFC mascon**（官方匿名可下载，物理量一致）。转换脚本 `data/grace/_convert_mascon_nc_to_grid_csv.py`。顺带修 4 个 bug：文件名不一致、`proxy_url` NameError、月份换算 round→floor（255 月曾被折叠 204）、`_GRACE_CSV` 路径深度。

## ✅ 第三步：代码层遗留 7 项（全部闭环）

| # | 项 | 结论 |
| --- | --- | --- |
| 1 | P4 历史复制（2011-2025 各 3月=2月/9月=8月） | **944 UPDATE + 17 DELETE + 27 INSERT**（P3 权威重建；名称变体模糊配对防误删 58 行真实数据）。验证：3/9 月 P4==P3 mismatch=0、非 3/9 月 0 影响 |
| 2 | destino/mercados 缩水 + 2026-06 复制 | **根因=旧 `_num` 选择性缩水**（源值≥1000 带千分位点被缩水、<1000 本就正确）→ 方案 A（2011-2025 用官方 serie 逐行因子，5,637 行）+ 方案 B（2026-01..05 小数启发式+和锚定）+ 删 2026-06 复制 17 行 + feature_bridge 标签改"千美元"。验证：destino 各国之和==Total==P5（184,422 差=0）；mercados 2026-01 Total==市场和（213,593 差=0）；value<1 残留=0 |
| 3 | argentina_mag row_hash | 无需改动（mag*\*/ipcva*\* 已有 row_hash PK 唯一索引，0 dup） |
| 4 | japan_estat 出口耗时 | `_fetch_timeout` 600→3600 + 双流向 + `_trade_row_exists` 增量跳过（冷启动 3520s<3600s） |
| 5 | EXPO_P1/P4 端点 | 确认无程序化端点（getdestinos/getmercados 空体），unavailable+告警正确 |
| 6 | grace 收尾 | `_simulate_grace` **保留**（治理护栏）；uncertainty_cm 高成本不接入（docstring 记录） |
| 7 | faostat 注释 | 无残留矛盾（cattle_fao.db 一致） |

**Item 2 关键教训**：8/24 修复 `_num` 后，历史行是旧解析结果（选择性缩水）；"全表 ×1000"会把本来正确的行（<1000）放大——必须用官方真值逐行判定。科迪下载 INAC 官方 serie（`Año|Mes|Mercado|País|Tons. Peso canal|Miles de USD`）实测后重设计，全部基于真值。

## 🧪 独立验收（主理人抽查，非科迪自报）

- destino 2025-01：China=45,219 / US=73,776 / PANAMÁ=972（保持）✓；各国之和 == Total == P5（184,422，0 mismatch）
- mercados 2026-01：Total=213,593 == 市场 dolares 和（差=0）✓
- 2026-06 mercados=0 残留、2026-05=17 ✓；value<1 残留 0 ✓
- Item 1 保持：P4=5,661 行、2025-03 P4==P3=186,792 ✓
- feature_bridge L137 label / L141 unit_note 已改"千美元" ✓

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | **commit 全部改动**（faostat/grace/uruguay_adapter + 测试 + feature_bridge 标签 + 修复脚本） | 用户 | P0 | 用户决定 |
| 2 | mercados 2026-05 dolares Total 行缺失（源缺口，市场行已自洽=1,089,404）；如需补插 Total 后续决策 | Cody + 用户 | P2 | 后续 |
| 3 | 2026-01..05 方案 B 为启发式（serie 未覆盖）：下次 INAC 发布官方真值后用真值复核 subset-sum 结果 | Cody | P2 | INAC 更新后 |
| 4 | 例行验证：fetch-all 真实全量（含 japan 双流向耗时预算）、治理脚本全绿 | Rex + Cody | P2 | 例行 |

---

## ⚠️ 待完善 / 已知局限

- **未 commit**：全部改动停留工作区，待用户提交。
- **FAO**：数据至 2024（2025 未发布）；33 个区域聚合体（无 M49）跳过属口径设计。
- **GRACE**：GSFC 非 JPL（切 JPL 需 Earthdata 凭证）；`uncertainty_cm` 恒 NULL（无下游消费）。
- **uruguay**：2026-06 源缺失（已删复制行）；2026-07 有 27 行 P3 累计 vs P4 月度口径差异（备查未动）；mercados 2026-05 Total 缺失。
- **历史遗留**：2026-08-24 前其他库潜在同型问题（选择性缩水模式）未全局排查——如需可另立任务扫描全部表。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）：FAO 灌数报告 / GRACE 调研+接入报告 / 第三步 7 项分批报告（m3 排查、缩水调查、serie 源格式实测、方案 A+B 执行）。
- 主理人（甄宇航）：多轮独立 SQLite 抽查（FAO 行数/国家、GRACE 8 牧区、Item1 P4==P3、Item2 各国之和==Total==P5、feature_bridge 标签）；2 次纠错打回（75 行误删风险、×1000 数学错误）。
- 备份链：`_backups_faostat_trade_2026-08-25/`、`_backups_grace_2026-08-25/`、`_backups_uruguay_m3_2026-08-25/`、`_backups_uruguay_expo_shrink_2026-08-25/`（回滚前）、`_backups_uruguay_expo_caliber_2026-08-25/`（最终）。
- 真值文件：`_tmp_serie_destino_c7938.xlsx`（INAC 官方）；修复脚本 `_fix_expo_caliber.py`、`_scan_uruguay_m3_duplicates.py`。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
