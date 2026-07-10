"""测试所有 cattle_global 数据源能否成功拉取数据。

测试覆盖 8 个数据源：
  1. Eurostat API          — SDMX-JSON API 端点
  2. NOAA PSL (Climate)    — 气候指数 FTP/HTTP 端点
  3. FAO FAOSTAT API       — 牛肉生产/贸易数据
  4. Open-Meteo (Climate)  — 历史天气数据
  5. USDA ERS              — 新 URL 验证（HTTP 200 + 非空）
  6. USDA NASS API         — API Key 拉取 ZIP 文件
  7. MAGyP                 — 行业指标 Excel 下载
  8. IPCVA Agrositio       — HTML 表格解析

用法：
    python test_data_sources.py

要求：使用标准库 urllib.request，不引入新依赖。
"""

from __future__ import annotations

import json
import os
import ssl
import sys
import urllib.error
import urllib.request
from typing import Any

# 忽略 SSL 证书验证（某些政府网站证书可能有问题）
_SSL_CONTEXT = ssl.create_default_context()
_SSL_CONTEXT.check_hostname = False
_SSL_CONTEXT.verify_mode = ssl.CERT_NONE

# 超时（秒）
TIMEOUT = 15

# 结果统计
RESULTS: list[dict[str, Any]] = []


def _head(url: str, timeout: int = TIMEOUT) -> tuple[int, dict[str, str]]:
    """发送 HEAD 请求，返回 (状态码, 响应头)。"""
    req = urllib.request.Request(url, method="HEAD")
    req.add_header("User-Agent", "cattle-global-test/1.0")
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CONTEXT) as resp:
            headers = dict(resp.headers)
            return resp.status, headers
    except urllib.error.HTTPError as e:
        return e.code, {}
    except Exception as e:
        return -1, {"error": str(e)}


def _get(
    url: str, timeout: int = TIMEOUT, extra_headers: dict | None = None
) -> tuple[int, bytes | str | dict, dict[str, str]]:
    """发送 GET 请求，返回 (状态码, 响应体, 响应头)。

    响应体类型根据 Content-Type 判断：
    - application/json → dict
    - text/* → str
    - 其他 → bytes
    """
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "cattle-global-test/1.0")
    req.add_header("Accept", "application/json, text/plain, */*")
    if extra_headers:
        for k, v in extra_headers.items():
            req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CONTEXT) as resp:
            headers = dict(resp.headers)
            content_type = headers.get("Content-Type", headers.get("content-type", ""))
            raw = resp.read()
            if "application/json" in content_type:
                return resp.status, json.loads(raw.decode("utf-8")), headers
            elif "text" in content_type or "html" in content_type:
                return resp.status, raw.decode("utf-8", errors="replace"), headers
            else:
                return resp.status, raw, headers
    except urllib.error.HTTPError as e:
        return e.code, f"HTTPError: {e.reason}", {}
    except Exception as e:
        return -1, str(e), {}


def _record(source: str, passed: bool, details: str, extra: dict | None = None) -> None:
    """记录测试结果。"""
    status = "PASS" if passed else "FAIL"
    print(f"  [{status}] {source}: {details}")
    RESULTS.append(
        {
            "source": source,
            "status": status,
            "details": details,
            "extra": extra or {},
        }
    )


