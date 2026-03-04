"""
Hardcoded cross-cycle variable crosswalk for NHANES cycles J (2017-18) and L (2021-22).
"""

# Each entry: concept -> list of {cycle, table, variable, note}
CROSSWALK: list[dict] = [
    {
        "concept": "Systolic BP reading 1",
        "cycle_j": {"table": "BPX_J", "variable": "BPXSY1"},
        "cycle_l": {"table": "BPXO_L", "variable": "BPXOSY1"},
        "note": "Method changed: auscultatory (J) → oscillometric (L)",
    },
    {
        "concept": "Systolic BP reading 2",
        "cycle_j": {"table": "BPX_J", "variable": "BPXSY2"},
        "cycle_l": {"table": "BPXO_L", "variable": "BPXOSY2"},
        "note": "Method changed: auscultatory (J) → oscillometric (L)",
    },
    {
        "concept": "Systolic BP reading 3",
        "cycle_j": {"table": "BPX_J", "variable": "BPXSY3"},
        "cycle_l": {"table": "BPXO_L", "variable": "BPXOSY3"},
        "note": "Method changed: auscultatory (J) → oscillometric (L)",
    },
    {
        "concept": "Diastolic BP reading 1",
        "cycle_j": {"table": "BPX_J", "variable": "BPXDI1"},
        "cycle_l": {"table": "BPXO_L", "variable": "BPXODI1"},
        "note": "Method changed: auscultatory (J) → oscillometric (L)",
    },
    {
        "concept": "Diastolic BP reading 2",
        "cycle_j": {"table": "BPX_J", "variable": "BPXDI2"},
        "cycle_l": {"table": "BPXO_L", "variable": "BPXODI2"},
        "note": "Method changed: auscultatory (J) → oscillometric (L)",
    },
    {
        "concept": "Diastolic BP reading 3",
        "cycle_j": {"table": "BPX_J", "variable": "BPXDI3"},
        "cycle_l": {"table": "BPXO_L", "variable": "BPXODI3"},
        "note": "Method changed: auscultatory (J) → oscillometric (L)",
    },
    {
        "concept": "Triglycerides",
        "cycle_j": {"table": "TRIGLY_J", "variable": "LBXTR"},
        "cycle_l": {"table": "TRIGLY_L", "variable": "LBXTLG"},
        "note": "Variable rename only; same assay",
    },
    {
        "concept": "Hypertension medication use",
        "cycle_j": {"table": "BPQ_J", "variable": "BPQ050A"},
        "cycle_l": {"table": "BPQ_L", "variable": "BPQ150"},
        "note": "Equivalent question wording across cycles",
    },
]


def lookup_crosswalk(variable: str | None = None, concept: str | None = None) -> list[dict]:
    """Return crosswalk entries matching variable name or concept (case-insensitive substring)."""
    results = []
    for entry in CROSSWALK:
        if variable:
            v_upper = variable.upper()
            if (
                entry["cycle_j"]["variable"].upper() == v_upper
                or entry["cycle_l"]["variable"].upper() == v_upper
            ):
                results.append(entry)
        elif concept:
            if concept.lower() in entry["concept"].lower():
                results.append(entry)
        else:
            results.append(entry)
    return results
