from __future__ import annotations

import io
import json
from datetime import datetime
from typing import Any

from openpyxl import Workbook

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfgen import canvas

    REPORTLAB_AVAILABLE = True
except ImportError:  # pragma: no cover - optional dependency fallback
    A4 = None
    pdfmetrics = None
    UnicodeCIDFont = None
    canvas = None
    REPORTLAB_AVAILABLE = False


def _safe_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)


def generate_html_report(backtest_result: dict[str, Any]) -> str:
    summary = backtest_result.get("summary", {}) or {}
    trades = backtest_result.get("trades", []) or []
    metrics_rows = "".join(f"<tr><td>{key}</td><td>{value}</td></tr>" for key, value in summary.items())
    trade_rows = "".join(
        f"<tr><td>{item.get('date', '')}</td><td>{item.get('side', '')}</td><td>{item.get('price', '')}</td><td>{item.get('volume', '')}</td></tr>"
        for item in trades[:100]
    )
    return f"""
<!doctype html>
<html lang=\"zh-CN\">
<head>
  <meta charset=\"UTF-8\" />
  <title>回测报告</title>
  <style>
    body {{ font-family: 'Segoe UI', 'PingFang SC', sans-serif; margin: 24px; color: #0f172a; }}
    h1, h2 {{ margin-bottom: 12px; }}
    .meta {{ color: #64748b; margin-bottom: 20px; }}
    table {{ width: 100%; border-collapse: collapse; margin-bottom: 24px; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 8px 10px; text-align: left; }}
    th {{ background: #e2e8f0; }}
    pre {{ background: #0f172a; color: #e2e8f0; padding: 16px; border-radius: 10px; overflow: auto; }}
  </style>
</head>
<body>
  <h1>量化回测报告</h1>
  <div class=\"meta\">生成时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</div>
  <h2>摘要指标</h2>
  <table>
    <thead><tr><th>指标</th><th>值</th></tr></thead>
    <tbody>{metrics_rows or '<tr><td colspan="2">无数据</td></tr>'}</tbody>
  </table>
  <h2>交易记录（前100条）</h2>
  <table>
    <thead><tr><th>日期</th><th>方向</th><th>价格</th><th>数量</th></tr></thead>
    <tbody>{trade_rows or '<tr><td colspan="4">无交易记录</td></tr>'}</tbody>
  </table>
  <h2>原始数据</h2>
  <pre>{_safe_json(backtest_result)}</pre>
</body>
</html>
""".strip()


def generate_excel_report(backtest_result: dict[str, Any]) -> bytes:
    workbook = Workbook()
    summary_sheet = workbook.active
    summary_sheet.title = "Summary"
    summary_sheet.append(["Metric", "Value"])
    for key, value in (backtest_result.get("summary", {}) or {}).items():
        summary_sheet.append([key, value])

    trades_sheet = workbook.create_sheet("Trades")
    trades_sheet.append(["date", "side", "price", "volume", "amount", "commission", "pnl"])
    for row in backtest_result.get("trades", []) or []:
        trades_sheet.append(
            [
                row.get("date"),
                row.get("side"),
                row.get("price"),
                row.get("volume"),
                row.get("amount"),
                row.get("commission"),
                row.get("pnl"),
            ]
        )

    equity_sheet = workbook.create_sheet("EquityCurve")
    equity_sheet.append(["date", "value"])
    for row in backtest_result.get("equity_curve", []) or []:
        equity_sheet.append([row.get("date"), row.get("value")])

    raw_sheet = workbook.create_sheet("RawJSON")
    raw_sheet.append(["payload"])
    raw_sheet.append([_safe_json(backtest_result)])

    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def generate_pdf_report(backtest_result: dict[str, Any]) -> bytes:
    if not REPORTLAB_AVAILABLE:
        raise RuntimeError("PDF 导出依赖 reportlab，当前环境未安装该依赖")

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    pdf.setFont("STSong-Light", 12)

    y = 800
    pdf.drawString(40, y, "量化回测报告")
    y -= 24
    pdf.drawString(40, y, f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    y -= 30
    pdf.drawString(40, y, "摘要指标：")
    y -= 20
    for key, value in list((backtest_result.get("summary", {}) or {}).items())[:20]:
        pdf.drawString(48, y, f"{key}: {value}")
        y -= 18
        if y < 80:
            pdf.showPage()
            pdf.setFont("STSong-Light", 12)
            y = 800

    pdf.drawString(40, y, "交易记录（前20条）：")
    y -= 20
    for row in (backtest_result.get("trades", []) or [])[:20]:
        text = (
            f"{row.get('date', '')} {row.get('side', '')} price={row.get('price', '')} volume={row.get('volume', '')}"
        )
        pdf.drawString(48, y, text[:90])
        y -= 18
        if y < 80:
            pdf.showPage()
            pdf.setFont("STSong-Light", 12)
            y = 800

    pdf.save()
    return buffer.getvalue()
