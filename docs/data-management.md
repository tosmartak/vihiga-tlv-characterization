# Data Management

## Core principles

1. Preserve source data exactly as exported.
2. Separate raw, interim, processed, analytical, and publication-ready files.
3. Make every correction traceable to a source record and decision.
4. Reproduce all derived data, tables, and figures from code.
5. Restrict raw exports and precise coordinates until data-sharing approval is documented.

## What belongs in Git

| Content | Default treatment |
|---|---|
| Scripts, tests, configuration templates | Version control |
| README files, protocols, decisions, analysis plans | Version control |
| XLSForms and external choice-list CSVs | Version control |
| Data dictionaries and entry registers without restricted fields | Version control |
| Raw ODK or FormShare exports | Do not commit by default |
| Exact GPS coordinates | Restricted by default |
| Interim and processed datasets | Do not commit by default |
| Generated audit workbooks, tables, and figures | Regenerate; selectively promote approved final assets |
| Internal report and manuscript drafts | Store in the approved internal workspace and link from the repository README |
| Credentials, API keys, tokens, passwords | Never commit |
| Approved large non-sensitive files | Consider Git LFS only after review |

Git LFS addresses large-file storage, not confidentiality, data governance, or the difficulty of purging historical versions. Do not enable it merely to place every spreadsheet or dataset in the repository.

## Source-file register

Maintain a machine-readable source register with at least:

- source file name
- season
- source system
- export date and time
- form title
- form version
- file size
- SHA-256 checksum
- custodian
- access classification
- notes

Maintain a planting-material register with at least:

- species and entry identifier
- season and location
- seed source
- regeneration batch or seed-lot identifier
- regeneration location and date
- harvest date
- generation or multiplication cycle, if known
- storage conditions and duration, if known
- viability or germination test information, if available
- person or record confirming the metadata
- notes on substitutions, mixing, replenishment, or uncertainty

## Raw-data rule

Files in `data/raw/` are immutable. If the field team supplies a corrected export, store it as a new dated source version and record how it supersedes the earlier file.

Do not:

- rename columns inside raw files
- edit values in Excel
- delete repeat rows
- replace valid categorical values with blanks
- overwrite an earlier export

## Correction log

Every source-record correction should contain:

- stable record identifier
- season
- variable
- original value
- corrected value
- reason
- evidence source
- person confirming
- date confirmed
- script or rule applying the correction

## Data states

Recommended dataset states:

1. `raw`: exact exports and repeat tables
2. `registered`: source files with checksums and metadata
3. `audited`: completeness and integrity flags added
4. `corrected`: verified corrections applied through code
5. `harmonised`: common variables and units created across form versions
6. `analysis-ready`: quality gates passed and exclusions documented
7. `frozen`: immutable input to a named report or manuscript version
8. `release`: de-identified, documented, and approved for sharing

## Naming convention

Use lowercase file names with hyphens or underscores consistently. Include the season, data state, and ISO date where useful.

Examples:

```text
tlv_s1_main_raw_2024-12-12.xlsx
tlv_s2_leaf-repeat_raw_2025-05-12.csv
tlv_all-seasons_harmonised_2026-08-15.parquet
tlv_analysis-freeze_v1.0_2026-09-01.parquet
```

Do not use names such as `final.xlsx`, `final2.xlsx`, or `latest_corrected.xlsx`.

## Quality gates before analysis

- Expected design grid confirmed
- Seasonal location-specific planting records checked against the confirmed 39-entry roster
- Missing submissions classified
- Duplicate identifiers checked
- Required values and structural non-applicability distinguished
- Chronology reviewed
- Repeat counts reconciled
- Germination sequences diagnosed
- Seed-regeneration and seed-lot metadata recovered or their absence documented
- Units verified
- Season-specific aggregation differences harmonized
- Correction log approved
- Analysis-ready data checksum recorded

## Publication release

Code, data, reports, and manuscripts may require different licences and approvals. Before public release, confirm:

- repository owner and institutional authorization
- author and contributor list
- acknowledgement and funding requirements
- coordinate masking or removal
- data de-identification
- data licence
- code licence
- citation file and DOI or repository handle
- approved public documentation

The Git repository should link to the approved publication dataset, report, and
manuscripts when those materials become available. It does not need to duplicate
the editable internal documents or the published data files.
