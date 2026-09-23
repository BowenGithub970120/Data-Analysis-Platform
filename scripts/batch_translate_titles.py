"""
批量翻译数据库中已入库的外文文章标题。

用法:
    python scripts/batch_translate_titles.py [--dry-run]

特性:
    - 限速 1.1s/次（百度标准版 QPS=1）
    - 自动跳过已含中文的标题
    - 支持 --dry-run 模式（只统计不实际翻译）
    - 每 10 条输出一次进度
"""

import sqlite3
import sys
from pathlib import Path

# 将 backend 加入 sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from backend.src.apps.beef_crawler.translator import translate_to_zh

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "crawler" / "beef_cattle_articles.db"
BATCH_SIZE = 10  # 每批提交一次
DRY_RUN = "--dry-run" in sys.argv


def main():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # 查询所有外文标题（不含中文字符的）
    cur.execute("SELECT id, title FROM articles WHERE title NOT GLOB '*[一-龥]*' ORDER BY id")
    rows = cur.fetchall()

    total = len(rows)
    print(f"待翻译标题: {total} 条")
    if DRY_RUN:
        print("*** DRY-RUN 模式，不实际写入数据库 ***")
        for row in rows[:20]:
            print(f"  [{row['id']}] {row['title'][:80]}")
        return

    translated = 0
    skipped = 0
    failed = 0

    updates = []

    for i, row in enumerate(rows, 1):
        article_id = row["id"]
        old_title = row["title"]

        # 去掉可能已有的 [EN] 前缀
        clean_title = old_title
        if clean_title.startswith("[EN] "):
            clean_title = clean_title[5:]

        # 调用翻译器（内部有缓存 + 限速 + 中文字符检测）
        try:
            new_title = translate_to_zh(clean_title)
        except Exception as e:
            print(f"  [{article_id}] 翻译异常: {e}")
            failed += 1
            continue

        # 判断是否实际翻译了
        if new_title == clean_title:
            # 已是中文，跳过
            skipped += 1
        elif new_title.startswith("[EN] "):
            # 翻译失败（降级为 [EN] 前缀），跳过
            skipped += 1
        else:
            # 翻译成功
            updates.append((new_title, article_id))
            translated += 1

        # 每 BATCH_SIZE 条提交一次
        if len(updates) >= BATCH_SIZE:
            cur.executemany("UPDATE articles SET title = ? WHERE id = ?", updates)
            conn.commit()
            updates = []

        # 进度输出
        if i % 10 == 0 or i == total:
            print(f"进度: {i}/{total} | 已翻译: {translated} | 跳过: {skipped} | 失败: {failed}")

        # 限速：百度翻译 QPS=1，每条约 1.1s
        # translate_to_zh 内部已有 _rate_limit(1100)，此处不再额外等待

    # 提交剩余
    if updates:
        cur.executemany("UPDATE articles SET title = ? WHERE id = ?", updates)
        conn.commit()

    # 输出统计
    print()
    print("=" * 60)
    print("批量翻译完成！")
    print(f"  总外文标题: {total}")
    print(f"  成功翻译:   {translated}")
    print(f"  跳过(已中文/降级): {skipped}")
    print(f"  失败:       {failed}")
    print("=" * 60)

    conn.close()


if __name__ == "__main__":
    main()
