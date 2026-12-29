"""
统一配置管理模块 (Pydantic Settings v2)

所有运行时配置从此模块读取，禁止在 Router/Service 中直接 os.environ.get() 或硬编码。
基于 Pydantic BaseSettings 提供类型安全 + 环境变量自动绑定 + .env 文件加载。

用法：
    from backend.src.shared.core.config import settings

    settings.PORT          # 后端端口（int）
    settings.SUPABASE_URL  # Supabase URL
    settings.CORS_ORIGINS  # CORS 允许来源列表

环境变量优先级：.env.local > .env > 系统环境变量
"""

import os
from pathlib import Path
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

# ═══════════════════════════════════════════════════════════════════════════════
# 项目路径常量（Pydantic 模型外，避免循环依赖）
# ═══════════════════════════════════════════════════════════════════════════════
# 路径锚点统一由 backend/src/shared/core/paths.py 提供（2026-09-23）。
# 历史教训：曾经此处写死 Path(__file__).resolve().parents[4]，只要模块被移动
# 就会静默指向错误目录（data/ 落在仓库根，parents[2] 只会指到 backend/src）。
# 任何需要 PROJECT_ROOT / BACKEND_DIR 的新代码，一律从 paths 导入，禁止自行推算。
from backend.src.shared.core.paths import PROJECT_ROOT as _PROJECT_ROOT  # 单一路径锚点

# ═══════════════════════════════════════════════════════════════════════════════
# 数据库目录：支持 ART_DATA_DIR 重定向（2026-10-11）
# ───────────────────────────────────────────────────────────────────────────────
# 背景：此前这三个目录是**写死的模块级常量、没有任何环境变量出口**，导致
# 测试进程与生产进程解析到**同一个** data/ 目录。于是任何在测试进程里走
# settings.DB_DIR / 默认引擎的代码，都会把表建进生产库 —— 实测
# `data/app/unified.db::test_items` 会被 ORM `Base.metadata.create_all` 建出来
# （create_all 操作的是全局注册表，会连带建出所有已注册模型，含测试模型）。
# 该污染只有「全量 pytest」才复现：单跑任一测试文件都不触发，因为触发条件是
# 某个测试模块被导入时注册了测试模型 + 另一个用例对真库调了 create_all。
#
# 修法（治本，而非事后清理）：给出 `ART_DATA_DIR` 环境变量出口。测试进程在
# conftest 里把它设到 tmp 目录，于是**测试根本无法写生产库** —— 不再依赖
# 「找到并修掉那个调用点」，调用方数量与位置都不影响。
#
# 未设置 ART_DATA_DIR 时行为与之前完全一致（仍指向 PROJECT_ROOT/data/*），
# 生产路径零变化。
_DATA_ROOT_ENV = "ART_DATA_DIR"


def _data_dir(*parts: str) -> Path:
    """解析数据目录：ART_DATA_DIR 有值时以其为根，否则用仓库内data/。"""
    override = os.environ.get(_DATA_ROOT_ENV, "").strip()
    root = Path(override).expanduser().resolve() if override else _PROJECT_ROOT / "data"
    return root.joinpath(*parts)


# 数据库目录分层（阶段三：物理重组完成）
_DATABASE_DIR_APP = _data_dir("app")  # 应用业务数据库
_DATABASE_DIR_CRAWLER = _data_dir("crawler")  # 爬虫原始数据
_DATABASE_DIR_CATTLE_GLOBAL = _data_dir("cattle_global")  # 全球活牛数据源

# 向后兼容别名（阶段二过渡期使用）
_DATABASE_DIR = _DATABASE_DIR_APP

# ═══════════════════════════════════════════════════════════════════════════════
# CORS 默认值
# ═══════════════════════════════════════════════════════════════════════════════

_CORS_DEFAULTS = [
    "http://localhost:5173",
    "http://localhost:8200",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:8200",
    # 局域网开发（非 localhost 访问时浏览器 origin 为局域网 IP）
    "http://192.168.5.35:8200",
    "http://192.168.5.35:5173",
    "http://172.20.80.1:8200",
    "http://172.20.80.1:5173",
]


