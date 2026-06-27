import json
import logging
import os
import sqlite3
from abc import ABC, abstractmethod
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime
from functools import wraps
from typing import Any, Generic, TypeVar

import numpy as np
import pandas as pd

# ===== 项目根目录 =====
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ===== 类型别名 =====
DF = TypeVar("DF", bound=pd.DataFrame)
Numeric = int | float | np.number
DateType = str | datetime | pd.Timestamp

# ===== 日志配置 =====
# 使用标准日志配置，便于生产环境排查问题
# 日志级别可通过环境变量 LOG_LEVEL 控制，默认 WARNING 以减少噪音
import os as _os  # noqa: E402

_log_level_name = _os.getenv("LOG_LEVEL", "WARNING").upper()
_log_level = getattr(logging, _log_level_name, logging.WARNING)
logging.basicConfig(
    level=_log_level,
    format="%(asctime)s - %(module)s - %(funcName)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)
logger.setLevel(_log_level)


# ===== 数据类定义 =====
@dataclass
class InventoryConfig:
    """库存计算配置（从文件加载）"""

    db_path: str
    date_format: str
    rolling_window: int
    default_numeric_value: float
    chunk_size: int
    cache_maxsize: int
    log_level: str
    enable_sql_param: bool

    @classmethod
    def load_from_file(cls, file_path: str = None) -> "InventoryConfig":
        """从JSON配置文件加载配置"""
        if file_path is None:
            file_path = os.path.join(PROJECT_ROOT, "inventory_config.json")

        DEFAULT_CONFIG = {
            "db_path": os.path.join(PROJECT_ROOT, "库存管理.db"),
            "date_format": "%Y-%m-%d",
            "rolling_window": 30,
            "default_numeric_value": 0.0,
            "chunk_size": 10000,
            "cache_maxsize": 128,
            "log_level": "INFO",
            "enable_sql_param": True,
        }

        try:
            with open(file_path, encoding="utf-8") as f:
                config_dict = json.load(f)
            full_config = {**DEFAULT_CONFIG, **config_dict}
            # 处理相对路径：如果 db_path 是相对路径，转换为绝对路径
            if "db_path" in full_config and not os.path.isabs(full_config["db_path"]):
                full_config["db_path"] = os.path.join(PROJECT_ROOT, full_config["db_path"])
            return cls(**full_config)
        except FileNotFoundError:
            logger.warning(f"配置文件 {file_path} 未找到，使用默认配置")
            return cls(**DEFAULT_CONFIG)
        except json.JSONDecodeError as e:
            logger.error(f"配置文件解析失败: {e}，使用默认配置")
            return cls(**DEFAULT_CONFIG)


# ===== 初始化配置 =====
CONFIG = InventoryConfig.load_from_file()
logger.setLevel(logging.getLevelName(CONFIG.log_level))

# ===== 常量定义 =====
DB_PATH = CONFIG.db_path
# 操作类型常量
INBOUND_TYPE = "入库"
OUTBOUND_TYPE = "出库"


# ===== 数据类定义：增强可复用性 =====
@dataclass
class AgeRange:
    """库龄区间定义（增加序列化/反序列化）"""

    name: str
    min_days: int | None
    max_days: int | None

    def contains(self, days: int) -> bool:
        """判断天数是否在区间内（优化边界逻辑）"""
        if pd.isna(days):
            return False
        days_int = int(days)
        if self.min_days is None and self.max_days is not None:
            return days_int <= self.max_days
        elif self.min_days is not None and self.max_days is None:
            return days_int > self.min_days
        elif self.min_days is not None and self.max_days is not None:
            return self.min_days < days_int <= self.max_days  # 左开右闭
        return False

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AgeRange":
        """从字典创建"""
        return cls(name=data["name"], min_days=data.get("min_days"), max_days=data.get("max_days"))

    def to_dict(self) -> dict[str, Any]:
        """序列化为字典"""
        return asdict(self)


@dataclass
class FieldMapping:
    """字段映射配置（增强容错）"""

    en_to_cn: dict[str, str]
    cn_to_en: dict[str, str]

    @classmethod
    def from_dict(cls, mapping_dict: dict[str, str]) -> "FieldMapping":
        """从字典创建（去重+容错）"""
        en_to_cn = {k.strip(): v.strip() for k, v in mapping_dict.items() if k and v}
        cn_to_en = {v: k for k, v in en_to_cn.items()}
        return cls(en_to_cn=en_to_cn, cn_to_en=cn_to_en)

    def get_cn(self, en_key: str, default: str = "") -> str:
        """安全获取中文映射"""
        return self.en_to_cn.get(en_key.strip(), default)

    def get_en(self, cn_key: str, default: str = "") -> str:
        """安全获取英文映射"""
        return self.cn_to_en.get(cn_key.strip(), default)


# ===== 配置加载：从外部文件读取（首次加载）=====
def load_static_config() -> tuple[list[AgeRange], FieldMapping, dict[str, Any], list[str]]:
    """加载静态配置（仅从static_config.json读取，无内置默认值）"""
    # 配置文件路径
    static_config_path = os.path.join(PROJECT_ROOT, "static_config.json")

    # 读取并解析配置文件
    try:
        with open(static_config_path, encoding="utf-8") as f:
            static_config = json.load(f)

        # 转换配置为对应对象/结构
        age_ranges = [AgeRange.from_dict(item) for item in static_config["age_ranges"]]
        field_mapping = FieldMapping.from_dict(static_config["field_mapping"])
        field_correspondence = static_config["field_correspondence"]
        date_columns = static_config["date_columns"]

        return age_ranges, field_mapping, field_correspondence, date_columns

    except FileNotFoundError:
        logger.error(f"静态配置文件不存在：{static_config_path}")
        raise  # 无默认配置，直接抛异常（也可根据需求调整为返回空/终止程序）
    except json.JSONDecodeError:
        logger.error(f"静态配置文件格式错误：{static_config_path}")
        raise
    except KeyError as e:
        logger.error(f"静态配置文件缺少必要字段：{e}")
        raise


# 初始化静态配置
AGE_RANGES, FIELD_MAPPING, FIELD_CORRESPONDENCE, DATE_COLUMNS = load_static_config()


# ===== 装饰器：增强版 =====
def handle_errors(
    default_return: Any = None, log_error: bool = True, raise_critical: bool = True, error_level: int = logging.ERROR
) -> Callable:
    """
    增强版错误处理装饰器
    :param default_return: 非致命错误返回值
    :param log_error: 是否记录日志
    :param raise_critical: 致命错误是否抛出
    :param error_level: 日志级别
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            func_name = func.__name__
            try:
                return func(*args, **kwargs)
            except (sqlite3.Error, pd.errors.EmptyDataError) as e:
                if log_error:
                    logger.log(error_level, f"[{func_name}] 数据/数据库错误: {str(e)}")
                return default_return
            except (KeyError, ValueError, TypeError) as e:
                if log_error:
                    logger.log(error_level, f"[{func_name}] 数据校验错误: {str(e)}")
                return default_return
            except Exception as e:
                if log_error:
                    logger.critical(f"[{func_name}] 致命错误: {str(e)}", exc_info=True)
                if raise_critical:
                    raise
                return default_return

        return wrapper

    return decorator


def log_execution_time(
    log_level: int = logging.INFO, log_args: bool = False, log_result_size: bool = False
) -> Callable:
    """
    增强版执行时间日志装饰器
    :param log_level: 日志级别
    :param log_args: 是否记录入参
    :param log_result_size: 是否记录返回值大小（仅对DataFrame/列表生效）
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            start_time = datetime.now()
            if log_args:
                logger.debug(f"[{func.__name__}] 入参: args={args}, kwargs={kwargs}")

            result = func(*args, **kwargs)

            elapsed = (datetime.now() - start_time).total_seconds()
            log_msg = f"[{func.__name__}] 执行耗时: {elapsed:.2f}秒"

            # 记录返回值大小
            if log_result_size:
                if isinstance(result, pd.DataFrame):
                    log_msg += f", 返回数据行数: {len(result)}, 列数: {len(result.columns)}"
                elif isinstance(result, (list, tuple, dict)):
                    log_msg += f", 返回数据长度: {len(result)}"

            logger.log(log_level, log_msg)
            return result

        return wrapper

    return decorator


def cache_with_key(
    key_func: Callable = lambda *args, **kwargs: (args, frozenset(kwargs.items())), maxsize: int = CONFIG.cache_maxsize
) -> Callable:
    """
    基于key_func的缓存装饰器
    """

    def decorator(func: Callable) -> Callable:
        # 创建一个缓存字典
        cache_dict = {}

        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            # 生成缓存键
            cache_key = key_func(*args, **kwargs)

            # 检查缓存
            if cache_key in cache_dict:
                return cache_dict[cache_key]

            # 执行原函数
            result = func(*args, **kwargs)

            # 缓存结果（控制最大数量）
            if len(cache_dict) >= maxsize:
                # LRU淘汰策略（简单实现：删除第一个键）
                # 注意：这不是真正的LRU，但对于大多数情况够用
                oldest_key = next(iter(cache_dict.keys()))
                del cache_dict[oldest_key]

            cache_dict[cache_key] = result
            return result

        # 提供清空缓存的接口
        wrapper.clear_cache = lambda: cache_dict.clear()
        wrapper.cache_info = lambda: f"缓存大小: {len(cache_dict)}/{maxsize}"

        return wrapper

    return decorator


# ===== 工具函数：增强健壮性 =====
@contextmanager
def db_connection(db_path: str = CONFIG.db_path) -> sqlite3.Connection:
    """数据库连接上下文管理器（支持参数化查询+超时）"""
    conn = None
    try:
        conn = sqlite3.connect(
            db_path,
            timeout=30,  # 增加超时时间，避免锁表
            detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
        )
        # 启用WAL模式，提升并发性能
        conn.execute("PRAGMA journal_mode=WAL")
        yield conn
    except sqlite3.Error as e:
        logger.error(f"数据库连接失败: {str(e)}")
        raise
    finally:
        if conn:
            conn.close()


def ensure_datetime(
    date_input: DateType | None, default: pd.Timestamp | None = None, raise_on_error: bool = False
) -> pd.Timestamp:
    """
    增强版日期转换函数
    :param date_input: 日期输入
    :param default: 转换失败默认值
    :param raise_on_error: 是否抛出异常
    """
    if date_input is None:
        return default or pd.NaT

    try:
        ts = pd.to_datetime(date_input, format=CONFIG.date_format, errors="coerce")
        if pd.isna(ts) and raise_on_error:
            raise ValueError(f"日期格式错误: {date_input}, 期望格式: {CONFIG.date_format}")
        return ts if not pd.isna(ts) else (default or pd.NaT)
    except Exception as e:
        if raise_on_error:
            raise ValueError(f"日期转换失败: {date_input}, 错误: {str(e)}")  # noqa: B904
        logger.warning(f"日期转换失败: {date_input}, 使用默认值: {default}")
        return default or pd.NaT


def safe_numeric(
    value: Any,
    default: float = CONFIG.default_numeric_value,
    min_val: Numeric | None = None,
    max_val: Numeric | None = None,
) -> float:
    """
    增强版数值转换（增加范围限制）
    :param value: 输入值
    :param default: 默认值
    :param min_val: 最小值限制
    :param max_val: 最大值限制
    """
    if pd.isna(value):
        return default

    try:
        num = float(value)
        # 范围限制
        if min_val is not None:
            num = max(num, min_val)
        if max_val is not None:
            num = min(num, max_val)
        return num
    except (ValueError, TypeError):
        logger.debug(f"数值转换失败: {value}, 使用默认值: {default}")
        return default


def validate_required_columns(
    df: pd.DataFrame, required_cols: list[str], func_name: str, allow_missing: bool = False
) -> list[str]:
    """
    增强版列校验（支持部分缺失）
    :param df: 数据框
    :param required_cols: 必需列
    :param func_name: 函数名（日志用）
    :param allow_missing: 是否允许缺失
    :return: 缺失的列
    """
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols and not allow_missing:
        error_msg = f"[{func_name}] 缺失必需列: {missing_cols}"
        logger.error(error_msg)
        raise ValueError(error_msg)
    return missing_cols


# ===== 数据加载层：抽象基类+性能优化 =====
class BaseDataLoader(ABC):
    """数据加载抽象基类"""

    @abstractmethod
    @handle_errors(default_return=pd.DataFrame(), raise_critical=False)
    @log_execution_time(log_result_size=True)
    def load_data(self) -> pd.DataFrame:
        """加载数据核心方法"""
        pass

    @abstractmethod
    def preprocess_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """数据预处理"""
        pass


class InventoryDataLoader(BaseDataLoader):
    """库存数据加载器（优化缓存+参数化查询）"""

    def __init__(self, db_path: str = CONFIG.db_path, use_cache: bool = True):
        self.db_path = db_path
        self.use_cache = use_cache
        self._cached_data: pd.DataFrame | None = None

    @cache_with_key(
        # 缓存键：(db_path,)，仅基于 db_path 缓存
        key_func=lambda *args, **kwargs: (args[0].db_path,) if args else (),
        maxsize=CONFIG.cache_maxsize,
    )
    def _load_from_db(self) -> pd.DataFrame:
        """从数据库加载（带缓存，缓存键包含db_path）"""
        with db_connection(self.db_path) as conn:
            try:
                # 首先尝试检测表名
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = [row[0] for row in cursor.fetchall()]

                # 优先使用 '库存数据'，如果不存在则尝试其他可能的表名
                table_name = None
                possible_names = ["库存数据", "库存管理", "inventory_data", "inventory"]

                for name in possible_names:
                    if name in tables:
                        table_name = name
                        break

                if table_name is None:
                    if tables:
                        # 如果数据库中有表，使用第一个表
                        table_name = tables[0]
                        logger.warning(f"未找到预期的表名，使用数据库中的第一个表: {table_name}")
                    else:
                        logger.error(f"数据库中没有任何表。数据库路径: {self.db_path}")
                        return pd.DataFrame()

                query = f"SELECT * FROM `{table_name}`"
                df = pd.read_sql_query(query, conn, params={})
                logger.info(f"从数据库表 '{table_name}' 加载 {len(df)} 条库存数据")
                return df
            except sqlite3.OperationalError as e:
                logger.error(f"数据库查询失败: {str(e)}")
                return pd.DataFrame()
            except Exception as e:
                logger.error(f"加载数据库数据时发生错误: {str(e)}")
                return pd.DataFrame()

    def load_data(self) -> pd.DataFrame:
        """加载数据（缓存逻辑优化）"""
        if self._cached_data is None:
            self._cached_data = self._load_from_db()
            if not self._cached_data.empty:
                self._cached_data = self.preprocess_data(self._cached_data)
        return self._cached_data.copy()

    def preprocess_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """增强版数据预处理"""
        if df.empty:
            return df

        # 1. 列名映射（中文→英文）
        # 关键修复：反转映射方向，从 cn_to_en 获取
        rename_map = {}
        for col in df.columns:
            en_name = FIELD_MAPPING.get_en(col, None)
            if en_name:
                rename_map[col] = en_name

        if rename_map:
            df = df.rename(columns=rename_map, errors="ignore")
            logger.info(f"列名映射: {list(rename_map.items())[:5]}...")  # 只打印前5个

        # 2. 日期字段处理（支持中英文列名）
        date_columns_to_check = DATE_COLUMNS + ["入库日期", "出库日期", "靠港日期", "生产日期"]
        for col in date_columns_to_check:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors="coerce")

        # 3. 数值字段处理（增加范围限制）
        numeric_fields = [
            "inbound_quantity",
            "inbound_weight",
            "outbound_quantity",
            "outbound_weight",
            "total_rmb_value",
            "billing_weight",
        ]
        for field in numeric_fields:
            if field in df.columns:
                df[field] = pd.to_numeric(df[field], errors="coerce").clip(lower=0).fillna(CONFIG.default_numeric_value)
        # 4. 删除冗余列（容错）
        df = df.drop(columns=["记录ID"], errors="ignore")

        return df


