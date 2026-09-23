from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.src.apps.backtest.infrastructure.report_exporter import (
    generate_excel_report,
    generate_html_report,
    generate_pdf_report,
)
from backend.src.shared.core.auth import get_current_user

router = APIRouter(prefix="/api/v1/reports", tags=["报告导出"], dependencies=[Depends(get_current_user)])


class ReportRequest(BaseModel):
    backtest_result: dict[str, Any] = Field(default_factory=dict)
    format: str = Field(default="html")


@router.post("/export")
async def export_report(body: ReportRequest):
    payload = body.backtest_result or {}
    fmt = body.format.lower()

    if fmt == "html":
        content = generate_html_report(payload).encode("utf-8")
        return StreamingResponse(
            iter([content]),
            media_type="text/html; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=backtest_report.html"},
        )

    if fmt == "excel":
        content = generate_excel_report(payload)
        return StreamingResponse(
            iter([content]),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=backtest_report.xlsx"},
        )

    if fmt == "pdf":
        try:
            content = generate_pdf_report(payload)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return StreamingResponse(
            iter([content]),
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=backtest_report.pdf"},
        )

    raise HTTPException(status_code=400, detail=f"不支持的格式: {body.format}")
