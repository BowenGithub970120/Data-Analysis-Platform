"""纯文本报盘格式解析器 - 测试版

格式样例:
  巴拿马19厂排边37.5
  阿根廷1014牛肋5肋42.5
  新西兰26/125b肋排骨52
  乌拉圭439谷饲安格斯70碎肉41
  国产板筋中段50
  澳洲3416厂肋排肉(谷饲安格斯150天)63.5
"""

import os
import re
import sys
from pathlib import Path

# 设置 FERNET_KEY
os.environ["FERNET_KEY"] = "nWwZX9nhWhx2nU0f3xpL0IpKVPVsFn2l8RBdkIooX5Q="

# 添加项目路径
_project_root = Path(__file__).resolve().parent.parent
_backend_dir = _project_root / "backend"
if str(_backend_dir) not in sys.path:
    sys.path.insert(0, str(_backend_dir))
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import requests
from bs4 import BeautifulSoup

# 已知产地列表（按字符从多到少排序，避免短产地先匹配）
KNOWN_COUNTRIES = [
    "哥斯达黎加",
    "尼加拉瓜",
    "玻利维亚",
    "哈萨克斯坦",
    "新西兰",
    "阿根廷",
    "乌拉圭",
    "巴拿马",
    "澳大利亚",
    "智利",
    "乌克兰",
    "俄罗斯",
    "美国",
    "加拿大",
    "墨西哥",
    "巴西",
    "澳洲",
    "国产",
    "内蒙",
    "内蒙古",
    "蒙",
]
# 按产地名称长度从长到短排序，避免短词优先匹配
KNOWN_COUNTRIES.sort(key=len, reverse=True)

# 等级关键词
GRADE_PATTERNS = [
    r"ps级",
    r"ps级",
    r"ps",
    r"ps",
    r"a级",
    r"s级",
    r"cl",
    r"vl",
    r"谷饲",
    r"草饲",
    r"安格斯",
    r"和牛",
    r"纯血",
    r"黑安格斯",
    r"谷饲安格斯",
    r"草饲安格斯",
    r"YP",
    r"YB",
    r"C级",
    r"B级",
]
GRADE_RE = re.compile(r"(" + "|".join(GRADE_PATTERNS) + r")", re.IGNORECASE)

# 价格正则：行尾的数字（可能带小数点，前面可能有空格）
PRICE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*$")

# 厂号正则：产地之后的数字/字母/符号组合（如 19, 1014, 26/125b, 12C, 82B, 9-26-52）
FACTORY_RE = re.compile(r"^([A-Za-z0-9]+(?:[\/\-\&][A-Za-z0-9]+)*)(?:厂)?")

# 城市关键词
CITY_KEYWORDS = [
    "天津",
    "北京",
    "上海",
    "广州",
    "深圳",
    "杭州",
    "南京",
    "成都",
    "武汉",
    "西安",
    "重庆",
    "郑州",
    "长沙",
    "哈尔滨",
    "沈阳",
    "济南",
    "青岛",
    "大连",
    "苏州",
    "无锡",
    "宁波",
    "福州",
    "厦门",
    "合肥",
    "南昌",
    "太原",
    "石家庄",
    "呼和浩特",
    "乌鲁木齐",
    "兰州",
    "西宁",
    "银川",
    "昆明",
    "贵阳",
    "南宁",
    "海口",
    "三亚",
]


def extract_price(line: str) -> tuple[str, str]:
    """从行尾提取价格，返回 (品名部分, 价格)"""
    m = PRICE_RE.search(line)
    if not m:
        return line, ""
    price = m.group(1)
    product_part = line[: m.start()].rstrip().rstrip(" ")
    return product_part, price


def extract_country(product_part: str) -> tuple[str, str]:
    """从品名开头提取产地，返回 (产地, 剩余部分)"""
    for country in KNOWN_COUNTRIES:
        if product_part.startswith(country):
            return country, product_part[len(country) :]
    # 未匹配，检查是否有其他常见产地特征
    # 检查是否以数字开头（可能是厂号开头，那么可能没有明确产地）
    return "", product_part


def extract_factory(remainder: str) -> tuple[str, str]:
    """从剩余部分开头提取厂号，返回 (厂号, 品名)"""
    m = FACTORY_RE.match(remainder)
    if m:
        factory = m.group(1)
        # 检查厂号后面是否有"厂"字
        rest_start = m.end()
        if rest_start < len(remainder) and remainder[rest_start] == "厂":
            rest_start += 1
        product = remainder[rest_start:].strip()
        # 验证：厂号不能太长，也不能太像品名
        if len(factory) <= 10 and any(c.isdigit() for c in factory):
            return factory, product
    return "", remainder


