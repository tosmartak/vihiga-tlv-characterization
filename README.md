# Multi-season Characterization of Traditional Leafy Vegetables in Vihiga County, Kenya

This repository supports the reproducible management, quality assurance, harmonization, analysis, and reporting of a three-season field characterization study of traditional leafy vegetables (TLVs) conducted in Vihiga County, Kenya.

The study evaluates species- and entry-level variation across establishment, phenology, vegetative morphology, reproductive traits, seed characteristics, and post-harvest seed traits. It also examines how consistently these characteristics are expressed across locations and seasons.

> **Project status:** Private working repository. Data completeness checks and source-record verification are in progress. Substantive analysis will begin only after the corrected seasonal datasets have passed the final integrity audit and a versioned analysis-ready data freeze has been created.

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
| Expected stage records | 1,326 per season and 3,978 across all three seasons |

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
| `block_id` | season + location + replicate | Identifies one complete spatial block in one environment |
| `seasonal_bed_id` | season + location + species + entry + replicate | Identifies one randomized entry bed in one block and season |
| `season_stage_id` | season + location + species + entry + replicate + stage | Uniquely identifies an expected stage submission |
| `subsample_id` | season-stage record + repeat position | Identifies a leaf, stalk, fruit, pod, plant, seed, or daily germination observation |

Raw repeat-level measurements will be retained. Means and other summaries will be recomputed during processing rather than accepted without verification.

The Season 1 XLSForm and the later-season form store selected traits at different levels of aggregation. These are valid form-version differences and must be harmonized explicitly. In particular, direct Season 1 aggregates must not be treated as though their missing nested rows were absent observations.

## Repository structure

```text
.
├── .github/                 # Issue and pull-request templates
├── config/
│   └── audit.yml            # Non-sensitive project-relative audit settings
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
│   ├── 01-ingest/
│   ├── 02-audit/
│   ├── 03-harmonise/
│   ├── 04-analysis/
│   ├── 05-figures/
│   └── 06-reporting/
├── outputs/                 # Regenerable outputs, ignored by Git
├── tests/                   # Automated checks for identifiers, ranges, and outputs
├── .gitattributes
├── .gitignore
├── CONTRIBUTING.md
├── requirements.txt
└── README.md
```

## Reproducible workflow

1. Register the exact source files, XLSForm versions, external choice lists, and checksums.
2. Register seed-regeneration and seed-lot metadata for each entry and season wherever records are available.
3. Import each season without changing the original exports.
4. Generate the complete expected design grid.
5. Audit missing stages, duplicates, chronology, required values, repeat counts, calculations, units, and cumulative germination patterns.
6. Resolve issues against paper records and document every correction.
7. Harmonize season-specific schemas while preserving source variables and measurement granularity.
8. Freeze and version the analysis-ready dataset.
9. Execute descriptive, species-specific, entry-specific, block-adjusted, stability, and multivariate analyses from scripted workflows.
10. Generate report and manuscript tables and figures directly from versioned analysis outputs.

Run the current audit from the repository root with:

```powershell
python .\scripts\02-audit\run_audit.py --config .\config\audit.yml
```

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

- Create one branch per bounded task, such as `audit/final-recheck` or `analysis/amaranth-models`.
- Use pull requests for changes to cleaning rules, harmonization logic, analytical models, or manuscript results.
- Record decisions that change variable interpretation or comparability in `docs/decisions/`.
- Never edit a raw export. Corrections must be recorded in a correction log and applied through code.
- Treat generated outputs as regenerable. Share approved audit workbooks, report drafts, and manuscript drafts through the internal project workspace and link them from this README.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the working conventions.

## Citation, ownership, and reuse

Author order, institutional affiliations, acknowledgements, funding statements, repository ownership, data access conditions, and licences will be confirmed by the project team before any public release. Until then, no open-source or open-data licence is granted.

When the first manuscript or report is published, this section should be replaced with the preferred citation, DOI or handle, and links to the approved public materials.
