"""Test the new OCR parsing logic"""

import re
import sys

sys.path.insert(0, r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\ocr_libs")
import easyocr

reader = easyocr.Reader(
    ["ch_sim", "en"],
    gpu=False,
    model_storage_directory=r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\ocr_libs\easyocr_models",
    user_network_directory=r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\ocr_libs\easyocr_models",
)

CITIES = [
    "上海",
    "天津",
    "青岛",
    "盐田",
    "广州",
    "深圳",
    "嘉兴",
    "昆山",
    "郑州",
    "河北",
    "北京",
    "南京",
    "苏州",
    "杭州",
    "宁波",
    "厦门",
    "福州",
    "武汉",
    "成都",
    "重庆",
    "西安",
    "大连",
    "沈阳",
    "济南",
    "长沙",
    "合肥",
    "阿北",
]

skip_keywords = [
    "分类",
    "厂号",
    "品牌",
    "品名",
    "所在地",
    "欢迎议价",
    "议价",
    "报盘",
    "山东鑫雪",
    "XINXUE",
    "进出口",
    "有限公司",
    "元/kg",
    "元/8",
    "元/k8",
    "元/8g",
    "联系电话",
    "手机",
    "电话",
    "微信",
    "联系人",
    "询价",
    "订货",
    "联系",
    "齐总",
    "进口产品",
    "现货报盘",
    "期货报盘",
    "黩",
    "。",
    "即",
    "~",
]

price_pattern = re.compile(r"^(\d{1,3}\.\d{2})$")
factory_pattern = re.compile(r"^(\d{2,8}(?:[A-Za-z]|/\d{2,8})?)$")
chinese_pattern = re.compile(r"^[\u4e00-\u9fff]+$")
city_pattern = re.compile(r"^(" + "|".join(CITIES) + r")$")

for img_name in ["test_xin.png", "test_xin2.png"]:
    img_path = r"C:\Users\Scarcity\Desktop\Data-analysis\scripts\output\_images" + "\\" + img_name
    results = reader.readtext(img_path, detail=0)

    lines = []
    for line in results:
        line = line.strip()
        if not line or len(line) < 2:
            continue
        if any(kw in line for kw in skip_keywords):
            continue
        if re.match(r"^\d{4}年\d{1,2}月\d{1,2}日", line):
            continue
        if re.match(r"^[|·•●○\-_=—·]+$", line):
            continue
        lines.append(line)

    parsed = []
    i = 0
    while i < len(lines) - 3:
        l0, l1, l2, l3 = lines[i], lines[i + 1], lines[i + 2], lines[i + 3]
        is_factory = bool(factory_pattern.match(l0))
        is_product = bool(chinese_pattern.match(l1)) and len(l1) >= 2
        is_price = bool(price_pattern.match(l2))
        is_city = bool(city_pattern.match(l3)) or (bool(chinese_pattern.match(l3)) and len(l3) <= 3)

        if is_factory and is_product and is_price and is_city:
            parsed.append({"factory": l0, "product": l1, "price": l2, "location": l3})
            i += 4
            continue
        i += 1

    print(img_name + ": " + str(len(parsed)) + " rows parsed")
    for p in parsed[:5]:
        print("  " + p["factory"] + " | " + p["product"] + " | " + p["price"] + " | " + p["location"])
    print()

    # Show failed lines
    print("First 20 filtered lines:")
    for idx, line in enumerate(lines[:20]):
        print("  [" + str(idx) + "] " + line)
    print()
