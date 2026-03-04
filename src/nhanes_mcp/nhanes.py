"""
NHANES data access: XPT download, codebook HTML parse, CDC variable search.
"""

import io
import json
from pathlib import Path

import bs4
import pandas as pd
import pyreadstat
import requests

from . import cache

# CDC URL patterns
_XPT_URL = "https://wwwn.cdc.gov/Nchs/Nhanes/{year_range}/{table}.XPT"
_CODEBOOK_URL = "https://wwwn.cdc.gov/Nchs/Nhanes/{year_range}/{table}.htm"
_SEARCH_URL = "https://wwwn.cdc.gov/nchs/nhanes/search/variablelist.aspx"

CYCLE_YEAR_RANGES = {
    "J": "2017-2018",
    "L": "2021-2022",
}

# Known tables by component (non-exhaustive; enough for autocomplete / list_tables)
KNOWN_TABLES: dict[str, dict[str, list[str]]] = {
    "J": {
        "demographics": ["DEMO_J"],
        "examination": ["BMX_J", "BPX_J", "DXXAAC_J", "DXXFEM_J", "DXXSPN_J", "DXXBMD_J"],
        "laboratory": ["TRIGLY_J", "HDL_J", "TCHOL_J", "GLU_J", "GHB_J", "INS_J", "BIOPRO_J"],
        "questionnaire": ["BPQ_J", "DIQ_J", "MCQ_J", "PAQ_J", "SMQ_J", "ALQ_J", "DBQ_J"],
        "dietary": ["DR1TOT_J", "DR2TOT_J"],
    },
    "L": {
        "demographics": ["DEMO_L"],
        "examination": ["BMX_L", "BPXO_L", "DXXAAC_L", "DXXFEM_L", "DXXSPN_L", "DXXBMD_L"],
        "laboratory": ["TRIGLY_L", "HDL_L", "TCHOL_L", "GLU_L", "GHB_L", "INS_L", "BIOPRO_L"],
        "questionnaire": ["BPQ_L", "DIQ_L", "MCQ_L", "PAQ_L", "SMQ_L", "ALQ_L", "DBQ_L"],
        "dietary": ["DR1TOT_L", "DR2TOT_L"],
    },
}


def _year_range(cycle: str) -> str:
    yr = CYCLE_YEAR_RANGES.get(cycle.upper())
    if not yr:
        raise ValueError(f"Unknown cycle '{cycle}'. Supported: {list(CYCLE_YEAR_RANGES)}")
    return yr


def download_xpt(table: str, cycle: str) -> pd.DataFrame:
    """Download (or load from cache) an NHANES XPT file and return a DataFrame."""
    year_range = _year_range(cycle)
    xpt_file = cache.xpt_path(table, year_range)

    if not cache.is_fresh(xpt_file):
        url = _XPT_URL.format(year_range=year_range, table=table.upper())
        resp = requests.get(url, timeout=60)
        resp.raise_for_status()
        xpt_file.write_bytes(resp.content)

    df, meta = pyreadstat.read_xport(str(xpt_file))
    return df


def get_codebook(table: str, cycle: str) -> list[dict]:
    """Fetch and parse CDC codebook HTML. Returns list of variable dicts."""
    year_range = _year_range(cycle)
    html_file = cache.html_path(table, year_range)

    if not cache.is_fresh(html_file):
        url = _CODEBOOK_URL.format(year_range=year_range, table=table.upper())
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        html_file.write_bytes(resp.content)

    soup = bs4.BeautifulSoup(html_file.read_bytes(), "lxml")
    variables = []

    # CDC codebook structure: each variable is a <div class="pagebreak"> section
    for section in soup.find_all("div", class_="pagebreak"):
        h3 = section.find("h3")
        if not h3:
            continue
        name_tag = h3.find("a", id=True)
        var_name = name_tag["id"].strip() if name_tag else h3.get_text(strip=True)

        desc_tag = section.find("dl")
        description = ""
        if desc_tag:
            # First <dd> usually has the label/description
            dd = desc_tag.find("dd")
            if dd:
                description = dd.get_text(" ", strip=True)

        # Value table (coded responses)
        value_table = []
        tbl = section.find("table")
        if tbl:
            headers = [th.get_text(strip=True) for th in tbl.find_all("th")]
            for row in tbl.find_all("tr")[1:]:
                cells = [td.get_text(strip=True) for td in row.find_all("td")]
                if cells:
                    value_table.append(dict(zip(headers, cells)))

        variables.append(
            {
                "variable": var_name,
                "description": description,
                "value_table": value_table,
            }
        )

    return variables


def search_variables(query: str, cycle: str | None = None) -> list[dict]:
    """
    Scrape CDC variable search endpoint for NHANES variables matching query.
    Returns list of {variable, description, table, cycle, component} dicts.
    """
    params = {
        "search[0][Variable]": query,
        "search[0][CycleBeginYear]": "",
        "search[0][CycleEndYear]": "",
        "search[0][Component]": "",
        "search[0][UseConstraints]": "",
        "format": "json",
    }

    # Try JSON endpoint first
    json_url = "https://wwwn.cdc.gov/nchs/nhanes/search/variableresults.aspx"
    try:
        resp = requests.get(json_url, params={"search": query, "format": "json"}, timeout=30)
        if resp.ok:
            try:
                data = resp.json()
                results = []
                items = data if isinstance(data, list) else data.get("Items", [])
                for item in items:
                    result = {
                        "variable": item.get("Variable", ""),
                        "description": item.get("SasLabel", item.get("Description", "")),
                        "table": item.get("DataFileName", ""),
                        "cycle": item.get("EndYear", ""),
                        "component": item.get("Component", ""),
                    }
                    if cycle:
                        target_year = CYCLE_YEAR_RANGES.get(cycle.upper(), "")
                        end_year = target_year.split("-")[-1] if target_year else ""
                        if str(result["cycle"]) != end_year:
                            continue
                    results.append(result)
                if results:
                    return results
            except json.JSONDecodeError:
                pass
    except requests.RequestException:
        pass

    # Fallback: scrape HTML GridView
    resp = requests.get(
        _SEARCH_URL,
        params={"SearchTerms": query},
        timeout=30,
    )
    resp.raise_for_status()
    soup = bs4.BeautifulSoup(resp.text, "lxml")
    results = []

    grid = soup.find("table", id=lambda x: x and "GridView" in x)
    if grid:
        headers = [th.get_text(strip=True) for th in grid.find_all("th")]
        for row in grid.find_all("tr")[1:]:
            cells = [td.get_text(strip=True) for td in row.find_all("td")]
            if not cells:
                continue
            row_dict = dict(zip(headers, cells))
            result = {
                "variable": row_dict.get("Variable Name", ""),
                "description": row_dict.get("SAS Label", row_dict.get("Variable Description", "")),
                "table": row_dict.get("Data File Name", ""),
                "cycle": row_dict.get("End Year", ""),
                "component": row_dict.get("Component", ""),
            }
            if cycle:
                target_year = CYCLE_YEAR_RANGES.get(cycle.upper(), "")
                end_year = target_year.split("-")[-1] if target_year else ""
                if str(result["cycle"]) != end_year:
                    continue
            results.append(result)

    return results
