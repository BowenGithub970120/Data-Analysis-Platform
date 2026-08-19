# ADR-018: 爬虫服务整合

**日期**: 2026-06-13 **状态**: 已接受（Accepted） **决定者**: 软件架构师

---

## 上下文

项目存在两个爬虫系统：

1. **`backend/crawlers/`** (Selenium/Playwright 浏览器模拟)
   - 目标站：roujiaosuo（肉交所）, beeftochina（必孚中国）, mooket（猫客）
   - 数据类型：价格/商品数据
   - `mooket_crawler.py` 达 93KB，不可维护
   - **含明文 Baidu API 密钥 (config.json)**

2. **`backend/beef_crawler/`** (Scrapy 框架)
   - 功能：牛肉产业新闻采集
   - 含 AI 分类、翻译服务、WebSocket 实时推送
   - 有独立 Dockerfile 和 Redis 桥接

两者同属"爬虫"领域，但分别在两个目录，没有统一的管理入口、监控、或调度策略。

## 决策

采用**统一爬虫服务架构**，两阶段整合：

### Phase A: 安全 + 目录整合（低风险，优先）

```
backend/crawlers/
├── __init__.py
├── config.py           # 统一配置（密钥从环境变量读取）
├── scheduler.py        # 统一调度器
├── registry.py         # 爬虫注册表（统一管理）
├── beef/               # 从 beef_crawler/ 迁入
│   ├── ai_classifier.py
│   ├── content_fetcher.py
│   ├── translator.py
│   ├── spiders/         # Scrapy 爬虫
│   └── ...
├── commodity/          # 原 crawlers/ 的商品爬虫
│   ├── roujiaosuo/
│   ├── beeftochina/
│   ├── mooket/
│   └── ...
└── routes/             # API 路由（从 beef_crawler/routes/ 迁入）
```

### Phase B: 架构升级（中风险，可选）

- 引入爬虫基类 `BaseCrawler`（统一生命周期、日志、错误处理）
- 统一监控仪表盘
- 统一 Redis 桥接

### 安全修复（最高优先级）

1. 立即从 Git 历史中移除 `crawlers/config.json` 中的 Baidu 密钥
2. 密钥迁移到 `.env` 中：`BAIDU_APP_ID`, `BAIDU_SECRET`
3. 轮换已泄露的 Baidu API 密钥

## 后果

### 正面

- ✅ **统一管理**：所有爬虫一个目录，一个调度器
- ✅ **安全合规**：密钥不再硬编码
- ✅ **新人友好**：爬虫领域边界清晰
- ✅ **运维简化**：一个 Dockerfile 替代两个

### 负面

- ⚠️ **Scrapy 框架兼容**：Scrapy 项目有特定目录约定，需验证迁移后是否正常
- ⚠️ **import 路径变更**：beef_crawler 相关 import 需批量更新
- ⚠️ **独立部署**：如果 beef_crawler 需要独立扩缩容，统一目录会增加复杂度

## 考虑的替代方案

1. **完全独立**（保持现状）：
   - 优点：零迁移成本
   - 缺点：两个爬虫系统无统一运维入口

2. **微服务拆分**：
   - 每个爬虫独立服务，独立扩缩容
   - 优点：最强隔离
   - 缺点：运维复杂度爆炸，1人团队不适用

---

**状态更新 (2026-07-26)**: 本 ADR 已接受并实施。爬虫已通过 `backend/src/apps/crawler/` DDD 模块整合，含 cattle_global 子模块（Brazil/USA/Argentina/Australia/Canada/Climate/Comtrade/EU/FAO/India/Japan/Korea/Mexico/MLA/New_Zealand/UK/Uruguay 18 个全球牛肉数据源）。Flask(5000) 独立进程运行 Selenium/Playwright 浏览器爬虫。APScheduler 统一管理所有爬虫调度。密钥已从 config.json 迁移到 .env 环境变量。