# ===== 数据转换层：减少冗余 =====
class TransactionDataTransformer:
    """事务数据转换（抽离通用逻辑）"""

    def __init__(self, field_correspondence: dict[str, Any] = FIELD_CORRESPONDENCE):
        self.field_correspondence = field_correspondence

    def _get_transaction_config(self, transaction_type: str) -> dict[str, Any]:
        """获取事务类型配置（抽离重复逻辑）"""
        configs = {
            "inbound": {
                "exclude_cols": {"outbound_quantity", "outbound_weight", "outbound_date"},
                "rename_map": {
                    "inbound_date": "operation_date",
                    "inbound_quantity": "quantity",
                    "inbound_weight": "weight",
                },
                "type_label": "入库",
                "deduplicate": True,
                "dedup_cols": ["box_no"],
            },
            "outbound": {
                "exclude_cols": {"inbound_quantity", "inbound_weight", "inbound_date"},
                "rename_map": {
                    "outbound_date": "operation_date",
                    "outbound_quantity": "quantity",
                    "outbound_weight": "weight",
                },
                "type_label": "出库",
                "deduplicate": False,
                "dedup_cols": [],
            },
        }
        if transaction_type not in configs:
            raise ValueError(f"事务类型无效: {transaction_type}，仅支持 inbound/outbound")
        return configs[transaction_type]

    @handle_errors(default_return=pd.DataFrame())
    @log_execution_time(log_result_size=True)
    def create_transaction_df(self, df: pd.DataFrame, transaction_type: str) -> pd.DataFrame:
        """创建事务数据框（通用逻辑）"""
        config = self._get_transaction_config(transaction_type)

        # 定义维度列（不应该被排除）
        dimension_cols = ["customer", "port", "warehouse", "factory_no", "category"]

        # 1. 选择列（容错） - 排除配置列，但保留维度列
        cols_to_exclude = config["exclude_cols"] - set(dimension_cols)  # 减去维度列
        available_cols = [col for col in df.columns if col not in cols_to_exclude]

        transaction_df = df[available_cols].copy()

        # 2. 重命名（容错）
        rename_map = {k: v for k, v in config["rename_map"].items() if k in transaction_df.columns}
        transaction_df = transaction_df.rename(columns=rename_map, errors="ignore")

        # 3. 过滤无效日期（关键修复：排除 operation_date 为空的记录）
        if "operation_date" in transaction_df.columns:
            before_count = len(transaction_df)
            transaction_df = transaction_df[transaction_df["operation_date"].notna()].copy()
            after_count = len(transaction_df)
            if before_count > after_count:
                logger.info(f"{config['type_label']}数据过滤: 移除 {before_count - after_count} 条无效日期记录")

        # 4. 标记类型
        transaction_df["type"] = config["type_label"]

        # 5. 去重（仅入库）
        if config["deduplicate"]:
            # 使用维度列 + 唯一标识列进行去重
            dedup_cols = config["dedup_cols"] + [col for col in dimension_cols if col in transaction_df.columns]
            transaction_df = transaction_df.drop_duplicates(subset=dedup_cols, keep="first")

        return transaction_df

    def combine_transaction_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """合并入库/出库数据（新增保留维度列）"""
        inbound_df = self.create_transaction_df(df, "inbound")
        outbound_df = self.create_transaction_df(df, "outbound")
        combined_df = pd.concat([inbound_df, outbound_df], ignore_index=True)

        # 空值填充（容错：字段缺失时补零，避免 KeyError）
        if "quantity" not in combined_df.columns:
            combined_df["quantity"] = 0.0
        else:
            combined_df["quantity"] = combined_df["quantity"].fillna(0.0)

        if "weight" not in combined_df.columns:
            combined_df["weight"] = 0.0
        else:
            combined_df["weight"] = combined_df["weight"].fillna(0.0)

        # 金额字段空值填充（如果字段存在）
        if "total_rmb_value" in combined_df.columns:
            combined_df["total_rmb_value"] = combined_df["total_rmb_value"].fillna(0.0)
        else:
            # 如果字段不存在，创建一个全为0的列
            combined_df["total_rmb_value"] = 0.0

        return combined_df


# ===== 核心计算层：抽象+性能优化 =====
class BaseCalculator(ABC, Generic[DF]):
    """计算抽象基类"""

    def __init__(self, df: DF):
        self.df = df.copy()
        self._validate_input()
        self._prepare_data()

    @abstractmethod
    def _validate_input(self) -> None:
        """输入校验"""
        pass

    @abstractmethod
    def _prepare_data(self) -> None:
        """数据预处理"""
        pass


