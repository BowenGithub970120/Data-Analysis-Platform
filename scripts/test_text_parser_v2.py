"""改进版纯文本报盘解析器"""

import os
import re
import sys
from pathlib import Path

os.environ["FERNET_KEY"] = "nWwZX9nhWhx2nU0f3xpL0IpKVPVsFn2l8RBdkIooX5Q="

_project_root = Path(__file__).resolve().parent.parent
_backend_dir = _project_root / "backend"
if str(_backend_dir) not in sys.path:
    sys.path.insert(0, str(_backend_dir))
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import requests
from bs4 import BeautifulSoup

# 已知产地列表（按字符从多到少排序）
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
    "内蒙古",
    "内蒙",
    "蒙",
    "蒙得",
    "蒙疆",
    "蒙疆山",
    "大庄园",
    "清月兴",
    "草原",
    "草原鑫河",
    "草原晶鑫",
    "天鹭湖",
    "中敖",
    "雨轩",
    "涝河桥",
    "犟阿牛",
    "埃瑞特",
    "巴羊牧勒",
    "金沙滩",
    "塞外鲜",
    "亿盛源",
    "赫尔立",
]
KNOWN_COUNTRIES.sort(key=len, reverse=True)

# 等级关键词
GRADE_TERMS = [
    "PS级",
    "ps级",
    "PS",
    "ps",
    "A级",
    "a级",
    "S级",
    "s级",
    "CL",
    "cl",
    "VL",
    "vl",
    "B级",
    "Yp",
    "yb",
    "谷饲",
    "草饲",
    "安格斯",
    "和牛",
    "纯血",
    "黑安格斯",
    "沃斯版",
    "银爵",
    "星牌",
    "星版",
    "高钙",
]

# 价格正则
PRICE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*$")

# 厂号+等级分离正则：匹配 数字+(字母+数字组合)+可选"厂"
# 支持格式：19, 1014, 26/125b, 12C, 82B, 21PS, 9-26-52, 486/930-931
FACTORY_GRADE_RE = re.compile(
    r"^(\d+(?:[A-Za-z]{0,2}\d*)*(?:[\/\-\&]\d+(?:[A-Za-z]{0,2}\d*)*)*)"  # 厂号数字部分
    r"(?:([A-Za-z]{1,3}(?:级)?))?"  # 厂号后的字母（可能是等级）
    r"(厂)?"  # 可选 "厂" 字
)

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
    m = PRICE_RE.search(line)
    if not m:
        return line, ""
    price = m.group(1)
    product_part = line[: m.start()].rstrip()
    return product_part, price


def extract_country(product_part: str) -> tuple[str, str]:
    for country in KNOWN_COUNTRIES:
        if product_part.startswith(country):
            return country, product_part[len(country) :]
    return "", product_part


def extract_factory_grade(remainder: str) -> tuple[str, str, str]:
    """从剩余部分提取厂号和厂号后面的等级字母"""
    factory = ""
    grade_from_factory = ""

    m = FACTORY_GRADE_RE.match(remainder)
    if m:
        factory = m.group(1)
        possible_grade = m.group(2) or ""
        # has_factory_marker = m.group(3)  # 当前未使用，保留注释

        # 验证厂号合理性
        if factory and len(factory) <= 12:
            # 如果possible_grade看起来像等级词，提取为等级
            if possible_grade:
                pg_upper = possible_grade.upper()
                if pg_upper in ["PS", "S", "A", "B", "YP", "YB", "CL", "VL"]:
                    grade_from_factory = pg_upper + ("级" if "级" not in possible_grade else "")
                    # 如果原来有"级"，也要清除
                elif possible_grade and possible_grade.isalpha() and len(possible_grade) <= 3:
                    # 太短的字母可能是等级，也保留
                    grade_from_factory = possible_grade

            rest_start = m.end()
            product = remainder[rest_start:]
            return factory, grade_from_factory, product

    return "", "", remainder


def extract_grade_from_product(product: str) -> tuple[list[str], str]:
    """从品名中提取等级关键词列表，返回清理后的品名"""
    found = []
    cleaned = product

    # 先提取括号内容
    brackets = re.findall(r"[（(][^）)]+[）)]", cleaned)
    for bp in brackets:
        inner = bp[1:-1].strip()
        # 检查括号内是否包含等级关键词
        for gt in GRADE_TERMS:
            if gt.lower() in inner.lower():
                found.append(inner)
                break
        cleaned = cleaned.replace(bp, "")

    # 从品名正文提取等级关键词
    for gt in sorted(GRADE_TERMS, key=len, reverse=True):
        pattern = re.compile(gt, re.IGNORECASE)
        if pattern.search(cleaned):
            found.append(gt)
            cleaned = pattern.sub(" ", cleaned)

    cleaned = re.sub(r"\s+", " ", cleaned).strip(" 、,，.。-—_")
    # 清理开头的 "级" 字（如 "级牛仔骨" → "牛仔骨"）
    if cleaned.startswith("级"):
        cleaned = cleaned[1:]

    return found, cleaned


def parse_quotation_line(line: str) -> dict:
    """解析单行纯文本报盘"""
    line = line.strip()
    if not line or len(line) < 6:
        return {}

    # 1. 提取价格
    product_part, price = extract_price(line)
    if not price:
        return {}

    # 价格合理性检查
    try:
        price_val = float(price)
        if price_val < 1 or price_val > 500:
            return {}
    except (ValueError, TypeError):
        return {}

    # 2. 提取产地
    country, remainder = extract_country(product_part)

    # 3. 提取厂号+可能的等级字母
    factory, grade_from_factory, product = extract_factory_grade(remainder)

    # 4. 从品名中提取等级关键词和括号备注
    grades, product_clean = extract_grade_from_product(product)
    if grade_from_factory:
        grades.insert(0, grade_from_factory)

    # 去重等级
    seen_grades = []
    for g in grades:
        gl = g.lower()
        if gl not in [s.lower() for s in seen_grades]:
            seen_grades.append(g)

    # 5. 提取城市
    city = ""
    for c in CITY_KEYWORDS:
        if c in product_clean:
            city = c
            break

    # 6. 提取备注：括号内容已经被提取为等级，如果还有特殊信息...
    remark = ""

    # 最终清理
    product_clean = product_clean.strip(" 、,，.。-—_")

    # 必须字段检查
    if not product_clean or len(product_clean) < 2:
        return {}

    # 品名不能全是数字
    if re.match(r"^[\d\.\-\/]+$", product_clean):
        return {}

    return {
        "品名": product_clean,
        "产地": country,
        "报价": price,
        "厂号": factory,
        "备注": remark,
        "城市": city,
        "等级": "、".join(seen_grades),
    }


def extract_text_lines_from_html(html: str) -> list[str]:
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
        print(f"  {r['品名']:<15} | {r['产地']:<6} | {r['厂号']:<10} | ¥{r['报价']:<6} | {r['等级']}")

    print("\n=== 跳过的行 ===")
    for s in skipped:
        print(f"  {s}")

    # 统计
    from collections import Counter

    print("\n=== 产地统计 ===")
    for c, n in Counter(r["产地"] for r in results if r["产地"]).most_common():
        print(f"  {c}: {n}")

    has_factory = sum(1 for r in results if r["厂号"])
    has_grade = sum(1 for r in results if r["等级"])
    print(f"\n有厂号: {has_factory}/{len(results)}, 有等级: {has_grade}/{len(results)}")
