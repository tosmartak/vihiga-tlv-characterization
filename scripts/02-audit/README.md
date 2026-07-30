# Completeness and Integrity Audit

This folder contains the reproducible audit used before substantive TLV analysis.

## What it checks

- the complete expected season-stage grid
- missing, duplicate, and unexpected submissions
- species, entry, location, replicate, season, and stage completeness
- season-specific XLSForm structures
- required fields and structural non-applicability
- repeat counts and repeat positions
- calculated means against raw repeat values
- cumulative germination patterns
- cross-stage chronology
- robust statistical review candidates
- unresolved unit and trait-definition questions

The rules preserve the confirmed Season 1 versus Seasons 2 and 3 form differences.
The literal response `None` for African nightshade fruit curvature is retained as
a valid observed category.

## Setup

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Place the three source exports, the deployed XLSForms, and the extracted external
choice-list CSVs in the paths declared in `config/audit.yml`. Keep the exports
unchanged and outside Git.

## Run

```powershell
python .\scripts\02-audit\run_audit.py --config .\config\audit.yml
```

The default outputs are:

```text
data/interim/audit/audit_data.json
outputs/audits/tlv_completeness_integrity_audit.xlsx
```

Both are generated and ignored by Git. Share the workbook through the approved
project workspace, not through GitHub, because it contains record-level audit
information.

When corrected exports are supplied, preserve the previous raw exports, update
the paths in `config/audit.yml`, rerun the command, and record the output date,
source checksums, and Git commit in the audit register.