class InventoryCalculator(BaseCalculator[pd.DataFrame]):
    """库存计算器（优化逻辑+边界处理）"""

    def _validate_input(self) -> None:
        """输入校验"""
        if self.df.empty:
            logger.warning("库存计算器输入数据为空")
            return
        required_cols = ["operation_date", "type"]
        validate_required_columns(self.df, required_cols, "InventoryCalculator", allow_missing=True)

    def _prepare_data(self) -> None:
        """数据预处理（优化排序）"""
        if "operation_date" in self.df.columns:
            self.df["operation_date"] = self.df["operation_date"].apply(ensure_datetime)
            # 按日期+类型排序，提升分组效率
            self.df = self.df.sort_values(["operation_date", "type"]).reset_index(drop=True)

    def calculate_daily_stats(self, target_field: str) -> pd.DataFrame:
        """计算每日统计（优化分组逻辑）"""
        if self.df.empty:
            return pd.DataFrame()

        # 容错：目标字段不存在则创建
        if target_field not in self.df.columns:
            self.df[target_field] = CONFIG.default_numeric_value
            logger.warning(f"目标字段 {target_field} 不存在，填充默认值 {CONFIG.default_numeric_value}")

        # 分组统计（优化unstack逻辑）
        daily_stats = (
            self.df.groupby(["operation_date", "type"])[target_field].sum().unstack(level="type", fill_value=0.0)
        )

        # 统一列名（容错）
        daily_stats["daily_inbound"] = daily_stats.get(INBOUND_TYPE, 0.0)
        daily_stats["daily_outbound"] = daily_stats.get(OUTBOUND_TYPE, 0.0)
        daily_stats["daily_net_inventory"] = daily_stats["daily_inbound"] - daily_stats["daily_outbound"]

        return daily_stats

    def fill_missing_dates(
        self, daily_stats: pd.DataFrame, start_date: DateType | None = None, end_date: DateType | None = None
    ) -> pd.DataFrame:
        """填充缺失日期（优化边界校验）"""
        if daily_stats.empty:
            return pd.DataFrame()

        # 1. 基础日期范围
        min_date = daily_stats.index.min()
        max_date = daily_stats.index.max()
        if pd.isna(min_date) or pd.isna(max_date):
            logger.warning("日期索引无效，无法填充缺失日期")
            return daily_stats

        # 2. 校验起始/结束日期
        start_date = ensure_datetime(start_date, default=min_date)
        end_date = ensure_datetime(end_date, default=max_date)

        # 容错：起始日期 > 结束日期
        if start_date > end_date:
            logger.warning(f"起始日期 {start_date} 大于结束日期 {end_date}，交换日期")
            start_date, end_date = end_date, start_date

        # 3. 生成完整日期范围（优化内存）
        date_range = pd.date_range(start=start_date, end=end_date, freq="D")
        daily_stats = daily_stats.reindex(date_range, fill_value=0.0)

        # 4. 前向填充（仅数值列）
        numeric_cols = ["daily_inbound", "daily_outbound", "daily_net_inventory"]
        for col in numeric_cols:
            if col in daily_stats.columns:
                daily_stats[col] = daily_stats[col].ffill().fillna(0.0)

        return daily_stats


# ===== 高层API：简化调用+统一接口 =====
@log_execution_time(log_result_size=True)
@handle_errors(default_return=pd.DataFrame(), raise_critical=False)
def get_inventory_summary(
    combined_df: pd.DataFrame,
    target_field: str = "weight",
    start_date: DateType | None = None,
    end_date: DateType | None = None,
    initial_inventory: float = 0.0,
    group_by_columns: str | list[str] | None = None,
) -> pd.DataFrame:
    # ========== 1. 参数标准化与验证 ==========
    # 使用新变量，避免修改参数
    if group_by_columns is None:
        group_by_list = []
    elif isinstance(group_by_columns, str):
        group_by_list = [group_by_columns.strip()] if group_by_columns.strip() else []
    else:
        group_by_list = [col.strip() for col in group_by_columns if isinstance(col, str) and col.strip()]

    # 过滤掉不存在的列（统一使用 valid_group_columns）
    valid_group_columns = [col for col in group_by_list if col in combined_df.columns]
    missing_cols = [col for col in group_by_list if col not in combined_df.columns]

    if missing_cols:
        logger.warning(f"分组列 {missing_cols} 不存在于数据中，将被忽略")

    # 基础字段校验
    required_cols = ["operation_date", "type"]
    missing_required_cols = [col for col in required_cols if col not in combined_df.columns]
    if missing_required_cols:
        logger.warning(f"缺失关键字段 {missing_required_cols}，返回空结果")
        return pd.DataFrame()

    # 如果 target_field 不存在，创建一个全为0的列
    if target_field not in combined_df.columns:
        logger.warning(f"目标字段 {target_field} 不存在于数据中，创建全为0的列")
        combined_df[target_field] = 0.0

    # ========== 2. 数据预处理 ==========
    try:
        combined_df = combined_df.copy()
        combined_df["operation_date"] = pd.to_datetime(combined_df["operation_date"])
    except Exception as e:
        logger.error(f"日期转换失败: {e}")
        return pd.DataFrame()

    if combined_df["operation_date"].isna().all():
        logger.warning("operation_date 全为空，返回空结果")
        return pd.DataFrame()

    # 处理分组列空值（使用 valid_group_columns）
    for col in valid_group_columns:
        combined_df[col] = combined_df[col].fillna("未知").astype(str).str.strip()

    # ========== 3. 核心逻辑：基于完整数据的累计计算 ==========
    # 创建布尔筛选器
    inbound_mask = combined_df["type"] == INBOUND_TYPE
    outbound_mask = combined_df["type"] == OUTBOUND_TYPE

    # 关键点1：基于完整数据计算，不先筛选日期
    if valid_group_columns:
        # 多维度分组
        group_keys = ["operation_date"] + valid_group_columns

        inbound_grouped = combined_df[inbound_mask].groupby(group_keys)[target_field].sum().rename("daily_inbound")

        outbound_grouped = combined_df[outbound_mask].groupby(group_keys)[target_field].sum().rename("daily_outbound")

        # 合并
        full_daily_stats = pd.merge(
            inbound_grouped.reset_index(), outbound_grouped.reset_index(), on=group_keys, how="outer"
        ).fillna(0.0)

    else:
        # 无分组
        inbound_grouped = (
            combined_df[inbound_mask].groupby("operation_date")[target_field].sum().rename("daily_inbound")
        )

        outbound_grouped = (
            combined_df[outbound_mask].groupby("operation_date")[target_field].sum().rename("daily_outbound")
        )

        full_daily_stats = pd.concat([inbound_grouped, outbound_grouped], axis=1, join="outer")
        full_daily_stats = full_daily_stats.fillna(0).reset_index()

    # 关键点2：计算每日净库存
    full_daily_stats["daily_net_inventory"] = full_daily_stats["daily_inbound"] - full_daily_stats["daily_outbound"]

    # 关键点3：计算从数据起始日开始的完整累计
    if valid_group_columns:
        # 按分组计算从第一天开始的累计
        full_daily_stats["full_history_cumulative"] = full_daily_stats.groupby(valid_group_columns)[
            "daily_net_inventory"
        ].cumsum()
    else:
        full_daily_stats["full_history_cumulative"] = full_daily_stats["daily_net_inventory"].cumsum()

    # 关键点4：计算实际库存（基于完整历史累计）
    full_daily_stats["actual_net_inventory"] = initial_inventory + full_daily_stats["full_history_cumulative"]

    # ========== 4. 日期筛选 ==========
    start_date = pd.to_datetime(start_date) if start_date is not None else full_daily_stats["operation_date"].min()
    end_date = pd.to_datetime(end_date) if end_date is not None else full_daily_stats["operation_date"].max()

    if start_date > end_date:
        start_date, end_date = end_date, start_date

    date_mask = (full_daily_stats["operation_date"] >= start_date) & (full_daily_stats["operation_date"] <= end_date)
    selected_stats = full_daily_stats[date_mask].copy()

    # ========== 5. 填充缺失日期 ==========
    if valid_group_columns and not selected_stats.empty:
        # 生成显示范围内的完整日期序列
        all_dates = pd.date_range(start=start_date, end=end_date, freq="D")
        date_df = pd.DataFrame({"operation_date": all_dates})

        # 获取选定范围内的分组组合
        unique_groups = selected_stats[valid_group_columns].drop_duplicates().reset_index(drop=True)

        if not unique_groups.empty:
            # 创建笛卡尔积
            date_df["_key"] = 1
            unique_groups["_key"] = 1

            complete_df = pd.merge(date_df, unique_groups, on="_key").drop("_key", axis=1)

            # 合并数据
            selected_stats = pd.merge(
                complete_df, selected_stats, on=["operation_date"] + valid_group_columns, how="left"
            )

            # 前向填充数值列
            numeric_cols = [
                "daily_inbound",
                "daily_outbound",
                "daily_net_inventory",
                "full_history_cumulative",
                "actual_net_inventory",
            ]
            for col in numeric_cols:
                if col in selected_stats.columns:
                    selected_stats[col] = selected_stats.groupby(valid_group_columns)[col].ffill().fillna(0.0)

    # 填充数值列后的处理：仅填充NaN值，不替换合法的0值
    # 同时添加数据质量标记
    if "actual_net_inventory" in selected_stats.columns:
        # 标记数据质量：actual（真实数据）、filled（填充数据）
        selected_stats["data_quality"] = "actual"
        filled_mask = selected_stats["actual_net_inventory"].isna()
        selected_stats.loc[filled_mask, "data_quality"] = "filled"

        # 只填充NaN值，保留合法的0值（库存为0是正常状态）
        selected_stats["actual_net_inventory"] = selected_stats["actual_net_inventory"].fillna(initial_inventory)

    # ========== 6. 计算显示范围内的累计值 ==========
    if valid_group_columns:
        selected_stats["display_cumulative"] = selected_stats.groupby(valid_group_columns)[
            "daily_net_inventory"
        ].cumsum()
    else:
        selected_stats["display_cumulative"] = selected_stats["daily_net_inventory"].cumsum()

    # ========== 7. 数据格式化 ==========
    # 删除中间计算字段（history_cumulative 和 period_cumulative 未被使用）
    selected_stats = selected_stats.drop(columns=["full_history_cumulative", "display_cumulative"], errors="ignore")

    # 数值精度
    numeric_cols = ["daily_inbound", "daily_outbound", "daily_net_inventory", "actual_net_inventory"]
    for col in numeric_cols:
        if col in selected_stats.columns:
            selected_stats[col] = selected_stats[col].round(4)

    # 日期格式化
    selected_stats["operation_date"] = selected_stats["operation_date"].dt.strftime(CONFIG.date_format)

    # 确定最终列顺序（只保留实际使用的字段，包含数据质量标记）
    base_columns = ["operation_date"] + valid_group_columns
    value_columns = ["daily_inbound", "daily_outbound", "daily_net_inventory", "actual_net_inventory", "data_quality"]

    final_columns = [col for col in (base_columns + value_columns) if col in selected_stats.columns]

    return selected_stats[final_columns].reset_index(drop=True)


"""[WARN]注意：若未选择完整时段，则“当日库存”的统计时段将与其他指标不一致。"""


