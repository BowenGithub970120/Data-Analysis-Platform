"""探索 INAC EXPO Power BI 报告模型，查找市场(mercado)维度字段。"""
import asyncio
import json
import logging
import sys

sys.path.insert(0, r"C:\Users\Scarcity\Desktop\Data-analysis")
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

from backend.src.apps.crawler.cattle_global.infrastructure.adapters.uruguay_adapter import (
    _PBI_EXPO_REPORT,
    _PBI_EXPO_MODEL,
    _pbi_querydata,
    _pbi_build_command,
    _pbi_decode_dsr,
    UA,
)
import aiohttp


async def probe_model():
    """尝试查询模型元数据（触发 DataShapes 错误以获取模型结构）。"""
    async with aiohttp.ClientSession(headers={"User-Agent": UA}) as session:
        # 尝试查询一个不存在的字段，触发 DataShapes 返回模型结构
        c = {"SourceRef": {"Source": "c"}}
        query = {
            "Version": 2,
            "From": [{"Name": "c", "Entity": "CumplidoEstadistico", "Type": 0}],
            "Select": [
                {"Column": {"Expression": c, "Property": "CampoInexistenteXYZ"}, "Name": "x"},
            ],
        }
        body = {
            "version": "1.0.0",
            "queries": [{"Query": _pbi_build_command(query, 1), "QueryId": ""}],
            "cancelQueries": [],
            "modelId": _PBI_EXPO_MODEL,
        }
        headers = {
            "User-Agent": UA,
            "content-type": "application/json;charset=UTF-8",
            "x-powerbi-resourcekey": _PBI_EXPO_REPORT,
            "referer": "https://app.powerbi.com/",
            "origin": "https://app.powerbi.com",
            "accept": "application/json, text/plain, */*",
        }
        try:
            async with session.post(
                "https://wabi-south-central-us-api.analysis.windows.net/public/reports/querydata?synchronous=true",
                data=json.dumps(body),
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=180),
            ) as resp:
                print("HTTP", resp.status)
                payload = json.loads(await resp.text())
                dsr = payload.get("results", [{}])[0].get("result", {}).get("data", {}).get("dsr", {})
                # 打印 DataShapes（模型结构）
                if "DataShapes" in dsr:
                    print(json.dumps(dsr["DataShapes"], ensure_ascii=False, indent=1)[:4000])
                else:
                    print("NO DataShapes, full dsr:", json.dumps(dsr, ensure_ascii=False)[:2000])
        except Exception as e:
            print("ERR:", type(e).__name__, e)


asyncio.run(probe_model())
