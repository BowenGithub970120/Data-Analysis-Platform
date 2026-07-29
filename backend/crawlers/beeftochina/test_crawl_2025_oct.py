"""测试脚本：爬取2025年10月工作日数据（跳过周末+国庆假期）"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))

from crawler import BeefToChinaCrawler

DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    '..', '..', '..', 'data', 'app', 'market_prices.db'
)
DB_PATH = os.path.abspath(DB_PATH)

crawler = BeefToChinaCrawler(db_path=DB_PATH)
crawler._run_sync(start_date="2025-09-04", end_date="2025-09-05")
