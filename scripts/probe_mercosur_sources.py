"""连通性探针：验证 magyp_mercosur_price_v2 各替代数据源是否可达、返回格式、能否程序化解析。

仅做只读探测，不写入任何 DB。
"""
from __future__ import annotations

import sys
import io
import json

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

import requests

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
}

MAGYP_URL = "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Planilla_indicadores_bovinos_desde_1990_MENSUAL.xlsx"

CEPEA_CATTLE = "https://www.cepea.org.br/en/indicator/cattle.aspx"
CEPEA_CALF = "https://www.cepea.org.br/en/indicator/calf.aspx"

# CEPEA 已知的历史序列下载/JSON 端点候选（探一下）
CEPEA_CANDIDATES = [
    "https://www.cepea.org.br/br/indicator/serie_cotacoes.jsp?cod=1&tipo=mes",
    "https://www.cepea.org.br/br/indicator/cotacoes.jsp?cod=1",
    "https://api.cepea.org.br/indicator/series?indicator=boi-gordo",
    "https://www.cepea.org.br/api/indicator/cattle",
]

# 乌拉圭 / 巴拉圭候选源
URUGUAY_CANDIDATES = [
    "https://www.giroganadero.com.uy/precios-referencia-inac/",
    "https://www.inac.com.uy/innovaportal/v/24712/1/innova.front/precios_de_la_carne",
    "https://www.tridge.com/intelligences/beef/price/uruguay",
]
PARAGUAY_CANDIDATES = [
    "https://www.rp.edu.py/",
    "https://www.tridge.com/intelligences/beef/price/paraguay",
]


def probe(name: str, url: str, timeout: int = 30) -> dict:
    """GET 探测一个 URL，返回摘要信息。"""
    info = {"name": name, "url": url}
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
        info["status"] = r.status_code
        info["content_type"] = r.headers.get("Content-Type", "")
        info["len"] = len(r.content)
        ctype = info["content_type"].lower()
        if "excel" in ctype or url.endswith(".xlsx") or url.endswith(".xls"):
            info["format"] = "xlsx/xls"
        elif "json" in ctype:
            info["format"] = "json"
        elif "html" in ctype:
            info["format"] = "html"
            # 标记是否含表格/脚本数据
            snippet = r.text[:500]
            info["has_table"] = "<table" in r.text.lower()
            info["snippet"] = snippet
        else:
            info["format"] = ctype or "unknown"
        info["ok"] = r.status_code == 200
    except Exception as exc:
        info["ok"] = False
        info["error"] = str(exc)[:200]
    return info


def main():
    results = []

    # 1. MAGyP 主工作簿
    results.append(probe("Argentina MAGyP workbook", MAGYP_URL))

    # 2. CEPEA 指标页
    results.append(probe("Brazil CEPEA cattle (boi gordo)", CEPEA_CATTLE))
    results.append(probe("Brazil CEPEA calf (bezerro)", CEPEA_CALF))

    # 3. CEPEA 候选端点
    for i, u in enumerate(CEPEA_CANDIDATES):
        results.append(probe(f"CEPEA candidate {i+1}", u))

    # 4. 乌拉圭候选
    for i, u in enumerate(URUGUAY_CANDIDATES):
        results.append(probe(f"Uruguay candidate {i+1}", u))

    # 5. 巴拉圭候选
    for i, u in enumerate(PARAGUAY_CANDIDATES):
        results.append(probe(f"Paraguay candidate {i+1}", u))

    print(json.dumps(results, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