class TurnoverCalculator(BaseCalculator[pd.DataFrame]):
    """周转天数计算器（支持分组维度+向量化+内存优化）"""

    def __init__(
        self,
        df: pd.DataFrame,
        rolling_window: int = CONFIG.rolling_window,
        group_by_columns: str | list[str] | None = None,  # 改为字符串或列表
    ):
        self.rolling_window = max(1, rolling_window)

        # 统一处理逻辑
        if group_by_columns is None:
            self.group_by_columns = []
        elif isinstance(group_by_columns, str):
            self.group_by_columns = [group_by_columns.strip()] if group_by_columns.strip() else []
        else:
            self.group_by_columns = [col.strip() for col in group_by_columns if isinstance(col, str) and col.strip()]

        # 提前过滤无效分组列
        self.valid_group_columns = [col for col in self.group_by_columns if col in df.columns]

        super().__init__(df)

    def _validate_input(self) -> None:
        required_cols = ["operation_date", "actual_net_inventory", "daily_outbound"]
        if self.valid_group_columns:
            required_cols.extend(self.valid_group_columns)
        validate_required_columns(self.df, required_cols, "TurnoverCalculator")

    def _prepare_data(self) -> None:
        # 修改为 self.valid_group_columns
        for col in self.valid_group_columns:
            self.df[col] = self.df[col].fillna("未知").astype(str).str.strip()

        if self.valid_group_columns:
            sort_cols = self.valid_group_columns + ["operation_date"]
            self.df.sort_values(sort_cols, inplace=True, ignore_index=True)

    def calculate_metrics(self) -> pd.DataFrame:
        keep_cols = self.valid_group_columns + ["operation_date", "actual_net_inventory", "daily_outbound"]
        result_df = self.df[keep_cols].copy()

        # 修改分组逻辑
        groupers = [pd.Grouper(key=col) for col in self.valid_group_columns] if self.valid_group_columns else []

        # 构建滚动对象：抽离公共参数，减少重复代码
        # closed="right" 表示包含当前日期，这对周转天数计算更合理
        roll_kwargs = {"window": self.rolling_window, "closed": "right", "min_periods": 1}

        if groupers:
            gb_outbound = result_df.groupby(groupers)["daily_outbound"]
            gb_inventory = result_df.groupby(groupers)["actual_net_inventory"]
        else:
            gb_outbound = result_df["daily_outbound"]
            gb_inventory = result_df["actual_net_inventory"]

        roll_outbound = gb_outbound.rolling(**roll_kwargs)
        roll_inventory = gb_inventory.rolling(**roll_kwargs)

        # 优化3：滚动计算后统一处理索引（避免多次reset_index）
        # 先计算所有滚动指标，再批量重置索引
        roll_results = pd.DataFrame(
            {
                "滚动出库总量": roll_outbound.sum().fillna(0.0),
                "滚动天数": roll_outbound.count().fillna(0).astype(int),
                "滚动库存总和": roll_inventory.sum().fillna(0.0),
            }
        ).reset_index(drop=True)

        # 合并滚动结果到主DF（避免逐列赋值的内存碎片）
        result_df = pd.concat([result_df, roll_results], axis=1)

        # 优化4：向量化计算派生指标（掩码复用，减少重复计算）
        mask_valid = (result_df["滚动天数"] > 0) & (result_df["滚动出库总量"] > 1e-6)

        # 批量计算派生指标（减少np.where调用次数）
        result_df["日均出库"] = np.where(mask_valid, result_df["滚动出库总量"] / result_df["滚动天数"], 0.0)
        result_df["滚动平均库存"] = np.where(mask_valid, result_df["滚动库存总和"] / result_df["滚动天数"], 0.0)

        # 优化5：周转天数计算（只保留平均库存法，删除当日库存法）
        result_df["库存周转天数_平均库存"] = np.where(
            mask_valid, result_df["滚动平均库存"] / result_df["日均出库"], 0.0
        )
        # 数值清洗：一次性处理无穷大+四舍五入
        result_df["库存周转天数_平均库存"] = result_df["库存周转天数_平均库存"].replace([np.inf, -np.inf], 0.0).round(2)

        # 优化6：清理所有中间变量（这些字段只用于计算，不应返回）
        # 删除：滚动平均库存、滚动出库总量、滚动库存总和、滚动天数、日均出库
        intermediate_cols = ["滚动平均库存", "滚动出库总量", "滚动库存总和", "滚动天数", "日均出库"]
        result_df.drop(columns=intermediate_cols, inplace=True, errors="ignore")

        if not result_df.empty and "operation_date" in result_df.columns:
            # 先统一转换为datetime，再提取范围
            result_df["operation_date"] = pd.to_datetime(result_df["operation_date"], errors="coerce")
            start_date = result_df["operation_date"].min()
            end_date = result_df["operation_date"].max()
            if not (pd.isna(start_date) or pd.isna(end_date)):
                all_dates = pd.date_range(start=start_date, end=end_date, freq="D")
                # 关键：根据原数据最终格式，决定生成datetime还是字符串
                date_df = pd.DataFrame({"operation_date": all_dates})
                # 确保合并时类型一致
                result_df_merge = result_df.copy()
                result_df_merge["operation_date"] = pd.to_datetime(result_df_merge["operation_date"])

                # 3. 分组场景补全
                if self.valid_group_columns:
                    unique_groups = result_df[self.valid_group_columns].drop_duplicates()
                    if not unique_groups.empty:
                        date_df["_key"] = 1
                        unique_groups["_key"] = 1
                        complete_df = pd.merge(date_df, unique_groups, on="_key").drop("_key", axis=1)
                        result_df = pd.merge(
                            complete_df, result_df, on=["operation_date"] + self.valid_group_columns, how="left"
                        )
                        # 关键修复：周转天数是时间相关指标，应该随时间增长
                        # 1. 先填充基础数据字段
                        base_cols = ["actual_net_inventory", "daily_outbound"]
                        for col in base_cols:
                            if col in result_df.columns:
                                result_df[col] = result_df.groupby(self.valid_group_columns)[col].ffill().fillna(0.0)

                        # 2. 周转天数特殊处理：前向填充（保持上一个有效值）
                        # 注意：周转天数是比率指标，不应该随时间线性增长
                        # 业务含义：如果没有新的出库，周转天数保持不变（库存周转速度不变）
                        # 同时添加数据质量标记
                        if "库存周转天数_平均库存" in result_df.columns:
                            result_df["turnover_data_quality"] = "actual"

                            for _group_vals, group_df in result_df.groupby(self.valid_group_columns):
                                group_df = group_df.sort_values("operation_date").reset_index(drop=True)

                                for idx, row in group_df.iterrows():
                                    if pd.notna(row["库存周转天数_平均库存"]) and row["库存周转天数_平均库存"] > 0:
                                        # 有实际数据
                                        result_df.loc[group_df.index[idx], "turnover_data_quality"] = "actual"
                                    elif pd.isna(row["库存周转天数_平均库存"]) or row["库存周转天数_平均库存"] == 0:
                                        # 无数据时，标记为填充值（前向填充会自动处理）
                                        result_df.loc[group_df.index[idx], "turnover_data_quality"] = "filled"

                                # 前向填充周转天数（保持上一个有效值）
                                result_df.loc[group_df.index, "库存周转天数_平均库存"] = (
                                    result_df.loc[group_df.index, "库存周转天数_平均库存"]
                                    .replace(0, np.nan)
                                    .ffill()
                                    .fillna(0.0)
                                )
                else:
                    # 无分组场景
                    result_df = pd.merge(date_df, result_df, on="operation_date", how="left")

                    # 先填充基础数据
                    base_cols = ["actual_net_inventory", "daily_outbound"]
                    for col in base_cols:
                        if col in result_df.columns:
                            result_df[col] = result_df[col].ffill().fillna(0.0)

                    # 周转天数特殊处理：前向填充（保持上一个有效值）
                    # 注意：周转天数是比率指标，不应该随时间线性增长
                    # 同时添加数据质量标记
                    if "库存周转天数_平均库存" in result_df.columns:
                        result_df = result_df.sort_values("operation_date").reset_index(drop=True)
                        result_df["turnover_data_quality"] = "actual"

                        for idx, row in result_df.iterrows():
                            if pd.notna(row["库存周转天数_平均库存"]) and row["库存周转天数_平均库存"] > 0:
                                result_df.loc[idx, "turnover_data_quality"] = "actual"
                            else:
                                result_df.loc[idx, "turnover_data_quality"] = "filled"

                        # 前向填充周转天数
                        result_df["库存周转天数_平均库存"] = (
                            result_df["库存周转天数_平均库存"].replace(0, np.nan).ffill().fillna(0.0)
                        )

        return result_df


class ComparisonCalculator:
    """环比/同比计算器（优化版：向量化计算）"""

    @staticmethod
    def calculate_wow(df: pd.DataFrame, value_col: str, date_col: str = "日期") -> pd.DataFrame:
        """
        计算环比（Week on Week）- 向量化优化版

        参数：
        - df: 包含日期和数值列的DataFrame
        - value_col: 数值列名
        - date_col: 日期列名

        返回：
        - 添加了 wow_value, wow_quality 列的DataFrame
        """
        result_df = df.copy()
        result_df[date_col] = pd.to_datetime(result_df[date_col], errors="coerce")
        result_df = result_df.sort_values(date_col).reset_index(drop=True)

        # 向量化计算：创建7天前的日期列
        result_df["target_date"] = result_df[date_col] - pd.Timedelta(days=7)

        # 使用 merge_asof 进行近似匹配（容忍±3天）
        result_df_prev = result_df[[date_col, value_col]].copy()
        result_df_prev = result_df_prev.rename(columns={date_col: "prev_date", value_col: "prev_value"})

        # merge_asof 需要排序
        result_df_prev = result_df_prev.sort_values("prev_date")
        result_df = result_df.sort_values("target_date")

        # 使用 merge_asof 进行时间匹配（容忍3天）
        merged = pd.merge_asof(
            result_df,
            result_df_prev,
            left_on="target_date",
            right_on="prev_date",
            direction="nearest",
            tolerance=pd.Timedelta(days=3),
        )

        # 计算环比
        merged["wow_value"] = 0.0
        valid_mask = (merged["prev_value"].notna()) & (merged["prev_value"] > 0)
        merged.loc[valid_mask, "wow_value"] = (
            (merged.loc[valid_mask, value_col] - merged.loc[valid_mask, "prev_value"])
            / merged.loc[valid_mask, "prev_value"]
            * 100
        )

        # 计算质量标签
        merged["date_diff"] = (merged["prev_date"] - merged["target_date"]).abs()
        merged["wow_quality"] = "无数据"
        merged.loc[merged["date_diff"].notna() & (merged["date_diff"] == pd.Timedelta(days=0)), "wow_quality"] = "精确"
        merged.loc[
            merged["date_diff"].notna()
            & (merged["date_diff"] <= pd.Timedelta(days=1))
            & (merged["date_diff"] > pd.Timedelta(days=0)),
            "wow_quality",
        ] = "良好"
        merged.loc[merged["date_diff"].notna() & (merged["date_diff"] > pd.Timedelta(days=1)), "wow_quality"] = "近似"

        # 清理临时列
        result_df = merged.drop(columns=["target_date", "prev_date", "prev_value", "date_diff"], errors="ignore")
        result_df = result_df.sort_values(date_col).reset_index(drop=True)

        return result_df

    @staticmethod
    def calculate_yoy(df: pd.DataFrame, value_col: str, date_col: str = "日期") -> pd.DataFrame:
        """
        计算同比（Year on Year）- 向量化优化版

        参数：
        - df: 包含日期和数值列的DataFrame
        - value_col: 数值列名
        - date_col: 日期列名

        返回：
        - 添加了 yoy_value, yoy_quality 列的DataFrame
        """
        result_df = df.copy()
        result_df[date_col] = pd.to_datetime(result_df[date_col], errors="coerce")
        result_df = result_df.sort_values(date_col).reset_index(drop=True)

        # 向量化计算：创建1年前的日期列
        result_df["target_date"] = result_df[date_col] - pd.DateOffset(years=1)

        # 使用 merge_asof 进行近似匹配（容忍±7天）
        result_df_prev = result_df[[date_col, value_col]].copy()
        result_df_prev = result_df_prev.rename(columns={date_col: "prev_date", value_col: "prev_value"})

        # merge_asof 需要排序
        result_df_prev = result_df_prev.sort_values("prev_date")
        result_df = result_df.sort_values("target_date")

        # 使用 merge_asof 进行时间匹配（容忍7天）
        merged = pd.merge_asof(
            result_df,
            result_df_prev,
            left_on="target_date",
            right_on="prev_date",
            direction="nearest",
            tolerance=pd.Timedelta(days=7),
        )

        # 计算同比
        merged["yoy_value"] = 0.0
        valid_mask = (merged["prev_value"].notna()) & (merged["prev_value"] > 0)
        merged.loc[valid_mask, "yoy_value"] = (
            (merged.loc[valid_mask, value_col] - merged.loc[valid_mask, "prev_value"])
            / merged.loc[valid_mask, "prev_value"]
            * 100
        )

        # 计算质量标签
        merged["date_diff"] = (merged["prev_date"] - merged["target_date"]).abs()
        merged["yoy_quality"] = "无数据"
        merged.loc[merged["date_diff"].notna() & (merged["date_diff"] <= pd.Timedelta(days=3)), "yoy_quality"] = "精确"
        merged.loc[
            merged["date_diff"].notna()
            & (merged["date_diff"] > pd.Timedelta(days=3))
            & (merged["date_diff"] <= pd.Timedelta(days=7)),
            "yoy_quality",
        ] = "良好"
        merged.loc[merged["date_diff"].notna() & (merged["date_diff"] > pd.Timedelta(days=7)), "yoy_quality"] = "近似"

        # 清理临时列
        result_df = merged.drop(columns=["target_date", "prev_date", "prev_value", "date_diff"], errors="ignore")
        result_df = result_df.sort_values(date_col).reset_index(drop=True)

        return result_df


