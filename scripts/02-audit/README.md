# Completeness and Integrity Audit

This folder contains the reproducible audit used before substantive TLV analysis.

## What it checks

- the complete expected logical stage grid
- missing, duplicate, and unexpected submissions
- species, entry, location, replicate, season, and stage completeness
- season-specific XLSForm structures
- required fields and structural non-applicability
- repeat counts and repeat positions
- calculated means against raw repeat values
- location-specific germination coverage, logical duplicates, and cumulative patterns
- cross-stage chronology
- robust statistical review candidates
- unresolved unit and trait-definition questions

The rules preserve the confirmed Season 1 versus Seasons 2 and 3 form differences.
The literal response `None` for African nightshade fruit curvature is retained as
a valid observed category.

Derived-value mismatches remain visible in `Calculation_Checks`, but they are
not counted as source-confirmation flags. The clean dataset recomputes those
means from the raw repeat rows. Repeat-count conflicts, suspicious raw values,
chronology conflicts, and inconsistent germination sequences remain separate
team-review actions.

Germination is handled separately from post-transplant field stages. Its scope is
set near the top of `run_audit.py`. The field team confirmed that Emmaloba and
Essunza used separate germination batches and that each location-specific batch
was distributed across its field replicates. All seasons therefore use the
`entry-location` setting. The expected germination unit is season × location ×
species × entry, while replicate is excluded. Repeated identical replicate
submissions are reported as logical duplicates.

Confirmed study semantics are also built into the audit: pod widths and pumpkin
seed dimensions are centimetres, and African nightshade plant branching is a
branch count. These decisions affect clean-data naming, not the preserved raw
export values. The complete version-controlled cleaning and harmonisation rules
are recorded in [`docs/data-cleaning-decisions.md`](../../docs/data-cleaning-decisions.md).

## Setup

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Place the three source exports, the deployed XLSForms, and the extracted external
choice-list CSVs in the project folders. The expected filenames are listed at
the top of `run_audit.py`. If a filename changes, edit it there. Keep the exports
unchanged and outside Git.

## Run

```powershell
python .\scripts\02-audit\run_audit.py
```

The default outputs are:

```text
data/interim/audit/audit_data.json
outputs/audits/tlv_completeness_integrity_audit_compatibility.xlsx
```

Both are generated and ignored by Git. Share the workbook through the approved
project workspace, not through GitHub, because it contains record-level audit
information.

When corrected exports are supplied, preserve the previous raw exports, update
the filenames near the top of `run_audit.py` if necessary, rerun the command,
and record the output date, source checksums, and Git commit in the audit
register.

It deliberately uses ordinary formatted ranges with one worksheet filter,
instead of Excel tables, charts, conditional-formatting rules, or dropdown
validations. All audit sheets and records remain present. This simpler file
structure is intended to maximize compatibility with Microsoft Excel.

The runner suppresses only the known harmless FormShare warning about a missing
default workbook style. Other warnings and errors remain visible. The output is
first written to a temporary file, checked as a valid XLSX package, reopened,
and only then moved into the final output path. An interrupted or failed run
therefore cannot overwrite the last valid audit workbook with a partial file.

