# Multi-season characterization of traditional leafy vegetables in Vihiga County, Kenya: Germination, phenology, and vegetative, reproductive, and seed traits

This repository supports the reproducible management, quality assurance, harmonization, analysis, and reporting of a three-season field characterization study of traditional leafy vegetables (TLVs) conducted in Vihiga County, Kenya.

The study evaluates species- and entry-level variation across establishment, phenology, vegetative morphology, reproductive traits, seed characteristics, and post-harvest seed traits. It also examines how consistently these characteristics are expressed across locations and seasons.

> **Project status, 2026-11-06.** Scientific freeze v1.0.0 covers 702 field beds and 234 germination batches across 29 linked tables. The clean Excel and R datasets are held in the project workspace. Catalogue work follows approval of the next step in the plan. [Data guide](data/README.md) · [Freeze record](implementations.md#c16-scientific-freeze-v100) · [Project plan](PLANS.md)

## Study at a glance

| Component | Design |
|---|---|
| Study locations | Emmaloba, Luanda Sub-county, and Essunza, Emuhaya Sub-county |
| Seasons | 3 |
| Location-season environments | 6 |
| Species | 8 traditional leafy vegetable species |
| Entries | 39 accessions, named varieties, or farmer-recognized types |
| Experimental design | Randomized complete block design within each location-season |
| Blocks | 3 spatial blocks; each contains one randomized bed for every entry |
| General stages | Germination, vegetative, inflorescence, fruit, seed, and post-harvest |
| Structural exception | Fruit stage is not applicable to amaranth |
| Expected seasonal field units | 234 per season |
| Germination batches | 78 per season; location-specific, without field-replicate independence |
| Expected logical stage records | 1,170 per season and 3,510 across all three seasons |

Each location contains one larger experimental plot divided into three common spatial blocks. Every block contains one bed for every entry, and entries are randomly allocated to beds within each block. The entry-by-block bed is the field experimental unit. The blocks help account for naturally occurring spatial variation, including possible slope or gradient effects; they are not deliberately imposed soil treatments.

The entries were re-randomized in every season and therefore did not retain the same physical bed positions across seasons. The same named entries were evaluated, but seeds were regenerated rather than taken from one unchanged physical seed batch for all three seasons.

The neutral term **entry** is used throughout the analytical workflow because the evaluated materials include genebank accessions, named varieties, and farmer-recognized or working types. Species- and variety-specific results will be reported wherever the design provides sufficient replication and comparison.

## Study objectives

1. Develop a detailed catalogue of the observed characteristics of each species and entry across developmental stages.
2. Quantify entry-level variation within species across locations and seasons.
3. Distinguish stable characteristics from traits that vary across observed environments.
4. Preserve and analyse within-unit variation from raw leaf, stalk, fruit, pod, plant, seed, and germination observations.
5. Produce reproducible evidence for conservation, future evaluation, breeding-oriented research, and wider use of traditional leafy vegetables.

## Planned outputs

- A comprehensive characterization report for institutional publication and CGSpace.
- A primary manuscript on developmental-stage-resolved phenotypic diversity and stability across locations and seasons.
- A conditional manuscript on germination dynamics and establishment stability, subject to the completeness and quality of the cumulative daily germination series.
- Reusable data dictionaries, harmonization rules, quality-control scripts, analysis code, tables, and figures.

The publication programme includes the catalogue and two manuscripts. The [analysis plan](docs/analysis-plan.md) records their questions, scope and conditions for proceeding.

The report will provide the complete species- and entry-level catalogue. The manuscripts will answer narrower inferential questions and will not claim nutritional superiority, consumer preference, disease resistance, or overall agronomic superiority because these outcomes were not directly measured.

The editable report and manuscript files are maintained in the approved internal
workspace rather than Git. Add the team links below when those documents are
created, and replace or supplement them with public links after publication.

| Material | Internal working link | Public link |
|---|---|---|
| Comprehensive characterization report | To be added | CGSpace handle to be added |
| Primary manuscript | To be added | DOI to be added |
| Conditional germination manuscript | To be added if it passes the quality gate | DOI to be added |

## Data architecture

The principal analytical identifiers are:

| Identifier | Composition | Purpose |
|---|---|---|
| `environment_id` | location + season | Identifies one of the six observed growing environments |
| `block` within `environment_id` | location-season + replicate | Identifies one common spatial block within an environment |
| `bed_id` | season + location + species-entry + block | Identifies one seasonal field bed shared across its field stages |
| `batch_id` | season + location + species-entry | Germination batch supplying three field beds; excludes block |
| `sample_id` | season + source table + source row UUID | Stable key for an observed organ/plant/seed sample |
| `parent_fruit_id` | key of the source sampled fruit | Nested seed join through exported parent row ID, not displayed fruit position |

The field-stage key applies after transplanting. Germination uses season + location + species + entry, with no replicate in its logical key. Daily observations belong to that batch. Nested seeds also need the sampled-fruit identity. Retain a mapping between raw submission IDs and logical analysis IDs.

The clean bundle retains valid repeat-level measurements and recomputes summaries from them. Restricted processing records link stable keys to immutable source submissions/UUIDs and retain original-summary comparisons.

The Season 1 XLSForm and the later-season form store selected traits at different levels of aggregation. These are valid form-version differences and must be harmonized explicitly. In particular, direct Season 1 aggregates must not be treated as though their missing nested rows were absent observations.

## Repository structure

```text
.
├── .github/                 # Issue and pull-request templates
├── data/
│   ├── raw/                 # Immutable source exports, ignored by Git
│   ├── interim/             # Intermediate files, ignored by Git
│   ├── processed/           # Analysis-ready data, ignored until approved
│   └── external/            # Weather, soil, and remote-sensing inputs
├── docs/
│   ├── decisions/           # Dated methodological and data decisions
│   ├── analysis-plan.md
│   ├── data-management.md
│   ├── repository-setup.md
│   └── study-design.md
├── instruments/
│   ├── xlsforms/            # Exact deployed XLSForm versions
│   ├── choice-lists/        # External CSV choice lists
│   └── README.md
├── metadata/
│   ├── data-dictionary/
│   ├── entry-register/
│   └── provenance/
├── scripts/
│   ├── 02-audit/
│   ├── 03-harmonise/        # Integrated cleaning, features and dictionary build
│   └── 04-analysis/         # Planned one entry point per approved output
├── outputs/                 # Regenerable outputs, ignored by Git
├── tests/                   # Automated checks for identifiers, ranges, and outputs
├── .gitattributes
├── .gitignore
├── CONTRIBUTING.md
├── requirements.txt
└── README.md
```

`instruments/materials/` retains descriptor sources; `instruments/xlsforms/old/` retains historical forms. Historical team-response workbooks currently remain under ignored `outputs/audits/`; they are evidence, not disposable generated outputs. The integrated cleaner is `scripts/03-harmonise/clean_tlv.R`, with focused checks in `tests/test_clean_tlv.R`. No substantive analysis entry point has been implemented.

## Project navigation

| File | Responsibility |
|---|---|
| [AGENTS.md](AGENTS.md) | Standing working instructions and approval boundaries |
| [Brains.md](Brains.md#working-agreement) | Working agreement, context, decisions and lessons |
| [PLANS.md](PLANS.md) | Forward phases and acceptance gates |
| [implementations.md](implementations.md) | Commands actually run, results, limitations and commit references |
| [Cleaning decisions](docs/data-cleaning-decisions.md) | Exact scientific rules and record dispositions |
| [Analysis plan](docs/analysis-plan.md) | Output questions, candidate methods and model approval status |
| [Instrument register](instruments/README.md) | Local form versions, hashes and provenance gaps |

## Reproducible workflow

1. Register the exact source files, XLSForm versions, external choice lists, and checksums.
2. Register seed-regeneration and seed-lot metadata for each entry and season wherever records are available.
3. Import each season without changing the original exports.
4. Generate the complete expected design grid.
5. Audit missing stages, duplicates, chronology, required values, repeat counts, calculations, units, and cumulative germination patterns.
6. Resolve issues against paper records and document every correction.
7. Use the [analysis plan](docs/analysis-plan.md) to connect each proposed feature to the questionnaires, choices and observed data.
8. Apply the [approved cleaning rules](docs/data-cleaning-decisions.md) and generate the clean Excel and R datasets and their matching dictionary from the same build.
9. Validate, approve, freeze and version the analysis-ready dataset.
10. Execute the agreed analyses sequentially from scripted workflows, finalizing provisional methods against diagnostics.
11. Generate report and manuscript tables and figures directly from versioned analysis outputs.

Run the integrated cleaning/features/dictionary build from the repository root with:

```powershell
$env:LC_ALL = 'C'
$env:LANG = 'C'
& 'C:\Program Files\R\R-4.6.1\bin\Rscript.exe' --vanilla .\scripts\03-harmonise\clean_tlv.R
& 'C:\Program Files\R\R-4.6.1\bin\Rscript.exe' --vanilla .\tests\test_clean_tlv.R
```

Use `Rscript --vanilla` on another machine with R on PATH. `renv.lock` records dependencies; the build loads the restored project library and checks the required package versions without installing anything. An explicit restored library may be provided through `TLV_R_LIBRARY`. On a new machine, restore dependencies in R with `source("renv/activate.R"); renv::restore()` before building. Restoration may need outbound HTTPS; the local build needs no incoming network permission, server or firewall change. No global R settings are changed by the cleaner.

Outputs and join instructions are in [data/README.md](data/README.md). For catalogue work, load the frozen files recorded in the release manifest. Use the build commands for reproducibility or a separate candidate review. Failed validation leaves the preceding valid artifacts in place.

The completed audit remains available for reproduction with:

```powershell
python .\scripts\02-audit\run_audit.py
```

Default outputs are `data/interim/audit/audit_data.json` and `outputs/audits/tlv_completeness_integrity_audit_compatibility.xlsx`, both ignored by Git. Interpret known raw flags with the cleaning log.

On this PC, the existing `.venv` launcher points to a missing Miniconda Python. Phase 0 used the app's Python 3.12 with the existing project packages, without installation or global changes:

```powershell
$env:PYTHONPATH = (Resolve-Path .\.venv\Lib\site-packages).Path
$env:PYTHONDONTWRITEBYTECODE = '1'
& "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" .\scripts\02-audit\run_audit.py
```

This is a verified local fallback, not a portable environment specification. Repair or recreate that launcher before a future audit reproduction, preserving its dependency inventory. It is not a prerequisite for the new R workflow. The system `python` currently has no project packages; do not assume the plain command selects the project environment.

See [Audit instructions](scripts/02-audit/README.md), [Study design](docs/study-design.md), [Data management](docs/data-management.md), and [Repository setup](docs/repository-setup.md) for operational detail.

## Data governance

Do not commit raw FormShare or ODK exports, exact GPS coordinates, credentials, tokens, or any restricted project information until the project lead and relevant institutional data steward have approved that use.

The repository ignores raw, interim, processed, and external data by default. This protects the team from accidentally committing restricted material. Approved de-identified or publication-ready datasets can later be released separately with an explicit data licence, documentation, and persistent identifier.

Git history is not an appropriate mechanism for correcting confidential data after accidental disclosure. If a sensitive value is committed, stop sharing the repository, rotate any exposed credentials, and notify the repository administrator immediately.

## Data availability

The research data are not stored in this Git repository. Raw, interim, and
analysis-ready datasets remain in the approved project workspace while data
completion, verification, documentation, and release approval are in progress.

When the approved publication dataset is released, add its repository link, DOI,
version, licence, and access conditions here:

- Publication dataset: To be added
- Data dictionary: To be added
- Reuse licence: To be confirmed

## Collaboration

- Preserve existing local edits. Use a focused `codex/` branch for new implementation work when appropriate.
- Follow the [approval rules](AGENTS.md#3-git-and-release-authority) for pushes, pull requests, merges and publication.
- Record exact cleaning rules in `docs/data-cleaning-decisions.md`; link historical decision records rather than duplicating them.
- Never edit a raw export. Corrections must be recorded in a correction log and applied through code.
- Treat generated outputs as regenerable. Share approved audit workbooks, report drafts, and manuscript drafts through the internal project workspace and link them from this README.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the working conventions.

## Citation, ownership, and reuse

Author order, institutional affiliations, acknowledgements, funding statements, repository ownership, data access conditions, and licences will be confirmed by the project team before any public release. Until then, no open-source or open-data licence is granted.

When the first manuscript or report is published, this section should be replaced with the preferred citation, DOI or handle, and links to the approved public materials.
