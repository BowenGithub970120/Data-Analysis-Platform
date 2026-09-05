"""测试 MLA API 各 report 最新数据。"""
import json
import urllib.request

for rpt, fd, td in [
    (3, "2026-07-01", "2026-08-29"),
    (3, "2026-06-01", "2026-08-29"),
    (7, "2026-07-01", "2026-08-29"),
    (10, "2026-07-01", "2026-08-29"),
]:
    url = f"https://api-mlastatistics.mla.com.au/report/{rpt}?fromDate={fd}&toDate={td}&page=1"
    try:
        r = urllib.request.urlopen(url, timeout=20)
        d = json.load(r)
        data = d.get("data", [])
        dates = sorted(
            {
                str(
                    x.get("result_date")
                    or x.get("report_date")
                    or x.get("indicator_date")
                    or x.get("calendar_date")
                    or ""
                )
                for x in data
            }
        )[-3:]
        total = d.get("total number rows")
        print(f"report{rpt} {fd}~{td}: total={total} rows={len(data)} latest={dates}")
    except Exception as e:  # noqa: BLE001
        print(f"report{rpt}: ERR {e}")