"""计算存货周转天数"""


@log_execution_time(log_result_size=True)
@handle_errors(default_return=pd.DataFrame())
def calculate_turnover(
    combined_df: pd.DataFrame,
    target_field: str = "weight",
    rolling_window: int = CONFIG.rolling_window,
    start_date: DateType | None = None,
    end_date: DateType | None = None,
    initial_inventory: float = 0.0,
    group_by_columns: str | list[str] | None = None,  # 统一名称
) -> pd.DataFrame:
    """
    完整流程：计算库存汇总 → 计算周转天数

    关键修复：
    1. 删除"库存周转天数_当日库存"指标（业务上不合理）
    2. 只保留"库存周转天数_平均库存"（标准算法）
    3. 周转天数在日期补全后重新计算，不前向填充
    """

    # 1. 空数据检查
    if combined_df.empty:
        logger.warning("输入的原始交易数据为空")
        return pd.DataFrame()

    # 2. 计算库存汇总
    inventory_summary_df = get_inventory_summary(
        combined_df=combined_df,
        target_field=target_field,
        start_date=start_date,
        end_date=end_date,
        initial_inventory=initial_inventory,
        group_by_columns=group_by_columns,
    )

    if inventory_summary_df.empty:
        logger.warning("库存汇总结果为空")
        return pd.DataFrame()

    # 3. 验证分组列（需要根据类型处理）
    if group_by_columns:
        if isinstance(group_by_columns, str):
            # 单列情况
            if group_by_columns not in inventory_summary_df.columns:
                logger.warning(f"分组列 {group_by_columns} 不在库存汇总结果中，按无维度计算")
                group_by_columns = None
        else:
            # 多列情况，检查每个列是否存在
            missing_cols = [col for col in group_by_columns if col not in inventory_summary_df.columns]
            if missing_cols:
                logger.warning(f"分组列 {missing_cols} 不在库存汇总结果中，按无维度计算")
                group_by_columns = None

    # 4. 初始化周转计算器
    # TurnoverCalculator 期望的是列表类型，所以需要转换
    if group_by_columns:
        if isinstance(group_by_columns, str):
            group_by_list = [group_by_columns]
        else:
            group_by_list = group_by_columns
    else:
        group_by_list = None

    calculator = TurnoverCalculator(inventory_summary_df, rolling_window, group_by_columns=group_by_list)

    # 5. 计算周转指标
    df = calculator.calculate_metrics()

    if df.empty:
        logger.warning("周转指标计算结果为空")
        return pd.DataFrame()

    # ========== 格式化部分（结合你的优化） ==========

    # 定义常量（提高可维护性）
    # 注意：只保留最终需要的字段，中间变量不返回
    VALUE_COLUMNS = ["operation_date", "actual_net_inventory", "库存周转天数_平均库存"]

    NUMERIC_COLUMNS = ["当日库存", "库存周转天数_平均库存"]

    # 构建保留列列表（需要处理分组列）
    keep_columns = VALUE_COLUMNS.copy()

    # 添加分组列到前面（修正逻辑）
    if group_by_columns:
        if isinstance(group_by_columns, str):
            # 单列情况
            if group_by_columns in df.columns:
                keep_columns.insert(0, group_by_columns)
        else:
            # 多列情况，添加所有存在的列
            for col in group_by_columns:
                if col in df.columns:
                    keep_columns.insert(0, col)

    # 筛选存在的列
    existing_columns = [col for col in keep_columns if col in df.columns]
    result_df = df[existing_columns].copy()

    # ========== 仅新增这几行：补全用户指定的日期范围（终极修复版） ==========
    if start_date and end_date and not result_df.empty:
        # 第一步：强制将原数据的operation_date转为datetime（核心修复）
        result_df["operation_date"] = pd.to_datetime(result_df["operation_date"], errors="coerce")

        # 转换日期格式
        start_dt = pd.to_datetime(start_date)
        end_dt = pd.to_datetime(end_date)
        # 生成完整日期（datetime类型，和原数据统一）
        all_dates = pd.date_range(start=start_dt, end=end_dt, freq="D")
        date_df = pd.DataFrame({"operation_date": all_dates})

        # 分组列处理
        group_list = (
            [group_by_columns] if isinstance(group_by_columns, str) else group_by_columns if group_by_columns else []
        )
        group_list = [col for col in group_list if col in result_df.columns]

        # 补全日期
        if group_list:
            unique_groups = result_df[group_list].drop_duplicates()
            if not unique_groups.empty:
                date_df["_key"] = 1
                unique_groups["_key"] = 1
                complete_df = pd.merge(date_df, unique_groups, on="_key").drop("_key", axis=1)
                # 合并（此时两边都是datetime类型，无冲突）
                result_df = pd.merge(complete_df, result_df, on=["operation_date"] + group_list, how="left")
                # 向前填充
                numeric_cols = [col for col in NUMERIC_COLUMNS if col in result_df.columns]
                for col in numeric_cols:
                    result_df[col] = result_df.groupby(group_list)[col].ffill().fillna(0.0)
            else:
                # 无分组数据时直接合并
                result_df = pd.merge(date_df, result_df, on="operation_date", how="left").ffill().fillna(0.0)
        else:
            result_df = pd.merge(date_df, result_df, on="operation_date", how="left").ffill().fillna(0.0)

        # 第二步：填充完成后，转回字符串格式（匹配原输出）
        result_df["operation_date"] = result_df["operation_date"].dt.strftime(CONFIG.date_format)

    # 日期格式化（保留 operation_date 列，不删除）
    if "operation_date" in result_df.columns:
        result_df["operation_date"] = pd.to_datetime(result_df["operation_date"], errors="coerce").dt.strftime(
            CONFIG.date_format
        )  # 使用配置

    # 列重命名
    if "actual_net_inventory" in result_df.columns:
        result_df = result_df.rename(columns={"actual_net_inventory": "当日库存"})

    # 数值舍入
    numeric_cols_to_round = [col for col in NUMERIC_COLUMNS if col in result_df.columns]
    if numeric_cols_to_round:
        result_df[numeric_cols_to_round] = result_df[numeric_cols_to_round].round(2)

    # 确定最终列顺序
    base_order = ["operation_date"]

    # 添加分组列（修正逻辑）
    if group_by_columns:
        if isinstance(group_by_columns, str):
            if group_by_columns in result_df.columns:
                base_order.append(group_by_columns)
        else:
            for col in group_by_columns:
                if col in result_df.columns:
                    base_order.append(col)

    base_order.extend(["库存周转天数_平均库存", "当日库存"])

    # 筛选实际存在的列
    final_columns = [col for col in base_order if col in result_df.columns]

    return result_df[final_columns].reset_index(drop=True)


