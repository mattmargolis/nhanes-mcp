# nhanes-mcp

Local MCP server for accessing NHANES (National Health and Nutrition Examination Survey) data
directly from Claude Code.

## Features

- Download and cache NHANES XPT files (7-day TTL at `~/.cache/nhanes_mcp/`)
- Parse CDC codebook HTML for variable descriptions
- Search CDC variable registry
- Cross-cycle variable crosswalk (J/2017-18 ↔ L/2021-22)
- SEQN-join merges between tables

## Supported Cycles

| Cycle | Year Range | Key Caveats |
|-------|------------|-------------|
| J | 2017-2018 | Auscultatory BP (BPX_J), LBXTR triglycerides, BPQ050A HTN meds |
| L | 2021-2022 | Oscillometric BP (BPXO_L, **not directly comparable to J**), LBXTLG triglycerides, BPQ150 HTN meds |

## Tools

| Tool | Purpose |
|------|---------|
| `list_cycles` | Cycle info with caveats |
| `list_tables(cycle, component?)` | Known tables, filterable by component |
| `get_codebook_tool(table, cycle)` | Variable descriptions from CDC codebook |
| `search_variables_tool(query, cycle?)` | CDC variable search |
| `get_data(table, cycle, variables?, max_rows?)` | Download XPT + return records |
| `get_crosswalk(variable?, concept?)` | Cross-cycle variable rename lookup |
| `merge_data(table1, table2, cycle, variables?)` | SEQN-join two tables |

## Installation

```bash
pip install -e ~/Documents/nhanes-mcp
```

## Registration with Claude Code

```bash
claude mcp add nhanes -- python -m nhanes_mcp
```

## Usage Examples

```
list the NHANES tables for cycle J
get the crosswalk for LBXTR
get SEQN, RIDAGEYR, RIAGENDR from DEMO_J
merge DEMO_J and BMX_J and return SEQN, RIDAGEYR, BMXBMI
```
