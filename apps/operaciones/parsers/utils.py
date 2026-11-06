"""Utilidades de fecha/hora para los parsers de documentos."""

from __future__ import annotations

from datetime import date, datetime, time


def to_date(val) -> date | None:
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    try:
        return datetime.strptime(str(val).strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def to_time(val) -> time | None:
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        return val.time()
    if isinstance(val, time):
        return val
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(str(val).strip(), fmt).time()
        except ValueError:
            continue
    return None


def to_str(val) -> str:
    if val is None:
        return ""
    return str(val).strip()