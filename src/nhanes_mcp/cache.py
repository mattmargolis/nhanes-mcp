"""
Disk cache for NHANES XPT files and codebook HTML.
Cache root: ~/.cache/nhanes_mcp/
TTL: 7 days
"""

import hashlib
import json
import os
import time
from pathlib import Path

CACHE_DIR = Path.home() / ".cache" / "nhanes_mcp"
RESULTS_DIR = CACHE_DIR / "results"
TTL_SECONDS = 7 * 24 * 3600  # 7 days


def _ensure_dirs() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def _cache_key(table: str, year_range: str) -> str:
    raw = f"{table.upper()}_{year_range}"
    return hashlib.md5(raw.encode()).hexdigest()


def xpt_path(table: str, year_range: str) -> Path:
    _ensure_dirs()
    key = _cache_key(table, year_range)
    return CACHE_DIR / f"{key}.xpt"


def html_path(table: str, year_range: str) -> Path:
    _ensure_dirs()
    key = _cache_key(table, year_range)
    return CACHE_DIR / f"{key}.html"


def is_fresh(path: Path) -> bool:
    if not path.exists():
        return False
    age = time.time() - path.stat().st_mtime
    return age < TTL_SECONDS


def save_result(label: str, data: list[dict]) -> Path:
    _ensure_dirs()
    safe_label = label.replace("/", "_").replace("\\", "_")
    out_path = RESULTS_DIR / f"{safe_label}.json"
    out_path.write_text(json.dumps(data, default=str), encoding="utf-8")
    return out_path


def get_result_path(label: str) -> Path:
    safe_label = label.replace("/", "_").replace("\\", "_")
    return RESULTS_DIR / f"{safe_label}.json"
