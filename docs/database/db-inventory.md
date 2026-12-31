# 业务数据库清单 (DB Inventory)

> ⚠️ **本文不再是真相源。** 「现在有哪些库、多大、多少行」以机器生成的 `data/db_catalog.json` 为准，维护手册见 **[sqlite-federation.md](./sqlite-federation.md)**。本文保留为**业务含义注释**（每个库是干什么的）与 2026-07-26 的历史快照。表格中的**路径与体积均已过期**，勿据此判断现状。

- 真相源：`data/db_catalog.json`（`python backend/scripts/scan_db_catalog.py` 生成，≈1.3s）
- 规则实现：`backend/scripts/db_layout_check.py`（CI + pre-commit + pytest 共用）
- 最近核对：2026-09-24 → 49 库 / 3.3 GB / 510 表 / 8,760,062 行

---

## 历史快照（2026-07-26）

**数据库总数**: 约41个（21业务DB + unified.db + shipping_freight.db + data/cattle_global/ 下18个独立DB）

| #   | 数据库文件                | 路径             | 大小      | 用途               | 状态       |
| --- | ------------------------- | ---------------- | --------- | ------------------ | ---------- |
| 1   | `market_prices.db`        | `database/`      | 0 MB      | 市场价格（空壳）   | 未使用     |
| 2   | `unified.db`              | `database/`      | 0 MB      | 统一数据库（空壳） | 未使用     |
| 3   | `article_categories.db`   | `database/data/` | 0 MB      | 文章分类           | 未使用     |
| 4   | `article_management.db`   | `database/data/` | 0.07 MB   | 文章管理           | 使用中     |
| 5   | `base_data.db`            | `database/data/` | 0.43 MB   | 基础数据           | 使用中     |
| 6   | `beeftochina_prices.db`   | `database/data/` | 16.79 MB  | 牛肉到中国价格     | 使用中     |
| 7   | `beef_cattle.db`          | `database/data/` | 10.96 MB  | 牛肉/牛只数据      | 使用中     |
| 8   | `customer_management.db`  | `database/data/` | 1.83 MB   | 客户管理           | 使用中     |
| 9   | `datacenter.db`           | `database/data/` | 0.05 MB   | 数据中心           | 使用中     |
| 10  | `iam.db`                  | `database/data/` | 0.05 MB   | 身份与访问管理     | 使用中     |
| 11  | `inventory_management.db` | `database/data/` | 3.27 MB   | 库存管理           | 使用中     |
| 12  | `logs.db`                 | `database/data/` | 172.55 MB | 系统日志           | 使用中     |
| 13  | `market_insight.db`       | `database/data/` | 19.43 MB  | 市场洞察           | 使用中     |
| 14  | `market_prices.db`        | `database/data/` | 512.32 MB | 市场价格（主力库） | **核心库** |
| 15  | `mooket.db`               | `database/data/` | 0 MB      | Mooket产品         | 未使用     |
| 16  | `mooket_products.db`      | `database/data/` | 478.09 MB | Mooket产品数据     | **核心库** |
| 17  | `overseas_live_cattle.db` | `database/data/` | 0.78 MB   | 海外活牛数据       | 使用中     |
| 18  | `profit_analysis.db`      | `database/data/` | 0.07 MB   | 利润分析           | 使用中     |
| 19  | `roujiaosuo_products.db`  | `database/data/` | 88 MB     | 肉交所产品         | **核心库** |
| 20  | `unified.db`              | `database/data/` | 2.44 MB   | 统一数据库（主力） | 使用中     |
| 21  | `wechat_miniapp.db`       | `database/data/` | 24.04 MB  | 微信小程序         | 使用中     |
| 22  | `wechat_oa.db`            | `database/data/` | 79.23 MB  | 微信公众号         | 使用中     |

> ⚠️ 上表的 `database/` 落点已是历史：这批库后来整体迁到了 `data/app/`，归入联邦目录的 `app` 分类。见 [sqlite-federation.md](./sqlite-federation.md)。

## 业务域分类（含义说明，仍有效）

### 牛肉信息业务 (Beef Info)

| 数据库                    | 说明               |
| ------------------------- | ------------------ |
| `beef_cattle.db`          | 牛只品种、养殖数据 |
| `beeftochina_prices.db`   | 进口牛肉到岸价     |
| `overseas_live_cattle.db` | 海外活牛市场       |
| `roujiaosuo_products.db`  | 肉交所产品行情     |
| `mooket_products.db`      | Mooket平台产品数据 |

### 市场数据 (Market Data)

