import re

file_path = str(Path(__file__).resolve().parent.parent.parent / "backend/beef_crawler/scrapy_spiders/beef_project/spiders/rss_spider.py")
with open(file_path, encoding="utf-8") as f:
    content = f.read()

# 为 RSS_SOURCES 和 HTML_SOURCES 中的每个 dict 添加 since_days: 10
# 策略：在每个 { ... } 块中，如果没有 since_days，就在 max_items 后面加

# 找所有源定义（RSS_SOURCES 和 HTML_SOURCES 中的 dict 块）
# 匹配 "name": "xxx", 开始的源定义块
source_pattern = re.compile(
    r'\{\s*"name":\s*"[^"]+",\s*"source":\s*"[^"]+",\s*"category":\s*"[^"]+",'
    r"(.*?)"
    r'(?<!\w)"since_days":\s*\d+',  # 确保没有 since_days
    re.DOTALL,
)

# 先标记已有 since_days 的源
existing = set()
for m in re.finditer(r'"name":\s*"([^"]+)"', content):
    name = m.group(1)
    # 检查后面100个字符内是否有 since_days
    end = min(m.end() + 200, len(content))
    snippet = content[m.end() : end]
    if re.search(r'"since_days"', snippet):
        existing.add(name)

print(f"已有 since_days 的源: {len(existing)} 个")
print(existing)

# 策略：在每个源定义的 "max_items": N, 后面加上 "since_days": 10,
# 但只对没有 since_days 的源

count = 0


def add_since_days(match):
    global count
    block = match.group(0)
    name_match = re.search(r'"name":\s*"([^"]+)"', block)
    name = name_match.group(1) if name_match else "unknown"
    if name in existing:
        return block
    # 在 max_items 后面加 since_days
    block_new = re.sub(
        r'("max_items":\s*\d+)(,\s*(?:"fetch_detail"|"use_proxy"|"rss_url"|"lang"|"lang"|"use_curl"|"list_url"|"category"|"source"|"item_sel"|"title_sel"|"date_sel"|"summary_sel"|"next_page_sel"|"since_days"|\}))',
        r'\1,\n        "since_days": 10',
        block,
        count=1,
    )
    if block_new != block:
        count += 1
        print(f"  + since_days=10 -> {name}")
    return block_new


# 匹配源定义块（从 "name" 开始，到下一个 { 或文件结束）
# 更简单：找到所有 "name": ... "max_items": ... 行块，在 max_items 后加
lines = content.split("\n")
new_lines = []
i = 0
added = 0
while i < len(lines):
    line = lines[i]
    new_lines.append(line)
    # 检查是否是 max_items 行，且下一个非空行没有 since_days
    m = re.match(r'(\s*)"max_items":\s*(\d+),', line)
    if m:
        indent = m.group(1)
        # 查看接下来的几行，看是否有 since_days
        j = i + 1
        has_since = False
        while j < len(lines) and j < i + 8:
            if '"since_days"' in lines[j]:
                has_since = True
                break
            if lines[j].strip().startswith('"') and '"since_days"' not in lines[j] and '"max_items"' not in lines[j]:
                # 遇到其他键，说明 max_items 后面没有 since_days
                break
            j += 1
        if not has_since:
            # 在 max_items 行后面插入 since_days
            indent_next = indent + "        "
            new_lines.append(f'{indent_next}"since_days": 10,  # 跳过 N 天前的旧文章')
            added += 1
    i += 1

print(f"\n共添加 {added} 个 since_days 配置")

new_content = "\n".join(new_lines)
with open(file_path, "w", encoding="utf-8") as f:
    f.write(new_content)
print("文件已更新")
