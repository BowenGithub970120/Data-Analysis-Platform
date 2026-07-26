"""
DuckDB数据读取器 — 与原始 data_api.py 完全兼容
================================================
"""

from __future__ import annotations

import logging
from typing import Optional

logger = logging.getLogger(__name__)

import pandas as pd


class DuckDBDataReader:
    """DuckDB数据读取器"""

    def __init__(self, duckdb_path: str):
        """
        初始化DuckDB读取器

        参数:
            duckdb_path: DuckDB数据库文件路径
        """
        self.duckdb_path = duckdb_path
        self.conn = None
        self._connect()

    def _connect(self):
        """连接DuckDB数据库"""
        try:
            import duckdb
            self.conn = duckdb.connect(self.duckdb_path)
            logger.info(f"[OK] 成功连接数据库: {self.duckdb_path}")

            # 检查 stock_daily 表是否存在
            self._check_tables()

        except ImportError:
            logger.info("[ERROR] duckdb未安装，请运行: pip install duckdb")
            raise
        except Exception as e:
            logger.warning(f"[ERROR] DuckDB连接失败: {e}")
            raise

    def _check_tables(self):
        """检查必要的数据表是否存在"""
        try:
            tables = self.conn.execute("SHOW TABLES").fetchall()
            table_names = {t[0] for t in tables}

            if 'stock_daily' not in table_names:
                logger.info()
                logger.info("=" * 60)
                logger.info("[WARN] 数据库中缺少 stock_daily 表（日线行情数据）")
                logger.info("=" * 60)
                logger.info()
                logger.info("当前数据库中只有以下表:", ', '.join(sorted(table_names)) if table_names else '（空）')
                logger.info()
                logger.info("你需要先下载日线数据，以下任选一种方式：")
                logger.info()
                logger.info("  方式1（推荐，不需要QMT）：")
                logger.info("    python run_gui.py")
                logger.info("    → 切换到「Tushare下载」标签页")
                logger.info("    → 勾选「日线行情」→ 设置股票数量和年份 → 点击下载")
                logger.info()
                logger.info("  方式2（命令行，需要Tushare Token）：")
                logger.info("    python tools/setup_duckdb.py")
                logger.info()
                logger.info("  方式3（需要QMT）：")
                logger.info("    python run_gui.py")
                logger.info("    → 切换到「数据管理」标签页 → 下载股票数据")
                logger.info()
                logger.info("=" * 60)
                return

            # 检查数据量
            count = self.conn.execute("SELECT COUNT(*) FROM stock_daily").fetchone()[0]
            if count == 0:
                logger.info(f"[WARN] stock_daily 表存在但数据为空（0 条记录），请先下载日线数据")
            else:
                date_range = self.conn.execute(
                    "SELECT MIN(date), MAX(date), COUNT(DISTINCT stock_code) FROM stock_daily"
                ).fetchone()
                logger.info(f"[OK] stock_daily: {date_range[2]} 只股票, {date_range[0]} ~ {date_range[1]}")

        except Exception as e:
            logger.warning(f"[WARN] 检查数据表失败: {e}")

    def get_stock_list(self, limit: Optional[int] = None) -> list[str]:
        """
        获取数据库中的股票列表

        参数:
            limit: 限制返回数量，None表示全部

        返回:
            List[str]: 股票代码列表
        """
        if self.conn is None:
            return []

        try:
            sql = "SELECT DISTINCT stock_code FROM stock_daily ORDER BY stock_code"
            if limit:
                sql += f" LIMIT {limit}"

            df = self.conn.execute(sql).fetchdf()
            return df['stock_code'].tolist()
        except Exception as e:
            logger.warning(f"[ERROR] 获取股票列表失败: {e}")
            return []

    def get_market_data(self, stock_list: list[str], start_date: str, end_date: Optional[str] = None) -> pd.DataFrame:
        """
        批量读取市场数据

        参数:
            stock_list: 股票代码列表
            start_date: 开始日期 '2024-01-01'
            end_date: 结束日期 '2024-12-31'

        返回:
            pd.DataFrame: 市场数据
        """
        if self.conn is None:
            return pd.DataFrame()

        try:
            # 构建SQL查询
            stocks_str = "', '".join(stock_list)
            sql = f"""
                SELECT * FROM stock_daily
                WHERE stock_code IN ('{stocks_str}')
                  AND date >= '{start_date}'
            """

            if end_date:
                sql += f" AND date <= '{end_date}'"

            sql += " ORDER BY stock_code, date"

            # 执行查询
            df = self.conn.execute(sql).fetchdf()

            if not df.empty:
                # 统一列名为小写
                df.columns = [col.lower() for col in df.columns]

            return df

        except Exception as e:
            err_msg = str(e)
            if 'stock_daily' in err_msg and 'does not exist' in err_msg:
                logger.warning(f"[ERROR] 数据查询失败: stock_daily 表不存在")
                logger.info("        请先下载日线数据: python run_gui.py → Tushare下载 → 勾选「日线行情」")
            else:
                logger.warning(f"[ERROR] 数据查询失败: {e}")
            return pd.DataFrame()

    def get_stock_info(self, stock_code: str) -> Optional[dict]:
        """
        获取股票基本信息

        参数:
            stock_code: 股票代码

        返回:
            Dict: 股票信息
        """
        if self.conn is None:
            return None

        try:
            sql = f"""
                SELECT
                    stock_code,
                    MIN(date) as first_date,
                    MAX(date) as last_date,
                    COUNT(*) as data_count
                FROM stock_daily
                WHERE stock_code = '{stock_code}'
                GROUP BY stock_code
            """

            result = self.conn.execute(sql).fetchdf()
            return result.iloc[0].to_dict() if not result.empty else None

        except Exception as e:
            logger.warning(f"[ERROR] 查询股票信息失败: {e}")
            return None

    def close(self):
        """关闭数据库连接"""
        if self.conn:
            self.conn.close()
            logger.info("[INFO] 数据库连接已关闭")