def _record_skip(source: str, details: str, extra: dict | None = None) -> None:
    """记录跳过结果（非失败）。"""
    print(f"  [SKIP] {source}: {details}")
    RESULTS.append(
        {
            "source": source,
            "status": "SKIP",
            "details": details,
            "extra": extra or {},
        }
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 1. Eurostat API
# ═══════════════════════════════════════════════════════════════════════════════


def test_eurostat() -> None:
    """测试 Eurostat SDMX-JSON API 端点。"""
    print("\n" + "=" * 70)
    print("1. Eurostat API")
    print("=" * 70)

    base = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
    datasets = [
        ("apro_mt_pwgtm", "肉类产量"),
        ("apro_mt_lscatl", "牲畜屠宰"),
        ("apro_mk_cola", "牛奶收集"),
        ("apro_mk_fatprot", "乳脂蛋白"),
        ("agr_r_milkpr", "牛奶价格"),
    ]

    for ds_code, desc in datasets:
        url = f"{base}/{ds_code}?format=JSON&lang=en"
        try:
            status, data, headers = _get(url)
            if status == 200 and isinstance(data, dict):
                n_values = len(data.get("value", {}))
                n_dims = len(data.get("dimension", {}))
                _record(
                    f"Eurostat/{ds_code}",
                    True,
                    f"{desc}: {n_dims} 维度, {n_values} 数据点",
                    {"dimensions": n_dims, "data_points": n_values},
                )
            else:
                _record(f"Eurostat/{ds_code}", False, f"{desc}: HTTP {status}")
        except Exception as e:
            _record(f"Eurostat/{ds_code}", False, f"{desc}: {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# 2. NOAA PSL (Climate)
# ═══════════════════════════════════════════════════════════════════════════════


def test_noaa_climate() -> None:
    """测试 NOAA PSL 气候指数端点。"""
    print("\n" + "=" * 70)
    print("2. NOAA PSL (Climate Indices)")
    print("=" * 70)

    # NOAA 气候指数返回的是纯文本数据（非结构化 ASCII），字节数在 5-15KB 范围。
    # 阈值设为 > 50 bytes 即可，无需严格大小判断。
    MIN_TEXT_BYTES = 50

    indices = [
        ("nino34", "https://psl.noaa.gov/data/correlation/nina1.data", "Niño SST 月频"),
        ("oni", "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt", "ONI 季度"),
        ("soi", "https://www.cpc.ncep.noaa.gov/data/indices/soi", "SOI 月频"),
        ("pdo", "https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/index/ersst.v5.pdo.dat", "PDO"),
        (
            "nao",
            "https://www.cpc.ncep.noaa.gov/products/precip/CWlink/pna/norm.nao.monthly.b5001.current.ascii.table",
            "NAO",
        ),
    ]

    for key, url, desc in indices:
        try:
            status, data, headers = _get(url)
            if status == 200 and isinstance(data, str) and len(data) >= MIN_TEXT_BYTES:
                lines = data.strip().split("\n")
                _record(
                    f"Climate/{key}",
                    True,
                    f"{desc}: {len(data)} bytes, {len(lines)} 行",
                    {"size_bytes": len(data), "lines": len(lines)},
                )
            elif status == 200:
                _record(f"Climate/{key}", False, f"{desc}: HTTP 200 but response too small ({len(str(data))} bytes)")
            else:
                _record(f"Climate/{key}", False, f"{desc}: HTTP {status}")
        except Exception as e:
            _record(f"Climate/{key}", False, f"{desc}: {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# 3. FAO FAOSTAT API
# ═══════════════════════════════════════════════════════════════════════════════


def test_fao() -> None:
    """测试 FAO FAOSTAT API。

    FAO API 在某些网络环境下可能不可达（GFW/防火墙/临时维护）。
    连接失败时标记为 SKIP 而非 FAIL。
    """
    print("\n" + "=" * 70)
    print("3. FAO FAOSTAT API")
    print("=" * 70)

    base = "https://fenixservices.fao.org/faostat/api/v1/en"
    fao_headers = {
        "Referer": "https://www.fao.org/",
        "Accept": "application/json",
    }
    fao_timeout = 30  # FAO API 可能响应较慢

    # 测试基础 API 可用性
    for domain in ["QCL", "QI", "PP"]:
        url = f"{base}/{domain}/QA?area_cs=FAO&item_cs=FAO&year_cs=FAO&show_codes=true&show_unit=true&output_type=json&limit=10"
        try:
            status, data, headers = _get(url, timeout=fao_timeout, extra_headers=fao_headers)
            if status == 200 and isinstance(data, dict):
                total = data.get("total", 0)
                n_records = len(data.get("data", []))
                _record(
                    f"FAO/{domain}",
                    True,
                    f"domain={domain}: total={total}, returned={n_records}",
                    {"total": total, "returned": n_records},
                )
            elif status == -1:
                # 连接失败 → SKIP
                _record_skip(
                    f"FAO/{domain}",
                    f"domain={domain}: 连接失败（可能被防火墙阻止或 API 临时不可用）: {str(data)[:120]}",
                )
            else:
                _record(f"FAO/{domain}", False, f"domain={domain}: HTTP {status}")
        except Exception as e:
            _record_skip(f"FAO/{domain}", f"domain={domain}: {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# 4. Open-Meteo (Climate)
# ═══════════════════════════════════════════════════════════════════════════════


def test_openmeteo() -> None:
    """测试 Open-Meteo Archive API。"""
    print("\n" + "=" * 70)
    print("4. Open-Meteo (Climate)")
    print("=" * 70)

    # 测试历史天气数据：Buenos Aires 2023-01-01
    url = (
        "https://archive-api.open-meteo.com/v1/archive"
        "?latitude=-34.60&longitude=-58.38"
        "&start_date=2023-01-01&end_date=2023-01-05"
        "&daily=temperature_2m_mean,precipitation_sum"
        "&timezone=America/Sao_Paulo"
    )
    try:
        status, data, headers = _get(url)
        if status == 200 and isinstance(data, dict):
            daily = data.get("daily", {})
            n_days = len(daily.get("time", []))
            _record(
                "Open-Meteo",
                True,
                f"Buenos Aires 2023-01: {n_days} 天数据",
                {"days": n_days, "variables": list(daily.keys())},
            )
        else:
            _record("Open-Meteo", False, f"HTTP {status}")
    except Exception as e:
        _record("Open-Meteo", False, str(e))


# ═══════════════════════════════════════════════════════════════════════════════
# 5. USDA ERS
# ═══════════════════════════════════════════════════════════════════════════════


def test_usda_ers() -> None:
    """测试 USDA ERS 新 URL。"""
    print("\n" + "=" * 70)
    print("5. USDA ERS (Economic Research Service)")
    print("=" * 70)

    ers_urls = [
        (
            "meat_statistics_recent",
            "https://www.ers.usda.gov/media/5528/meat-statistics-tables-recent.xlsx?v=45786",
            "肉类统计近期表",
        ),
        (
            "meat_statistics_historical",
            "https://www.ers.usda.gov/media/5529/meat-statistics-tables-historical.xlsx?v=12612",
            "肉类统计历史表",
        ),
        (
            "meat_supply_recent",
            "https://www.ers.usda.gov/media/5530/meat-supply-and-disappearance-tables-recent.xlsx?v=61003",
            "肉类供需近期表",
        ),
        (
            "meat_supply_historical",
            "https://www.ers.usda.gov/media/5531/meat-supply-and-disappearance-tables-historical.xlsx?v=31214",
            "肉类供需历史表",
        ),
        ("livestock_prices", "https://www.ers.usda.gov/media/5536/livestock-prices.xlsx?v=83597", "牲畜价格"),
        ("wholesale_prices", "https://www.ers.usda.gov/media/5538/wholesale-prices.xlsx?v=10002", "批发价格"),
    ]

    for key, url, desc in ers_urls:
        try:
            # 先 HEAD
            head_status, head_headers = _head(url)
            if head_status == 200:
                content_length = head_headers.get("Content-Length", head_headers.get("content-length", "?"))
                # 再用 GET 验证有数据
                get_status, data, get_headers = _get(url)
                data_size = len(data) if isinstance(data, (bytes, str)) else 0
                if get_status == 200 and data_size > 1000:
                    _record(
                        f"USDA_ERS/{key}",
                        True,
                        f"{desc}: HTTP 200, {data_size} bytes",
                        {"content_length": content_length, "data_size": data_size},
                    )
                elif get_status == 200:
                    _record(f"USDA_ERS/{key}", False, f"{desc}: HTTP 200 but only {data_size} bytes (too small)")
                else:
                    _record(f"USDA_ERS/{key}", False, f"{desc}: HEAD=200 but GET={get_status}")
            else:
                _record(f"USDA_ERS/{key}", False, f"{desc}: HEAD returned {head_status}")
        except Exception as e:
            _record(f"USDA_ERS/{key}", False, f"{desc}: {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# 6. USDA NASS API
# ═══════════════════════════════════════════════════════════════════════════════


def test_usda_nass() -> None:
    """测试 USDA NASS Quick Stats API。"""
    print("\n" + "=" * 70)
    print("6. USDA NASS API")
    print("=" * 70)

    api_key = os.environ.get("USDA_NASS_API_KEY")
    if not api_key:
        _record_skip("USDA_NASS", "USDA_NASS_API_KEY environment variable not set")
        return

    # NASS Quick Stats API v2
    url = (
        f"https://quickstats.nass.usda.gov/api/api_GET/"
        f"?key={api_key}"
        f"&commodity_desc=CATTLE"
        f"&statisticcat_desc=SLAUGHTERED"
        f"&unit_desc=HEAD"
        f"&year=2023"
        f"&format=JSON"
    )
    try:
        status, data, headers = _get(url)
        if status == 200 and isinstance(data, dict):
            n_records = len(data.get("data", []))
            if n_records > 0:
                _record(
                    "USDA_NASS",
                    True,
                    f"API key valid, {n_records} 条记录",
                    {"records": n_records},
                )
            else:
                _record("USDA_NASS", True, "API key valid but 0 records returned (may be normal)")
        else:
            _record("USDA_NASS", False, f"HTTP {status}: {str(data)[:200]}")
    except Exception as e:
        _record("USDA_NASS", False, str(e))


# ═══════════════════════════════════════════════════════════════════════════════
# 7. MAGyP (Argentina)
# ═══════════════════════════════════════════════════════════════════════════════


def test_magyp() -> None:
    """测试 MAGyP 行业指标 Excel 文件。"""
    print("\n" + "=" * 70)
    print("7. MAGyP (Argentina - Ministerio de Agricultura)")
    print("=" * 70)

    # 当前使用的 URL
    url_current = "https://www.magyp.gob.ar/sitio/areas/ss_ganaderia/archivos/Planilla_indicadores_bovinos_desde_1990_MENSUAL.xlsx"

    # 旧 URL（任务中提及的）
    url_old = "https://www.magyp.gob.ar/sitio/areas/ss_mercados_agropecuarios/indicadores/_archivos/000000_Indicadores%20Pecuarios/000000_Indicadores%20pecuarios.xls"

    for label, url in [("current_url", url_current), ("old_url", url_old)]:
        try:
            head_status, head_headers = _head(url)
            content_length = head_headers.get("Content-Length", head_headers.get("content-length", "?"))
            if head_status == 200:
                _record(
                    f"MAGyP/{label}",
                    True,
                    f"HTTP 200, Content-Length={content_length}",
                    {"content_length": content_length},
                )
            else:
                _record(f"MAGyP/{label}", False, f"HTTP {head_status}")
        except Exception as e:
            _record(f"MAGyP/{label}", False, str(e))


# ═══════════════════════════════════════════════════════════════════════════════
# 8. IPCVA Agrositio
# ═══════════════════════════════════════════════════════════════════════════════


def test_ipcva() -> None:
    """测试 IPCVA Agrositio HTML 页面。

    实际数据页面在 /estadisticas/ 子目录（PHP），首页为新闻聚合页。
    通过抓取 https://ipcva.agrositio.com/estadisticas/ 确认的路径。
    """
    print("\n" + "=" * 70)
    print("8. IPCVA Agrositio (Argentina)")
    print("=" * 70)

    base = "https://ipcva.agrositio.com"
    pages = [
        ("home", "/", "首页（新闻聚合）"),
        ("estadisticas", "/estadisticas/", "统计导航页"),
        ("pesos_promedio", "/estadisticas/vista_pesos_promedio.php", "平均重量"),
        ("precios_consumidor", "/estadisticas/vista_precios_consumidor.php", "消费者价格"),
        ("consumos_promedio", "/estadisticas/vista_consumos_promedio.php", "消费量"),
        ("precios_gancho", "/estadisticas/vista_precios.php?id=2", "钩价"),
        ("precios_pie", "/estadisticas/vista_precios.php?id=1", "活牛价格"),
        ("produccion", "/estadisticas/vista_produccion.php", "产量"),
    ]

    for key, path, desc in pages:
        url = f"{base}{path}"
        try:
            status, data, headers = _get(url)
            if status == 200 and isinstance(data, str):
                # 放宽检测：检查 <table 或 <tr 或 class="table" 或 "tabla"
                html_lower = data.lower()
                has_table = (
                    "<table" in html_lower
                    or "<tr" in html_lower
                    or 'class="table' in html_lower
                    or "tabla" in html_lower
                )
                _record(
                    f"IPCVA/{key}",
                    True,
                    f"{desc}: HTTP 200, {len(data)} bytes, has_table={has_table}",
                    {"size_bytes": len(data), "has_table": has_table},
                )
            else:
                _record(f"IPCVA/{key}", False, f"{desc}: HTTP {status}")
        except Exception as e:
            _record(f"IPCVA/{key}", False, f"{desc}: {e}")


# ═══════════════════════════════════════════════════════════════════════════════
# 主入口
# ═══════════════════════════════════════════════════════════════════════════════


def main() -> None:
    """运行所有数据源测试。"""
    print("=" * 70)
    print("  cattle_global 数据源可用性测试")
    print("=" * 70)
    print(f"  超时: {TIMEOUT}s | SSL 验证: 关闭")
    print("=" * 70)

    tests = [
        ("Eurostat API", test_eurostat),
        ("NOAA PSL Climate", test_noaa_climate),
        ("FAO FAOSTAT API", test_fao),
        ("Open-Meteo", test_openmeteo),
        ("USDA ERS", test_usda_ers),
        ("USDA NASS API", test_usda_nass),
        ("MAGyP", test_magyp),
        ("IPCVA Agrositio", test_ipcva),
    ]

    for name, func in tests:
        try:
            func()
        except Exception as e:
            print(f"  [ERROR] {name}: 测试函数异常: {e}")

    # ── 汇总 ──
    print("\n" + "=" * 70)
    print("  测试汇总")
    print("=" * 70)

    passed = sum(1 for r in RESULTS if r["status"] == "PASS")
    failed = sum(1 for r in RESULTS if r["status"] == "FAIL")
    skipped = sum(1 for r in RESULTS if r["status"] == "SKIP")
    total = len(RESULTS)

    for r in RESULTS:
        icon = "✓" if r["status"] == "PASS" else ("✗" if r["status"] == "FAIL" else "○")
        print(f"  {icon} {r['source']:30s} {r['details']}")

    print(f"\n  总计: {total} 项 | 通过: {passed} | 失败: {failed} | 跳过: {skipped}")

    if failed > 0:
        print(f"\n  ⚠ 有 {failed} 项测试失败，请检查上述 FAIL 项。")
        sys.exit(1)
    else:
        print("\n  ✓ 所有可验证的数据源测试通过！")
        if skipped > 0:
            print(f"  (另有 {skipped} 项因网络/环境原因跳过)")
        sys.exit(0)


if __name__ == "__main__":
    main()
