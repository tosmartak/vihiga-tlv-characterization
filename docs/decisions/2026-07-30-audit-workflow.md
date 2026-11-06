# Audit Workflow Decision

**Date:** 2026-07-30

**Historical decision, annotated 2026-11-04:** The original stage totals below are preserved as history and superseded by [D02](../data-cleaning-decisions.md#d02-germination-unit-duplicates-and-cumulative-semantics): 1,170 logical records per season and 3,510 overall. The audit validates all three form paths but reads the configured Season 3 reference for its design grid; it does not independently verify every deployed form. The current runner and [C3](../../implementations.md#c3-local-phase-0-checkpoint) establish actual commands and outputs.

## Decision

The preliminary completeness and integrity audit is a reproducible code workflow
under `scripts/02-audit/`. The complete audit is run with:

```powershell
python .\scripts\02-audit\run_audit.py
```

The workflow reads immutable seasonal exports, the exact deployed XLSForms, and
the external choice lists. It creates an intermediate audit JSON file and a
formatted Excel workbook. Both generated files remain outside version control.

## Confirmed design basis

- 39 entries
- two locations
- three randomized complete blocks per location-season
- three seasons
- 234 field experimental units per season
- 1,326 expected stage submissions per season
- 3,978 expected stage submissions overall
- fruit stage structurally inapplicable to amaranth

## Interpretation rules preserved in code

- Germination repeat values are intended as cumulative daily counts.
- `None` is a valid African nightshade fruit-curvature category and is not
  missing.
- Season 1 direct aggregates and shallower repeat structures are valid form
  differences, not absent observations.
- Entry beds were re-randomized each season, so the same entry did not retain
  the same physical bed position across seasons.
- Seeds were regenerated across seasons, so season comparisons may also reflect
  seed-lot history where batch metadata are unavailable.
- Statistical outliers are review candidates, not automatic errors or
  exclusions.
- A digitally missing stage record does not establish whether a crop failed,
  never reached the stage, was not planted, or has an unentered paper record.

## Output management

The default workbook path is:

```text
outputs/audits/tlv_completeness_integrity_audit_compatibility.xlsx
```

Each shared audit should be accompanied by the source-export date or version,
source checksums, configuration version, Git commit, run date, and reviewer.
