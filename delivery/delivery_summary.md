# AICoding 架构方案 · 集成交付汇总（G6）

> 主理人（team-lead）合稿说明 · 2026-09-11 · Workflow A 全量架构方案交付

## 一、交付物清单（6 份）

| # | 文档 | Owner | Gate | 状态 |
| --- | --- | --- | --- | --- |
| 1 | `.workbuddy/output/material_digest.md` | 闻资料（knowledge-ingest-engineer） | G1 | ✅ 已过审 |
| 2 | `.workbuddy/output/research_report.md` | 查有据（research-analyst） | G2 | ✅ 已过审 |
| 3 | `.workbuddy/output/高层架构设计.md` | 许边界（business-architect） | G3 | ✅ 已过审 |
| 4 | `.workbuddy/output/系统设计.md` | 高见远（system-architect） | G4 | ✅ 已过审 |
| 5 | `.workbuddy/output/UserStory.md` | 顾全景（product-story-designer） | G4 | ✅ 已过审 |
| 6 | `.workbuddy/output/部署设计.md` | 毕落地（platform-architect） | G5 | ✅ 已过审 |
| 7 | `.workbuddy/output/安全设计.md`（v1.1） | 严守正（security-architect） | G5 | ✅ 返工后过审 |

附属产物：`部署拓扑图.drawio`（platform-architect）。

## 二、术语统一结果

启动基线术语（ART / GStack / cattle_global / PSD v2 / DDD / 双轨路由）在六份文档中全部沿用，无同义异名冲突。交叉扫描确认：

- ART / GStack / cattle_global / PSD：六份文档全部命中；
- 权威数字一致：Legacy 814 端点（8 子包）、DDD 19 域 / 4810 端点、beef(145) + sktime(55) 永久保留，三份中游/上游文档口径一致；
- 基础设施命名一致：art-ssm-prod（部署侧 1 处定义、安全侧 21 处引用）、4 个安全组（sg-art-prod-clb/app/mid、sg-art-uat-app）双侧逐字一致；
- stale 旧值（Beef 59/Sktime 21、"12 个域"）仅以「已判 stale」标注形式出现，无一处作为现值引用。

## 三、冲突裁决清单

### 资料层冲突（material_digest §3，X1~X11）

| 编号 | 冲突 | 裁决 |
| --- | --- | --- |
| X1 | Legacy 端点计数 59/21 vs 145/55/814 | 以 ADR-028 AST 实测为准：814（beef 145 / sktime 55 永久保留）；旧值标 stale |
| X2 | DDD 域数量 12/14/18/19 | 权威值 19 域（18 standard 域 + 调度能力；调度引擎位于 core 层，非 apps 独立域） |
| X3 | FastAPI 端口 8002 vs 8001 | 非真冲突，分口径表述：单体/开发 8002 + Flask 5000；独立部署 Gateway 8001 |
| X4 | ADR 编号-标题映射错位 | 引用 ADR 必须回源核对文件本体 |
| X5 | ADR-026 状态 Proposed vs Accepted | 以文件本体 Accepted（已落地）为准 |
| X6 | 中国平衡表数据源独立公式 vs USDA 混合 | 并列保留：中国 4 段公式为主（更精确），USDA 参考对比，回退硬编码降级 |
| X7 | 数据库总数口径 22 vs 更多 | 按用途分述，不强行归一 |
| X8 | shipping_freight 归属 | 已并入 crawler/cattle_global，旧 ADR-002 表述废弃 |
| X9 | ADR 数量 19 篇 vs 实存 29 篇 | 以文件系统实存为准 |
| X10 | 数据周期语义 过滤 vs 轴控 | 现状=数据过滤；目标=dataZoom 轴控（D5 机制设计，GLOBAL tab 排除） |
| X11 | NORMALIZED 发布点演进 | 以 EXECUTION-SUMMARY 现状为准 |

### 跨文档冲突（Phase 5.4 交叉 diff，C-1~C-3）