class InventoryAgeCalculator:
    """基于实际净库存的库龄计算器"""

    def __init__(
        self,
        combined_df: pd.DataFrame,
        target_field: str = "weight",
        initial_inventory: float = 0.0,
        include_same_day: bool = False,
        group_by_columns: str | list[str] | None = None,  # 统一名称
    ):
        self.combined_df = combined_df
        self.target_field = target_field
        self.initial_inventory = initial_inventory
        self.include_same_day = include_same_day
        self.group_by_columns = self._validate_group_columns(group_by_columns)  # 修改方法名

    def _validate_group_columns(self, group_by_columns):
        """验证分组列"""
        if group_by_columns is None:
            return []
        elif isinstance(group_by_columns, str):
            group_by_columns = [group_by_columns]

        valid_cols = [col for col in group_by_columns if col in self.combined_df.columns]
        return valid_cols

    def get_daily_inventory(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        获取每日库存统计
        """
        inventory_df = get_inventory_summary(
            combined_df=self.combined_df,
            target_field=self.target_field,
            start_date=start_date,
            end_date=end_date,
            initial_inventory=self.initial_inventory,
            group_by_columns=self.group_by_columns,  # 使用 group_by_columns
        )

        if inventory_df.empty:
            logger.warning("库存统计数据为空")
            return pd.DataFrame()

        # 格式化日期列
        inventory_df["operation_date"] = pd.to_datetime(inventory_df["operation_date"])
        return inventory_df

    def get_daily_inbound_summary(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        获取每日入库汇总（用于计算库龄权重）
        """
        df = self.combined_df.copy()
        df["operation_date"] = pd.to_datetime(df["operation_date"])

        # 筛选入库记录
        inbound_df = df[df["type"] == INBOUND_TYPE].copy()
        if inbound_df.empty:
            return pd.DataFrame()

        # 按日期和分组汇总
        group_keys = ["operation_date"] + self.group_by_columns if self.group_by_columns else ["operation_date"]

        inbound_summary = inbound_df.groupby(group_keys)[self.target_field].sum().reset_index()
        inbound_summary = inbound_summary.rename(
            columns={"operation_date": "operation_date", self.target_field: "daily_inbound_weight"}
        )

        # 筛选日期范围
        start_date = pd.to_datetime(start_date)
        end_date = pd.to_datetime(end_date)
        date_mask = (inbound_summary["operation_date"] >= start_date) & (inbound_summary["operation_date"] <= end_date)
        inbound_summary = inbound_summary[date_mask]

        if not inbound_summary.empty:
            # 调用已有的 _fill_missing_dates 方法
            inbound_summary = self._fill_missing_dates(
                df=inbound_summary, start_date=start_date, end_date=end_date, fill_columns=["daily_inbound_weight"]
            )
        else:
            # 空数据时生成完整日期骨架
            all_dates = pd.date_range(start=start_date, end=end_date, freq="D")
            inbound_summary = pd.DataFrame(
                {
                    "operation_date": all_dates.strftime(CONFIG.date_format)  # 转为字符串
                }
            )
            if self.group_by_columns:
                unique_groups = self.combined_df[self.group_by_columns].drop_duplicates()
                if unique_groups.empty:
                    unique_groups = pd.DataFrame({col: ["未知"] for col in self.group_by_columns})
                inbound_summary["_key"] = 1
                unique_groups["_key"] = 1
                inbound_summary = pd.merge(inbound_summary, unique_groups, on="_key").drop("_key", axis=1)
            inbound_summary["daily_inbound_weight"] = 0.0
        return inbound_summary

    def get_box_age_details(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        获取箱号库龄明细
        """
        df = self.combined_df.copy()

        # 提取入库记录
        inbound_df = df[df["type"] == INBOUND_TYPE].copy()
        if inbound_df.empty:
            logger.warning(f"get_box_age_details: 没有入库记录，日期范围: {start_date} 到 {end_date}")
            return pd.DataFrame()

        inbound_df["operation_date"] = pd.to_datetime(inbound_df["operation_date"])
        inbound_df = inbound_df.rename(columns={"operation_date": "inbound_date"})

        # 提取出库记录
        outbound_df = df[df["type"] == OUTBOUND_TYPE].copy()
        if not outbound_df.empty:
            outbound_df["operation_date"] = pd.to_datetime(outbound_df["operation_date"])
            outbound_df = outbound_df.rename(columns={"operation_date": "outbound_date"})
            outbound_df = outbound_df[["box_no", "outbound_date"]].copy()

        # 合并出入库
        box_info = inbound_df[["box_no", "inbound_date", self.target_field] + self.group_by_columns].copy()

        if not outbound_df.empty:
            box_info = pd.merge(box_info, outbound_df, on="box_no", how="left")

        # 生成每日库龄明细
        start_date_dt = pd.to_datetime(start_date)
        end_date_dt = pd.to_datetime(end_date)

        # ── Batch 6: 优化 Pandas 向量化计算 (消除 iterrows 和 while 循环) ──
        # 1. 计算每个箱子的在库起始和结束日期
        box_info["in_stock_start"] = box_info["inbound_date"].clip(lower=start_date_dt)
        if "outbound_date" in box_info.columns:
            box_info["in_stock_end"] = box_info["outbound_date"].fillna(end_date_dt).clip(upper=end_date_dt)
        else:
            box_info["in_stock_end"] = end_date_dt

        # 过滤掉无效记录（起始日期 > 结束日期）
        valid_boxes = box_info[box_info["in_stock_start"] <= box_info["in_stock_end"]].copy()
        skipped_count = len(box_info) - len(valid_boxes)

        if valid_boxes.empty:
            logger.warning(
                f"get_box_age_details: 日期范围 {start_date} 到 {end_date} 内没有箱号在库记录。"
                f"总入库记录数: {len(box_info)}, 跳过记录数: {skipped_count}, "
                f"入库日期范围: {inbound_df['inbound_date'].min()} 到 {inbound_df['inbound_date'].max()}"
            )
            # ... (保留原有的空数据返回逻辑)
            all_dates = pd.date_range(start=start_date, end=end_date, freq="D")
            empty_df = pd.DataFrame({"operation_date": all_dates.strftime(CONFIG.date_format)})
            if self.group_by_columns:
                unique_groups = self.combined_df[self.group_by_columns].drop_duplicates()
                if unique_groups.empty:
                    unique_groups = pd.DataFrame({col: ["未知"] for col in self.group_by_columns})
                empty_df["_key"] = 1
                unique_groups["_key"] = 1
                empty_df = pd.merge(empty_df, unique_groups, on="_key").drop("_key", axis=1)
            empty_df["box_no"] = "未知"
            empty_df["age_days"] = 0
            empty_df["inbound_weight"] = 0.0
            empty_df["inbound_date"] = pd.NaT
            return empty_df

        # 2. 向量化展开日期 (使用 Index.repeat)
        # 计算每个箱子需要展开的天数
        valid_boxes["days_in_stock"] = (valid_boxes["in_stock_end"] - valid_boxes["in_stock_start"]).dt.days + 1

        # 重复行
        expanded_boxes = valid_boxes.loc[valid_boxes.index.repeat(valid_boxes["days_in_stock"])].reset_index(drop=True)

        # 3. 计算每一行的 operation_date
        # 使用 groupby.cumcount() 生成每天的偏移量
        expanded_boxes["day_offset"] = expanded_boxes.groupby(level=0).cumcount()
        expanded_boxes["operation_date"] = expanded_boxes["in_stock_start"] + pd.to_timedelta(
            expanded_boxes["day_offset"], unit="D"
        )

        # 4. 计算库龄
        expanded_boxes["age_days"] = (expanded_boxes["operation_date"] - expanded_boxes["inbound_date"]).dt.days
        if self.include_same_day:
            expanded_boxes.loc[expanded_boxes["age_days"] == 0, "age_days"] = 1

        # 5. 整理输出列
        rename_dict = {self.target_field: "inbound_weight"}
        expanded_boxes = expanded_boxes.rename(columns=rename_dict)

        keep_cols = ["operation_date", "box_no", "age_days", "inbound_weight", "inbound_date"]
        if self.group_by_columns:
            keep_cols.extend(self.group_by_columns)

        box_age_df = expanded_boxes[keep_cols].copy()

        # ========== 仅新增这几行：补全缺失日期 ==========
        box_age_df = self._fill_missing_dates(
            df=box_age_df, start_date=start_date, end_date=end_date, fill_columns=["age_days", "inbound_weight"]
        )
        # 向前填充inbound_date
        if "inbound_date" in box_age_df.columns and self.group_by_columns:
            box_age_df["inbound_date"] = box_age_df.groupby(self.group_by_columns + ["box_no"])["inbound_date"].ffill()
        elif "inbound_date" in box_age_df.columns:
            box_age_df["inbound_date"] = box_age_df.groupby(["box_no"])["inbound_date"].ffill()

        return box_age_df

    def calculate_weighted_age(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        基于实际库存的加权平均库龄计算（修复版：按箱号追踪实际库存）

        核心改进：
        1. 不再按比例分配库存（错误假设）
        2. 按箱号追踪实际剩余库存（入库 - 出库）
        3. 使用箱号实际剩余库存作为权重
        """
        logger.info(f"计算加权平均库龄: {start_date} 到 {end_date}")

        # 1. 获取基础数据
        inventory_df = self.get_daily_inventory(start_date, end_date)

        if inventory_df.empty:
            logger.warning("库存统计数据为空，返回空结果")
            return self._create_empty_result(start_date, end_date)

        # 2. 按箱号计算实际剩余库存
        df = self.combined_df.copy()
        df["operation_date"] = pd.to_datetime(df["operation_date"])

        # 提取入库记录
        inbound_df = df[df["type"] == INBOUND_TYPE][
            ["box_no", "operation_date", self.target_field] + self.group_by_columns
        ].copy()
        inbound_df = inbound_df.rename(columns={"operation_date": "inbound_date", self.target_field: "inbound_weight"})

        # 提取出库记录（关键修复：按箱号 + 分组列汇总）
        if self.group_by_columns:
            # 有分组维度时，按箱号 + 分组列汇总出库
            outbound_df = df[df["type"] == OUTBOUND_TYPE][
                ["box_no"] + self.group_by_columns + [self.target_field]
            ].copy()
            outbound_df = outbound_df.groupby(["box_no"] + self.group_by_columns)[self.target_field].sum().reset_index()
            merge_keys = ["box_no"] + self.group_by_columns
        else:
            # 无分组维度时，只按箱号汇总
            outbound_df = df[df["type"] == OUTBOUND_TYPE][["box_no", self.target_field]].copy()
            outbound_df = outbound_df.groupby("box_no")[self.target_field].sum().reset_index()
            merge_keys = ["box_no"]

        outbound_df = outbound_df.rename(columns={self.target_field: "outbound_weight"})

        # 合并计算每个箱号的剩余库存（使用正确的合并键）
        box_inventory = pd.merge(inbound_df, outbound_df, on=merge_keys, how="left")
        box_inventory["outbound_weight"] = box_inventory["outbound_weight"].fillna(0.0)
        box_inventory["remaining_weight"] = (box_inventory["inbound_weight"] - box_inventory["outbound_weight"]).clip(
            lower=0
        )

        # 过滤掉已经完全出库的箱号
        box_inventory = box_inventory[box_inventory["remaining_weight"] > 0].copy()

        if box_inventory.empty:
            logger.warning("没有在库箱号，返回空结果")
            return self._create_empty_result(start_date, end_date)

        # 3. 生成每日库龄明细（使用实际剩余库存作为权重）
        start_date_dt = pd.to_datetime(start_date)
        end_date_dt = pd.to_datetime(end_date)

        # ── Batch 6: 优化 Pandas 向量化计算 (消除 iterrows 和 while 循环) ──
        # 1. 计算每个箱子的在库起始日期
        box_inventory["in_stock_start"] = box_inventory["inbound_date"].clip(lower=start_date_dt)

        # 过滤掉无效记录（起始日期 > 结束日期）
        valid_boxes = box_inventory[box_inventory["in_stock_start"] <= end_date_dt].copy()

        if valid_boxes.empty:
            logger.warning("没有生成库龄明细记录")
            return self._create_empty_result(start_date, end_date)

        # 2. 向量化展开日期 (使用 Index.repeat)
        # 计算每个箱子需要展开的天数
        valid_boxes["days_in_stock"] = (end_date_dt - valid_boxes["in_stock_start"]).dt.days + 1

        # 重复行
        expanded_boxes = valid_boxes.loc[valid_boxes.index.repeat(valid_boxes["days_in_stock"])].reset_index(drop=True)

        # 3. 计算每一行的 operation_date
        expanded_boxes["day_offset"] = expanded_boxes.groupby(level=0).cumcount()
        expanded_boxes["operation_date"] = expanded_boxes["in_stock_start"] + pd.to_timedelta(
            expanded_boxes["day_offset"], unit="D"
        )

        # 4. 计算库龄
        expanded_boxes["age_days"] = (expanded_boxes["operation_date"] - expanded_boxes["inbound_date"]).dt.days
        if self.include_same_day:
            expanded_boxes.loc[expanded_boxes["age_days"] == 0, "age_days"] = 1

        # 5. 整理输出列
        expanded_boxes = expanded_boxes.rename(columns={"remaining_weight": "box_weight"})

        keep_cols = ["operation_date", "box_no", "age_days", "box_weight"]
        if self.group_by_columns:
            keep_cols.extend(self.group_by_columns)

        box_age_df = expanded_boxes[keep_cols].copy()

        # 4. 计算加权平均库龄
        group_keys = ["operation_date"] + self.group_by_columns if self.group_by_columns else ["operation_date"]

        # 计算加权和
        box_age_df["weighted_age"] = box_age_df["age_days"] * box_age_df["box_weight"]

        if self.group_by_columns:
            weighted_sum = box_age_df.groupby(group_keys)["weighted_age"].sum().reset_index(name="weighted_sum")
            total_weight = box_age_df.groupby(group_keys)["box_weight"].sum().reset_index(name="total_weight")

            result = pd.merge(weighted_sum, total_weight, on=group_keys)
            result["加权平均库龄"] = (result["weighted_sum"] / result["total_weight"]).fillna(0.0).round(2)
            result = result[group_keys + ["加权平均库龄"]]
        else:
            weighted_sum = box_age_df.groupby("operation_date")["weighted_age"].sum()
            total_weight = box_age_df.groupby("operation_date")["box_weight"].sum()

            weighted_age = (weighted_sum / total_weight).fillna(0.0).round(2)
            result = weighted_age.reset_index(name="加权平均库龄")

        # 5. 填充缺失日期（库龄应该随时间增长，所以需要特殊处理）
        result = self._fill_missing_dates_for_age(result, start_date, end_date)

        # 6. 格式化输出
        result["operation_date"] = result["operation_date"].dt.strftime(CONFIG.date_format)

        # 7. 添加净库存信息
        merge_on = group_keys
        if "actual_net_inventory" in inventory_df.columns:
            inventory_display = inventory_df[merge_on + ["actual_net_inventory"]].copy()
            inventory_display["operation_date"] = inventory_display["operation_date"].dt.strftime(CONFIG.date_format)

            result = pd.merge(result, inventory_display, on=merge_on, how="left")
            result["当日实际净库存"] = result["actual_net_inventory"].fillna(self.initial_inventory).round(2)
            result = result.drop(columns=["actual_net_inventory"], errors="ignore")
        else:
            result["当日实际净库存"] = self.initial_inventory

        return result.reset_index(drop=True)

    def calculate_age_range_inventory(self, start_date: str, end_date: str) -> pd.DataFrame:
        """
        基于实际库存的库龄区间库存计算（修复版：按箱号追踪实际库存）
        """
        logger.info(f"计算库龄区间库存: {start_date} 到 {end_date}")

        # 1. 获取基础数据
        inventory_df = self.get_daily_inventory(start_date, end_date)

        if inventory_df.empty:
            logger.warning("库存统计数据为空，返回空结果")
            return self._create_empty_age_range_result(start_date, end_date)

        # 2. 按箱号计算实际剩余库存（与 calculate_weighted_age 相同逻辑）
        df = self.combined_df.copy()
        df["operation_date"] = pd.to_datetime(df["operation_date"])

        # 提取入库记录
        inbound_df = df[df["type"] == INBOUND_TYPE][
            ["box_no", "operation_date", self.target_field] + self.group_by_columns
        ].copy()
        inbound_df = inbound_df.rename(columns={"operation_date": "inbound_date", self.target_field: "inbound_weight"})

        # 提取出库记录（关键修复：按箱号 + 分组列汇总）
        if self.group_by_columns:
            # 有分组维度时，按箱号 + 分组列汇总出库
            outbound_df = df[df["type"] == OUTBOUND_TYPE][
                ["box_no"] + self.group_by_columns + [self.target_field]
            ].copy()
            outbound_df = outbound_df.groupby(["box_no"] + self.group_by_columns)[self.target_field].sum().reset_index()
            merge_keys = ["box_no"] + self.group_by_columns
        else:
            # 无分组维度时，只按箱号汇总
            outbound_df = df[df["type"] == OUTBOUND_TYPE][["box_no", self.target_field]].copy()
            outbound_df = outbound_df.groupby("box_no")[self.target_field].sum().reset_index()
            merge_keys = ["box_no"]

        outbound_df = outbound_df.rename(columns={self.target_field: "outbound_weight"})

        # 合并计算每个箱号的剩余库存（使用正确的合并键）
        box_inventory = pd.merge(inbound_df, outbound_df, on=merge_keys, how="left")
        box_inventory["outbound_weight"] = box_inventory["outbound_weight"].fillna(0.0)
        box_inventory["remaining_weight"] = (box_inventory["inbound_weight"] - box_inventory["outbound_weight"]).clip(
            lower=0
        )

        # 过滤掉已经完全出库的箱号
        box_inventory = box_inventory[box_inventory["remaining_weight"] > 0].copy()

        if box_inventory.empty:
            logger.warning("没有在库箱号，返回空结果")
            return self._create_empty_age_range_result(start_date, end_date)

        # 3. 生成每日库龄明细
        start_date_dt = pd.to_datetime(start_date)
        end_date_dt = pd.to_datetime(end_date)

        records = []
        for _, row in box_inventory.iterrows():
            current_date = max(row["inbound_date"], start_date_dt)

            while current_date <= end_date_dt:
                age_days = (current_date - row["inbound_date"]).days
                if self.include_same_day and age_days == 0:
                    age_days = 1

                record = {
                    "operation_date": current_date,
                    "box_no": row["box_no"],
                    "age_days": age_days,
                    "box_weight": row["remaining_weight"],
                }

                if self.group_by_columns:
                    for col in self.group_by_columns:
                        record[col] = row[col]

                records.append(record)
                current_date += pd.Timedelta(days=1)

        if not records:
            logger.warning("没有生成库龄明细记录")
            return self._create_empty_age_range_result(start_date, end_date)

        box_age_df = pd.DataFrame(records)

        # 4. 分类库龄区间
        def classify_age(age_days):
            for age_range in AGE_RANGES:
                if age_range.contains(age_days):
                    return age_range.name
            return "未知"

        box_age_df["age_bucket"] = box_age_df["age_days"].apply(classify_age)

        # 5. 按库龄区间汇总
        group_keys = ["operation_date"] + self.group_by_columns if self.group_by_columns else ["operation_date"]

        if self.group_by_columns:
            bucket_keys = group_keys + ["age_bucket"]
            bucket_summary = box_age_df.groupby(bucket_keys, observed=True)["box_weight"].sum().reset_index()

            pivot = bucket_summary.pivot_table(
                index=group_keys, columns="age_bucket", values="box_weight", fill_value=0.0
            ).reset_index()
        else:
            bucket_summary = (
                box_age_df.groupby(["operation_date", "age_bucket"], observed=True)["box_weight"].sum().reset_index()
            )

            pivot = bucket_summary.pivot_table(
                index="operation_date", columns="age_bucket", values="box_weight", fill_value=0.0
            ).reset_index()

        # 6. 确保所有库龄区间都有列
        all_buckets = [r.name for r in AGE_RANGES]
        for bucket in all_buckets:
            if bucket not in pivot.columns:
                pivot[bucket] = 0.0

        # 7. 计算总计
        pivot["库存_总计"] = pivot[all_buckets].sum(axis=1)

        # 8. 重命名列
        result = pivot.copy()
        for bucket in all_buckets:
            if bucket in result.columns:
                result[f"库存_{bucket}"] = result[bucket].round(2)
                result = result.drop(columns=[bucket], errors="ignore")

        # 9. 填充缺失日期（库龄区间也应该随时间变化）
        fill_columns = [f"库存_{b}" for b in all_buckets] + ["库存_总计"]
        result = self._fill_missing_dates(result, start_date, end_date, fill_columns=fill_columns)

        # 10. 格式化输出
        result["operation_date"] = result["operation_date"].dt.strftime(CONFIG.date_format)

        # 11. 添加净库存
        merge_on = group_keys
        if "actual_net_inventory" in inventory_df.columns:
            inventory_display = inventory_df[merge_on + ["actual_net_inventory"]].copy()
            inventory_display["operation_date"] = inventory_display["operation_date"].dt.strftime(CONFIG.date_format)

            result = pd.merge(result, inventory_display, on=merge_on, how="left")
            result["当日实际净库存"] = result["actual_net_inventory"].fillna(self.initial_inventory).round(2)
            result = result.drop(columns=["actual_net_inventory"], errors="ignore")
        else:
            result["当日实际净库存"] = self.initial_inventory

        # 12. 整理列顺序
        final_cols = ["operation_date"]
        if self.group_by_columns:
            final_cols.extend(self.group_by_columns)
        final_cols.extend([f"库存_{b}" for b in all_buckets])
        final_cols.extend(["库存_总计", "当日实际净库存"])

        return result[final_cols].reset_index(drop=True)

    def _create_empty_result(self, start_date: str, end_date: str) -> pd.DataFrame:
        """创建空结果"""
        result = self._create_base_result_df(start_date, end_date)
        result["加权平均库龄"] = 0.0
        result["当日实际净库存"] = self.initial_inventory
        result["operation_date"] = result["operation_date"].dt.strftime(CONFIG.date_format)

        # 重命名为中文
        rename_map = {"operation_date": "日期"}
        result = result.rename(columns={k: v for k, v in rename_map.items() if k in result.columns})
        return result

    def _create_empty_age_range_result(self, start_date: str, end_date: str) -> pd.DataFrame:
        """创建空库龄区间结果"""
        result = self._create_base_result_df(start_date, end_date)
        for r in AGE_RANGES:
            result[f"库存_{r.name}"] = 0.0
        result["库存_总计"] = 0.0
        result["当日实际净库存"] = self.initial_inventory
        result["operation_date"] = result["operation_date"].dt.strftime(CONFIG.date_format)

        # 重命名为中文
        rename_map = {"operation_date": "日期"}
        result = result.rename(columns={k: v for k, v in rename_map.items() if k in result.columns})
        return result

    def _create_base_result_df(self, start_date: str, end_date: str) -> pd.DataFrame:
        """创建 operation_date × 分组 的基础骨架 DataFrame"""

        all_dates = pd.date_range(start=pd.to_datetime(start_date), end=pd.to_datetime(end_date), freq="D")

        # 无分组：只返回日期
        if not self.group_by_columns:
            return pd.DataFrame({"operation_date": all_dates})

        # 提取唯一分组组合
        unique_groups = self.combined_df[self.group_by_columns].drop_duplicates().reset_index(drop=True)

        if unique_groups.empty:
            return pd.DataFrame({"operation_date": all_dates})

        # 构造 MultiIndex
        index = pd.MultiIndex.from_product(
            [all_dates, unique_groups.itertuples(index=False, name=None)],
            names=["operation_date"] + self.group_by_columns,
        )

        # 直接从 index 构造 DataFrame（不依赖任何 df）
        base_df = index.to_frame(index=False)

        return base_df

    def _fill_missing_dates(self, df, start_date, end_date, fill_columns=None):
        """填充缺失日期（普通指标：前向填充）"""
        if df.empty:
            return df

        all_dates = pd.date_range(start=start_date, end=end_date, freq="D")

        if self.group_by_columns:
            unique_groups = df[self.group_by_columns].drop_duplicates().reset_index(drop=True)
            if not unique_groups.empty:
                date_df = pd.DataFrame({"operation_date": all_dates})
                date_df["_key"] = 1
                unique_groups["_key"] = 1
                complete_df = pd.merge(date_df, unique_groups, on="_key").drop(columns="_key")

                result = pd.merge(complete_df, df, on=["operation_date"] + self.group_by_columns, how="left")

                if fill_columns:
                    for col in fill_columns:
                        if col in result.columns:
                            result[col] = result.groupby(self.group_by_columns)[col].ffill().fillna(0.0)
                return result

        date_df = pd.DataFrame({"operation_date": all_dates})
        result = pd.merge(date_df, df, on="operation_date", how="left").fillna(0.0)
        return result

    def _fill_missing_dates_for_age(self, df, start_date, end_date):
        """
        填充缺失日期（库龄专用：随时间增长）

        关键逻辑：
        - 如果某天没有数据，库龄应该在上一天的基础上 +1
        - 而不是简单的前向填充（那样库龄不会增长）

        业务含义：
        - 库存不动的情况下，每过一天，库龄就增加1天
        - 这符合"库龄 = 当前日期 - 入库日期"的定义
        """
        if df.empty:
            return df

        all_dates = pd.date_range(start=start_date, end=end_date, freq="D")

        if self.group_by_columns:
            unique_groups = df[self.group_by_columns].drop_duplicates().reset_index(drop=True)
            if not unique_groups.empty:
                date_df = pd.DataFrame({"operation_date": all_dates})
                date_df["_key"] = 1
                unique_groups["_key"] = 1
                complete_df = pd.merge(date_df, unique_groups, on="_key").drop(columns="_key")

                result = pd.merge(complete_df, df, on=["operation_date"] + self.group_by_columns, how="left")

                # 库龄特殊处理：计算日期差异，累加到库龄上
                # 同时添加数据质量标记
                if "加权平均库龄" in result.columns:
                    result["age_data_quality"] = "actual"

                    for _group_vals, group_df in result.groupby(self.group_by_columns):
                        group_df = group_df.sort_values("operation_date").reset_index(drop=True)

                        last_valid_age = None
                        last_valid_date = None

                        for idx, row in group_df.iterrows():
                            if pd.notna(row["加权平均库龄"]) and row["加权平均库龄"] > 0:
                                # 有实际计算的库龄数据
                                last_valid_age = row["加权平均库龄"]
                                last_valid_date = row["operation_date"]
                                result.loc[group_df.index[idx], "age_data_quality"] = "actual"
                            elif last_valid_age is not None and last_valid_date is not None:
                                # 无数据时，库龄随时间增长（标记为计算值）
                                days_diff = (row["operation_date"] - last_valid_date).days
                                result.loc[group_df.index[idx], "加权平均库龄"] = last_valid_age + days_diff
                                result.loc[group_df.index[idx], "age_data_quality"] = "calculated"
                            else:
                                # 没有历史数据，保持为0
                                result.loc[group_df.index[idx], "加权平均库龄"] = 0.0
                                result.loc[group_df.index[idx], "age_data_quality"] = "missing"

                return result
        else:
            date_df = pd.DataFrame({"operation_date": all_dates})
            result = pd.merge(date_df, df, on="operation_date", how="left")

            # 库龄特殊处理
            # 同时添加数据质量标记
            if "加权平均库龄" in result.columns:
                result = result.sort_values("operation_date").reset_index(drop=True)
                result["age_data_quality"] = "actual"

                last_valid_age = None
                last_valid_date = None

                for idx, row in result.iterrows():
                    if pd.notna(row["加权平均库龄"]) and row["加权平均库龄"] > 0:
                        # 有实际计算的库龄数据
                        last_valid_age = row["加权平均库龄"]
                        last_valid_date = row["operation_date"]
                        result.loc[idx, "age_data_quality"] = "actual"
                    elif last_valid_age is not None and last_valid_date is not None:
                        # 无数据时，库龄随时间增长（标记为计算值）
                        days_diff = (row["operation_date"] - last_valid_date).days
                        result.loc[idx, "加权平均库龄"] = last_valid_age + days_diff
                        result.loc[idx, "age_data_quality"] = "calculated"
                    else:
                        # 没有历史数据，保持为0
                        result.loc[idx, "加权平均库龄"] = 0.0
                        result.loc[idx, "age_data_quality"] = "missing"

            return result


# 对外接口（参数名统一为 group_by_col）
@log_execution_time(log_result_size=True)
@handle_errors(default_return=pd.DataFrame(), raise_critical=False)
def calculate_weighted_inventory_age(
    combined_df: pd.DataFrame,
    start_date: str,
    end_date: str,
    target_field: str = "weight",
    initial_inventory: float = 0.0,
    group_by_columns: str | list[str] | None = None,
) -> pd.DataFrame:
    """
    基于实际库存的加权平均库龄计算（新版本）
    """
    calculator = InventoryAgeCalculator(
        combined_df=combined_df,
        target_field=target_field,
        initial_inventory=initial_inventory,
        include_same_day=False,
        group_by_columns=group_by_columns,
    )
    return calculator.calculate_weighted_age(start_date, end_date)


@log_execution_time(log_result_size=True)
@handle_errors(default_return=pd.DataFrame(), raise_critical=False)
def calculate_inventory_by_age_ranges(
    combined_df: pd.DataFrame,
    start_date: str,
    end_date: str,
    target_field: str = "weight",
    include_same_day: bool = False,
    initial_inventory: float = 0.0,
    group_by_columns: str | list[str] | None = None,
) -> pd.DataFrame:
    """
    基于实际库存的库龄区间库存计算（新版本）
    """
    calculator = InventoryAgeCalculator(
        combined_df=combined_df,
        target_field=target_field,
        initial_inventory=initial_inventory,
        include_same_day=include_same_day,
        group_by_columns=group_by_columns,
    )
    return calculator.calculate_age_range_inventory(start_date, end_date)


def convert_to_dict(data: Any, orient: str = "records", date_format: str = "%Y-%m-%d") -> dict | list[dict]:
    """
    通用字典转换函数，支持多类型数据转换

    参数说明：
    - data: 待转换数据（支持DataFrame、数据类实例、列表、元组、基础类型等）
    - orient: DataFrame转换方向（records/list/dict，默认records）
    - date_format: 日期格式化字符串（默认%Y-%m-%d）

    返回值：
    - 转换后的字典/字典列表（保持原数据结构）
    """
    # 处理空值
    if data is None:
        return {}

    # 处理 pandas NA 类型（修复：避免对非数值类型调用 pd.isna）
    try:
        if pd.isna(data):
            return {}
    except (TypeError, ValueError):
        pass

    # 处理DataFrame（核心场景）
    if isinstance(data, pd.DataFrame):
        # 先清理数据：替换NaN/NaT，格式化日期
        df = data.copy()

        # 格式化日期列
        for col in df.columns:
            if pd.api.types.is_datetime64_any_dtype(df[col]):
                df[col] = df[col].dt.strftime(date_format).fillna("")

        # 替换数值型空值为0，其他空值为空字符串
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        df[numeric_cols] = df[numeric_cols].fillna(0.0)
        df = df.fillna("")

        # 按指定方向转换
        if orient == "records":
            return df.to_dict(orient="records")
        elif orient == "list":
            return df.to_dict(orient="list")
        elif orient == "dict":
            return df.to_dict(orient="dict")
        else:
            raise ValueError(f"不支持的orient类型: {orient}，可选值：records/list/dict")

    # 处理数据类实例（如AgeRange、FieldMapping等）
    try:
        # 检测是否为dataclass实例
        if hasattr(data, "__dataclass_fields__"):
            return asdict(data)
    except Exception as _exc:
        logger.exception("Suppressed error in inventory_data_computation")
        pass

    # 处理列表/元组（递归转换）
    if isinstance(data, (list, tuple)):
        return [convert_to_dict(item, orient=orient, date_format=date_format) for item in data]

    # 处理numpy数值类型（转换为Python原生类型）
    if isinstance(data, np.generic):
        return data.item()

    # 处理基础类型（直接返回）
    if isinstance(data, (int, float, str, bool)):
        return data

    # 处理普通字典（递归转换值）
    if isinstance(data, dict):
        return {key: convert_to_dict(value, orient=orient, date_format=date_format) for key, value in data.items()}

    # 其他类型（尝试字符串化）
    try:
        return str(data)
    except Exception as _exc:
        logger.exception("Suppressed error in inventory_data_computation")
        return {}


__all__ = [
    # 配置类/实例
    "InventoryConfig",
    "CONFIG",
    # 数据类
    "AgeRange",
    "FieldMapping",
    # 常量
    "DB_PATH",
    "INBOUND_TYPE",
    "OUTBOUND_TYPE",
    "AGE_RANGES",
    "FIELD_MAPPING",
    "FIELD_CORRESPONDENCE",
    "DATE_COLUMNS",
    # 装饰器
    "handle_errors",
    "log_execution_time",
    "cache_with_key",
    # 工具函数
    "db_connection",
    "ensure_datetime",
    "safe_numeric",
    "validate_required_columns",
    # 数据加载/转换类
    "BaseDataLoader",
    "InventoryDataLoader",
    "TransactionDataTransformer",
    # 核心计算函数
    "get_inventory_summary",
    "calculate_turnover",
    "calculate_weighted_inventory_age",
    "calculate_inventory_by_age_ranges",
    # 计算器类
    "InventoryCalculator",
    "TurnoverCalculator",
    "InventoryAgeCalculator",
    "ComparisonCalculator",
]
