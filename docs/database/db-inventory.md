# 业务数据库清单 (DB Inventory)

**日期**: 2026-07-26 | **数据库总数**: 约41个（21业务DB + unified.db + shipping_freight.db + data/cattle_global/ 下18个独立DB） | **总大小**: 需重新盘点

## 数据库概览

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

## 业务域分类

### 牛肉信息业务 (Beef Info)

| 数据库                    | 大小      | 说明               |
| ------------------------- | --------- | ------------------ |
| `beef_cattle.db`          | 10.96 MB  | 牛只品种、养殖数据 |
| `beeftochina_prices.db`   | 16.79 MB  | 进口牛肉到岸价     |
| `overseas_live_cattle.db` | 0.78 MB   | 海外活牛市场       |
| `roujiaosuo_products.db`  | 88 MB     | 肉交所产品行情     |
| `mooket_products.db`      | 478.09 MB | Mooket平台产品数据 |

### 市场数据 (Market Data)

| 数据库              | 大小      | 说明           |
| ------------------- | --------- | -------------- |
| `market_prices.db`  | 512.32 MB | 主力市场价格库 |
| `market_insight.db` | 19.43 MB  | 市场洞察分析   |
| `base_data.db`      | 0.43 MB   | 基础行情数据   |

### 运营管理 (Operations)

| 数据库                    | 大小    | 说明         |
| ------------------------- | ------- | ------------ |
| `customer_management.db`  | 1.83 MB | 客户信息     |
| `inventory_management.db` | 3.27 MB | 库存管理     |
| `profit_analysis.db`      | 0.07 MB | 利润分析     |
| `article_management.db`   | 0.07 MB | 文章内容管理 |

### 平台基础 (Platform)

| 数据库          | 大小      | 说明               |
| --------------- | --------- | ------------------ |
| `unified.db`    | 2.44 MB   | 统一数据库（核心） |
| `iam.db`        | 0.05 MB   | 身份认证与授权     |
| `datacenter.db` | 0.05 MB   | 数据中心配置       |
| `logs.db`       | 172.55 MB | 系统运行日志       |

### 微信生态 (WeChat)

| 数据库              | 大小     | 说明       |
| ------------------- | -------- | ---------- |
| `wechat_oa.db`      | 79.23 MB | 公众号数据 |
| `wechat_miniapp.db` | 24.04 MB | 小程序数据 |

### Cattle Global 牛业数据

| 数据库                  | 路径                  | 说明                           |
| ----------------------- | --------------------- | ------------------------------ |
| `cattle_global.db`      | `data/cattle_global/` | 主库（汇总数据）               |
| `cattle_brazil.db`      | `data/cattle_global/` | 巴西产区（SECEX + 产业链）     |
| `cattle_usa.db`         | `data/cattle_global/` | 美国产区（USDA/NASS/MARS/ERS） |
| `cattle_climate.db`     | `data/cattle_global/` | 气候/遥感/遥相关指数           |
| `cattle_fao.db`         | `data/cattle_global/` | FAO 国际供需数据               |
| `cattle_argentina.db`   | `data/cattle_global/` | 阿根廷产区（MAG/MAGYP/IPCVA）  |
| `cattle_australia.db`   | `data/cattle_global/` | 澳大利亚产区                   |
| `cattle_canada.db`      | `data/cattle_global/` | 加拿大产区                     |
| `cattle_comtrade.db`    | `data/cattle_global/` | UN Comtrade 贸易数据           |
| `cattle_europe.db`      | `data/cattle_global/` | 欧洲产区                       |
| `cattle_india.db`       | `data/cattle_global/` | 印度产区                       |
| `cattle_japan.db`       | `data/cattle_global/` | 日本产区                       |
| `cattle_korea.db`       | `data/cattle_global/` | 韩国产区                       |
| `cattle_mexico.db`      | `data/cattle_global/` | 墨西哥产区                     |
| `cattle_mla.db`         | `data/cattle_global/` | 澳大利亚 MLA 数据              |
| `cattle_new_zealand.db` | `data/cattle_global/` | 新西兰产区                     |
| `cattle_uk.db`          | `data/cattle_global/` | 英国产区                       |
| `cattle_uruguay.db`     | `data/cattle_global/` | 乌拉圭产区                     |

> 共 18 个独立 DB，详见 [cattle_global.md](./cattle_global.md)

### Shipping Freight 海运运价

| 数据库 | 路径 | 说明 |
| --- | --- | --- |
| `shipping_freight.db` | `database/data/shipping_freight.db` | 海运运价（CICFI/XSI-C/FBX），7国→中国运价看板 |

### 待清理空壳

| 数据库                        | 位置             | 建议                                 |
| ----------------------------- | ---------------- | ------------------------------------ |
| `market_prices.db` (0MB)      | `database/`      | 可删除（数据在 `database/data/` 下） |
| `unified.db` (0MB)            | `database/`      | 可删除（数据在 `database/data/` 下） |
| `article_categories.db` (0MB) | `database/data/` | 可删除                               |
| `mooket.db` (0MB)             | `database/data/` | 可删除                               |

## 核心发现

1. **冗余空壳**: 4个0MB的 `.db` 文件可安全删除，释放目录整洁度（`data/` 下空壳已在 v3.0.1 清理）
2. **日志膨胀**: `logs.db` 172MB 需要日志轮转或定期清理策略
3. **数据孤岛**: `database/` 根目录仍有历史残留空壳
4. **RLS状态**: 本地SQLite无RLS机制，RLS仅在Supabase PostgreSQL端生效
5. **最大库**: `market_prices.db`(512MB) + `mooket_products.db`(478MB) 合计 ~1GB
6. **Cattle Global 多库**: 18个独立DB 在 `data/cattle_global/` 下，覆盖全球主要产区
