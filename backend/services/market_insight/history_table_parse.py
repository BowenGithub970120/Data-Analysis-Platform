"""
字段解析：Excel 列名 → 结构化字段
从 history_table.py 提取，包含商务部/汇易网/海关总署/巴西海关的字段解析逻辑。
"""

from __future__ import annotations

CALIBER_KEYWORDS = {
    "当期值",
    "下月预报",
    "下期预报",
    "当月值",
    "当月值(当月预报)",
    "累计值",
    "去年同比",
}
METRIC_KEYWORDS = {
    "到港数量",
    "装船数量",
    "进口数量",
    "进口金额",
    "进口均价",
    "出口单价",
    "出口数量",
}
REGION_SCOPE_PROVINCES = {
    "北京",
    "天津",
    "上海",
    "重庆",
    "河北",
    "山西",
    "辽宁",
    "吉林",
    "黑龙江",
    "江苏",
    "浙江",
    "安徽",
    "福建",
    "江西",
    "山东",
    "河南",
    "湖北",
    "湖南",
    "广东",
    "海南",
    "四川",
    "贵州",
    "云南",
    "陕西",
    "甘肃",
    "青海",
    "内蒙古",
    "广西",
    "西藏",
    "宁夏",
    "新疆",
    "北京市",
    "天津市",
    "上海市",
    "重庆市",
    "河北省",
    "山西省",
    "辽宁省",
    "吉林省",
    "黑龙江省",
    "江苏省",
    "浙江省",
    "安徽省",
    "福建省",
    "江西省",
    "山东省",
    "河南省",
    "湖北省",
    "湖南省",
    "广东省",
    "海南省",
    "四川省",
    "贵州省",
    "云南省",
    "陕西省",
    "甘肃省",
    "青海省",
}
_CUSTOMS_TRADE_MODES = {
    "一般贸易",
    "保税监管场所进出境货物",
    "海关特殊监管区域物流货物",
    "进料加工贸易",
    "来料加工装配贸易",
    "其他",
    "其他贸易",
}

SHEET_NAME_ALIASES = {
    "海关": "海关总署",
}


def _normalize_sheet_name(sheet_name: str | None) -> str:
    text = str(sheet_name or "").strip()
    return SHEET_NAME_ALIASES.get(text, text)


def _normalize_label_text(value: str) -> str:
    return str(value or "").replace("：", ":").replace("（", "(").replace("）", ")").strip()


def _format_customs_product_display(value: str) -> str:
    text = _normalize_label_text(value)
    if "(" in text and text.endswith(")"):
        name, code = text.rsplit("(", 1)
        return f"{name.strip()}（{code[:-1].strip()}）"
    return text


def _strip_customs_product_code(value: str) -> str:
    text = _normalize_label_text(value)
    return text.split("(")[0].strip() if "(" in text else text


def _parse_mofcom_field(field_name: str) -> dict[str, str]:
    parts = [item.strip() for item in _normalize_label_text(field_name).split(":") if item.strip()]
    if len(parts) < 4:
        raise ValueError("商务部字段结构不足 4 段")
    metric_name = parts[1]
    unit = "吨" if "数量" in metric_name else "美元/吨" if "均价" in metric_name else "美元"
    return {
        "source": "mofcom",
        "sheet_name": "商务部",
        "field_name": field_name,
        "product_category": parts[0],
        "metric_name": metric_name,
        "caliber": parts[2],
        "region_name": parts[3],
        "display_label": parts[3],
        "unit": unit,
    }


def _parse_huiyi_field(field_name: str) -> dict[str, str]:
    parts = [item.strip() for item in _normalize_label_text(field_name).split(":") if item.strip()]
    if len(parts) < 3:
        raise ValueError("汇易网字段结构不足 3 段")
    product_category = parts[0] if ("牛" in parts[0] or "肉" in parts[0]) else "冻牛肉"
    metric_name = parts[1]
    if len(parts) >= 4 and parts[3] in CALIBER_KEYWORDS:
        region_name = parts[2]
        caliber = parts[3]
    elif parts[2] in CALIBER_KEYWORDS:
        region_name = "合计"
        caliber = parts[2]
    else:
        region_name = parts[2]
        caliber = "当月值"
    unit = "吨" if "数量" in metric_name else "美元/吨" if "均价" in metric_name else "美元"
    return {
        "source": "huiyi",
        "sheet_name": "汇易网",
        "field_name": field_name,
        "product_category": product_category,
        "metric_name": metric_name,
        "caliber": caliber,
        "region_name": region_name,
        "display_label": region_name,
        "unit": unit,
    }