def _parse_cors(raw: str) -> list[str]:
    """解析逗号分隔的 CORS 来源字符串。"""
    return [o.strip() for o in raw.split(",") if o.strip()]


# ═══════════════════════════════════════════════════════════════════════════════
# Pydantic Settings
# ═══════════════════════════════════════════════════════════════════════════════


class _Settings(BaseSettings):
    """全局配置 — Pydantic Settings v2，类型安全 + 环境变量自动绑定。

    字段命名保持 UPPER_CASE 以兼容环境变量和旧代码。
    """

    model_config = SettingsConfigDict(
        extra="ignore",
        populate_by_name=True,
        # 注意：不设置 env_file，因为 main.py 已通过 dotenv 加载 .env 到 os.environ。
        # Pydantic Settings 从 os.environ 读取，保持与旧版行为一致。
    )

    # ━━━ 环境 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    APP_ENV: str = Field(default="development", description="运行环境: development | staging | production")
    DEBUG: bool = Field(default=False, description="调试模式")

    @property
    def IS_PRODUCTION(self) -> bool:
        """生产环境判定（向后兼容属性）。"""
        return self.APP_ENV == "production"

    # ━━━ 服务端口 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    PORT: int = Field(
        default=8002,
        gt=0,
        le=65535,
        validation_alias="BACKEND_PORT",
        description="后端服务端口",
    )
    HOST: str = Field(
        default="0.0.0.0",
        validation_alias="BACKEND_HOST",
        description="后端服务绑定地址",
    )

    # ━━━ Supabase ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    SUPABASE_URL: str = Field(default="", description="Supabase 项目 URL")
    SUPABASE_KEY: str = Field(
        default="",
        validation_alias="SUPABASE_ANON_KEY",
        description="Supabase 匿名公钥",
    )
    SUPABASE_SERVICE_KEY: str = Field(
        default="",
        validation_alias="SUPABASE_SERVICE_ROLE_KEY",
        description="Supabase service_role 密钥",
    )
    JWT_SECRET: str = Field(default="", description="JWT 签名密钥")

    # ━━━ CORS ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    CORS_ORIGINS: str | list[str] = Field(
        default_factory=lambda: list(_CORS_DEFAULTS),
        description="CORS 允许来源列表（逗号分隔字符串或列表）",
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _parse_cors_origins(cls, v: Any) -> list[str]:
        """解析 CORS 来源：支持逗号分隔字符串或列表。

        生产环境禁止使用通配符 "*"，必须配置具体域名。
        """
        if isinstance(v, str):
            # 优先 ALLOWED_ORIGINS（历史兼容），其次 CORS_ORIGINS
            raw = os.environ.get("ALLOWED_ORIGINS", "") or v
            if raw:
                origins = _parse_cors(raw)
            else:
                origins = list(_CORS_DEFAULTS)
        elif isinstance(v, list):
            origins = v
        else:
            origins = list(_CORS_DEFAULTS)

        # 生产环境安全检查：禁止通配符
        _app_env = os.environ.get("APP_ENV", "development").lower()
        if _app_env == "production" and "*" in origins:
            raise ValueError(
                "生产环境 CORS_ORIGINS 不允许包含 '*'，必须配置具体域名。"
                "请设置 CORS_ORIGINS 或 ALLOWED_ORIGINS 环境变量。"
            )

        return origins

    # ━━━ PostgreSQL (ADR-004) ━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    POSTGRES_HOST: str = Field(default="localhost")
    POSTGRES_PORT: int = Field(default=5432, gt=0, le=65535)
    POSTGRES_USER: str = Field(default="art_user")
    POSTGRES_PASSWORD: str = Field(default="")
    POSTGRES_DB: str = Field(default="art_quant")

    @property
    def DATABASE_URL(self) -> str:
        """异步数据库连接 URL（asyncpg / aiosqlite）。

        优先读取 DATABASE_URL 环境变量，否则构建 PostgreSQL/SQLite URL。
        使用 sqlalchemy.engine.URL.create() 构建，避免密码明文拼接在 URL 中。
        """
        env_url = os.environ.get("DATABASE_URL", "")
        if env_url:
            return env_url
        if self.POSTGRES_PASSWORD:
            return str(
                URL.create(
                    drivername="postgresql+asyncpg",
                    username=self.POSTGRES_USER,
                    password=self.POSTGRES_PASSWORD,
                    host=self.POSTGRES_HOST,
                    port=self.POSTGRES_PORT,
                    database=self.POSTGRES_DB,
                ).render_as_string(hide_password=False)
            )
        return f"sqlite+aiosqlite:///{self.DB_DIR / 'unified.db'}"

    @property
    def SYNC_DATABASE_URL(self) -> str:
        """同步数据库连接 URL（Alembic 迁移 / 同步引擎）。

        优先读取 SYNC_DATABASE_URL 环境变量。
        """
        env_url = os.environ.get("SYNC_DATABASE_URL", "")
        if env_url:
            return env_url
        # 未单独配置时从 DATABASE_URL 派生（2026-09-23 修复）：
        # 只设 DATABASE_URL 而漏设 SYNC_DATABASE_URL，会让 Alembic 迁移跑在
        # 另一个库上（异步 Postgres + 同步 SQLite），是静默灾难。
        async_env = os.environ.get("DATABASE_URL", "")
        if async_env:
            return async_env.replace("+asyncpg", "").replace("+aiosqlite", "")
        if self.POSTGRES_PASSWORD:
            return str(
                URL.create(
                    drivername="postgresql",
                    username=self.POSTGRES_USER,
                    password=self.POSTGRES_PASSWORD,
                    host=self.POSTGRES_HOST,
                    port=self.POSTGRES_PORT,
                    database=self.POSTGRES_DB,
                )
            )
        return f"sqlite:///{self.DB_DIR / 'unified.db'}"

    # ━━━ PostgreSQL 连接池 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    DATABASE_POOL_SIZE: int = Field(default=10, ge=1, description="连接池大小")
    DATABASE_MAX_OVERFLOW: int = Field(default=20, ge=0, description="连接池溢出上限")
    DATABASE_POOL_TIMEOUT: int = Field(default=30, ge=1, description="等待连接超时（秒）")
    DATABASE_POOL_RECYCLE: int = Field(default=3600, ge=60, description="连接复用超时（秒）")

    # ━━━ 数据库路径 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    # 分层数据库目录（阶段二新增，阶段三物理重组时修改 default_factory 即可）
    DB_DIR_APP: Path = Field(
        default_factory=lambda: _DATABASE_DIR_APP,
        description="应用业务数据库目录",
    )
    DB_DIR_CRAWLER: Path = Field(
        default_factory=lambda: _DATABASE_DIR_CRAWLER,
        description="爬虫原始数据目录",
    )
    DB_DIR_CATTLE_GLOBAL: Path = Field(
        default_factory=lambda: _DATABASE_DIR_CATTLE_GLOBAL,
        description="全球活牛数据源目录",
    )
    # 调度器数据目录已随 scheduler 模块移除 (2026-07-31)

    # 向后兼容别名（阶段二过渡期，指向 DB_DIR_APP）
    DB_DIR: Path = Field(
        default_factory=lambda: _DATABASE_DIR_APP,
        description="数据库文件目录（向后兼容，等同于 DB_DIR_APP）",
    )

    # 旧数据库路径属性（向后兼容，供迁移模块使用）
    @property
    def DB_PATH_LOGS(self) -> Path:
        return self.DB_DIR / "logs.db"

    @property
    def DB_PATH_ARTICLE(self) -> Path:
        return self.DB_DIR / "article_management.db"

    @property
    def DB_PATH_DICT(self) -> Path:
        return self.DB_DIR / "unified.db"

    @property
    def DB_PATH_PROFIT(self) -> Path:
        return self.DB_DIR / "profit_analysis.db"

    @property
    def DB_PATH_MARKET_PRICES(self) -> Path:
        return self.DB_DIR / "market_prices.db"

    @property
    def DB_PATH_ROUJIAOSUO(self) -> Path:
        return self.DB_DIR_CRAWLER / "roujiaosuo_products.db"

    @property
    def DB_PATH_BEEF_CATTLE(self) -> Path:
        return self.DB_DIR_CRAWLER / "industry_news.db"

    @property
    def DB_PATH_BEEFTOCHINA(self) -> Path:
        return self.DB_DIR_CRAWLER / "beeftochina_prices.db"

    @property
    def DB_PATH_MOOKET(self) -> Path:
        return self.DB_DIR_CRAWLER / "mooket_products.db"

    @property
    def DB_PATH_CUSTOMER(self) -> Path:
        return self.DB_DIR / "customer_management.db"

    @property
    def DB_PATH_MARKET_INSIGHT(self) -> Path:
        return self.DB_DIR / "market_insight.db"

    @property
    def DB_PATH_BREAK_EVEN(self) -> Path:
        return self.DB_DIR / "unified.db"

    @property
    def DB_PATH_BASE_DATA(self) -> Path:
        return self.DB_DIR / "base_data.db"

    # ━━━ Cattle Global DDD (14 数据源 + 统一 DB) ━━━━━━━━
    @property
    def DB_PATH_CATTLE_GLOBAL(self) -> Path:
        """Cattle Global 统一数据库（DDD 重构后的主 DB）。"""
        return self.DB_DIR_CATTLE_GLOBAL / "cattle_global.db"

    @property
    def DB_PATH_GLOBAL_PSD(self) -> Path:
        """全球供需平衡表独立数据库（USDA FAS PS&D 原始数据 2026-07-11）。

        路径: data/app/global_psd.db
        表: psd_countries / psd_commodities / psd_raw / psd_pull_log
        设计原则: 仅保存原始数据,所有派生指标(自给率/YoY/校验)由前端实时计算。
        """
        return self.DB_DIR / "global_psd.db"

    @property
    def DB_PATH_QUANT_METRICS(self) -> Path:
        """回测指标快照独立数据库。

        路径: data/app/quant_metrics.db
        表: quant_metric_snapshots（标量指标，供历史分位 / 策略对比统计）
        schema 由 db/migrations/app/quant_metrics/ 独占定义（ADR-036），不并入 unified.db。
        """
        return self.DB_DIR / "quant_metrics.db"

    @property
    def DB_PATH_SHIPPING_FREIGHT(self) -> Path:
        """海运运价模块独立数据库。

        路径: data/app/shipping_freight.db
        表: shipping_routes / shipping_prices / shipping_crawl_logs
        存储全球海运运价指数数据（CICFI/XSIC/FBX/WCI/SEARATES/BDI）。
        """
        return self.DB_DIR / "shipping_freight.db"

    @property
    def CATTLE_GLOBAL_SOURCE_DIR(self) -> Path:
        """14 个源 SQLite 数据库所在目录（迁移/反射时读取）。

        等同于 DB_DIR_CATTLE_GLOBAL，保留此属性以兼容旧代码。
        """
        return self.DB_DIR_CATTLE_GLOBAL

    # 各数据源的独立 DB 路径（反射/迁移用）
    @property
    def DB_PATH_ARGENTINA(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_argentina.db"

    @property
    def DB_PATH_BRAZIL(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_brazil.db"

    @property
    def DB_PATH_USA(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_usa.db"

    @property
    def DB_PATH_MARS(self) -> Path:
        """MARS (My Market News) API 数据源 DB 路径。

        MARS 数据属于美国市场，与 USA 共用 cattle_usa.db。
        """
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_usa.db"

    @property
    def DB_PATH_AUSTRALIA(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_australia.db"

    @property
    def DB_PATH_CANADA(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_canada.db"

    @property
    def DB_PATH_EUROPE(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_europe.db"

    @property
    def DB_PATH_NEW_ZEALAND(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_new_zealand.db"

    @property
    def DB_PATH_URUGUAY(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_uruguay.db"

    @property
    def DB_PATH_MEXICO(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_mexico.db"

    @property
    def DB_PATH_PARAGUAY(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_paraguay.db"

    @property
    def DB_PATH_JAPAN(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_japan.db"

    @property
    def DB_PATH_KOREA(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_korea.db"

    @property
    def DB_PATH_UK(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_uk.db"

    @property
    def DB_PATH_CLIMATE(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_climate.db"

    @property
    def DB_PATH_COMTRADE(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_comtrade.db"

    @property
    def DB_PATH_FAO(self) -> Path:
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_fao.db"

    @property
    def DB_PATH_MLA(self) -> Path:
        # 2026-09-06 数据治理：MLA 数据源并入澳大利亚主库 cattle_australia.db
        # （与 ABS 同库；前端 Australia Tab 的 MLA 区块直接读此库）。
        # 存量数据已物理搬运，见桌面备份 db_backup_2026-09-06/cattle_mla.db。
        return self.CATTLE_GLOBAL_SOURCE_DIR / "cattle_australia.db"

    @property
    def DB_PATHS(self) -> dict[str, Path]:
        """数据源名称 → 源 DB 路径映射。

        Collector 基类通过此映射自动定位源 DB，
        无需各子类硬编码 settings.DB_PATH_XXX。
        """
        return {
            "argentina": self.DB_PATH_ARGENTINA,
            "brazil": self.DB_PATH_BRAZIL,
            "usa": self.DB_PATH_USA,
            "australia": self.DB_PATH_AUSTRALIA,
            "canada": self.DB_PATH_CANADA,
            "europe": self.DB_PATH_EUROPE,
            "new_zealand": self.DB_PATH_NEW_ZEALAND,
            "uruguay": self.DB_PATH_URUGUAY,
            "climate": self.DB_PATH_CLIMATE,
            "comtrade": self.DB_PATH_COMTRADE,
            "fao": self.DB_PATH_FAO,
            "mla": self.DB_PATH_MLA,
            # MARS 数据属于美国市场，与 USA 共用 cattle_usa.db
            "mars": self.DB_PATH_MARS,
            # 新增：写入 cattle_climate.db
            "grain_futures": self.DB_PATH_CLIMATE,
            "pasture_weather": self.DB_PATH_CLIMATE,
            "pasture_pdsi": self.DB_PATH_CLIMATE,
            "pasture_spei": self.DB_PATH_CLIMATE,
            "pasture_soil_moisture": self.DB_PATH_CLIMATE,
            # T04 Phase 4A: P2 新数据源 (ERS + NASS + Drought) → cattle_usa.db
            "ers_feed_grains": self.DB_PATH_USA,
            "ers_livestock_outlook": self.DB_PATH_USA,
            "nass_cattle_inventory": self.DB_PATH_USA,
            "us_drought": self.DB_PATH_USA,
            # T03 Phase 3: NASS Cold Storage → cattle_usa.db
            "cold_storage": self.DB_PATH_USA,
            # 注意：cftc_cot / nass_pasture_crop / nass_pasture_condition 真实表位于 cattle_usa.db。
            # 经 climate_extra.py 的 _resolve_db_path 通过 source= 映射解析到 cattle_usa.db，
            # 而非默认的 cattle_climate.db（易误以为在 climate.db，特此标注）。
            "cftc_cot": self.DB_PATH_USA,
            "nass_pasture_crop": self.DB_PATH_USA,
            "nass_pasture_condition": self.DB_PATH_USA,
            # WASDE 月度供需报告 → cattle_climate.db
            "wasde": self.DB_PATH_CLIMATE,
            # GRACE 地下水 → cattle_climate.db
            "grace": self.DB_PATH_CLIMATE,
            # 牧场气象125点 → cattle_climate.db
            "pasture_weather_125": self.DB_PATH_CLIMATE,
            # Agridata EU 价格 → cattle_europe.db（与 Eurostat 共用）
            "agridata": self.DB_PATH_EUROPE,
            # Phase 1: AMS LMR 活牛强制报告价格 → cattle_usa.db
            "ams_lmr": self.DB_PATH_MARS,
            # Phase 1: World Bank Pink Sheet → cattle_climate.db
            "wb_pink_sheet": self.DB_PATH_CLIMATE,
            # Phase 1: IMF WEO 宏观 → cattle_global.db
            "imf_weo": self.DB_PATH_CATTLE_GLOBAL,
            # Phase 2: FAS GATS 贸易 → cattle_usa.db
            "fas_gats": self.DB_PATH_USA,
            # Phase 2: FAS PSD Wrapper → 实际写入 global_psd.db (由 GlobalPsdRepository 独立管理)
            # 此处 DB_PATHS 仅声明 source_name，collector 通过 GlobalPsdRepository 直接写入 global_psd.db
            "fas_psd": self.DB_PATH_GLOBAL_PSD,
            # Phase 3: 6 个新国家独立 DB
            "mexico": self.DB_PATH_MEXICO,
            "paraguay": self.DB_PATH_PARAGUAY,
            "japan_estat": self.DB_PATH_JAPAN,
            "korea": self.DB_PATH_KOREA,
            "uk": self.DB_PATH_UK,
        }

    # ━━━ 缓存 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    REDIS_URL: str = Field(default="", description="Redis/Valkey 连接 URL")
    CACHE_TTL: int = Field(default=300, ge=1, description="内存缓存 TTL（秒）")
    CACHE_MEMORY_SIZE: int = Field(default=200, ge=1, description="内存缓存最大条目数")
    CACHE_REDIS_TTL: int = Field(default=3600, ge=1, description="Redis 缓存 TTL（秒）")
    CACHE_KEY_PREFIX: str = Field(default="art:", description="缓存键前缀")
    CACHE_ENABLE: bool = Field(default=True, description="是否启用缓存")

    # ━━━ Cattle Global 采集配置 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    CATTLE_GLOBAL_FETCH_TIMEOUT: int = Field(
        default=600,
        ge=1,
        description="Cattle Global 单数据源采集超时（秒），BaseCollector._fetch_timeout 默认值",
    )
    CATTLE_GLOBAL_RATE_LIMIT: int = Field(
        default=5,
        ge=1,
        description="Cattle Global 全局并发采集限制（asyncio.Semaphore）",
    )

    def get_cache_config(self) -> dict[str, Any]:
        """生成 CacheManager 配置字典。

        当 REDIS_URL 为空时，仅使用内存 L1 缓存（向后兼容）。
        设置 REDIS_URL 后自动启用 Redis L2 缓存（进程间共享）。
        """
        cfg: dict[str, Any] = {
            "enable_cache": self.CACHE_ENABLE,
            "ttl": self.CACHE_TTL,
            "memory_cache_size": self.CACHE_MEMORY_SIZE,
            "key_prefix": self.CACHE_KEY_PREFIX,
        }
        if self.REDIS_URL:
            cfg["redis_url"] = self.REDIS_URL
            cfg["redis_ttl"] = self.CACHE_REDIS_TTL
        return {"cache": cfg}

    # ━━━ 量化告警调度器 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    ALERT_SCHEDULER_INTERVAL: int = Field(default=60, ge=1, description="告警调度间隔（秒）")

    # ━━━ 开发模式 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    DEV_USER_ID: str = Field(default="dev-user", description="开发环境默认用户 ID")
    ENABLE_MOCK_REALTIME: bool = Field(default=False, description="启用模拟实时数据")

    # ━━━ AI / 翻译 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    AI_CLASSIFIER_ENGINE: str = Field(default="", description="AI 分类引擎")
    AI_CLASSIFIER_ENABLED: bool = Field(default=False, description="启用 AI 分类")
    GEMINI_API_KEY: str = Field(default="")
    GROQ_API_KEY: str = Field(default="")
    SILICONFLOW_API_KEY: str = Field(default="")
    BAIDU_APP_ID: str = Field(default="")
    BAIDU_SECRET: str = Field(default="")
    TENCENT_SECRET_ID: str = Field(default="")
    TENCENT_SECRET_KEY: str = Field(default="")
    TRANSLATE_ENGINE: str = Field(default="baidu", description="翻译引擎: baidu | tencent | ...")

    # ━━━ AI Pipeline (LLM 驱动策略优化) ━━━━━━━━━━━━━━━━━━━━
    AI_PIPELINE_LLM_BASE_URL: str = Field(
        default="https://api.openai.com/v1",
        description="AI Pipeline LLM API base URL (OpenAI-compatible)",
    )
    AI_PIPELINE_LLM_API_KEY: str = Field(
        default="",
        description="AI Pipeline LLM API key",
    )
    AI_PIPELINE_LLM_MODEL: str = Field(
        default="gpt-4o",
        description="AI Pipeline LLM model name",
    )
    AI_PIPELINE_MAX_ROUNDS: int = Field(
        default=5,
        ge=1,
        le=20,
        description="AI Pipeline maximum optimization rounds",
    )
    AI_PIPELINE_EARLY_STOP_SCORE: float = Field(
        default=82.0,
        ge=0.0,
        le=100.0,
        description="AI Pipeline early stop score threshold",
    )

    # ━━━ 消息队列 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    RABBITMQ_URL: str = Field(
        default="amqp://guest:guest@localhost:5672/",
        description="RabbitMQ 连接 URL",
    )

    # ━━━ 线程执行器 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    API_EXECUTOR_WORKERS: int = Field(
        default=4,
        ge=1,
        description="API 路径线程池大小（鉴权/字典/配置类短任务）",
    )
    JOB_EXECUTOR_WORKERS: int = Field(
        default=16,
        ge=1,
        description="采集/批量 job 线程池大小",
    )

    # ━━━ SSRF 安全防护 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    SSRF_ALLOW_PRIVATE_IPS: str | None = Field(
        default=None,
        description='是否允许内网/回环地址："1"/"true"/"yes"/"on" 表示允许；None 表示按环境自动判定（非 production 允许）',
    )
    SSRF_ALLOWED_DOMAINS: str = Field(
        default="",
        description="SSRF 域名白名单（逗号分隔）；为空表示不限制公网域名",
    )

    # ━━━ 审计日志 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    AUDIT_LOG_DIR: str = Field(
        default="logs",
        description="审计日志目录（相对 backend 运行目录）",
    )

    # ━━━ 启动期严格模式开关 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    STRICT_BOOT: bool = Field(
        default=False,
        description="启动期严格模式：关键组件缺失时中止启动（而非仅记日志继续）",
    )
    EVENTBUS_STRICT: bool = Field(
        default=False,
        description="事件总线严格模式：必要订阅缺失时中止启动",
    )

    # ━━━ API Key 加密 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    LLM_KEY_ENCRYPTION_KEY: str = Field(
        default="",
        description="LLM API Key 加密主密钥（64 个十六进制字符，32 字节）",
    )

    # ━━━ SQLite 调优 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    SQLITE_PRAGMA_ENABLED: bool = Field(
        default=True,
        description="是否启用统一 SQLite baseline PRAGMA（busy_timeout/foreign_keys/cache_size）",
    )
    SQL_SLOW_QUERY_TRACE: bool = Field(
        default=False,
        description="是否启用慢查询追踪（输出到日志）",
    )
    SQLITE_INSTRUMENTATION_ENABLED: bool = Field(
        default=True,
        description="是否启用 SQLite 全局插桩（锁等待/慢查询/写事务耗时指标）",
    )

    # ━━━ 幂等性中间件 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    IDEMPOTENCY_ENFORCE: bool = Field(
        default=False,
        description="是否强制要求幂等性 Token（写接口必须携带 Idempotency-Key）",
    )

    # ━━━ 审计写入中间件 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    AUDIT_WRITE_MIDDLEWARE: bool = Field(
        default=True,
        description="是否启用审计写入中间件（默认启用，设为 false/0 关闭）",
    )

    # ━━━ 调度器 JobStore ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    SCHEDULER_JOBSTORE: str = Field(
        default="memory",
        description="调度器 jobstore 类型：memory（内存，默认） | sqlalchemy（持久化）",
    )

    # ━━━ 日志保留期清理 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    LOGS_RETENTION_ENABLED: bool = Field(
        default=True,
        description="是否启用 logs.db 保留期自动清理",
    )
    LOGS_RETENTION_DAYS: int | None = Field(
        default=None,
        description="日志保留天数（None 表示使用脚本默认值）",
    )
    LOGS_RETENTION_KEEP_BACKUPS: int | None = Field(
        default=None,
        description="日志备份保留份数（None 表示使用脚本默认值）",
    )

    # ━━━ 爬虫 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    INDUSTRY_NEWS_CRAWLER_PORT: int = Field(default=5000, gt=0, le=65535)

    # ━━━ 爬虫凭证（敏感配置，从环境变量读取）━━━━━━━━━━━━━
    # 牛小号
    NIUXIAOHAO_PHONE: str = Field(default="", description="牛小号爬虫登录手机号")
    NIUXIAOHAO_PASSWORD: str = Field(default="", description="牛小号爬虫登录密码")

    # 必孚（beeftochina）
    BEEFTOCHINA_RESOLVE_IP: str = Field(
        default="140.249.145.113",
        description="beeftochina 网站 DNS 强制解析 IP（解决 DNS 劫持问题）",
    )
    BEEF_TO_CHINA_USERNAME: str = Field(default="", description="必孚网站登录用户名")
    BEEF_TO_CHINA_PASSWORD: str = Field(default="", description="必孚网站登录密码")

    # 爬虫 SSL 校验
    CRAWLER_VERIFY_SSL: bool = Field(
        default=False,
        description="爬虫请求是否验证 SSL 证书（反爬场景可能需要关闭）",
    )

    # USDA FAS API
    USDA_FAS_API_KEY: str = Field(default="", description="USDA FAS API Key")

    # ━━━ SMTP / 邮件通知 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    SMTP_HOST: str = Field(default="smtp.qq.com", description="SMTP 服务器地址")
    SMTP_PORT: int = Field(default=587, gt=0, le=65535, description="SMTP 服务器端口")
    SMTP_USER: str = Field(default="", description="SMTP 登录用户名")
    SMTP_PASSWORD: str = Field(
        default="",
        validation_alias="SMTP_PASS",
        description="SMTP 登录密码（兼容 SMTP_PASS 环境变量）",
    )
    SMTP_FROM: str = Field(default="", description="SMTP 发件人地址（默认使用 SMTP_USER）")
    SMTP_USE_TLS: bool = Field(default=True, description="SMTP 是否使用 TLS")
    SMTP_USE_SSL: bool = Field(default=False, description="SMTP 是否使用 SSL")

    # ━━━ 通知渠道 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    WECHAT_WEBHOOK_URL: str = Field(default="", description="企业微信机器人 Webhook URL")
    SMS_API_URL: str = Field(default="", description="SMS 短信 API URL")

    # ━━━ Twilio ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    TWILIO_ACCOUNT_SID: str = Field(default="", description="Twilio Account SID")
    TWILIO_AUTH_TOKEN: str = Field(default="", description="Twilio Auth Token")
    TWILIO_FROM_NUMBER: str = Field(default="", description="Twilio 发信号码")

    # ━━━ 信号通知 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    SIGNAL_NOTIFY_TIMEOUT_SEC: float = Field(
        default=6.0,
        ge=1.0,
        description="信号通知请求超时时间（秒）",
    )
    SIGNAL_WEBHOOK_SIGNING_SECRET: str = Field(
        default="",
        description="信号 Webhook 签名密钥（用于验证请求来源）",
    )

    # ━━━ 工具方法 ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
    def get_db_path(self, filename: str) -> Path:
        """统一数据库路径获取（兼容 get_db_path 工具函数）。"""
        return self.DB_DIR / filename

    def ensure_db_dir(self) -> None:
        """确保所有数据库目录存在。"""
        self.DB_DIR_APP.mkdir(parents=True, exist_ok=True)
        self.DB_DIR_CRAWLER.mkdir(parents=True, exist_ok=True)
        self.DB_DIR_CATTLE_GLOBAL.mkdir(parents=True, exist_ok=True)


# ═══════════════════════════════════════════════════════════════════════════════
# 全局单例
# ═══════════════════════════════════════════════════════════════════════════════

settings = _Settings()
