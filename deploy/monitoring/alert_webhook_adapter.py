"""
告警 Webhook 适配器 — 将 Prometheus AlertManager 告警转发到飞书/企微

使用方式：
  1. 启动此服务：python alert_webhook_adapter.py --port 9099
  2. 在 AlertManager 中配置 webhook_configs.url 指向 http://localhost:9099/alert
  3. 设置环境变量：
     - FEISHU_WEBHOOK_URL：飞书机器人 Webhook 地址
     - WECOM_WEBHOOK_URL：企微机器人 Webhook 地址（可选）

依赖：pip install fastapi uvicorn httpx
"""

import logging
import os
from datetime import datetime

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="Alert Webhook Adapter")

FEISHU_WEBHOOK_URL = os.getenv("FEISHU_WEBHOOK_URL", "")
WECOM_WEBHOOK_URL = os.getenv("WECOM_WEBHOOK_URL", "")


def format_feishu_card(alerts: list[dict]) -> dict:
    """将 AlertManager 告警转为飞书富文本消息卡片"""
    elements = []
    for alert in alerts:
        status = alert.get("status", "firing")
        labels = alert.get("labels", {})
        annotations = alert.get("annotations", {})

        severity = labels.get("severity", "unknown")
        alert_name = labels.get("alertname", "Unknown")
        summary = annotations.get("summary", "无摘要")
        description = annotations.get("description", "")

        # 状态图标
        icon = "[BLOCKER]" if status == "firing" else "🟢"
        sev_icon = {"critical": "[CRITICAL]", "warning": "[WARN]"}.get(severity, "[INFO]")

        elements.append(
            {
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"{icon} **{alert_name}** {sev_icon}`{severity}`\n{summary}\n{description}",
                },
            }
        )

    return {
        "msg_type": "interactive",
        "card": {
            "header": {
                "title": {
                    "tag": "plain_text",
                    "content": f"🚨 ART 平台告警 ({len(alerts)} 条)",
                },
                "template": "red" if any(a.get("status") == "firing" for a in alerts) else "green",
            },
            "elements": elements,
        },
    }


def format_wecom_markdown(alerts: list[dict]) -> dict:
    """将 AlertManager 告警转为企微 Markdown 消息"""
    lines = ["## 🚨 ART 平台告警\n"]
    for alert in alerts:
        status = alert.get("status", "firing")
        labels = alert.get("labels", {})
        annotations = alert.get("annotations", {})

        severity = labels.get("severity", "unknown")
        alert_name = labels.get("alertname", "Unknown")
        summary = annotations.get("summary", "无摘要")

        icon = "[BLOCKER]" if status == "firing" else "🟢"
        lines.append(f"{icon} **{alert_name}** [{severity}]")
        lines.append(f"> {summary}\n")

    return {
        "msgtype": "markdown",
        "markdown": {"content": "\n".join(lines)},
    }


async def send_to_feishu(payload: dict) -> None:
    """发送到飞书 Webhook"""
    if not FEISHU_WEBHOOK_URL:
        logger.warning("FEISHU_WEBHOOK_URL 未配置，跳过飞书通知")
        return
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(FEISHU_WEBHOOK_URL, json=payload)
            logger.info(f"飞书通知发送: {resp.status_code}")
    except Exception as e:
        logger.error(f"飞书通知发送失败: {e}")


async def send_to_wecom(payload: dict) -> None:
    """发送到企微 Webhook"""
    if not WECOM_WEBHOOK_URL:
        logger.warning("WECOM_WEBHOOK_URL 未配置，跳过企微通知")
        return
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(WECOM_WEBHOOK_URL, json=payload)
            logger.info(f"企微通知发送: {resp.status_code}")
    except Exception as e:
        logger.error(f"企微通知发送失败: {e}")


@app.post("/alert")
async def receive_alert(request: Request):
    """接收 AlertManager Webhook 并转发"""
    body = await request.json()

    alerts = body.get("alerts", [])
    if not alerts:
        return JSONResponse({"status": "no alerts"})

    logger.info(f"收到 {len(alerts)} 条告警")

    # 并行发送
    feishu_payload = format_feishu_card(alerts)
    wecom_payload = format_wecom_markdown(alerts)

    await send_to_feishu(feishu_payload)
    await send_to_wecom(wecom_payload)

    return JSONResponse({"status": "ok", "count": len(alerts)})


@app.get("/health")
async def health():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=9099)
    args = parser.parse_args()

    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=args.port)
