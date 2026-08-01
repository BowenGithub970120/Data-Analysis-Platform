# e-Stat appId 申请 + India 替代数据源调研 + 旧文件清理

**日期**：2026-07-30 **工作流**：系统设计（数据源调研） **参与成员**：estat-researcher（e-Stat 调研）、india-researcher（India 数据源调研）

---

## 📌 TL;DR（执行摘要）

- **e-Stat appId**：免费、即时获取、无需日本电话，4 步完成注册 ✅
- **India 数据源**：Comtrade 镜像数据法是填补空白的**最可行方案**（⭐5星），汇总越南+马来西亚+埃及等伙伴的进口数据即可覆盖大部分出口；TradeStat 官网是官方数据最佳免费入口（⭐4星）
- **旧文件清理**：0 字节 `comtrade.db` 已备份到桌面后删除 ✅
- **下一步**：立即申请 e-Stat appId → 实施 Comtrade 镜像数据采集器 → 实测 e-Stat 全链路

---

## 🎯 核心结论卡片

| 项目       | 内容                                      |
| ---------- | ----------------------------------------- |
| 整体评级   | 🟢 方向明确，可立即执行                   |
| 阻塞项数量 | 0                                         |
| 关键行动项 | 3 条                                      |
| 建议下一步 | 申请 e-Stat appId → 实施镜像数据法 → 实测 |

---

## 一、e-Stat appId 申请流程

### 关键信息

| 项目       | 内容                                    |
| ---------- | --------------------------------------- |
| 费用       | **完全免费**（允许商业使用，CC BY 4.0） |
| 审核       | **即时获取**，点击 Issue 即生成         |
| 跨版本     | v1.0/v2.0/v3.0 共用同一 appId           |
| 请求限制   | **无硬性频率限制**（FAQ 确认）          |
| 数量限制   | 每账户最多 3 个 appId                   |
| 日本电话   | **不需要**，英文界面，海外可注册        |
| 单次数据量 | 最多 100,000 条，超出用 NEXT_KEY 分页   |
| 响应格式   | XML / JSON / JSONP / CSV                |

### 用户操作清单（4 步）

```
Step 1: 打开 https://www.e-stat.go.jp/en/mypage/user/preregister
Step 2: 输入邮箱 → 提交 → 收验证邮件 → 点击链接 → 填写信息完成注册
Step 3: 登录 → My Page → API（Issue Application ID）
Step 4: 填写应用名 / URL（本地填 http://localhost/）/ 概述 → 点击 Issue → 复制 appId
```

### 获取后操作

拿到 appId 后，设为环境变量 `ESTAT_APP_ID`，然后运行：

```bash
# 验证 API 连通性
curl "https://api.e-stat.go.jp/rest/3.0/app/json/getStatsList?appId=YOUR_APP_ID&lang=J&searchWord=牛"
```

```bash
# 验证统计数据获取
curl "https://api.e-stat.go.jp/rest/3.0/app/json/getStatsData?appId=YOUR_APP_ID&lang=J&statsDataId=0003065345"
```

### 参考链接

- 注册入口：https://www.e-stat.go.jp/en/mypage/user/preregister
- 开发者指南：https://www.e-stat.go.jp/api/en/api-dev/dev_guide
- API 规范 PDF：https://www.e-stat.go.jp/api/sites/default/files/uploads/2019/07/API-specVer3.0.pdf
- FAQ：https://www.e-stat.go.jp/api/en/api-dev/faq

---

## 二、India 替代数据源调研

### 核心发现

**India 在 UN Comtrade 中无 HS 级别贸易数据**（已确认，不是代码 bug），但 India 有丰富的内部官方贸易数据。通过镜像数据法（汇总贸易伙伴的进口数据）是填补空白的最佳方案。

### 方案排序（按可行性）

| 排名 | 方案 | 可行性 | 推荐理由 |
| --- | --- | --- | --- |
| **1** | **镜像数据法 (Comtrade API)** | ⭐⭐⭐⭐⭐ | 免费 API，已有验证经验，HS 6 位精度，可编程。汇总 VN+MY+EG 等伙伴即覆盖大部分出口 |
| **2** | **TradeStat 官网** | ⭐⭐⭐⭐ | 官方数据最权威，免费，月度更新，Excel 下载。但需手动/爬虫获取 |
| **3** | **ITC Trade Map** | ⭐⭐⭐⭐ | 免费注册，Beta 全功能开放，可视化好。适合交叉验证 |
| **4** | **APEDA AgriXchange** | ⭐⭐⭐ | 农产品专项数据，但只有年度，颗粒度粗 |
| **5** | **OEC API** | ⭐⭐⭐ | 有免费 API，但年度数据时效差 |
| **6** | **DGCIS 付费** | ⭐⭐ | 最精确（HS 8 位），但按条收费 |
| **7** | **data.gov.in** | ⭐ | 数据陈旧且不持续更新 |

