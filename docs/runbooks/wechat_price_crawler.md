# 公众号价格爬虫 Runbook

> 最后更新: 2026-07-25状态: 生产运行中

## 概述

公众号价格爬虫从前端配置的13个牛肉行业公众号中抓取报价文章（标题+链接），按价格/报盘关键词筛选，不爬取正文。支持增量模式和日期过滤。

## 启动命令

```bash
# 从 backend 目录运行（子进程模式，由 scheduler 调用）
cd backend
python -m src.apps.crawler.infrastructure.wechat_price_crawler

# 带参数运行
python -m src.apps.crawler.infrastructure.wechat_price_crawler \
  --accounts "国际冷链,临鋆国际,鑫雪进出口" \
  --keywords "期货,现货,报价,报盘" \
  --max 5000 \
  --after 2026-06-20 \
  --output C:/Users/Scarcity/Desktop/公众号报价爬虫 \
  --incremental
```

## 调度位置

- **调度器**: `backend/crawlers/scheduler.py` → `start_wechat_price()`
- **调度方式**: 子进程启动，通过 `subprocess.Popen` 运行 `python -m src.apps.crawler.infrastructure.wechat_price_crawler`
- **APScheduler 集成**: 未接入定时调度，需通过前端手动触发或 scheduler API

## 覆盖的公众号

13个牛肉行业公众号：

| #   | 公众号名称                         |
| --- | ---------------------------------- |
| 1   | 国际冷链                           |
| 2   | 临鋆国际                           |
| 3   | 鑫雪进出口                         |
| 4   | 中仓国际                           |
| 5   | 天津宝润德                         |
| 6   | 上海一骥                           |
| 7   | 牛小号                             |
| 8   | 食心食意刘舸ge                     |
| 9   | 福瑞牛供应链                       |
| 10  | 冻师傅牧和-徐帅                    |
| 11  | 冻师傅-查理                        |
| 12  | 蔡金素牧和牛羊肉                   |
| 13  | 乔东强-牧伦食心食意185\*\*\*\*0277 |

## 关键词筛选

```
期货, 现货, 报盘, 报价, 价格表, 价格单, 报价单, 成交价,
参考价, 指导价, 市场价, 出厂价, 批发价, 调价, 涨价, 跌价,
降价, 今日价, 最新价, 行情价
```

## 日志位置

- **调度器日志**: 通过 scheduler 的 `_append_log("wechat_price", msg)` 写入内存缓冲（最多 500 行）
- **子进程 stdout**: 由 scheduler 实时捕获并追加到日志缓冲区
- **前端查看**: `GET /api/v1/crawler/process/logs/wechat_price`

## 输出位置

- 默认输出到桌面 `~/Desktop/公众号报价爬虫/`
- 可通过 `--output` 参数自定义
- 增量状态文件: `wechat_price_crawler_state.json`（记录已爬取文章链接）

## 常见故障

### 1. API 限流 (WeChat API Rate Limit)

**症状**: 子进程输出中包含 `errcode=45011` 或 `api freq out of limit`

**原因**: 微信公众平台 API 对单个 IP 有调用频率限制

**恢复步骤**:

1. 等待 5-10 分钟后重试
2. 减少 `--max` 参数值（如 5000 → 2000）
3. 使用 `--incremental` 模式，避免重复抓取

### 2. 公众号改名

**症状**: 某公众号返回 `errcode=40013 invalid appid` 或无文章数据

**原因**: 公众号可能已改名或停用

**恢复步骤**:

1. 检查前端配置中的公众号名单是否与实际一致
2. 移除已失效的公众号名称
3. 在前端爬虫配置页面更新公众号列表

### 3. Cookie/Token 过期

**症状**: API 返回 `errcode=40001 invalid credential`

**原因**: 微信 API 的 access_token 或 Cookie 已过期

**恢复步骤**:

1. 重新获取微信公众号平台的 Cookie/Token
2. 更新前端爬虫配置中的认证凭据
3. 重新启动爬虫

### 4. 子进程异常退出

**症状**: scheduler 日志显示 `exit_code != 0`

**恢复步骤**:

1. 查看完整日志输出定位具体错误
2. 确认 Python 环境可正常导入 `wechat_price_crawler` 模块
3. 确认输出目录有写入权限

## 配置参数

| 参数           | 说明                   | 默认值                      |
| -------------- | ---------------------- | --------------------------- |
| `accounts`     | 公众号名单（逗号分隔） | 13 个内置默认名单           |
| `keywords`     | 筛选关键词（逗号分隔） | 20 个内置默认关键词         |
| `max_articles` | 最大文章数             | 5000                        |
| `after_date`   | 仅爬取该日期之后的文章 | 2026-06-20                  |
| `output_dir`   | 输出目录               | `~/Desktop/公众号报价爬虫/` |
| `incremental`  | 增量模式               | false                       |

## 数据流

```
微信公众平台 API (Cookie/Token)
    ↓ HTTP 请求
wechat_price_crawler.py (子进程)
    ↓ 关键词过滤 + 增量去重
输出目录 (Excel/CSV 文件)
    ↓ 前端上传
market_prices.db (通过 import 端点)
```

## 依赖

- `requests`: HTTP 请求
- `pandas`: 数据处理和 Excel 输出
- 微信公众平台 API 凭据（Cookie + Token）
