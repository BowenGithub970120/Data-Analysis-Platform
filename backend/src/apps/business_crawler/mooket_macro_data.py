"""
牧集宏观数据融合模块（基于现有登录态与数据库，不修改原有牧集爬虫）
- 复用 data/crawler/mooket_auth.json 认证文件
- 复用 market_prices.db 数据库文件
- 通过牧集 factorData API 同步“宏观数据”到新表 mooket_macro_data
"""

from __future__ import annotations

import json
import logging
import random
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib import error as urllib_error
from urllib import request

from backend.src.apps.business_crawler.stealth_utils import random_ua
from backend.src.shared.common.db_path import get_db_path
from backend.src.shared.core.ssrf import guard_request

logger = logging.getLogger(__name__)

_AUTH_FILE = Path(get_db_path("mooket_auth.json"))
_DB_PATH = get_db_path("market_prices.db")
_BASE_URL = "https://gateway.mujidigital.com"
_WEB_URL = "https://web.mooket.com/factorData/index"


class MooketMacroAuthError(RuntimeError):
    """牧集宏观数据认证错误"""


class MooketMacroClient:
    def __init__(self):
        self.auth = self._load_auth()
        self.token_payload = self._extract_token_payload(self.auth)
        self.access_token = (
            self.token_payload.get("access_token")
            or self.token_payload.get("accessToken")
            or self.token_payload.get("token")
            or ""
        ).strip('"')
        self.refresh_token = (
            self.token_payload.get("refresh_token") or self.token_payload.get("refreshToken") or ""
        ).strip('"')
        if not self.access_token:
            raise MooketMacroAuthError("未找到可用的 access token，请先完成牧集登录")

    @staticmethod
    def _load_auth() -> dict[str, Any]:
        if not _AUTH_FILE.exists():
            raise MooketMacroAuthError("未检测到牧集认证文件，请先登录")
        try:
            return json.loads(_AUTH_FILE.read_text(encoding="utf-8"))
        except Exception as exc:
            raise MooketMacroAuthError(f"读取牧集认证文件失败: {exc}") from exc

    @staticmethod
    def _normalize_storage_value(value: Any) -> Any:
        if not isinstance(value, str):
            return value
        text = value.strip()
        if not text:
            return text
        if text and text[0] not in "{[":
            return text
        try:
            return json.loads(text)
        except Exception:
            logger.exception("Unexpected error in mooket_macro_data")

            return text

    @staticmethod
    def _extract_token_payload(auth_data: dict[str, Any]) -> dict[str, Any]:
        candidates: list[Any] = []
        for key in ("token", "auth", "result"):
            if isinstance(auth_data.get(key), dict):
                candidates.append(auth_data[key])

        for storage_key in ("localStorage", "sessionStorage"):
            storage = auth_data.get(storage_key) or {}
            if isinstance(storage, dict):
                candidates.extend(storage.values())

        normalized_candidates = [MooketMacroClient._normalize_storage_value(item) for item in candidates]

        for item in normalized_candidates:
            if isinstance(item, dict) and any(
                k in item
                for k in (
                    "access_token",
                    "accessToken",
                    "refresh_token",
                    "refreshToken",
                    "MUJI_ERP_access_token",
                    "MUJI_ERP_refresh_token",
                    "MUJI_access_token",
                )
            ):
                access_token = (
                    item.get("access_token")
                    or item.get("accessToken")
                    or item.get("token")
                    or item.get("MUJI_ERP_access_token")
                    or item.get("MUJI_access_token")
                )
                refresh_token = (
                    item.get("refresh_token") or item.get("refreshToken") or item.get("MUJI_ERP_refresh_token")
                )
                return {
                    "access_token": access_token,
                    "refresh_token": refresh_token,
                }
            if isinstance(item, str) and len(item) > 20:
                stripped = item.strip()
                if not stripped or stripped[0] not in "{[":
                    continue
                try:
                    parsed = json.loads(item)
                except Exception:
                    logger.exception("Unexpected error in mooket_macro_data")

                    continue
                if isinstance(parsed, dict) and any(
                    k in parsed
                    for k in (
                        "access_token",
                        "accessToken",
                        "refresh_token",
                        "refreshToken",
                        "MUJI_ERP_access_token",
                        "MUJI_ERP_refresh_token",
                        "MUJI_access_token",
                    )
                ):
                    return {
                        "access_token": parsed.get("access_token")
                        or parsed.get("accessToken")
                        or parsed.get("token")
                        or parsed.get("MUJI_ERP_access_token")
                        or parsed.get("MUJI_access_token"),
                        "refresh_token": parsed.get("refresh_token")
                        or parsed.get("refreshToken")
                        or parsed.get("MUJI_ERP_refresh_token"),
                    }

        local_storage = auth_data.get("localStorage") or {}
        if isinstance(local_storage, dict):
            direct_access = MooketMacroClient._normalize_storage_value(
                local_storage.get("MUJI_ERP_access_token")
                or local_storage.get("MUJI_access_token")
                or local_storage.get("access_token")
            )
            direct_refresh = MooketMacroClient._normalize_storage_value(
                local_storage.get("MUJI_ERP_refresh_token") or local_storage.get("refresh_token")
            )
            if direct_access:
                return {
                    "access_token": direct_access,
                    "refresh_token": direct_refresh,
                }

        raise MooketMacroAuthError("认证文件中未找到 token 信息，请重新登录牧集")

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json;charset=UTF-8",
            "Referer": _WEB_URL,
            "Accept": "application/json, text/plain, */*",
            "User-Agent": random_ua(),
            "Sec-Ch-Ua": '"Chromium";v="126", "Google Chrome";v="126", "Not?A_Brand";v="99"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"',
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Origin": "https://web.mooket.com",
        }
        if extra:
            headers.update(extra)
        return headers

    def _request_json(
        self, url: str, *, data: dict[str, Any] | None = None, headers: dict[str, str] | None = None, _retries: int = 3
    ) -> dict[str, Any]:
        body = None if data is None else json.dumps(data).encode("utf-8")
        req = request.Request(url, data=body, headers=self._headers(headers))
        last_exc = None
        for attempt in range(_retries):
            try:
                with request.urlopen(guard_request(req), timeout=20) as resp:
                    payload = json.loads(resp.read())
                break
            except request.HTTPError as exc:
                # HTTPError 是 URLError 的子类，必须在前捕获
                detail = ""
                try:
                    detail = exc.read().decode("utf-8", errors="ignore")
                except Exception as _exc:
                    logger.exception("Suppressed error in mooket_macro_data")
                    detail = exc.reason or ""
                if exc.code in (401, 403):
                    if self.refresh_access_token():
                        req = request.Request(url, data=body, headers=self._headers(headers))
                        with request.urlopen(guard_request(req), timeout=20) as resp:
                            payload = json.loads(resp.read())
                        break
                    else:
                        raise MooketMacroAuthError("牧集登录态已失效，请重新登录后再同步宏观数据") from exc
                else:
                    raise RuntimeError(f"牧集接口请求失败({exc.code}): {detail or exc.reason or url}") from exc
            except (urllib_error.URLError, OSError) as exc:
                last_exc = exc
                if attempt < _retries - 1:
                    wait = 2**attempt
                    logger.warning("牧集 API 请求失败 (尝试 %d/%d): %s，%ds 后重试", attempt + 1, _retries, exc, wait)
                    time.sleep(wait)
                    # 重建 request（旧连接已关闭）
                    req = request.Request(url, data=body, headers=self._headers(headers))
                    continue
                raise RuntimeError(f"牧集接口请求失败(重试 {_retries} 次后): {exc}") from exc
        else:
            raise RuntimeError(f"牧集接口请求失败(重试 {_retries} 次后): {last_exc}") from last_exc
        if payload.get("code") not in (None, 200):
            if str(payload.get("code")) in ("401", "403") and self.refresh_access_token():
                req = request.Request(url, data=body, headers=self._headers(headers))
                with request.urlopen(guard_request(req), timeout=20) as resp:
                    payload = json.loads(resp.read())
            else:
                raise RuntimeError(payload.get("message") or payload.get("msg") or f"牧集接口请求失败: {url}")
        return payload

    def refresh_access_token(self) -> bool:
        if not self.refresh_token:
            return False
        payload = {
            "refreshToken": self.refresh_token,
            "accessToken": self.access_token,
        }
        headers = {
            "Authorization": "Basic bWFsbGVlLW11amktdWFjOm1hbGlTb2FDbGllbnRTZWNyZXQ=",
            "Content-Type": "application/json",
        }
        try:
            result = self._request_json(f"{_BASE_URL}/uac/auth/user/refreshToken", data=payload, headers=headers)
            new_token = (result.get("result") or {}).get("result") or {}
            access = new_token.get("access_token") or new_token.get("accessToken")
            refresh = new_token.get("refresh_token") or new_token.get("refreshToken")
            if not access:
                return False
            self.access_token = access
            if refresh:
                self.refresh_token = refresh
            self._persist_token(new_token)
            return True
        except Exception as exc:
            logger.warning("刷新牧集 access token 失败: %s", exc)
            return False

    def _persist_token(self, token_payload: dict[str, Any]) -> None:
        auth_data = self.auth.copy()
        local_storage = dict(auth_data.get("localStorage") or {})
        local_storage["mooket_macro_token"] = json.dumps(token_payload, ensure_ascii=False)
        auth_data["localStorage"] = local_storage
        auth_data["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        _AUTH_FILE.write_text(json.dumps(auth_data, ensure_ascii=False, indent=2), encoding="utf-8")

    def get_tree(
        self, keyword: str = "", category: list[int] | None = None, freq_list: list[int] | None = None
    ) -> list[dict[str, Any]]:
        payload: dict[str, Any] = {"keyword": keyword, "category": category or [1, 2, 3, 4, 5, 6, 7, 8]}
        if freq_list:
            payload["updateFrequencyList"] = freq_list
        return (
            self._request_json(
                f"{_BASE_URL}/info/infoAppFm/queryAppFactorListWithTree",
                data=payload,
            ).get("result")
            or []
        )

    def get_factor_detail(self, factor_id: str) -> dict[str, Any]:
        return (
            self._request_json(f"{_BASE_URL}/info/infoAppFm/queryAppFactorDetail", data={"factorId": factor_id}).get(
                "result"
            )
            or {}
        )

    def get_record_list(self, factor_id: str, page_num: int = 1, page_size: int = 100) -> dict[str, Any]:
        return (
            self._request_json(
                f"{_BASE_URL}/info/infoAppFm/queryAppInfoFmFactorRecordList",
                data={"id": factor_id, "pageNum": page_num, "pageSize": page_size},
            ).get("result")
            or {}
        )

    def get_all_records(self, factor_id: str, page_size: int = 500, max_records: int = 0) -> list[dict]:
        """获取指标的历史记录（自动翻页，可按条数限制）

        Args:
            factor_id: 指标ID
            page_size: API 每页请求数量
            max_records: 最多获取条数，0=不限制
        """
        all_records: list[dict[str, Any]] = []
        page_num = 1
        while True:
            result = self.get_record_list(factor_id, page_num=page_num, page_size=page_size)
            records = result.get("list") or result.get("records") or []
            # 应用条数上限
            if max_records > 0:
                remaining = max_records - len(all_records)
                if remaining <= 0:
                    break
                if len(records) > remaining:
                    records = records[:remaining]
            all_records.extend(records)
            total_pages = int(result.get("pages", 1) or 1)
            if page_num >= total_pages or (max_records > 0 and len(all_records) >= max_records):
                break
            page_num += 1
        return all_records


def ensure_macro_table() -> None:
    conn = sqlite3.connect(_DB_PATH, timeout=30)
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS mooket_macro_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                factor_id TEXT NOT NULL,
                factor_name TEXT NOT NULL,
                category_path TEXT,
                product_category TEXT,
                origin TEXT,
                feeding_mode TEXT,
                product_name TEXT,
                date TEXT NOT NULL,
                metric_value REAL,
                unit TEXT,
                price_type TEXT,
                compare_date TEXT,
                change_value REAL,
                change_ratio REAL,
                source TEXT NOT NULL DEFAULT 'macro_api',
                raw_json TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(factor_id, date)
            )
            """
        )
        # 兼容旧版数据库：添加 UNIQUE 约束（CREATE TABLE IF NOT EXISTS 不会重建已有表）
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_mooket_macro_factor_date ON mooket_macro_data(factor_id, date)"
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_macro_factor_id ON mooket_macro_data(factor_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_macro_date ON mooket_macro_data(date)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_macro_name ON mooket_macro_data(factor_name)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_mooket_macro_updated_at ON mooket_macro_data(updated_at)")
        # 兼容旧版数据库：追加可能缺失的列（ADD COLUMN 若列已存在会报错，捕获忽略）
        for _col_ddl in [
            "ALTER TABLE mooket_macro_data ADD COLUMN sku_code TEXT",
            "ALTER TABLE mooket_macro_data ADD COLUMN factory_code TEXT",
            "ALTER TABLE mooket_macro_data ADD COLUMN spot_price REAL",
            "ALTER TABLE mooket_macro_data ADD COLUMN supply_type TEXT",
        ]:
            try:
                conn.execute(_col_ddl)
            except Exception as _exc:  # noqa: BLE001 DDL additive migration, column may already exist
                pass  # 列已存在，忽略
        conn.commit()
    finally:
        conn.close()


class MooketMacroSyncService:
    def __init__(self, log_callback=None):
        ensure_macro_table()
        self.client = MooketMacroClient()
        self.stop_flag = False
        self._log = log_callback or (lambda msg: logger.info(msg))

    def stop(self) -> None:
        self.stop_flag = True

    @staticmethod
    def _flatten_tree(nodes: list[dict[str, Any]], prefix: str = "") -> list[dict[str, str]]:
        result: list[dict[str, str]] = []
        for node in nodes or []:
            title = str(node.get("title") or node.get("name") or "").strip()
            factor_id = str(node.get("key") or node.get("id") or "").strip()
            path = f"{prefix}/{title}".strip("/") if title else prefix
            children = node.get("children") or []
            if factor_id and not children:
                result.append({"factor_id": factor_id, "factor_name": title or factor_id, "category_path": prefix})
            if children:
                result.extend(MooketMacroSyncService._flatten_tree(children, path))
        return result

    @staticmethod
    def _to_float(value: Any) -> float | None:
        if value in (None, "", "-"):
            return None
        text = str(value).replace("%", "").replace(",", "").replace("+", "").strip()
        if not text:
            return None
        try:
            return float(text)
        except ValueError:
            return None

    @staticmethod
    def _pick(row: dict[str, Any], *keys: str) -> str:
        for key in keys:
            value = row.get(key)
            if value not in (None, ""):
                return str(value)
        return ""

    @staticmethod
    def _infer_data_category(factor_name: str, category_desc: str) -> str:
        """根据 categoryDesc 或指标名称推断数据分类：猪产品 / 牛产品 / 宏观数据"""
        text = (category_desc or "") + (factor_name or "")
        if "猪" in text:
            return "猪产品"
        if "牛" in text:
            return "牛产品"
        return "宏观数据"

    def sync_macro_data(
        self,
        *,
        keyword: str = "",
        limit: int = 0,
        page_size: int = 0,
        category: list[int] | None = None,
    ) -> dict[str, Any]:
        """同步牧集宏观数据。

        Args:
            keyword: 关键词过滤
            limit: 最多处理因子数量，0=全部
            page_size: 每个因子最多获取条数，0=不限制
            category: 分类ID列表
        """
        self._log("正在获取牧集宏观指标树...")
        tree = self.client.get_tree(keyword=keyword, category=category)
        leaves = self._flatten_tree(tree)
        if limit > 0:
            leaves = leaves[:limit]
        self._log(f"获取到 {len(leaves)} 个指标，开始同步数据...")

        conn = sqlite3.connect(_DB_PATH, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        inserted = 0
        skipped = 0
        processed = 0
        errors = 0

        try:
            for leaf in leaves:
                if self.stop_flag:
                    self._log("同步已停止（用户请求）")
                    break
                factor_id = leaf["factor_id"]
                factor_name = leaf["factor_name"]
                category_path = leaf.get("category_path") or ""  # noqa: F841
                try:
                    detail = self.client.get_factor_detail(factor_id)
                    records = self.client.get_all_records(factor_id, page_size=500, max_records=page_size)
                except Exception as exc:
                    errors += 1
                    self._log(f"获取指标 {factor_id}({factor_name}) 失败，跳过: {exc}")
                    continue

                # ── 正确字段映射（基于实际 API 返回）──────────────────────
                # 单位：measureUnit（如"美元/千克"）
                unit = self._pick(detail, "measureUnit", "unit", "factorUnit", "dataUnit")
                # 数据分类：由 categoryDesc + 指标名称推断（猪产品/牛产品/宏观数据）
                category_desc = self._pick(detail, "categoryDesc", "categoryName")
                product_category = self._infer_data_category(factor_name, category_desc)
                # 产品名称
                product_name = self._pick(detail, "factorName", "name") or factor_name
                # 产地/来源
                origin = self._pick(detail, "origin", "countryName", "resource")
                # 饲养方式
                feeding_mode = self._pick(detail, "feedingMode")
                # 数据周期：updateFrequencyDesc（如"日"/"周"/"月"）
                price_type = self._pick(detail, "updateFrequencyDesc", "updateFrequency") or "宏观指标"
                # 数据来源
                source = self._pick(detail, "source", "resource", "dataSource")
                if not source:
                    # 尝试从 remark 或 description 中解析 HTML 标签
                    import re

                    text_to_search = (
                        str(detail.get("remark", ""))
                        + str(detail.get("description", ""))
                        + str(detail.get("content", ""))
                    )
                    match = re.search(r"数据来源：.*?<span[^>]*>(.*?)</span>", text_to_search)
                    if match:
                        source = match.group(1).strip()
                source = source or "牧集"
                # ─────────────────────────────────────────────────────────

                # 将有效记录按日期排序，便于计算涨跌
                valid_records: list[tuple[str, float]] = []
                for row in records:
                    date = self._pick(
                        row, "marketDate", "updateTime", "date", "recordDate", "statDate", "marketDateDesc"
                    )
                    if not date:
                        continue
                    raw_value = (
                        row.get("recordValue")
                        if row.get("recordValue") is not None
                        else row.get("value")
                        if row.get("value") is not None
                        else row.get("dataValue")
                    )
                    if raw_value is None:
                        continue
                    mv = self._to_float(raw_value)
                    if mv is None:
                        continue
                    valid_records.append((date, mv, row))

                # 按日期升序排列，计算相邻涨跌
                valid_records.sort(key=lambda x: x[0])

                for idx, (date, metric_value, row) in enumerate(valid_records):
                    # 涨跌：与前一条记录相比
                    if idx > 0:
                        prev_value = valid_records[idx - 1][1]
                        if prev_value and prev_value != 0:
                            change_value: float | None = round(metric_value - prev_value, 6)
                            change_ratio: float | None = round((metric_value - prev_value) / prev_value * 100, 4)
                        else:
                            change_value = None
                            change_ratio = None
                    else:
                        change_value = None
                        change_ratio = None

                    compare_date = self._pick(row, "compareDate", "baseDate")
                    raw_json = json.dumps({"detail": detail, "record": row}, ensure_ascii=False)

                    conn.execute(
                        """
                        INSERT INTO mooket_macro_data (
                            factor_id, factor_name, category_path, product_category, origin,
                            feeding_mode, product_name, date, metric_value, unit, price_type,
                            compare_date, change_value, change_ratio, source, raw_json,
                            created_at, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(factor_id, date) DO NOTHING
                        """,
                        (
                            factor_id,
                            factor_name,
                            leaf.get("category_path", ""),
                            product_category,
                            origin,
                            feeding_mode,
                            product_name,
                            date,
                            metric_value,
                            unit,
                            price_type,
                            compare_date,
                            change_value,
                            change_ratio,
                            source,
                            raw_json,
                            now,
                            now,
                        ),
                    )
                    if conn.execute("SELECT changes()").fetchone()[0] > 0:
                        inserted += 1
                    else:
                        skipped += 1
                processed += 1
                if processed % 5 == 0 or processed == len(leaves):
                    self._log(
                        f"宏观数据同步: {processed}/{len(leaves)} 指标, 新增{inserted}, 跳过{skipped}, 失败{errors}"
                    )
                if self.stop_flag:
                    self._log(f"收到停止信号，已处理 {factor_id}")
                    break
                # 因子间随机间隔，模拟用户浏览行为
                time.sleep(random.uniform(1.5, 4.0))
            conn.commit()
            return {
                "success": True,
                "processed_factors": processed,
                "inserted": inserted,
                "skipped": skipped,
                "errors": errors,
                "total_factors": len(leaves),
                "stopped": self.stop_flag,
                "message": "牧集宏观数据同步已停止" if self.stop_flag else "牧集宏观数据同步完成",
            }
        finally:
            conn.close()
