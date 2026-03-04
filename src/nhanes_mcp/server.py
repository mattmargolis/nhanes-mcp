"""
FastMCP server with all NHANES tool definitions.
"""

import json
from pathlib import Path

import mcp
from mcp.server.fastmcp import FastMCP

from . import cache
from .crosswalk import lookup_crosswalk
from .nhanes import CYCLE_YEAR_RANGES, KNOWN_TABLES, download_xpt, get_codebook, search_variables

mcp_server = FastMCP("nhanes")

MAX_INLINE_ROWS = 500


def _df_to_output(df, label: str) -> dict:
    """Return inline JSON if ≤500 rows, else write to cache and return path."""
    records = df.to_dict(orient="records")
    if len(records) <= MAX_INLINE_ROWS:
        return {"row_count": len(records), "data": records}
    out_path = cache.save_result(label, records)
    return {
        "row_count": len(records),
        "message": f"Result too large for inline display ({len(records)} rows). Saved to:",
        "path": str(out_path),
    }


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------


@mcp_server.tool()
def list_cycles() -> dict:
    """
    Return available NHANES cycles with year ranges and key caveats.

    Returns info on cycles J (2017-18) and L (2021-22).
    """
    return {
        "cycles": [
            {
                "cycle": "J",
                "year_range": "2017-2018",
                "caveats": [
                    "Blood pressure via auscultatory method (BPX_J: BPXSY1/2/3, BPXDI1/2/3)",
                    "Triglycerides variable: LBXTR (TRIGLY_J)",
                    "HTN meds: BPQ050A (BPQ_J)",
                ],
            },
            {
                "cycle": "L",
                "year_range": "2021-2022",
                "caveats": [
                    "Blood pressure via oscillometric method (BPXO_L: BPXOSY1/2/3, BPXODI1/2/3) — NOT directly comparable to cycle J",
                    "Triglycerides variable renamed to LBXTLG (TRIGLY_L)",
                    "HTN meds: BPQ150 (BPQ_L)",
                    "COVID-19 pandemic may have affected participation and data collection",
                ],
            },
        ]
    }


@mcp_server.tool()
def list_tables(cycle: str, component: str | None = None) -> dict:
    """
    List known NHANES tables for a cycle, optionally filtered by component.

    Args:
        cycle: Cycle letter — 'J' (2017-18) or 'L' (2021-22).
        component: Optional filter — one of 'demographics', 'examination',
                   'laboratory', 'questionnaire', 'dietary'.
    """
    cycle = cycle.upper()
    if cycle not in KNOWN_TABLES:
        return {"error": f"Unknown cycle '{cycle}'. Supported: {list(KNOWN_TABLES)}"}

    tables_by_component = KNOWN_TABLES[cycle]

    if component:
        comp = component.lower()
        if comp not in tables_by_component:
            return {
                "error": f"Unknown component '{component}'. "
                f"Supported: {list(tables_by_component)}"
            }
        return {"cycle": cycle, "component": comp, "tables": tables_by_component[comp]}

    return {
        "cycle": cycle,
        "year_range": CYCLE_YEAR_RANGES[cycle],
        "tables": tables_by_component,
    }


@mcp_server.tool()
def get_codebook_tool(table: str, cycle: str) -> dict:
    """
    Fetch and parse the CDC codebook for an NHANES table.

    Returns variable names, descriptions, and coded value tables.

    Args:
        table: NHANES table name, e.g. 'DEMO_J' or 'BMX_L'.
        cycle: Cycle letter — 'J' (2017-18) or 'L' (2021-22).
    """
    try:
        variables = get_codebook(table, cycle)
        return {
            "table": table.upper(),
            "cycle": cycle.upper(),
            "variable_count": len(variables),
            "variables": variables,
        }
    except Exception as exc:
        return {"error": str(exc)}