| 数据库              | 说明           |
| ------------------- | -------------- |
| `market_prices.db`  | 主力市场价格库 |
| `market_insight.db` | 市场洞察分析   |
| `base_data.db`      | 基础行情数据   |

### 运营管理 (Operations)

| 数据库                    | 说明         |
| ------------------------- | ------------ |
| `customer_management.db`  | 客户信息     |
| `inventory_management.db` | 库存管理     |
| `profit_analysis.db`      | 利润分析     |
| `article_management.db`   | 文章内容管理 |

### 平台基础 (Platform)

| 数据库          | 说明               |
| --------------- | ------------------ |
| `unified.db`    | 统一数据库（核心） |
| `iam.db`        | 身份认证与授权     |
| `datacenter.db` | 数据中心配置       |
| `logs.db`       | 系统运行日志       |

### 微信生态 (WeChat)

| 数据库              | 说明       |
| ------------------- | ---------- |
| `wechat_oa.db`      | 公众号数据 |
| `wechat_miniapp.db` | 小程序数据 |

### Cattle Global 牛业数据

路径 `data/cattle_global/`，联邦目录归类 `cattle_global`。

| 数据库                  | 说明                             |
| ----------------------- | -------------------------------- |
| `cattle_global.db`      | 主库（汇总数据）                 |
| `cattle_brazil.db`      | 巴西产区（SECEX + 产业链）       |
| `cattle_usa.db`         | 美国产区（USDA/NASS/MARS/ERS）   |
| `cattle_climate.db`     | 气候/遥感/遥相关指数             |
| `cattle_fao.db`         | FAO 国际供需数据                 |
| `cattle_argentina.db`   | 阿根廷产区（MAG/MAGYP/IPCVA）    |
| `cattle_australia.db`   | 澳大利亚产区（ABS + MLA 同源库） |
| `cattle_canada.db`      | 加拿大产区（StatCan）            |
| `cattle_comtrade.db`    | UN Comtrade 贸易数据             |
| `cattle_europe.db`      | 欧洲产区                         |
| `cattle_india.db`       | 印度产区                         |
| `cattle_japan.db`       | 日本产区（e-Stat）               |
| `cattle_korea.db`       | 韩国产区                         |
| `cattle_mexico.db`      | 墨西哥产区（SIAP）               |
| `cattle_mla.db`         | 澳大利亚 MLA 数据                |
| `cattle_new_zealand.db` | 新西兰产区（Stats NZ）           |
| `cattle_uk.db`          | 英国产区                         |
| `cattle_uruguay.db`     | 乌拉圭产区                       |

> 详见 [cattle_global.md](./cattle_global.md)

### Shipping Freight 海运运价

| 数据库                | 说明                                          |
| --------------------- | --------------------------------------------- |
| `shipping_freight.db` | 海运运价（CICFI/XSI-C/FBX），7国→中国运价看板 |

### 全球供需平衡表 PSD

| 数据库 | 落点（例外） | 说明 |
| --- | --- | --- |
| `global_psd.db` | `data/app/` | USDA FAS PS&D，归类 `app`（唯一不在 `data/cattle_global/` 的 cattle_global 数据源） |

## 2026-07-26 时的结论（部分已解决）

1. ~~冗余空壳：4个0MB的 `.db` 可删除~~ → `data/` 下的空壳已在 v3.0.1 清理；源码树内的 6 个影子库 2026-09-23 移出（ADR-034）。
2. **日志膨胀**：`logs.db` 需要轮转/清理策略 —— **未解决**。
3. ~~数据孤岛：`database/` 根目录历史残留空壳~~ → 整体迁 `data/`，联邦目录接管。
4. **RLS**：本地 SQLite 无 RLS，RLS 仅在 Supabase PostgreSQL 端生效 —— PostgreSQL 从未接线（ADR-034），即**本地与容器两边都没有 RLS**。
5. **最大库**：`market_prices.db` + `mooket_products.db` 合计约 1GB —— 仍是写入热点。

## ⛔ 归档禁写表（ADR-057 D1，2026-12-31）

| 表 | 库 | 状态 | 说明 |
| --- | --- | --- | --- |
| `quant_backtests` | `app/unified.db` | **禁写（保留空表）** | 回测写入的唯一落点是 `backtest_history`；本表是 A6 归档后的空表，迁移里有 6 个索引 + 2 个外键引用它，故保留。DDD 仓储的写方法已物理封死（抛 `NotImplementedError`），`db_layout_check` 第 5 条「禁写表保持 0 行」防夹具再生。 |
