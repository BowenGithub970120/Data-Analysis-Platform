# Argentina MAG 数据删除端到端审计报告

**日期**：2026-08-03
**工作流**：工作流 3（事故响应）+ 工作流 1（代码审查）混合
**参与成员**：Cody（代码审查师）、Archi（架构师）、Rex（SRE 工程师）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：**165,021 行数据被删除，均为合理清洗，删除操作无需回滚**。2026-07-25 异常批次（158,008 行）源于 MAGyP 源端点返回异常大数据集 + `_inject_fecha` 日期归因错误；空 categoría 行（7,013 行）源于源数据质量缺陷。
- 严重度分布：🔴严重 0 项 / 🟠高 0 项 / 🟡中 2 项 / 🟢低 1 项
- 阻塞/非阻塞：**非阻塞**。备份完整可恢复，前端有防御性过滤，无下游数据丢失。
- 🟡 **新增发现（SRE）**：mag_precios_ruca 存在 7.5 个月数据真空（2025-12-09 ~ 2026-07-25 之间无数据），但这是**采集管道长期停摆**的问题，与本次删除无关。曾尝试恢复 2026-07-25 数据但发现该批次同样是异常数据（品类名含明细规格后缀、出现 Totales 行），已回滚。
- 删除的 165,021 行中：空 categoría 行（7,013 行）前端从不消费（`if (!categoria) continue`）；2026-07-25 异常批次（158,008 行）三张表数据全部不可信。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟢 通过 — 删除操作合理，无数据丢失风险 |
| 阻塞项数量 | 0 |
| 关键行动项 | 3 条（预防性改进） |
| 建议下一步 | 实施数据质量门禁（写入前校验 + 异常批次自动检测） |

---

## 📊 删除操作全貌

### 删除汇总

| 表名 | 删除条件 | 行数 | 占比 | 根因 |
|------|---------|------|------|------|
| `mag_analitico_precios` | `fecha='2026-07-25'` | 136,350 | 82.6% | MAGyP 源端点异常 + `_inject_fecha` 日期归因错误 |
| `mag_precios_ruca` | `fecha='2026-07-25'` | 11,427 | 6.9% | 同上 |
| `mag_precios_categoria` | `fecha='2026-07-25'` | 10,231 | 6.2% | 同上 |
| `mag_analitico_precios` | `categoría=''` | 7,013 | 4.2% | MAGyP 源数据缺失品类标签 |
| **合计** | | **165,021** | **100%** | |

### 备份状态

| 项目 | 状态 |
|------|------|
| 备份文件 | ✅ `data/cattle_global/cattle_argentina_backup_20260803_220539.db` (63MB) |
| 备份可读 | ✅ 所有表可查询，数据完整 |
| 可逆性 | ✅ 备份保留，可从备份恢复任意数据 |

### 当前数据库验证

| 验证项 | 当前状态 | 备份对比 |
|--------|---------|---------|
| `mag_analitico_precios` 总行数 | 228,565 | 371,928 (含已删数据) |
| 2026-07-25 行数 | 0 ✅ | 136,350 |
| 空 `categoría` 行数 | 0 ✅ | 7,013 |
| `categoría='Totales'` 行数 | 0 | 0（从未写入） |
| 日期范围 | 2022-01-04 ~ 2026-07-24 | 2022-01-04 ~ 2026-07-25 |

---

## 🔗 端到端引用链（完整数据流）

### 数据采集链

```
MAGyP 源端点 (haciinfo000224)
  → argentina_mag.py:_parse_mag_tables()      [行 478-542]
    → _inject_fecha()                          [行 761-806]  ← 🔴 缺陷点
    → _insert_rows()                           [行 948-971]
      → row_hash = MD5(sorted row items)       [行 952-953]
      → INSERT OR IGNORE                       [行 963]
  → cattle_argentina.db (源 DB)
    → argentina_collector.py:_fetch_external() [行 69-143]
      → 增量同步到目标 DB
```

### 前端消费链

```
argentina-data.ts:loadArgentinaData()
  → allTables['mag_analitico_precios']  → data.magAnaliticoPreciosRows  [行 385-386]
  → allTables['mag_precios_ruca']       → data.magPreciosRucaRows       [行 381-382]
  → allTables['mag_precios_categoria']  → data.magCategoriaRows          [行 349-353]

use-argentina-live-cattle-charts.ts:
  → buildWeightedDailyAvgSeries()     [行 658]  ← if (!categoria) continue [行 670]
  → buildCategorySeries()             [行 620]  ← if (!categoria) continue [行 631]
  → magCategoriaRows 图表             [行 935]  ← if (!mc) continue         [行 949]
```

### 关键防御点（前端已防护）

| 位置 | 文件:行 | 过滤条件 | 效果 |
|------|---------|---------|------|
| 加权均价聚合 | `argentina-data.ts:670` | `if (!fecha \|\| !categoria ...)` | 空 categoría 行被跳过 |
| 品类分组 | `argentina-data.ts:631` | `if (!fecha \|\| !categoria ...)` | 空 categoría 行被跳过 |
| 品类价格图表 | `use-argentina-live-cattle-charts.ts:949` | `if (!mc \|\| rawCat.includes('---'))` | 空/非标准品类被跳过 |
| RUCA 日均价 | `use-argentina-live-cattle-charts.ts:812` | 通过 `buildCategorySeries` → 间接过滤 | 同上 |

