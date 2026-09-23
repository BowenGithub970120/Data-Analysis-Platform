"""
直接运行牛小号爬虫（全量爬取）
绕过 Web 后端，直接调用 NiuxiaohaoCrawler
"""

import os
import sys

# 确保项目根目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


from backend.src.apps.business_crawler.niuxiaohao import NiuxiaohaoCrawler
from backend.src.apps.business_crawler.niuxiaohao.crawler import DB_PATH


def main():
    print("=" * 60)
    print("牛小号 牛肉报盘爬虫 - 直接运行模式（全量爬取）")
    print(f"目标库: {DB_PATH}")
    print("=" * 60)

    crawler = NiuxiaohaoCrawler(
        max_records=0,  # 0 = 不限制，全量爬取
        start_date="",
        end_date="",
    )

    print("\n[步骤1] 游客登录...")
    if not crawler.login_as_guest():
        print("❌ 登录失败！请检查网络或牛小号网站是否可访问")
        return

    print("✅ 登录成功")
    print("\n[步骤2] 获取分类列表...")
    crawler.fetch_categories()
    if not crawler.categories:
        print("⚠️  未获取到分类，尝试直接爬取...")
    else:
        total_subcats = sum(len(v) for v in crawler.categories.values())
        print(f"✅ 获取到 {len(crawler.categories)} 个一级分类，{total_subcats} 个子分类")

    print("\n[步骤3] 开始爬取报盘（全量，max_records=0）...")
    print("提示：按 Ctrl+C 可随时停止")
    print("-" * 60)

    try:
        result = crawler.run()
        print("\n" + "=" * 60)
        print("爬取完成！")
        print(f"结果: {result}")
        print("=" * 60)
    except KeyboardInterrupt:
        print("\n\n⚠️  用户中断爬取")
        crawler.stop_flag = True
    except Exception as e:
        import traceback

        print(f"\n❌ 爬取异常: {e}")
        traceback.print_exc()


if __name__ == "__main__":
    main()
