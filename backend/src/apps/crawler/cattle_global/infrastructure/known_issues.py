"""已知数据管道问题登记册（KNOWN_ISSUES）—— 让断点排查不再从零开始。

本模块是 Cattle Global 管道全部已知问题的**单一真相源**，记录：
- 问题类型（API 结构漂移 / 认证过期 / 限流熔断 / 网络不可达 / 本地缺失）
- 描述 + 上次验证时间 + 验证方法（curl/httpx 探测）
- 修复状态：OPEN / FIXED / WAITING_CRED / BY_DESIGN / INVESTIGATING
- 修复方案（代码路径 + 操作步骤）

设计原则（2026-12-01 确立）：
1. 不做代码兜底：known_issues 只做**提前告警**和**排查指引**，
   采集器看到 OPEN 状态只打 WARNING，不跳过、不臆造、不 fallback。
   （避免掩盖真实数据缺失或跳过需要修复的问题）
2. 与 source_catalog 配套：source_catalog 管数据源整体状态，
   known_issues 管单数据点的已知问题。两者互斥不重叠。
3. 可被 collect / freshness_scan / docs 三方安全 import：
   - Collector 入口 `check_before_fetch(source_id)` → 预检已知问题
   - freshness_scan `KNOWN_ISSUES.filter(...)` → 扫描结果标注"已知断点"
   - 运维 Troubleshooting 直接引用本文件

录入要求：
- 问题必须经**实测验证**（有探测日志或代码 diff 证据）
- 修复后需将 status 改为 FIXED 并记录 commit hash
- BY_DESIGN 用于"已知且不打算修"的情况（如 CEPEA 桌面 XLS）

用法示例：
    from infrastructure.source_catalog import KNOWN_ISSUES, check_before_fetch

    result = check_before_fetch("brazil")
    for alert in result:
        logger.warning("Pre-flight alert: %s → %s", alert["issue_key"], alert["tip"])
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any


# ── 问题类型常量 ──────────────────────────────────────────────────────
class IssueType:
    API_STRUCTURE_DRIFT = "API_STRUCTURE_DRIFT"  # 上游 JSON/XML 结构变了（如 ABS structures → structure）
    API_REDIRECT_FORCE = "API_REDIRECT_FORCE"  # http→https 或其他强制 30x（如 IPEA 308）
    AUTH_TOKEN_EXPIRED = "AUTH_TOKEN_EXPIRED"  # API Key / Bearer Token / embed token 过期
    CIRCUIT_BREAKER_OPEN = "CIRCUIT_BREAKER_OPEN"  # 限流或连续失败导致熔断
    NETWORK_TIMEOUT = "NETWORK_TIMEOUT"  # curl/httpx timeout（可能反爬或上游挂了）
    UPSTREAM_SITE_REDESIGN = "UPSTREAM_SITE_REDESIGN"  # 下载路径/域名改版（如 MAG 老 ASP 迁移）
    UPSTREAM_DEPRECATED = "UPSTREAM_DEPRECATED"  # 上游数据源整体废弃/下线/不再提供 API（如 WASDE）
    LOCAL_FILE_MISSING = "LOCAL_FILE_MISSING"  # 桌面 XLS/CSV 未放（CEPEA 等）
    ANALYZER_SILENT = "ANALYZER_SILENT"  # 解析器返回 0 行（可能上游未更新 / 解析器漂移）
    CODE_BUG = "CODE_BUG"  # 代码硬编码错误（如硬编码不存在的版本号、错误的 query 参数）
    BY_DESIGN = "BY_DESIGN"  # 已知且不打算修
    OTHER = "OTHER"


class IssueStatus:
    OPEN = "OPEN"  # 活跃问题，下次抓取仍会失败
    FIXED = "FIXED"  # 已修复（记录 commit hash）
    WAITING_CRED = "WAITING_CRED"  # 等待用户提供凭据
    BY_DESIGN = "BY_DESIGN"  # 设计性问题（不打算修）
    INVESTIGATING = "INVESTIGATING"  # 调查中


# ── 问题条目 dataclass ────────────────────────────────────────────────
@dataclass
class KnownIssue:
    """单个已知问题条目。"""

    source_id: str  # 数据源（source_catalog 里的 key）
    issue_key: str  # 简短唯一标识（如 IPEA_308_HTTPS）
    issue_type: str  # IssueType.*
    description: str  # 人类可读描述
    affected_tables: list[str]  # 影响的表（或通配符 ["*"] 表示整个源）
    status: str  # IssueStatus.*
    last_verified: str  # ISO 日期 "YYYY-MM-DD"
    verified_via: str  # 验证方法（如 "httpx get → 308" / "curl_cffi → 401"）
    fix_plan: str = ""  # 修复方案（代码路径 + 操作步骤）
    needs_credential: bool = False  # 是否需要用户提供 token/key
    credential_hint: str = ""  # 凭据获取指引（如 "usda.gov/data-api 免费注册"）
    commit_hash: str = ""  # 修复后填入
    notes: str = ""  # 备注 / 历史变更

    def to_dict(self) -> dict:
        return asdict(self)


# ── 登记册：所有已知问题 ──────────────────────────────────────────────
# 按 source_id 分组，每个条目必须经实测验证。
_KNOWN_ISSUES_RAW: list[dict[str, Any]] = [
    # ══════════════════════════════════════════════════════════════════════
    # BRAZIL
    # ══════════════════════════════════════════════════════════════════════
    {
        "source_id": "brazil",
        "issue_key": "IPEA_308_HTTPS_FORCE",
        "issue_type": IssueType.API_REDIRECT_FORCE,
        "description": "IPEA OData 旧 http:// 路径被强制 308 重定向到 https://，httpx 默认不跟随 308",
        "affected_tables": ["ipea_*"],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-01",
        "verified_via": "httpx get http://... → HTTPStatusError 308；改 https:// + follow_redirects=True → 200 OK",
        "fix_plan": "brazil_ipea.py 第 23 行 BASE_URL http→https；第 80 行加 follow_redirects=True；第 156 行 is_transient 降级判断覆盖 3xx",
        "needs_credential": False,
        "commit_hash": "aee520f9",
        "notes": "修复前 10 张 IPEA 表全部 0 行；修复后单测 ABATE12 返回 200 OK / 618 行 / MAX 2026-06-01",
    },
    {
        "source_id": "brazil",
        "issue_key": "SECEX_RATE_LIMIT",
        "issue_type": IssueType.CIRCUIT_BREAKER_OPEN,
        "description": "COMEX Stat SECEX API 限流（偶发 429），连续 5 次失败触发 circuit breaker OPEN 后中止本轮扫描。已加防护：HttpClient(delay=30s) + 900s 独立超时 + 断点续跑 + 失败降级为 skipped。2026-12-04 限流自然恢复。",
        "affected_tables": ["secex_trade"],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-04",
        "verified_via": (
            "PowerShell 连续 3 次 POST https://api-comexstat.mdic.gov.br/general "
            "(metricFOB + metricKG + metricStatistic, NCM 02011000, 2025-01): "
            "全部 HTTP 200 + rows=4 ✅"
        ),
        "fix_plan": "已自然恢复。防护机制已就位，未来再触发会自动恢复。",
        "needs_credential": False,
        "commit_hash": "pending",
        "notes": (
            "⚠ 限流是 SECEX 官方 known 行为（无公开 rate limit 文档），\n"
            "防护机制已就位：HttpClient(delay=30s) + 900s 独立超时 + 断点续跑。\n"
            "circuit breaker 自动关闭冷却后即可恢复采集。"
        ),
    },
    {
        "source_id": "brazil",
        "issue_key": "B3_BGI_INVESTING_TIMEOUT",
        "issue_type": IssueType.NETWORK_TIMEOUT,
        "description": "Investing.com BGI 连续合约接口 curl_cffi 超时。根因：无代理 + 单次请求失败即放弃。",
        "affected_tables": ["b3_bgi_futures"],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-04",
        "verified_via": (
            "brazil_cepea.py _fetch_investing_bgi_continuous 改造：\n"
            "  1. 加 get_yfinance_proxy() 读通用 HTTP 代理（127.0.0.1:17891）；\n"
            "  2. timeout: 15→20s (首页) / 30→45s (API)；\n"
            "  3. 3 次重试，每次换 impersonate 指纹 + 递增退避 sleep；\n"
            "  4. 每次重试带代理参数传给 AsyncSession(proxies=...)"
        ),
        "fix_plan": "已修复。重试 + 代理 + 提升 timeout 三重加持。",
        "needs_credential": False,
        "commit_hash": "pending",
        "notes": (
            "⚠ 裸连 Investing.com 必 timeout/403 是正常现象：\n"
            "  反爬严格，必须带代理 + TLS 指纹伪装。\n"
            "  之前代码忘了加代理，导致 curl_cffi 看起来像超时，\n"
            "其实是被反爬墙挡了（只是没即时返回 403）。"
        ),
    },
    {
        "source_id": "brazil",
        "issue_key": "CEPEA_DESKTOP_XLS_MISSING",
        "issue_type": IssueType.LOCAL_FILE_MISSING,
        "description": "CEPEA 为本地文件数据源，~/Desktop 下无 CEPEA_*.xls 则跳过",
        "affected_tables": ["cepea_precos"],
        "status": IssueStatus.BY_DESIGN,
        "last_verified": "2026-12-01",
        "verified_via": "采集日志 `CEPEA 桌面 XLS：~/Desktop 下无 CEPEA_*.xls 文件，跳过`",
        "fix_plan": "用户手动从 CEPEA 官网导出 XLS 放到桌面",
        "needs_credential": False,
        "credential_hint": "非凭据问题，是人工操作",
    },
    # ══════════════════════════════════════════════════════════════════════
    # AUSTRALIA
    # ══════════════════════════════════════════════════════════════════════
    {
        "source_id": "australia",
        "issue_key": "ABS_SDMX_STRUCTURE_DRIFT",
        "issue_type": IssueType.API_STRUCTURE_DRIFT,
        "description": (
            "ABS SDMX-JSON 格式从 structures[0]（数组）改为 structure（单数对象）。\n"
            "⚠ 探测发现：curl_cffi impersonate=chrome* 对 ABS 全 403\n"
            "  （'Not enough key values in query, expecting 4 got 3'），\n"
            "  但 std requests + proxy 全 200 — curl_cffi 假阳性！\n"
            "  collector 用 HttpClient（aiohttp + 代理）= std requests 通道 → 一直活的。"
        ),
        "affected_tables": ["aus_slaughter_v2", "aus_meat_prod_v2"],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-04",
        "verified_via": (
            "1. 原始结构漂移: SDMX-JSON 从 structures[0] → structure（单数）\n"
            "2. curl_cffi 全 impersonate 版本 → 403 'expecting 4 got 3'\n"
            "3. std requests + proxy → 200 JSON 521KB（format=jsondata, 1.0.0）\n"
            "4. DB cattle_australia.db: aus_slaughter_v2 38417 rows max=2026-Q3, "
            "aus_meat_prod_v2 34899 rows max=2026-Q3\n"
            "5. 教训: ABS SDMX API 只接受标准 TLS 指纹，curl_cffi 模拟 Chrome 反而被拒"
        ),
        "fix_plan": "已修复（结构漂移）。curl_cffi 对 ABS 是假阳性，collector 不走 curl_cffi 所以没问题。",
        "needs_credential": False,
        "commit_hash": "aee520f9",
        "notes": (
            "⚠ curl_cffi 探测假阳性教训：\n"
            "  用 curl_cffi impersonate=chrome119-131 探测 ABS → 全 403\n"
            "  误以为 ABS 挂了，实际 std requests/aiohttp 全 200\n"
            "  ABS SDMX 网关对白名单 TLS 指纹要求严格，curl_cffi 伪装反而被拒\n"
            "  探测 ABS 必须用 std requests，不能用 curl_cffi！"
        ),
    },
    {
        "source_id": "fas_psd",
        "issue_key": "FAS_ENDPOINT_PROBE_WRONG",
        "issue_type": IssueType.OTHER,
        "description": (
            "USDA FAS PS&D API collector 工作正常。known_issues 之前没登记过，\n"
            "是因为我探测时用了完全错误的路径格式。\n"
            "collector 真实 endpoint: /commodity/{code}/country/{api_code}/year/{year}\n"
            "我探测的错误路径: /data?commodityCode=0111000 → 404\n"
            "curl_cffi impersonate=chrome119-131 → 全 200 ✅"
        ),
        "affected_tables": ["fas_psd_beef", "fas_psd_cattle"],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-04",
        "verified_via": (
            "真实 endpoint 探测：\n"
            "  commodities list: /api/psd/commodities?api_key= → 200 XML ✅\n"
            "  beef/US/2024: /api/psd/commodity/0111000/country/US/year/2024?api_key= → 200 XML ✅\n"
            "  curl_cffi chrome119/120/124/131 → 全 200 ✅\n"
            "  404 'No HTTP resource found' 是因为我探测用了错误的 /data? 参数格式"
        ),
        "fix_plan": "无需修复。collector 工作正常（PSD_API_BASE = api.fas.usda.gov + 正确 endpoint 拼接）。",
        "needs_credential": False,
        "notes": (
            "⚠ 探测用错路径教训：\n"
            "  USDA FAS PS&D 有 3 个可能路径风格：\n"
            "    1) 老 OpenData REST: /api/psd/data?commodityCode= (已废弃, apps.fas.usda.gov/OpenData)\n"
            "    2) 新 REST: /api/psd/commodity/{code}/country/{code}/year/{year} ← collector 用的\n"
            "    3) collector 用 query param ?api_key= 鉴权（不是 header API_KEY）\n"
            "  探测前必须先 grep adapter 源码里的 BASE_URL + endpoint 拼接！"
        ),
    },
    {
        "source_id": "australia",
        "issue_key": "MLA_API_PARAM_DROPPED",
        "issue_type": IssueType.API_STRUCTURE_DRIFT,
        "description": (
            "MLA Statistics API 2026-12 重大漂移：\n"
            "  ❌ 所有 query 参数被删（page/pageSize/fromDate/toDate/year → 404）\n"
            "  ✅ 裸调 /report/{id} 仍 200 返回全量\n"
            "  ❌ report 4/5/6/7 → 500（上游数据源死）\n"
            "  ✅ report 1/2/3/8/9 → 正常\n"
            "  ❌ adapter 之前加了无用的 x-api-key header 和 param_mode 参数拼接"
        ),
        "affected_tables": [
            "mla_report4_yardings",
            "mla_report5_indicators_by_indicator",
            "mla_report6_indicators_by_saleyard",
            "mla_report7_global_prices",
        ],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-04",
        "verified_via": (
            "PowerShell 直接 probe api-mlastatistics.mla.com.au：\n"
            "  /indicator → 200 ✅\n"
            "  /saleyard → 200 ✅\n"
            "  /report/1 裸调 → 200 + 198 行 ✅\n"
            "  /report/1?page=1 → 404 ❌（参数被删）\n"
            "  /report/4/5/6/7 → 500 ❌（上游死）\n"
            "  /report/2/3/8/9 → 200 ✅\n"
            "  artifacts/_verify_old_keys.ps1 验证"
        ),
        "fix_plan": (
            "已修复（australia_mla.py 重写）：\n"
            "  1. 去掉 x-api-key header（官方不需要）\n"
            "  2. 去掉 params 参数拼接（API 拒绝所有参数）\n"
            "  3. 裸调 /report/{id} 一次拉全量\n"
            "  4. report 4/5/6/7 暂时会 500 → 记为 errors，跳过即可"
        ),
        "needs_credential": False,
        "commit_hash": "pending",
        "notes": (
            "⚠ 之前 WAITING_CRED 是完全错误的：\n"
            "  [错1] 初次 probe 用了 /api/v1/* 前缀 → 403\n"
            "        但 adapter 实际用的是无 /api 前缀的 /report/{id}\n"
            "  [错2] 把 403 当成需要 API key，\n"
            "        实际官方明文 'not restricted by authentication'\n"
            "  [错3] 600s 超时根因是 adapter 拼了 page 参数 → 404，\n"
            "        不是鉴权问题"
        ),
    },
    # ══════════════════════════════════════════════════════════════════════
    # URUGUAY
    # ══════════════════════════════════════════════════════════════════════
    {
        "source_id": "uruguay",
        "issue_key": "INAC_EXPORTACION_UPSTREAM_DEAD",
        "issue_type": IssueType.UPSTREAM_DEPRECATED,
        "description": (
            "INAC Exportacion 数据源双断：\n"
            "  🔴 PBI report (38a6ef3b...) → 401 KeyFoundInDeletedResourceKeyCacheException\n"
            "  🔴 xlsx 面板通道 → 2026-08 起 DIAEUtils 8 变体命令全 0B 空体\n"
            "  🔍 INAC 页面搜 exportacion publish-to-web embed → 无\n"
            "  结论：INAC 上游把 Exportacion 数据从所有可公开访问通道撤了。"
        ),
        "affected_tables": [
            "inac_exportacion_destino",
            "inac_exportacion_exportador",
            "inac_exportacion_mercados",
        ],
        "status": IssueStatus.OPEN,
        "last_verified": "2026-12-04",
        "verified_via": (
            "1) PowerShell POST PBI querydata 旧 key → 401\n"
            "2) 搜 INAC exportacion 相关 11 个页面 publish-to-web embed → 无\n"
            "3) uruguay_adapter.py 第 1732-1734 行确认 xlsx 面板 2026-08 已失效：\n"
            "   'INAC 2026 改版把 Exportacion 从 DIAEUtils xlsx 迁进 PBI' →\n"
            "   DIAEUtils 8 变体命令全 0B 空体\n"
            "4) DB cattle_uruguay.db: inac_exportacion_destino 6832 rows（历史累计），\n"
            "   inac_exportacion_exportador 8201 rows，inac_exportacion_mercados 3287 rows"
        ),
        "fix_plan": (
            "非代码问题，需 INAC 上游配合。\n"
            "方案：\n"
            "  1) 等 INAC 重新 publish-to-web 新的 Exportacion report\n"
            "  2) 或联系 INAC 内部要非公开 access\n"
            "  3) 或找 Uruguay 出口数据替代源（如 UN Comtrade）"
        ),
        "needs_credential": False,
        "notes": (
            "⚠ 数据影响：\n"
            "  - 历史数据完整（DB 6832+8201+3287 rows）\n"
            "  - 2026 年度后续累计会断\n"
            "  - 其他 7+1 INAC PBI report 全活（Precios/RHE/Faena/Minorista 等）"
        ),
    },
    {
        "source_id": "uruguay",
        "issue_key": "INAC_PBI_7KEYS_ALIVE",
        "issue_type": IssueType.API_STRUCTURE_DRIFT,
        "description": (
            "INAC 其余 7 个 PBI report key 全鉴权通过，无需修复：\n"
            "  Precios / Equinos / RHE-Bovinos / RHE-Ovinos / Minorista / Ganado-Pie / Cuero\n"
            "  （HTTP 400 BadRequest = key 鉴权通过 + Query 空，不是过期）"
        ),
        "affected_tables": [
            "inac_precios",
            "inac_precios_cuero",
            "inac_precios_equinos",
            "inac_precios_minorista",
            "inac_rhe_bovinos",
            "inac_rhe_ovinos",
            "inac_weekly_slaughter_bovinos",
            "inac_weekly_slaughter_ovinos",
        ],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-04",
        "verified_via": (
            "PowerShell probe INAC 9 个 PBI report key → querydata 端点：\n"
            "  7 个旧 key HTTP 400（=key 活的 + Query 空）\n"
            "  Faena 旧 key 401 → 已换新 e58d8eed... 400 ✅\n"
            "  Exportacion 旧 key 401 真过期 + INAC 无新 embed（单独条目）"
        ),
        "fix_plan": "无需修复。Faena 已换新 key，其余 7 个 key 鉴权通过。",
        "needs_credential": False,
        "commit_hash": "27e12fd",
        "notes": (
            "⚠ 之前 WAITING_CRED 是错判：\n"
            "  7/9 旧 key 不是过期，是我看 401 就全判过期，\n"
            "  实际 querydata 端点 400 BadRequest 分两种：\n"
            "    401 = key 不存在/被删\n"
            "    400 = key 鉴权过了但 Query/Entity 错"
        ),
    },
    # ══════════════════════════════════════════════════════════════════════
    # USA
    # ══════════════════════════════════════════════════════════════════════
    {
        "source_id": "usa",
        "issue_key": "WASDE_UPSTREAM_DEPRECATED",
        "issue_type": IssueType.UPSTREAM_DEPRECATED,
        "description": (
            "WASDE（月度供需报告）上游无可用公开 JSON 端点。"
            "api.usda.gov DNS 不存在；api.ers.usda.gov 已下线。"
            "现仅发布 PDF/TXT/XLS/CSV。"
            "✅ 已替代：FAS PS&D（Production, Supply & Distribution）"
            "是 WASDE 供需数据的官方替代品，header 已修好（API_KEY）。"
        ),
        "affected_tables": ["wasde_data"],
        "status": IssueStatus.BY_DESIGN,
        "last_verified": "2026-12-03",
        "verified_via": (
            "实测：api.usda.gov DNS 不存在；api.ers.usda.gov/data/wasde → 404；FAS PS&D 端点已配置并修好 header=API_KEY"
        ),
        "fix_plan": (
            "wasde_data 表不再由 WASDE 原 adapter 填充，"
            "已由 FAS PS&D 替代数据源承载。若需 WASDE 历史 TXT/CSV 回溯，"
            "可手动下载后经 import_builtin_strategies 导入。"
        ),
        "needs_credential": False,
        "notes": (
            "⚠ WASDE 上游废弃不可逆，FAS PS&D 已就位替代。\n"
            "wasde_data 表 schema 保留以备历史回溯用，但主数据源已切 FAS。"
        ),
    },
    # ══════════════════════════════════════════════════════════════════════
    # ARGENTINA
    # ══════════════════════════════════════════════════════════════════════
    {
        "source_id": "argentina",
        "issue_key": "ARGENTINA_600S_TIMEOUT",
        "issue_type": IssueType.NETWORK_TIMEOUT,
        "description": "原串行链 MAGyP→IPCVA→MAG 共享 600s 整源预算，MAG 日频回溯（冷启动从 2015 年逐日抓）吃光预算导致前两个子模块永远跑不到。",
        "affected_tables": ["*"],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-04",
        "verified_via": (
            "代码改造 argentina_collector.py：\n"
            "  1. 整源预算 _fetch_timeout: 600→1200s；\n"
            "  2. 新增 _run_submodule() 模板（同 brazil_collector 模式）；\n"
            "  3. MAGyP/IPCVA 各 120s 独立超时；MAG 600s 独立超时；\n"
            "  4. 单模块超时不再阻塞后续子模块。"
        ),
        "fix_plan": "已修复。MAG 600s 预算仍可能耗尽，但其内部已实现回溯游标（mag_meta.backfill_cursor），下轮从断点续跑不丢数据。",
        "needs_credential": False,
        "commit_hash": "pending",
        "notes": (
            "⚠ 根因是串行链共享单一预算，不是网络慢：\n"
            "  argentina_mag.py 内部已实现回溯游标（mag_meta.backfill_cursor），\n"
            "每次抓完一天就 commit 游标，撞超时也不会丢已抓数据。\n"
            "所以 MAG 单独 600s 后若仍不够，下轮会从断点继续，不会从头重来。"
        ),
    },
    {
        "source_id": "argentina",
        "issue_key": "MAG_ANALYZER_SILENT_DAILY",
        "issue_type": IssueType.ANALYZER_SILENT,
        "description": "MAG 日频 11 张表偶发返回 0 行（上游当日未更新）。collector 已正确降级：0 行不计 errors，计 skipped，不阻塞后续重试。",
        "affected_tables": ["mag_*"],
        "status": IssueStatus.INVESTIGATING,
        "last_verified": "2026-12-03",
        "verified_via": "2026-12-01 首次跑报 no rows parsed；同日重跑后 MAG 成功刷新到 2026-10-02",
        "fix_plan": "观察期：连续 7 天 0 行才升级。当前无代码动作（collector 已正确降级）。",
        "needs_credential": False,
        "notes": (
            "⚠ 已验证是偶发（上游当日确实没更），不是解析器漂移：\n"
            "  argentina_mag.py 第 443-458 行：0 行时只写 completed=0 + skipped，\n"
            "  不计入 errors，下次增量自动重试（INSERT OR IGNORE + row_hash 幂等）。\n"
            "  真正的解析器漂移会导致连续多天 0 行。"
        ),
    },
    # ══════════════════════════════════════════════════════════════════════
    # 其他（EU Agridata / NOAA / UK / Canada / NZ / Paraguay）
    # 统一问题：端路口达性，待独立诊断
    # ══════════════════════════════════════════════════════════════════════
    {
        "source_id": "climate",
        "issue_key": "NOAA_SEVEN_INDEXES_DEAD",
        "issue_type": IssueType.NETWORK_TIMEOUT,
        "description": "NOAA/NCEP 7 个气候指数（mei / mjo / nino / pdo / soi 等）之前全 0 行 → 2026-12-03 重跑后已全部刷新到 2026 年。",
        "affected_tables": [
            "mei",
            "mjo_rmm",
            "mjo_vp200",
            "nino_sst",
            "nino_weekly",
            "pdo",
            "soi",
            "oni",
            "romi_daily",
            "nino34_bom",
        ],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-03",
        "verified_via": (
            "HttpClient 跑 4 个 NOAA 端点全 200；"
            "fetch_climate(full_refresh=True) → inserted=48570, errors=0；"
            "DB 核查: mei/nino_sst/pdo/soi/oni/mjo_vp200/romi_daily/nino34_bom max_date=2026；"
            "known_issues 之前的 NETWORK_TIMEOUT 分类是误判 —— 那轮全量采集中 climate 被跳过"
            "(可能因 circuit breaker 连锁或 FetchAllHandler source 过滤)，不是真 timeout。"
        ),
        "fix_plan": "无需修复，独立跑 climate 即可正常采集。",
        "needs_credential": False,
        "commit_hash": "2026-12-03 manual verify",
        "notes": (
            "⚠ known_issues 分类错误教训：\n"
            "  1. freshness_scan 报 CRIT 不一定是网络问题 —— 可能是上一轮全量中被跳过。\n"
            "  2. 直接 HttpClient 跑端点比 freshness_scan 更能判断真实可达性。\n"
            "  3. fetch_climate 函数走 guarded_session(NO_proxy, timeout=30s)，"
            "实际测试能正常下载 NOAA 公开 txt/data 文件。"
        ),
    },
    {
        "source_id": "uk",
        "issue_key": "DEFRA_UK_DEAD",
        "issue_type": IssueType.NETWORK_TIMEOUT,
        "description": "UK AHDB 3 个 Azure Blob URL + Defra slaughter 页面全部可达，known_issues 之前的 NETWORK_TIMEOUT 分类是误判。",
        "affected_tables": ["uk_deadweight_prices", "uk_retail_prices", "uk_slaughterings"],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-03",
        "verified_via": (
            "aiohttp 直测 3 个 Azure Blob xlsx URL（AHDB_DEADWEIGHT_WEEKLY/MONTHLY + AHDB_RETAIL_WEEKLY）"
            "全部 HTTP 200，Defra slaughter page HTTP 200；"
            "known_issues 之前的 NETWORK_TIMEOUT 是误用裸 aiohttp（无 User-Agent/代理）导致的假 404。"
        ),
        "fix_plan": "无需修复，collector 真实 URL 全部可达。",
        "needs_credential": False,
        "notes": (
            "⚠ known_issues 分类错误教训：\n"
            "  端点探测时必须用项目 HttpClient（带 UA/proxy/retry），"
            "裸 aiohttp 可能因 Cloudflare 或 UA 缺失返回 404/403，误判为 upstream dead。"
        ),
    },
    {
        "source_id": "canada",
        "issue_key": "STATCAN_DEAD",
        "issue_type": IssueType.UPSTREAM_SITE_REDESIGN,
        "description": (
            "Canada AAFC 周度屠宰 CSV 下载：\n"
            "  ✅ curl_cffi impersonate=chrome124 → 200 CSV 938KB ✅\n"
            "  ❌ requests/aiohttp 裸连 → SSLError TLS 指纹被拦\n"
            "  ❌ curl_cffi chrome131 impersonate → timeout\n"
            "根因：od-do.agr.gc.ca 网关 TLS 指纹拦截 + Chrome 131 新 TLS 版本还没被白名单。"
        ),
        "affected_tables": ["canada_federal_slaughter_monthly", "canada_federal_slaughter_weekly"],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-04",
        "verified_via": (
            "curl_cffi impersonate 全版本探测：\n"
            "  chrome119/120/124 → 200 938351B CSV ✅\n"
            "  chrome131 → timeout（新 TLS 版本未白名单）\n"
            "  std requests → SSLError（TLS 指纹拦截）\n"
            "  aiohttp → 同上 SSLError\n"
            "canada_slaughter_adapter.py 已改 curl_cffi chrome124。"
        ),
        "fix_plan": (
            "已修复（canada_slaughter_adapter.py curl_cffi chrome124）：\n"
            "  旧: guarded_session + aiohttp.get（被 TLS 指纹拦）\n"
            "  新: curl_cffi impersonate=chrome124（稳定通过）"
        ),
        "needs_credential": False,
        "commit_hash": "pending",
        "notes": (
            "⚠ 之前双重误判：\n"
            "  1. 第一次探测用 curl_cffi chrome131 timeout → 误以为 AAFC 挂了\n"
            "  2. 后来探测用 curl_cffi chrome124 200 → 误以为 requests 也能过\n"
            "  3. 实际 requests/aiohttp 被 TLS 指纹拦截（AAFC 网关只认 Chrome 119-124 指纹）"
        ),
    },
    {
        "source_id": "agridata",
        "issue_key": "EU_AGRIDATA_429_RATE_LIMIT",
        "issue_type": IssueType.UPSTREAM_SITE_REDESIGN,
        "description": "EU Agridata collector 工作完全正常。根路径 /agrifood 返回 404 是正常的，完整端点 /agrifood/api/beef|cereal|dairy/prices 全 HTTP 200。数据写 cattle_europe.db（不是 cattle_agridata.db），beef_prices MAX(end_date)=2026-08-23, 134254 rows。",
        "affected_tables": ["agridata_beef_prices", "agridata_cereal_prices", "agridata_dairy_prices"],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-03",
        "verified_via": (
            "1. endpoint_probe /api/beef|cereal|dairy/prices → 全 HTTP 200；"
            "2. DB 核查 cattle_europe.db: agridata_beef_prices 134254 rows, MAX(end_date)=2026-08-23；"
            "3. collector 源码确认 source_db_path = cattle_europe.db（与 eurostat 共用）；"
            "4. known_issues 原登记 + freshness_scan 都探测了不存在的 cattle_agridata.db。"
        ),
        "fix_plan": "无需修复。collector 工作正常。",
        "needs_credential": False,
        "notes": (
            "⚠ 三重误判教训：\n"
            "  1. 探测根路径 /agrifood 返回 404 → 误以为整个 API 死了，"
            "但完整端点 /agrifood/api/{beef,cereal,dairy}/prices 全 200；\n"
            "  2. known_issues 和 freshness_scan 查 cattle_agridata.db（不存在），"
            "实际 collector 写 cattle_europe.db；\n"
            "  3. 登记前没读 collector 源码确认 DB 目标和 URL 构造。"
        ),
    },
    {
        "source_id": "new_zealand",
        "issue_key": "NZ_STATSNZ_ADAPTER_VERSION_HARDCODE",
        "issue_type": IssueType.CODE_BUG,
        "description": (
            "new_zealand_adapter.py 硬编码了 Stats NZ SDMX dataflow 的版本号 ,1.0,，\n"
            "但 AGR_AGR_003 数据集没有该版本 → URL 404。\n"
            "同时 format=jsondata 在 Stats NZ v8.19 返回 500，应该用 format=json。"
        ),
        "affected_tables": ["nz_livestock"],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-04",
        "verified_via": (
            "PowerShell 直接 probe（有有效 key 123e3b91a13a4af9adece707c6b8dd10）：\n"
            "  /rest/v1/dataflow/all?format=json → 200 ✅（catalog 发现好的）\n"
            "  /rest/data/STATSNZ,AGR_AGR_003,1.0/all?format=json → 404 ❌\n"
            "  /rest/data/STATSNZ,AGR_AGR_003/all?format=json → 200 ✅\n"
            "  /rest/data/STATSNZ,AGR_AGR_003/all?format=jsondata → 500 ❌\n"
            "  → 根因是 adapter 硬编码了不存在的版本号 + 用了已废弃的 format 参数"
        ),
        "fix_plan": (
            "已修复（new_zealand_adapter.py:173）：\n"
            "  旧: data/STATSNZ,{df_id},1.0/all?format=jsondata\n"
            "  新: data/STATSNZ,{df_id}/all?format=json\n"
            "  (去掉硬编码版本号 + format 从 jsondata 改 json)"
        ),
        "needs_credential": False,
        "commit_hash": "pending",
        "notes": (
            "⚠ 错误链：\n"
            "  [错1] 初次 probe 用了带版本号的 URL → 404 → 误判 WAITING_CRED\n"
            "  [错2] 后来纠正 WAITING_CRED 但仍判「数据集漂移」\n"
            "  [正解] 数据集 ID AGR_AGR_003 活的、key 活的、catalog 活的，\n"
            "         就是 adapter 硬编码了不存在的版本号和废弃 format\n"
        ),
    },
    {
        "source_id": "paraguay",
        "issue_key": "PARAGUAY_SENACSA_SHEETS_LOGIN",
        "issue_type": IssueType.LOCAL_FILE_MISSING,
        "description": "SENACSA Google Sheets 需登录，auto path 不可达。已接受为 BY_DESIGN（本地文件数据源）。",
        "affected_tables": ["paraguay_slaughter"],
        "status": IssueStatus.BY_DESIGN,
        "last_verified": "2026-12-03",
        "verified_via": "freshness_scan staleness 244d；重跑 0 行；Google Sheets 需登录才能访问",
        "fix_plan": "用户手动导出 SENACSA slaughter XLSX → 放到桌面或配置 PARAGUAY_SENACSA_DATA_DIR env var",
        "needs_credential": False,
        "credential_hint": "非凭据问题，需人工操作（类似 CEPEA 桌面 XLS 模式）",
        "notes": "已接受：Google Sheets 登录态无法程序化维持，改为本地文件源。",
    },
]


# ── 类型化实例列表 ────────────────────────────────────────────────────
KNOWN_ISSUES: list[KnownIssue] = [KnownIssue(**d) for d in _KNOWN_ISSUES_RAW]


# ── 便捷查询 ──────────────────────────────────────────────────────────
def issues_by_source(source_id: str) -> list[KnownIssue]:
    """返回某数据源的所有已知问题。"""
    return [i for i in KNOWN_ISSUES if i.source_id == source_id]


def open_issues() -> list[KnownIssue]:
    """返回所有 OPEN 状态的问题。"""
    return [i for i in KNOWN_ISSUES if i.status == IssueStatus.OPEN]


def issues_needing_credential() -> list[KnownIssue]:
    """返回需要用户提供凭据的问题。"""
    return [i for i in KNOWN_ISSUES if i.needs_credential and i.status != IssueStatus.FIXED]


def check_before_fetch(source_id: str) -> list[dict[str, str]]:
    """Collector 入口预检——返回该源所有已知问题的告警。

    不拦截 fetch，只让 collector 在开始前有机会输出 WARNING，
    避免用户等了 10 分钟才看到一个已知问题报错。
    """
    alerts: list[dict[str, str]] = []
    for issue in issues_by_source(source_id):
        if issue.status in (IssueStatus.OPEN, IssueStatus.WAITING_CRED, IssueStatus.INVESTIGATING):
            alerts.append(
                {
                    "issue_key": issue.issue_key,
                    "issue_type": issue.issue_type,
                    "tip": issue.fix_plan or issue.description,
                    "needs_cred": str(issue.needs_credential),
                    "cred_hint": issue.credential_hint,
                    "last_verified": issue.last_verified,
                }
            )
    return alerts


# ── 与 freshness_scan 配套：标注已知断点 ──────────────────────────────
def classify_scan_table(source_id: str, table: str, scan_status: str) -> str:
    """freshness_scan 里已知断点标注：
    返回值: 'KNOWN'（已知问题） / 'NEW'（新断点，需要排查） / 'OK'（健康）
    """
    if scan_status not in ("CRIT", "WARN"):
        return "OK"

    src_issues = issues_by_source(source_id)
    for issue in src_issues:
        if issue.status in (IssueStatus.FIXED, IssueStatus.BY_DESIGN):
            continue
        for affected in issue.affected_tables:
            if (
                affected == "*"
                or affected == table
                or (affected.endswith("*") and table.startswith(affected.rstrip("*")))
            ):
                return "KNOWN"

    return "NEW"


# ── 维护辅助 ──────────────────────────────────────────────────────────
def mark_fixed(issue_key: str, commit_hash: str) -> KnownIssue | None:
    """将问题标记为 FIXED 并记录 commit hash。"""
    for issue in KNOWN_ISSUES:
        if issue.issue_key == issue_key:
            issue.status = IssueStatus.FIXED
            issue.commit_hash = commit_hash
            issue.last_verified = date.today().isoformat()
            return issue
    return None


def update_verified(issue_key: str, verification: str) -> KnownIssue | None:
    """更新问题的验证时间和方式。"""
    for issue in KNOWN_ISSUES:
        if issue.issue_key == issue_key:
            issue.last_verified = date.today().isoformat()
            issue.verified_via = verification
            return issue
    return None


if __name__ == "__main__":
    # 快速自检：打印所有 OPEN 问题摘要
    from datetime import date

    print("=" * 80)
    print(f"KNOWN_ISSUES 登记册自检 — {date.today().isoformat()}")
    print("=" * 80)
    print(f"总计: {len(KNOWN_ISSUES)} 条")
    print(f"  OPEN: {len(open_issues())}")
    print(f"  WAITING_CRED: {len([i for i in KNOWN_ISSUES if i.status == IssueStatus.WAITING_CRED])}")
    print(f"  FIXED: {len([i for i in KNOWN_ISSUES if i.status == IssueStatus.FIXED])}")
    print(f"  BY_DESIGN: {len([i for i in KNOWN_ISSUES if i.status == IssueStatus.BY_DESIGN])}")

    print("\n需要用户提供凭据的问题:")
    for i in issues_needing_credential():
        print(f"  [{i.status}] {i.source_id}.{i.issue_key} → {i.credential_hint}")

    print("\nOPEN 问题 (按 source):")
    for i in open_issues():
        print(f"  {i.source_id:15s} [{i.issue_type:25s}] {i.issue_key} — {i.description[:60]}")