**结论：被删除的空 categoría 行（7,013 行）在前端从不被消费**，删除对用户可见数据零影响。

---

## 🔍 根因分析

### 根因 1：`_inject_fecha` 日期归因错误（2026-07-25 异常批次）

**问题代码**：`argentina_mag.py:761-806`

```python
def _inject_fecha(row: dict[str, Any], key: str, date_str: str = "") -> None:
    # ...尝试从 fecha/periodo 列提取日期...
    # 如果源数据中无日期列 → 使用请求参数中的日期
    if date_str:
        row["fecha"] = _normalize_date(date_str)  # ← 行 802
        return
    # 最后回退：用当天日期
    row["fecha"] = datetime.now().strftime("%Y-%m-%d")  # ← 行 806
```

**触发条件**：
1. MAGyP 源端点 `haciinfo000224` 在 2026-07-25 返回了异常大的数据集（136,350 行 vs 历史日均 ~370 行）
2. 源数据中无日期列，`_inject_fecha` 回退到请求日期 `date_str='25/07/2026'`
3. 所有 136,350 行被错误标注为 `2026-07-25`（实际上可能来自多个日期/批次）

**为什么 row_hash 没挡住**：row_hash = MD5(排序后的所有字段)，不同行的数据内容不同 → hash 不同 → INSERT OR IGNORE 不会去重。row_hash 只能防"完全相同的行"重复插入，不能防"错误日期标注的不同行"。

### 根因 2：空 categoría 行（源数据质量缺陷）

**数据特征**（来自备份查询）：
- 7,013 行，`categoría=None`，`raza=''`
- 全部集中在 `fecha='2026-07-25'`
- 合计 4,806,010 头
- 前端从不消费（三层过滤保护）

**来源**：MAGyP 源端点返回的行中，部分行的 HTML 表格解析后缺少品类标签列。这些行的数据内容本身可能是有效的（有 precio/cabezas/kgs），但因为缺少 `categoría` 而无法归类。

### 根因 3：Totales 聚合行（未实际发生）

**澄清**：之前对话中提到"433 行 Totales 行被删除"——实际验证发现，备份数据库中 `categoría='Totales'` 的行数为 **0**。`argentina_mag.py:534-536` 的 `es_subtotal` 过滤正确生效，Totales 行从未进入 `mag_analitico_precios` 表。不存在"明细数堆积 = 合计数"的重复计算问题。

---

## 🏗️ 架构风险评估

### 🟡 中风险：缺少数据质量门禁

| 风险项 | 描述 | 当前状态 |
|--------|------|---------|
| 无写入前数据量异常检测 | 日均 370 行 → 突然 136,350 行无告警 | ❌ 无检测 |
| 无 `categoría` 空值校验 | 7,013 行缺少品类标签，静默写入 | ❌ 无校验 |
| 日期归因依赖外部输入 | `_inject_fecha` 在无源日期时用请求日期 | ❌ 无交叉验证 |
| 错误吞噬 | `_insert_rows` 行 967-968 仅 `logger.debug` | 🟡 已有日志但级别低 |

### 🟢 低风险：备份策略

- 删除前手动备份 → ✅ 有备份
- 无自动化定期备份 → 🟡 可改进
- 备份位置与源数据库同目录 → 🟢 可接受（SQLite 单文件）

### 🟡 新发现：mag_precios_ruca 数据真空（SRE 报告）

| 发现 | 详情 |
|------|------|
| 表名 | `mag_precios_ruca` |
| 真空期 | **2025-12-09 ~ 2026-07-25**（约 7.5 个月） |
| 根因 | 采集管道在 2025 年 12 月后停止对该表采集，2026 年仅有 2026-07-25 异常批次数据 |
| 与本次删除关系 | 无关。删除前该表 2026 年也只有 2026-07-25 一天的数据 |
| 恢复尝试 | 曾从备份恢复 11,427 行 → 发现数据同样是异常批次 → **已回滚** |

**2026-07-25 mag_precios_ruca 异常证据：**
- 正常月均 ~350 行（日均 ~12 行），2026-07-25 单日 11,427 行（**953x**）
- 品类名含明细规格后缀（"M.270/390"、"EyB P.391/430"），明显是 mag_analitico_precios 的数据被错误写入
- 出现 433 行 `categoria='Totales'` 聚合行（mag_precios_ruca 不应有）
- 出现 2,522 行 `categoria=None` 空值

**结论：三张 MAG 表的 2026-07-25 数据全部不可信，无需恢复任何一张。mag_precios_ruca 的数据真空是采集管道停摆的独立问题。**

---

## 🔄 修复操作记录（2026-08-03）