@mcp_server.tool()
def search_variables_tool(query: str, cycle: str | None = None) -> dict:
    """
    Search for NHANES variables by keyword.

    Scrapes the CDC variable search endpoint.

    Args:
        query: Search term, e.g. 'triglycerides', 'blood pressure', 'BMI'.
        cycle: Optional cycle filter — 'J' or 'L'.
    """
    try:
        results = search_variables(query, cycle)
        return {"query": query, "result_count": len(results), "results": results}
    except Exception as exc:
        return {"error": str(exc)}


@mcp_server.tool()
def get_data(
    table: str,
    cycle: str,
    variables: list[str] | None = None,
    max_rows: int | None = None,
) -> dict:
    """
    Download an NHANES XPT file and return records.

    Returns data inline if ≤500 rows, otherwise writes JSON to cache and
    returns the file path.

    Args:
        table: NHANES table name, e.g. 'DEMO_J'.
        cycle: Cycle letter — 'J' or 'L'.
        variables: Optional list of column names to return (default: all).
        max_rows: Optional row limit.
    """
    try:
        df = download_xpt(table, cycle)

        if variables:
            missing = [v for v in variables if v not in df.columns]
            existing = [v for v in variables if v in df.columns]
            df = df[existing]
            if missing:
                pass  # will note below

        if max_rows:
            df = df.head(max_rows)

        label = f"{table}_{cycle}"
        if variables:
            label += "_" + "_".join(variables[:4])

        result = _df_to_output(df, label)

        if variables:
            missing = [v for v in variables if v not in df.columns]
            if missing:
                result["missing_variables"] = missing

        result["table"] = table.upper()
        result["cycle"] = cycle.upper()
        result["total_columns"] = len(df.columns)
        result["columns"] = list(df.columns)
        return result
    except Exception as exc:
        return {"error": str(exc)}


@mcp_server.tool()
def get_crosswalk(variable: str | None = None, concept: str | None = None) -> dict:
    """
    Look up cross-cycle variable renames between NHANES cycles J and L.

    Provide either a variable name (e.g. 'LBXTR') or a concept keyword
    (e.g. 'triglycerides', 'blood pressure').

    Args:
        variable: Exact variable name to look up (case-insensitive).
        concept: Keyword to search concept descriptions.
    """
    if not variable and not concept:
        entries = lookup_crosswalk()
        return {"all_entries": entries}

    entries = lookup_crosswalk(variable=variable, concept=concept)
    if not entries:
        return {
            "found": False,
            "message": f"No crosswalk entry found for variable='{variable}' concept='{concept}'",
        }
    return {"found": True, "entries": entries}


@mcp_server.tool()
def merge_data(
    table1: str,
    table2: str,
    cycle: str,
    variables: list[str] | None = None,
) -> dict:
    """
    Download two NHANES tables and SEQN-join them, returning merged records.

    Args:
        table1: First table name, e.g. 'DEMO_J'.
        table2: Second table name, e.g. 'BMX_J'.
        cycle: Cycle letter — 'J' or 'L'.
        variables: Optional list of columns to keep after merge.
                   Always includes SEQN.
    """
    try:
        df1 = download_xpt(table1, cycle)
        df2 = download_xpt(table2, cycle)

        if "SEQN" not in df1.columns:
            return {"error": f"SEQN not found in {table1}"}
        if "SEQN" not in df2.columns:
            return {"error": f"SEQN not found in {table2}"}

        merged = df1.merge(df2, on="SEQN", how="inner", suffixes=(f"_{table1}", f"_{table2}"))

        if variables:
            keep = ["SEQN"] + [v for v in variables if v != "SEQN"]
            missing = [v for v in keep if v not in merged.columns]
            existing = [v for v in keep if v in merged.columns]
            merged = merged[existing]

        label = f"merge_{table1}_{table2}_{cycle}"
        result = _df_to_output(merged, label)
        result.update(
            {
                "table1": table1.upper(),
                "table2": table2.upper(),
                "cycle": cycle.upper(),
                "columns": list(merged.columns),
            }
        )
        if variables:
            missing = [v for v in variables if v not in merged.columns]
            if missing:
                result["missing_variables"] = missing
        return result
    except Exception as exc:
        return {"error": str(exc)}