### 推荐实施方案：镜像数据法

**原理**：India 的主要牛肉贸易伙伴（越南、马来西亚、埃及等）在 UN Comtrade 中报告详细 HS 数据。通过查询这些国家"从 India 进口"的数据来推算 India 出口。

**关键 HS 编码**：

- HS 020130 — 鲜冷去骨水牛肉
- HS 020230 — 冻去骨水牛肉（India 出口主力，2024-25 约 $3.74B）
- HS 0201 — 鲜冷牛肉
- HS 0202 — 冻牛肉

**主要贸易伙伴**（需从这些国家的 Comtrade 数据中提取 partner=India 的进口）：

| 伙伴国     | M49 码 | 占 India 出口比例 | Comtrade 数据 |
| ---------- | ------ | ----------------- | ------------- |
| 越南       | 704    | ~40%              | ✅ 有 HS 数据 |
| 马来西亚   | 458    | ~20%              | ✅ 有 HS 数据 |
| 埃及       | 818    | ~10%              | ✅ 有 HS 数据 |
| 阿联酋     | 784    | ~8%               | ✅ 有 HS 数据 |
| 沙特阿拉伯 | 682    | ~5%               | ✅ 有 HS 数据 |

**实现方式**：

- 使用现有的 Comtrade 适配器框架
- 新增 `_INDIA_MIRROR_TARGETS` 配置（伙伴国列表 + M49 码）
- 查询方式：`reporterCode=<伙伴国>&partnerCode=356&cmdCode=02&flowCode=M&period=<年份>`
- 汇总所有伙伴国的 "Import from India" 数据 = India 出口的镜像数据

### 备选方案：TradeStat 爬虫

如果镜像数据法覆盖不足，可以补充 TradeStat 官网数据：

- 入口：tradestat.commerce.gov.in
- 选 "Buffalo Meat" → 选国别 → 选月份 → 下载 Excel
- 数据来源于 DGCIS（最权威的 India 官方贸易数据）
- 需要编写简单的爬虫脚本

---

## 三、旧文件清理

| 文件 | 操作 | 结果 |
| --- | --- | --- |
| `data/cattle_global/comtrade.db`（0 字节） | 备份到桌面 → 删除 | ✅ 已备份至 `桌面/comtrade.db.old-backup`，原文件已删除 |

---

## ✅ 行动清单

| # | 行动 | 紧急度 | 说明 |
| --- | --- | --- | --- |
| 1 | 申请 e-Stat appId | P0 | 4 步注册，5 分钟可完成。拿到后设 `ESTAT_APP_ID` 环境变量 |
| 2 | 实施 Comtrade 镜像数据采集器 | P0 | 汇总 VN+MY+EG+AE+SA 等 5-8 个伙伴国的 India 进口数据，填补 India 空库 |
| 3 | 实测 e-Stat 全链路 | P1 | appId 到手后运行 `fetch_japan_estat()`，验证 JSON 解析和 5 张表落库 |
| 4 | TradeStat 爬虫（备选） | P2 | 如果镜像数据法覆盖不足，补充 TradeStat 官方月度数据 |

---

## ⚠️ 待完善 / 已知局限

- 镜像数据法只能覆盖报告数据的贸易伙伴，小国可能不报告 → 存在 5-10% 数据缺口
- 镜像数据有 CIF/FOB 价差（伙伴国进口报 CIF，India 出口报 FOB），金额需适当调整
- e-Stat statsDataId `0003065345` 需首次运行后验证是否准确
- 如果桌面 `comtrade.db.old-backup` 不再需要可手动删除

---

## 📚 数据来源 & 成员产出索引

- estat-researcher：e-Stat 注册流程、API 限制、4 步清单
- india-researcher：7 个数据源调研、镜像数据法方案、HS 编码对照、贸易伙伴列表

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