def extract_grade(product: str) -> tuple[str, str]:
    """从品名中提取等级信息，返回 (等级, 清理后的品名)"""
    grades = []
    cleaned = product

    # 多次匹配，提取所有等级
    while True:
        m = GRADE_RE.search(cleaned)
        if not m:
            break
        grade = m.group(1).strip()
        if grade and grade.lower() not in [g.lower() for g in grades]:
            grades.append(grade)
        # 从品名中移除此等级词
        cleaned = cleaned[: m.start()] + cleaned[m.end() :]

    # 清理多余空格
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    # 清理多余标点
    cleaned = cleaned.strip("、,，.。-—_")

    return "、".join(grades), cleaned


def parse_quotation_line(line: str) -> dict:
    """解析单行纯文本报盘"""
    line = line.strip()
    if not line or len(line) < 6:
        return {}

    # 1. 提取价格
    product_part, price = extract_price(line)
    if not price:
        return {}

    # 2. 提取产地
    country, remainder = extract_country(product_part)

    # 3. 提取厂号
    factory, product = extract_factory(remainder)

    # 4. 提取等级
    grade, product_clean = extract_grade(product)

    # 5. 提取城市（从品名中查找）
    city = ""
    for c in CITY_KEYWORDS:
        if c in product_clean:
            city = c
            break

    # 6. 清理备注：如果品名中有括号内容，提取为备注
    remark = ""
    bracket_parts = re.findall(r"[（(][^）)]+[）)]", product_clean)
    if bracket_parts:
        remark = " ".join(bracket_parts)
        # 从品名中移除括号内容
        for bp in bracket_parts:
            product_clean = product_clean.replace(bp, "")
        product_clean = re.sub(r"\s+", " ", product_clean).strip()

    # 最终清理品名
    product_clean = product_clean.strip("、,，.。-—_ ")

    # 必须字段检查：至少有价格和非空品名
    if not product_clean or len(product_clean) < 2:
        return {}

    # 价格合理性检查（1-500之间）
    try:
        price_val = float(price)
        if price_val < 1 or price_val > 500:
            return {}
    except (ValueError, TypeError):
        return {}

    return {
        "品名": product_clean,
        "产地": country,
        "报价": price,
        "厂号": factory,
        "备注": remark,
        "城市": city,
        "等级": grade,
    }


def extract_text_lines_from_html(html: str) -> list[str]:
    """从 HTML 中提取所有非空文本行"""
    soup = BeautifulSoup(html, "html.parser")
    content = soup.find(id="js_content") or soup.find("div", class_="rich_media_content")
    if not content:
        return []
    text = content.get_text("\n", strip=True)
    lines = []
    for line in text.split("\n"):
        line = line.strip()
        if line and len(line) < 200:
            lines.append(line)
    return lines


# ============ 测试 ============
if __name__ == "__main__":
    url = "https://mp.weixin.qq.com/s/v6dbYurDBOrC6f5o7ptbdw"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/122.0.0.0 Safari/537.36",
        "Referer": "https://mp.weixin.qq.com/",
    }
    resp = requests.get(url, headers=headers, timeout=30)
    resp.encoding = "utf-8"

    lines = extract_text_lines_from_html(resp.text)
    print(f"共 {len(lines)} 行文本")

    results = []
    skipped = []
    for line in lines:
        parsed = parse_quotation_line(line)
        if parsed:
            results.append(parsed)
        else:
            skipped.append(line)

    print(f"\n成功解析 {len(results)} 条，跳过 {len(skipped)} 条")

    print("\n=== 前 15 条解析结果 ===")
    for r in results[:15]:
        print(
            f"  品名: {r['品名']:<20} | 产地: {r['产地']:<6} | 厂号: {r['厂号']:<10} | 价格: {r['报价']:<6} | 等级: {r['等级']}"
        )

    print("\n=== 跳过的行（前 10 条） ===")
    for s in skipped[:10]:
        print(f"  {s}")

    # 按产地统计
    from collections import Counter

    country_stats = Counter(r["产地"] for r in results if r["产地"])
    print("\n=== 产地统计 ===")
    for c, n in country_stats.most_common(15):
        print(f"  {c}: {n}")

    # 有厂号 vs 无厂号
    with_factory = sum(1 for r in results if r["厂号"])
    no_factory = sum(1 for r in results if not r["厂号"])
    print(f"\n有厂号: {with_factory}, 无厂号: {no_factory}")

    # 有等级统计
    with_grade = sum(1 for r in results if r["等级"])
    print(f"有等级标注: {with_grade}")
