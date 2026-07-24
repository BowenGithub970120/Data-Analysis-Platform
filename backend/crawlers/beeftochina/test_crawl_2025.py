"""
Standalone test script: crawl 2025-11-11 ~ 2025-11-30
Purpose: observe cross-year date navigation issues
"""
import sys
import os
import time
from datetime import datetime

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

# DB path
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", "database", "data", "market_prices.db")
DB_PATH = os.path.abspath(DB_PATH)

# Log file
LOG_FILE = os.path.join(os.path.dirname(__file__), "test_crawl_2025.log")

log_lines = []

def log_callback(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    log_lines.append(line)

def main():
    from crawlers.beeftochina.crawler import BeefToChinaCrawler

    crawler = BeefToChinaCrawler(
        db_path=DB_PATH,
        username="",  # rely on cookies
        password="",
        use_proxy=False,
        proxy_address="",
        page_timeout=30,
        implicit_wait=10,
        log_callback=log_callback,
    )

    print(f"=== Crawl test: 2025-11-11 ~ 2025-11-30 ===")
    print(f"DB: {DB_PATH}")
    print(f"Cookie file: {crawler.cookie_file}")
    print()

    result = crawler.run(start_date="2025-11-11", end_date="2025-11-30")

    print()
    print("=== Result ===")
    print(result)

    # Write log
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        f.write(f"Crawl test: 2025-11-11 ~ 2025-11-30\n")
        f.write(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Result: {result}\n")
        f.write("=" * 80 + "\n")
        for line in log_lines:
            f.write(line + "\n")

    print(f"\nLog saved to: {LOG_FILE}")

if __name__ == "__main__":
    main()
