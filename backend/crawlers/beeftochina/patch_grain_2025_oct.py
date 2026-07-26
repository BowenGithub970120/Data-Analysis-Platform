"""补谷饲数据脚本：只抓2025年10月每天的现货-谷饲数据（跳过已存在的）"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))

from crawler import BeefToChinaCrawler
import sqlite3

DB_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    '..', '..', '..', 'database', 'data', 'market_prices.db'
)
DB_PATH = os.path.abspath(DB_PATH)

# 跳过10-17，只补10-20~10-31谷饲
TARGET_DATES = [
    "2025-10-20", "2025-10-21", "2025-10-22", "2025-10-23", "2025-10-24",
    "2025-10-27", "2025-10-28", "2025-10-29", "2025-10-30", "2025-10-31",
]

if not missing_dates:
    print("所有日期谷饲数据完整，无需补抓！")
    sys.exit(0)

print(f"缺谷饲数据的日期: {missing_dates}")

crawler = BeefToChinaCrawler(db_path=DB_PATH)
crawler._log("=" * 60)
crawler._log(f"补谷饲模式启动 | 目标日期: {missing_dates}")

driver = None
try:
    crawler._log("正在创建ChromeDriver...")
    driver = crawler._create_driver()
    crawler._driver = driver
    crawler._log("[OK] ChromeDriver创建成功")

    # 登录
    crawler._log("尝试加载已保存的认证数据...")
    auth_ok = crawler._load_cookies(driver)
    if not auth_ok:
        crawler._log("需要重新登录...")
        if not crawler._login(driver):
            crawler._log("[FAIL] 登录失败")
            sys.exit(1)
        crawler._save_cookies(driver)
        driver.get(crawler.DATA_URL)
        crawler.human.sleep(3)
    else:
        crawler._log("[OK] 认证有效")
        crawler.human.sleep(2)

    if not crawler._ensure_logged_in(driver):
        crawler._log("[FAIL] 登录态丢失")
        sys.exit(1)

    # 先切到现货-草饲（确保起始状态一致）
    crawler._click_tab(driver, "现货")
    crawler._click_feeding(driver, "草饲")

    for date in missing_dates:
        crawler._log(f"\n{'='*40}")
        crawler._log(f"补谷饲: {date}")

        if not crawler._ensure_logged_in(driver):
            crawler._log(f"[FAIL] 登录态丢失，终止")
            break

        # 设置日期
        date_ok = crawler._set_date(driver, date)
        if not date_ok:
            crawler._log(f"日期设置失败，跳过 {date}")
            continue

        # 切谷饲
        if not crawler._click_feeding(driver, "谷饲"):
            crawler._log(f"[WARN] 谷饲tab切换失败，跳过 {date}")
            continue

        # 验证日期
        feeding_date = crawler._read_page_date(driver, date)
        if feeding_date != date:
            crawler._log(f"谷饲页面日期={feeding_date}不匹配，尝试_set_date修复")
            adjusted = crawler._set_date(driver, date)
            if adjusted:
                feeding_date = crawler._read_page_date(driver, date)

        if feeding_date != date:
            crawler._log(f"谷饲日期仍不匹配({feeding_date}!={date})，跳过")
            # 切回草饲
            crawler._click_feeding(driver, "草饲")
            continue

        # 抓谷饲数据
        records = crawler._scrape_spot(driver, feeding_date, "谷饲")
        crawler._log(f"  抓到 {len(records)} 条谷饲记录")
        if records:
            saved = crawler._save_records(crawler._dedupe_records(records))
            crawler._log(f"  保存 {saved} 条")

        # 切回草饲（为下一天准备）
        crawler._click_feeding(driver, "草饲")

    # 最终去重
    dup_removed = crawler._dedup_db()
    if dup_removed:
        crawler._log(f"数据库去重完成，删除 {dup_removed} 条重复记录")

    crawler._log("\n补谷饲完成！")
    crawler._log(str(crawler.get_stats()))

finally:
    if driver:
        try:
            driver.quit()
        except:
            pass
    crawler._driver = None