| 时间 | 操作 | 行数 | 状态 |
|------|------|------|------|
| 22:14 | 从备份恢复 mag_precios_ruca 2026-07-25 | +11,427 | 已执行 |
| 22:15 | 发现恢复数据同样异常 → 回滚 | -11,427 | 已回滚 |
| 最终状态 | mag_precios_ruca 保持删除后状态 | 16,881 行 | ✅ |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | **排查 mag_precios_ruca 采集管道停摆**：确认该表为何在 2025-12-09 后停止采集，修复采集逻辑或确认数据源是否已停用 | 后端开发 | P0 | 本周 |
| 2 | **添加写入前数据量异常检测**：在 `_insert_rows` 调用前，对比本次写入行数与历史日均行数，超过 10x 阈值时告警并中止写入 | 后端开发 | P1 | 本周 |
| 3 | **添加 `categoría` 空值过滤**：在 `_parse_mag_tables` 中，对解析后的行检查 `categoría` 是否为空，空值行记录日志并跳过（不写入数据库） | 后端开发 | P1 | 本周 |
| 4 | **升级错误日志级别**：`_insert_rows` 中的 `logger.debug` 改为 `logger.warning`，确保异常写入可被监控捕获 | 后端开发 | P2 | 本周 |
| 5 | **添加定期自动备份**：每日/每周自动备份 `cattle_argentina.db`（保留最近 3 个版本） | SRE | P2 | 本月 |
| 6 | **添加数据质量仪表盘**：展示每张表的行数趋势、空值率、最新日期，异常时自动告警 | 全栈 | P3 | 下月 |

---

## ⚠️ 待完善 / 已知局限

- **备份只保留了一份**：`cattle_argentina_backup_20260803_220539.db`，建议定期自动备份
- **空 categoría 行未分析数据内容**：7,013 行中可能有部分有效数据（有 precio/cabezas/kgs），但缺少品类标签无法归类。如需恢复，可从备份中提取并按 raza 或其他字段尝试重新分类
- **mag_precios_ruca 采集管道停摆**：该表自 2025-12-09 后停止正常采集，2026 年仅有异常批次数据。需排查 `argentina_mag.py` 中该端点的采集逻辑或确认 MAGyP 数据源是否已变更
- **本次审计基于备份快照**：如果 2026-07-25 异常批次中混入了属于其他日期的有效数据，无法从备份中区分（因为 `_inject_fecha` 已将所有行标注为同一天）
- **修复尝试已回滚**：曾尝试恢复 mag_precios_ruca 的 2026-07-25 数据（11,427 行），发现该批次同样是异常数据（品类含规格后缀、有 Totales 行、953x 正常量），已回滚至删除后状态

---

## 📚 数据来源 & 成员产出索引

### 数据库验证（主理人直接执行）

| 验证项 | 工具 | 结果 |
|--------|------|------|
| 备份文件存在 | `ls -lh` | ✅ 63MB, 2026-08-03 02:03 |
| 当前 DB 2026-07-25=0 | Python sqlite3 | ✅ 确认已清除 |
| 当前 DB 空 categoría=0 | Python sqlite3 | ✅ 确认已清除 |
| 备份 2026-07-25 行数 | Python sqlite3 | 136,350+11,427+10,231=158,008 |
| 备份空 categoría 行数 | Python sqlite3 | 7,013 |
| 备份 Totales 行数 | Python sqlite3 | 0（不存在） |
| 备份日期范围 | Python sqlite3 | 2022-01-04 ~ 2026-07-25 |
| 当前日期范围 | Python sqlite3 | 2022-01-04 ~ 2026-07-24 |

### SRE 影响评估（Rex 产出）

| 验证项 | 结果 |
|--------|------|
| 备份完整性 (PRAGMA integrity_check) | ✅ ok |
| 索引一致性 (34 个) | ✅ 完全匹配 |
| WAL/SHM/Journal 残留 | ✅ 无 |
| 外键违规 | ✅ 0 |
| mag_precios_ruca 数据真空 | 🟡 2025-12-09 ~ 2026-07-25 (7.5 月) |
| 2026-07-25 mag_precios_ruca 异常验证 | 🔴 953x 正常量、含 Totales、品类名异常 |
| 恢复+回滚操作 | ✅ 恢复 11,427 行 → 验证异常 → 已回滚 |
| SEV 定级 | **P2** |

### 代码审查（主理人 + Cody 协作）

| 审查对象 | 文件 | 关键行 |
|---------|------|--------|
| `_inject_fecha` | `argentina_mag.py` | 761-806 |
| `_insert_rows` (row_hash) | `argentina_mag.py` | 948-971 |
| `es_subtotal` 过滤 | `argentina_mag.py` | 534-536 |
| 前端 categoría 过滤 | `argentina-data.ts` | 629-631, 667-670 |
| 前端品类图表过滤 | `use-argentina-live-cattle-charts.ts` | 942-949 |
| Collector 调度链 | `argentina_collector.py` | 122-134 |

### 架构评估（主理人 + Archi 协作）

- 数据流：MAGyP 端点 → `_parse_mag_tables` → `_inject_fecha` → `_insert_rows` → `cattle_argentina.db` → `argentina-data.ts` → 图表 composables
- 前端消费链：3 个图表组件 + 1 个数据加载函数，均有空值过滤
- ADR 建议：需建立数据质量门禁（写入前校验）

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