def _parse_brazil_customs_field(field_name: str) -> dict[str, str]:
    parts = [item.strip() for item in _normalize_label_text(field_name).split(":") if item.strip()]
    if len(parts) < 5:
        raise ValueError("巴西海关字段结构不足 5 段")
    region_name = parts[0]
    metric_name = parts[1]
    product_category = parts[3]
    caliber = parts[4] if parts[4] in CALIBER_KEYWORDS else "当月值"
    unit = "美元/吨" if "单价" in metric_name else "千吨" if "数量" in metric_name else "吨"
    return {
        "source": "brazil_customs",
        "sheet_name": "巴西海关",
        "field_name": field_name,
        "product_category": product_category,
        "metric_name": metric_name,
        "caliber": caliber,
        "region_name": region_name,
        "display_label": region_name,
        "unit": unit,
    }


def _parse_customs_field(field_name: str) -> dict[str, str]:
    parts = [item.strip() for item in _normalize_label_text(field_name).split(":") if item.strip()]
    if len(parts) < 3:
        raise ValueError("海关总署字段结构不足 3 段")
    product_category = _format_customs_product_display(parts[0])
    metric_name = parts[1]
    product_display = _strip_customs_product_code(product_category)
    unit = "千克" if metric_name == "进口数量" else "元/吨" if metric_name == "进口均价" else "美元"

    if len(parts) >= 4:
        third = parts[2]
        last = parts[-1]
        if third in _CUSTOMS_TRADE_MODES:
            trade_mode = third
            caliber = last if last in CALIBER_KEYWORDS else "当月值"
            return {
                "source": "customs",
                "sheet_name": "海关总署",
                "field_name": field_name,
                "product_category": product_category,
                "product_display": product_display,
                "metric_name": metric_name,
                "caliber": caliber,
                "trade_mode": trade_mode,
                "region_name": product_display,
                "region_scope": "product",
                "display_label": product_display,
                "unit": unit,
            }
        if third.endswith("省") or third.endswith("市") or third in REGION_SCOPE_PROVINCES:
            caliber = last if last in CALIBER_KEYWORDS else "当月值"
            return {
                "source": "customs",
                "sheet_name": "海关总署",
                "field_name": field_name,
                "product_category": product_category,
                "product_display": product_display,
                "metric_name": metric_name,
                "caliber": caliber,
                "trade_mode": "",
                "region_name": third,
                "region_scope": "province",
                "display_label": third,
                "unit": unit,
            }
        if third in CALIBER_KEYWORDS:
            return {
                "source": "customs",
                "sheet_name": "海关总署",
                "field_name": field_name,
                "product_category": product_category,
                "product_display": product_display,
                "metric_name": metric_name,
                "caliber": third,
                "trade_mode": "",
                "region_name": product_display,
                "region_scope": "product",
                "display_label": product_display,
                "unit": unit,
            }
        caliber = last if last in CALIBER_KEYWORDS else "当月值"
        return {
            "source": "customs",
            "sheet_name": "海关总署",
            "field_name": field_name,
            "product_category": product_category,
            "product_display": product_display,
            "metric_name": metric_name,
            "caliber": caliber,
            "trade_mode": "",
            "region_name": product_display,
            "region_scope": "product",
            "display_label": product_display,
            "unit": unit,
        }

    caliber = parts[2] if parts[2] in CALIBER_KEYWORDS else "当月值"
    return {
        "source": "customs",
        "sheet_name": "海关总署",
        "field_name": field_name,
        "product_category": product_category,
        "product_display": product_display,
        "metric_name": metric_name,
        "caliber": caliber,
        "trade_mode": "",
        "region_name": product_display,
        "region_scope": "product",
        "display_label": product_display,
        "unit": unit,
    }


def _parse_history_field_name(sheet_name: str, field_name: str) -> dict[str, str]:
    sheet_name = _normalize_sheet_name(sheet_name)
    if sheet_name == "商务部":
        return _parse_mofcom_field(field_name)
    if sheet_name == "汇易网":
        return _parse_huiyi_field(field_name)
    if sheet_name == "海关总署":
        return _parse_customs_field(field_name)
    if sheet_name == "巴西海关":
        return _parse_brazil_customs_field(field_name)
    raise ValueError(f"不支持的数据源：{sheet_name}")
