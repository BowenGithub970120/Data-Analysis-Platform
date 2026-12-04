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
        "description": "COMEX Stat SECEX API 限流，连续 5 次失败触发 circuit breaker OPEN",
        "affected_tables": ["secex_trade"],
        "status": IssueStatus.OPEN,
        "last_verified": "2026-12-01",
        "verified_via": "采集日志 `连续 5 次失败，疑似 SECEX 限流；中止本轮扫描`",
        "fix_plan": "降 concurrent_fetchers 或切片速率；circuit breaker 冷却后自动恢复",
        "needs_credential": False,
    },
    {
        "source_id": "brazil",
        "issue_key": "B3_BGI_INVESTING_TIMEOUT",
        "issue_type": IssueType.NETWORK_TIMEOUT,
        "description": "Investing.com BGI 连续合约接口 curl_cffi 超时（反爬或上游抖动）",
        "affected_tables": ["b3_bgi_futures"],
        "status": IssueStatus.OPEN,
        "last_verified": "2026-12-01",
        "verified_via": "采集日志 `curl: (28) Connection timed out after 15017ms` — 已 swallow exception，不阻塞",
        "fix_plan": "提升 timeout 到 30s；加 curl_cffi retry；或直接 yfinance 降级（已有）",
        "needs_credential": False,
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
        "description": "ABS SDMX-JSON 格式从 structures[0]（数组）改为 structure（单数对象）",
        "affected_tables": ["aus_slaughter_v2", "aus_meat_prod_v2"],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-01",
        "verified_via": "探测 `data/api.abs.gov.au/rest/data/ABS,LSTOCK_SLAUGHT,1.0.0/all?format=jsondata` → 返回 keys=['structure', 'dataSets'] 而非 ['structures', ...]",
        "fix_plan": "australia_abs.py 第 130-138 行：struct_raw = .get('structure') or .get('structures') + 兼容 list/single",
        "needs_credential": False,
        "commit_hash": "aee520f9",
        "notes": "修复后 LSTOCK_SLAUGHT 解析 36116 行观测数据；ABS 采集日志不再报 KeyError: 'structures'",
    },
    {
        "source_id": "australia",
        "issue_key": "MLA_600S_TIMEOUT",
        "issue_type": IssueType.NETWORK_TIMEOUT,
        "description": "MLA collector 600s 超时 0 行入库；可能卡在某个 endpoint 或限流",
        "affected_tables": ["*"],
        "status": IssueStatus.OPEN,
        "last_verified": "2026-12-01",
        "verified_via": "采集日志 `mla: _fetch_external timed out after 600s (600.06s) inserted=0`",
        "fix_plan": "单独跑 `python -m backend.src.apps.crawler.cattle_global --sources mla` 定位卡住的 endpoint",
        "needs_credential": False,
    },
    # ══════════════════════════════════════════════════════════════════════
    # URUGUAY
    # ══════════════════════════════════════════════════════════════════════
    {
        "source_id": "uruguay",
        "issue_key": "INAC_PBI_401_TOKEN_EXPIRED",
        "issue_type": IssueType.AUTH_TOKEN_EXPIRED,
        "description": "INAC Power BI embed token 过期，PBI 通道 11 张表的年度累计停在 2026-08~09（stale 67~93 天）。xlsx 面板通道（DIAEUtils cmdaction）+ 周度直链 11 张表继续正常更新到 2026-11-30。",
        "affected_tables": [
            # PBI 通道（受 401 影响）
            "inac_precios",
            "inac_precios_cuero",
            "inac_precios_equinos",
            "inac_precios_minorista",
            "inac_exportacion_destino",
            "inac_exportacion_exportador",
            "inac_exportacion_mercados",
            "inac_rhe_bovinos",
            "inac_rhe_ovinos",
            "inac_weekly_slaughter_bovinos",
            "inac_weekly_slaughter_ovinos",
        ],
        "status": IssueStatus.WAITING_CRED,
        "last_verified": "2026-12-02",
        "verified_via": (
            "采集日志 `INAC PBI expo-destino: HTTP 401` + "
            "freshness_scan: PBI 表 max_date=2026-08~09（stale 67-93d CRIT），"
            "xlsx 面板表 max_date=2026-11-30（stale 2d OK）。"
            "DB 核查 cattle_uruguay.db：32 表 / 历史数据完整（2011~2025 全部年度在库）。"
        ),
        "fix_plan": "刷新 Power BI embed token（中低优先）。DB 存量完整，xlsx 面板通道 FAENA/EXPO 11 张表继续正常更新，token 过期仅影响 PBI 通道 11 张表 2026 年度后续累计。",
        "needs_credential": True,
        "credential_hint": "（中低优先）用户手动登录 INAC 内部 Power BI → 重新生成 embed token → 更新 uruguay_adapter.py / .env.local",
        "notes": (
            "⚠ 2026-12-02 错误判断修正：\n"
            "  [错1] 初次看到采集日志 `HTTP 401` 就标全源断裂，"
            "未回头查 DB 哪些表真的续不上。\n"
            "  [错2] 把 year 列 MAX=2026 误认为是「全年累计」，"
            "实际是「年度累计停在某个月份」。freshness_scan 正确解析出"
            "year=2026 → date=2026-XX-31 后再和 month 组合 → MAX 精确到月。\n"
            "  [正解]：PBI 通道表 CRIT（年度累计停在 8~9 月）vs "
            "xlsx 面板表 OK（累计到 11 月）。全源共 32 表，"
            "11 张 PBI + 11 张 xlsx + 3 张年度分段 + 2 张状态表 + 1 张 INE + 1 张周直链\n"
            "  教训：采集日志 WARNING ≠ 全源断裂。"
            "必须 DB 核查 + freshness_scan 交叉验证影响面。"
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
            "WASDE（月度供需报告）无可用公开 JSON 端点："
            "api.usda.gov DNS 不存在（getaddrinfo failed），"
            "api.ers.usda.gov 已下线返回 404。"
            "上游现仅发布 PDF/TXT/XLS/CSV，无 API。"
            "代码里原 fallback 走 FAS PS&D（已修 header=API_KEY），"
            "是 WASDE 供需数据的官方替代。"
        ),
        "affected_tables": ["wasde_data"],
        "status": IssueStatus.OPEN,
        "last_verified": "2026-12-03",
        "verified_via": (
            "实测：api.usda.gov DNS 不存在；"
            "api.ers.usda.gov/data/wasde → 404；"
            "ERS 公开下载页 www.ers.usda.gov/publications/wasde/ → 404 + 反爬虫。"
            "USDA 现只在 esmis.nal.usda.gov 发 PDF/TXT/XLS/XML，"
            "或 usda.gov/historical-wasde-report-data-3 发 CSV。"
        ),
        "fix_plan": (
            "方案 A（推荐）：完全依赖 FAS PS&D 替代 WASDE ——"
            "PS&D 本身就是国际供需数据集，认证已修好。"
            "方案 B：加 adapter 抓 usda.gov/historical-wasde-report-data-3 的 CSV。"
            "方案 C：手动下载 WASDE TXT/CSV 放桌面 → 类似 CEPEA 模式导入。"
        ),
        "needs_credential": False,
        "notes": (
            "⚠ 2026-12-03 两次纠正：\n"
            "  [错1] 最初标 WAITING_CRED（缺 USDA_API_KEY），"
            "但代码注释早写了 WASDE upstream 已废弃，不是缺 key。\n"
            "  [错2] 后来以为 FAS key 也是缺失，"
            "实测 .env.local 有 FAS/NASS key，"
            "只是 FAS key 过期 + header 名用错（X-API-Key → API_KEY）。\n"
            "  [正解] WASDE = 上游废了；FAS = key 过期 + header 错；"
            "NASS = key 有效但请求参数组合可能有问题。"
        ),
    },
    # ══════════════════════════════════════════════════════════════════════
    # ARGENTINA
    # ══════════════════════════════════════════════════════════════════════
    {
        "source_id": "argentina",
        "issue_key": "ARGENTINA_600S_TIMEOUT",
        "issue_type": IssueType.NETWORK_TIMEOUT,
        "description": "MAGyP Excel 下载 + IPCVA + MAG 日频回溯串行链 600s 整体超时",
        "affected_tables": ["*"],
        "status": IssueStatus.OPEN,
        "last_verified": "2026-12-01",
        "verified_via": "采集日志 `argentina: _fetch_external timed out after 600s (600.03s) inserted=0`",
        "fix_plan": "将 MAGyP / IPCVA / MAG 拆成独立子模块，或提升 timeout 到 900s；单独跑 --sources argentina 定位具体耗时点",
        "needs_credential": False,
        "notes": "MAG DLL 端点本身可达（aiohttp 验证 200 OK），超时是串行链长度问题",
    },
    {
        "source_id": "argentina",
        "issue_key": "MAG_ANALYZER_SILENT_DAILY",
        "issue_type": IssueType.ANALYZER_SILENT,
        "description": "MAG 日频 11 张表有时返回 0 行（上游当日未更新 / 或解析器临时漂移）",
        "affected_tables": ["mag_*"],
        "status": IssueStatus.OPEN,
        "last_verified": "2026-12-01",
        "verified_via": "采集日志 `MAG mag_analitico_precios: no data rows parsed (source may not have updated yet)`",
        "fix_plan": "重试机制：单轮 0 行不视为错误；次日再跑应该就有了。若连续 7 天 0 行则升级为 INVESTIGATING",
        "needs_credential": False,
        "notes": "2026-12-01 第一次跑报 no rows parsed；同日重跑后 MAG 成功刷新到 2026-10-02",
    },
    # ══════════════════════════════════════════════════════════════════════
    # 其他（EU Agridata / NOAA / UK / Canada / NZ / Paraguay）
    # 统一问题：端路口达性，待独立诊断
    # ══════════════════════════════════════════════════════════════════════
    {
        "source_id": "agridata",
        "issue_key": "EU_AGRIDATA_429_RATE_LIMIT",
        "issue_type": IssueType.CIRCUIT_BREAKER_OPEN,
        "description": "EU Agridata REST API 限流（429），3 张 weekly 表全部 CRIT 100 天",
        "affected_tables": ["agridata_*", "agridata_beef_prices"],
        "status": IssueStatus.OPEN,
        "last_verified": "2026-12-01",
        "verified_via": "freshness_scan staleness 100d；重跑 0 行入库",
        "fix_plan": "检查 collector 429 重试策略；考虑降低并发",
        "needs_credential": False,
    },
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
        "description": "STATCAN_DEAD 完全是误判。canada_slaughter_adapter 用 AAFC（od-do.agr.gc.ca）从没用过 StatCan。AAFC CSV 下载成功，DB 数据新鲜（weekly end_dt=2026-09-05, 9282 行）。known_issues 之前探测了 collector 根本不用的 StatCan 端点（403 Cloudflare）。",
        "affected_tables": ["canada_federal_slaughter_monthly", "canada_federal_slaughter_weekly"],
        "status": IssueStatus.FIXED,
        "last_verified": "2026-12-03",
        "verified_via": (
            "1. 查 canada_slaughter_adapter.py → AAFC_CSV_URL = od-do.agr.gc.ca（不是 StatCan）；"
            "2. endpoint_probe AAFC → HTTP 200；"
            "3. fetch_slaughter_csv(full_refresh=True) → inserted_weekly=60, inserted_monthly=2154；"
            "4. DB 核查: MAX(end_dt)=2026-09-05, 9282 rows。"
        ),
        "fix_plan": "无需修复。collector 工作正常。",
        "needs_credential": False,
        "notes": (
            "⚠ 三重误判教训：\n"
            "  1. 探测器选了 collector 从没用到的 StatCan（403），没用 AAFC（200）；\n"
            "  2. freshness_scan CRIT 因列名探测失败（collector 写 end_dt 而非 week_end_dt）；\n"
            "  3. known_issues 登记时没读 collector 源码就下结论。"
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
        "issue_key": "NZ_MEAT_BOARD_DEAD",
        "issue_type": IssueType.NETWORK_TIMEOUT,
        "description": "NZ Meat Board 周屠宰 0 行（Stats NZ + NZ Meat Board 端点）",
        "affected_tables": ["nz_weekly_slaughter"],
        "status": IssueStatus.OPEN,
        "last_verified": "2026-12-01",
        "verified_via": "freshness_scan staleness 111d；重跑 0 行",
        "fix_plan": "单独跑 `--sources new_zealand` 探测端点",
        "needs_credential": False,
    },
    {
        "source_id": "paraguay",
        "issue_key": "PARAGUAY_SENACSA_SHEETS_LOGIN",
        "issue_type": IssueType.AUTH_TOKEN_EXPIRED,
        "description": "SENACSA Google Sheets 需登录，auto path 不可达；env var 本地文件路径未配置",
        "affected_tables": ["paraguay_slaughter"],
        "status": IssueStatus.OPEN,
        "last_verified": "2026-12-01",
        "verified_via": "freshness_scan staleness 244d；重跑 0 行",
        "fix_plan": "配置 PARAGUAY_SENACSA_DATA_URL 或 PARAGUAY_SENACSA_DATA_DIR env var",
        "needs_credential": True,
        "credential_hint": "方案 A：在 .env.local 配 PARAGUAY_SENACSA_DATA_DIR=<本地目录>；方案 B：Google Sheets 需手动导出",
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