| 编号 | 冲突 | 裁决与修复 |
| --- | --- | --- |
| C-1 | 安全侧误写「非腾讯云自托管」vs 部署侧腾讯云+Supabase 混合 | 部署侧权威；安全设计 v1.1 已改为腾讯云形态（CAM/CWP/SSM 原生语义恢复） |
| C-2 | 安全组规则未与部署侧命名对应 | 安全 §5.2.3 重写为 4 安全组逐组规则表，与部署 §3.2.4 一一对应 |
| C-3 | KMS 落地方案 环境变量+Vault vs 部署侧 SSM | 部署侧权威选型 art-ssm-prod；安全侧主方案改为 SSM，环境变量仅限开发态，Vault 为可选演进 |

## 四、全链路一致性终验（6 项交叉 diff）

| 检查项 | 结果 |
| --- | --- |
| VPC/子网名称与 CIDR（部署 §3 vs 安全 §5.1） | ✅ 三 VPC（10.10/10.20/10.30.0.0/16）双侧一致 |
| 安全组数量与命名（部署 §3.2.4 vs 安全 §5.2.3） | ✅ 4 组一一对应 |
| KMS/Vault 实例名（部署 §2.2.4 vs 安全 §6.1） | ✅ art-ssm-prod |
| 密钥分级标识（安全 §6.1 权威） | ✅ L4，部署侧引用 security 权威 |
| 日志保留期（部署 ≥ 安全） | ✅ 双侧 ≥1 年（WAF 日志 90 天热+1 年冷，MVP 未启用） |
| WAF 厂商与版本（安全 §5.2.1 权威） | ✅ ModSecurity + OWASP CRS，双侧一致 |

## 五、遗留待办（不阻塞归档，移交实施阶段）

1. **U-01** USDA FAS PSD API 限流阈值与再分发许可条款（security-architect 实施期正式审查）
2. **U-02** yfinance 等第三方金融数据源商用边界
3. **U-03/T-3** 前端性能实测基线（web-vitals + Lighthouse CI，完整版 F12）
4. **T-1** P50/P90 分位值、QPS/TPS 并发上限实测回填（platform/system 实施期）
5. **风险 R-01~R-05**（research_report §5.1）：永久双轨死代码漂移（高）最需持续治理

## 六、2026-09-12 修订记录

文档-代码漂移修正（以代码为准）：

1. 错误码体系：6 位错误码（A/B/C + HTTP 200）改为 4 位数字按域分段（1xxx 通用 / 2xxx 量化 / 3xxx 市场 / 4xxx 系统 / 5xxx 监控），HTTP 状态码真实返回（系统设计 §3.5.1、安全设计引用处）。
2. 统一响应结构：`Result<T>{code:string,msg,data,traceId}` 改为 `ApiResponse{code:int, data, message, trace_id, timestamp}`（backend/core/responses.py）；`backend/core/schemas.py` 引用修正。
3. 前端工程结构：`frontend/src/{stores,pages}` + "Pinia 5 store" 改为仓库根 `src/`，状态 `src/store/modules/`，页面组件 `src/views/`。
4. 调度域：scheduler 非 apps 独立域，调度引擎位于 core 层（backend/core/scheduler_engine.py）。
5. psd_raw 国别清单修正为 11 国实测：US/BR/AR/UY/AU/NZ/EU/IN/MX/RU/CH（中国码 CH 非 CN，无 CA/JP，含 UY/NZ）。
6. SMS 通知渠道表述改为「预留接口，SMTP/Webhook 已实现，SMS 未实现」。

待人工确认：`data/app/global_psd.db` 路径——代码实测即此路径（backend/core/config.py），与文档一致，未见 `database/data/global_psd.db`，未做替换。

同日代码侧已落地（供文档后续回填）：

- `/healthz` + `/readyz` 探针别名
- SSRF 出口防护（backend/core/ssrf.py + safe_http 接入）
- fetch-all 5/min 专用限流
- 幂等三件套（X-Idempotency-Key 中间件 + 模拟盘 biz_req_no 唯一索引）
- 业务审计日志（backend/core/audit.py，接入采集/模拟盘）
- HTTPS 自托管 Nginx 配置（docker/nginx/）
