"""
因子服务 — PDF 导出
===================
从 factor_service.py 提取的 export_factor_pdf。
"""

from __future__ import annotations

import base64
import io
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def export_factor_pdf(
    factor_name: str,
    symbol: str,
    period: str,
    ic_stats: dict[str, Any] | None = None,
    factor_stats: list[dict[str, Any]] | None = None,
    ic_series: list[float] | None = None,
) -> dict[str, Any]:
    """生成因子分析 PDF 报告，返回 base64 编码内容 + 文件名。"""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"因子分析报告：{factor_name}", styles["Title"]),
        Spacer(1, 12),
        Paragraph(f"标的：{symbol}　周期：{period}", styles["Normal"]),
        Spacer(1, 12),
    ]

    if ic_stats:
        story.append(Paragraph("IC 统计摘要", styles["Heading2"]))
        ic_data = [["指标", "值"]]
        for key, value in ic_stats.items():
            display = f"{value:.4f}" if isinstance(value, int | float) else str(value)
            ic_data.append([str(key), display])
        ic_table = Table(ic_data, colWidths=[150, 220])
        ic_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563eb")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                ]
            )
        )
        story.extend([ic_table, Spacer(1, 16)])

    if factor_stats:
        story.append(Paragraph("因子描述统计", styles["Heading2"]))
        stat_data = [["统计项", "值"]]
        for item in factor_stats:
            stat_data.append([str(item.get("name", "--")), str(item.get("value", "--"))])
        stat_table = Table(stat_data, colWidths=[150, 220])
        stat_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                ]
            )
        )
        story.extend([stat_table, Spacer(1, 16)])

    if ic_series:
        story.append(Paragraph("IC 时序摘要", styles["Heading2"]))
        story.append(
            Paragraph(
                f"样本点数：{len(ic_series)}；首尾 5 个值：{', '.join(f'{v:.4f}' for v in ic_series[:5])}",
                styles["Normal"],
            )
        )

    doc.build(story)
    buffer.seek(0)
    encoded = base64.b64encode(buffer.read()).decode("utf-8")
    filename = f"factor_report_{factor_name}_{symbol}_{period}.pdf"
    return {"pdf_base64": encoded, "filename": filename}
