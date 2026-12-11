with open("backend/src/apps/industry_news_crawler/scrapy_spiders/industry_news_project/spiders/rss_spider.py", encoding="utf-8") as f:
    content = f.read()

# 1. 删除 "since_days" 相关行
# 匹配: "since_days": N, 注释行
lines = content.split("\n")
new_lines = []
i = 0
while i < len(lines):
    line = lines[i]
    # 跳过独立 since_days 行（带或不带注释）
    stripped = line.strip()
    if stripped.startswith('"since_days":') or stripped.startswith("'since_days':"):
        # 跳过这一行和可能的注释行
        i += 1
        # 如果下一行是注释，也跳过
        if i < len(lines) and ("跳过" in lines[i] or "days" in lines[i].lower()):
            i += 1
        continue
    new_lines.append(line)
    i += 1

content = "\n".join(new_lines)

# 2. 移除开头的 import datetime, timedelta (如果有的话在文件顶部)
# 但保留其他 datetime 引用

with open("backend/src/apps/industry_news_crawler/scrapy_spiders/industry_news_project/spiders/rss_spider.py", "w", encoding="utf-8") as f:
    f.write(content)

print("done")
