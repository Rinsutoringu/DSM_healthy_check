"""smartctl -A/-A -j 输出解析。"""

from __future__ import annotations

import json
import re
from typing import Any

from .models import SmartAttributeRow, SmartAttributeType
from .smart_names import get_attribute_name_cn


def _int_or_none(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(str(value).strip(), 0)
    except (TypeError, ValueError):
        match = re.match(r"^[+-]?\d+", str(value).strip())
        return int(match.group()) if match else None


def _raw_string(value: Any) -> str:
    if isinstance(value, dict):
        if value.get("string") is not None:
            return str(value["string"])
        if value.get("value") is not None:
            return str(value["value"])
    return "" if value is None else str(value)


def _attr_type(raw_type: Any = None, flags: Any = None) -> SmartAttributeType:
    if isinstance(flags, dict) and isinstance(flags.get("prefailure"), bool):
        return SmartAttributeType.PRE_FAIL if flags["prefailure"] else SmartAttributeType.OLD_AGE
    text = str(raw_type or (flags.get("string") if isinstance(flags, dict) else "")).lower()
    if "pre-fail" in text or "prefail" in text:
        return SmartAttributeType.PRE_FAIL
    if "old_age" in text or "old-age" in text or "old age" in text:
        return SmartAttributeType.OLD_AGE
    return SmartAttributeType.UNKNOWN


def parse_smart_json(raw: str | dict[str, Any]) -> list[SmartAttributeRow]:
    """解析 smartctl JSON；坏 JSON、缺表或坏行均安全返回已解析结果。"""
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
        table = data.get("ata_smart_attributes", {}).get("table", [])
    except (AttributeError, TypeError, json.JSONDecodeError):
        return []
    rows: list[SmartAttributeRow] = []
    for item in table if isinstance(table, list) else []:
        if not isinstance(item, dict):
            continue
        attr_id = _int_or_none(item.get("id"))
        if attr_id is None:
            continue
        name = str(item.get("name") or "Unknown")
        flags = item.get("flags")
        flag = flags.get("string") if isinstance(flags, dict) else flags
        try:
            rows.append(SmartAttributeRow(
                id=attr_id, name_en=name, name_cn=get_attribute_name_cn(name, attr_id),
                flag=str(flag) if flag is not None else None,
                value=_int_or_none(item.get("value")), worst=_int_or_none(item.get("worst")),
                thresh=_int_or_none(item.get("thresh")),
                attr_type=_attr_type(item.get("type"), flags),
                updated=str(item["updated"]) if item.get("updated") is not None else None,
                when_failed=str(item["when_failed"]) if item.get("when_failed") is not None else None,
                raw_value=_raw_string(item.get("raw")),
            ))
        except (TypeError, ValueError):
            continue
    return rows


def parse_smart_text(raw: str) -> list[SmartAttributeRow]:
    """按空白分词解析 -A 表格，并将 RAW_VALUE 余下内容完整合并。"""
    rows: list[SmartAttributeRow] = []
    for line in (raw or "").splitlines():
        tokens = line.split()
        if len(tokens) < 10 or not re.fullmatch(r"\d+", tokens[0]):
            continue
        # ID, name, flag, value, worst, thresh, type, updated, when_failed, raw...
        attr_id = _int_or_none(tokens[0])
        if attr_id is None:
            continue
        try:
            row = SmartAttributeRow(
                id=attr_id, name_en=tokens[1], name_cn=get_attribute_name_cn(tokens[1], attr_id),
                flag=tokens[2], value=_int_or_none(tokens[3]), worst=_int_or_none(tokens[4]),
                thresh=_int_or_none(tokens[5]), attr_type=_attr_type(tokens[6]),
                updated=tokens[7], when_failed=tokens[8], raw_value=" ".join(tokens[9:]),
            )
            rows.append(row)
        except (TypeError, ValueError):
            continue
    return rows


def parse_smart_attributes(raw_json: str | None, raw_text: str | None) -> list[SmartAttributeRow]:
    """优先 JSON，JSON 无有效属性时回退到纯文本。"""
    if raw_json:
        rows = parse_smart_json(raw_json)
        if rows:
            return rows
    return parse_smart_text(raw_text or "")


def extract_raw_number(raw_value: Any) -> float | None:
    """提取 RAW_VALUE 开头的主数值，例如 ``26 (Min/Max 25/32)`` -> 26.0。"""
    match = re.match(r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))", str(raw_value or ""))
    return float(match.group(1)) if match else None
