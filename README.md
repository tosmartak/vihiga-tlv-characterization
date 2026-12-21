# Multi-season characterization of traditional leafy vegetables in Vihiga County, Kenya: Germination, phenology, and vegetative, reproductive, and seed traits

This repository supports the reproducible management, quality assurance, harmonization, analysis, and reporting of a three-season field characterization study of traditional leafy vegetables (TLVs) conducted in Vihiga County, Kenya.

**Interactive catalogue:** [Explore the catalogue](https://tosmartak.github.io/vihiga-tlv-characterization/) · [Supporting tables](https://tosmartak.github.io/vihiga-tlv-characterization/#view=tables) · [Complete supplementary PDF](https://tosmartak.github.io/vihiga-tlv-characterization/downloads/vihiga-tlv-catalogue-supplement-revised-print.pdf).

The public companion covers all eight crops, 39 entries and the comparative synthesis. Main catalogue publication is forthcoming. The repository and its reviewed history are public; Pages serves only the verified `site/` package. Editable Word files, analytical Excel/RDS datasets, the Excel dictionary and audit outputs remain local. [Publication and verification](implementations.md#c246-public-repository-and-github-pages-publication).

The study evaluates species- and entry-level variation across establishment, phenology, vegetative morphology, reproductive traits, seed characteristics, and post-harvest seed traits. It also examines how consistently these characteristics are expressed across locations and seasons.

> **Project status, 2026-12-19.** Scientific freeze v1.0.0 covers 702 field beds and 234 nursery batches across 29 linked tables. The 393-page Word catalogue is preserved. The local dashboard covers all eight crops, 39 entries and seven comparative-synthesis themes with 22 comparisons, full entry/site/season filters, compact charts, contextual cards, original figures and canonical supporting tables. The final two-pass review checks all 408 crop controls, 7,116 numerical cells, 39 entry filters, 48 crop-setting filters, 22 synthesis filters and 167 canonical table panels, plus responsive layouts and real downloads. Explore replaces duplicate Compare; old links retain selections. Interface accents share dark green, with lighter glass sticky filters. Scientific colours and all source values are unchanged. Observation dates span 2024–2026, with nursery sowing in 2024/2025. Overview/About identify Alliance of Bioversity International and CIAT implementation and Biovision Foundation funding; the shared footer carries those credits. Public files, team Methods/author inputs and explicit publication approval remain separate gates. Formal citation/licensing metadata is deferred until print publication under the owner's instruction. [Data guide](data/README.md) · [Local dashboard](outputs/catalogue/interactive/index.html) · [Current implementation](implementations.md#c241-dashboard-credits-card-padding-and-publication-options)

**Current local files, 2026-12-21.** The continuing working report is now `vihiga-tlv-catalogue-revised.docx`, renamed without content changes. The website retains a Publication forthcoming placeholder link for the unpublished catalogue and downloads the complete supplementary PDF. C245 supersedes the earlier non-clickable badge with aligned cards and the shared dark-green/white hover treatment. Superseded report snapshots are discarded rather than archived. The website operates from bundled data independently of local analytical files; the future institutional deposit contains cleaned, processed data, with its permanent link to be added later. [Cleanup and verification](implementations.md#c244-project-cleanup-public-downloads-and-report-rename).

## Study at a glance

**Published, 2026-12-21.** This repository and its reviewed history are public. GitHub Pages serves the verified website package, including the complete supplementary PDF and exact table links. The earlier [repository assessment](docs/data-management.md#public-repository-assessment-2026-12-21) remains the dated evidence supporting this decision. [C246 execution](implementations.md#c246-public-repository-and-github-pages-publication).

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
├── .github/                 # Templates and verified Pages deployment workflow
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
├── outputs/                 # Regenerable local outputs, ignored by Git
├── site/                    # Approved public website, figures and supplementary PDF
├── tests/                   # Automated checks for identifiers, ranges, and outputs
├── .gitattributes
├── .gitignore
├── CONTRIBUTING.md
├── requirements.txt
└── README.md
```

`instruments/materials/` retains descriptor sources, and `instruments/xlsforms/old/` retains historical forms. Historical team-response workbooks remain under ignored `outputs/audits/` as evidence. The integrated cleaner is `scripts/03-harmonise/clean_tlv.R`, with focused checks in `tests/test_clean_tlv.R`. The catalogue analysis entry point is `scripts/04-analysis/catalogue.R`.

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
& 'C:\Program Files\R\R-4.6.1\bin\Rscript.exe' --vanilla .\scripts\03-harmonise\clean_tlv.R --candidate
& 'C:\Program Files\R\R-4.6.1\bin\Rscript.exe' --vanilla .\tests\test_clean_tlv.R
```

Use `Rscript --vanilla` on another machine with R on PATH. `renv.lock` records dependencies; the build loads the restored project library and checks the required package versions without installing anything. An explicit restored library may be provided through `TLV_R_LIBRARY`. On a new machine, restore dependencies in R with `source("renv/activate.R"); renv::restore()` before building. Restoration may need outbound HTTPS; the local build needs no incoming network permission, server or firewall change. No global R settings are changed by the cleaner.

The cleaner requires `--candidate`. It writes the dataset, dictionary and candidate manifest to `outputs/clean-candidate/`. The frozen release retains its existing locations in the [data guide](data/README.md). Publication or a new scientific freeze is a separate approval.

### Build the catalogue

The [catalogue guide](outputs/catalogue/revision/README.md) links the approved Word and PDF files, the searchable companion and the detailed report rebuild. The [written content map](docs/catalogue-report-map.md) governs the report sequence and evidence.

The [crop-comparison review copy (retired; disposition record)](outputs/catalogue/revision/cleanup-recovery.csv) reorganizes the report's figures and tables into complete comparisons within each crop, without separate entry sections. The saved source remains available for comparison. The [coverage crosswalk](outputs/catalogue/revision/crop-comparison-coverage.csv) preserves evidence destinations and the original profile prose for the subsequent narrative revision.

The current [Methods Word](outputs/catalogue/revision/print-proof/vihiga-tlv-catalogue-revised.docx) contains the approved front matter, completed eight crop chapters, seven-theme synthesis, Discussion, use/limits/future evaluation and Conclusion. Its figure/table lists follow Contents, Executive Summary starts on page 15 and Introduction on page 17. The report has 393 pages, 73 main tables, 95 supplementary tables, 181 SVG analytical figures and eighteen Zotero fields. It is 2,325,082 bytes with SHA-256 `5d0159f919e935320525f5d165b649902417e5571dad02acabcc30baa78e6dea`. The matching supplementary Word/vector PDF remains 123 pages. [C228 checks](implementations.md#c228-exhibit-lists-in-front-matter) establish its saved pagination and conservation. Team Methods/source inputs and publication author details remain separate outstanding items.

### Publish and maintain the interactive catalogue

The public package is `site/`. Its complete supplementary PDF is `site/downloads/vihiga-tlv-catalogue-supplement-revised-print.pdf`; visitors receive this approved copy from GitHub Pages, independently of the local editable documents. The public dashboard retains Publication forthcoming for the main catalogue until its institutional publication URL is available. The exact same `data.js` observations and original SVG/600 dpi PNG bytes support the local and public applications. The published package is about 117 MB; no artwork or PDF is recompressed.

Each evidence table has a stable fragment link, for example `#view=tables&table=S1`. All S1–S95 and main Tables 1–72 are available. Use Copy link to this table in an open evidence panel. The complete PDF remains available for offline reading. Report integration uses the final verified live URLs and is a later editorial step.

After rebuilding and verifying the local dashboard, create an unoccupied package destination through the existing catalogue entry point:

```powershell
$env:TLV_CATALOGUE_BUILD = Join-Path $env:TEMP 'tlv-pages-build'
python -B scripts/04-analysis/reorganize_catalogue.py --source outputs/catalogue/revision/print-proof/vihiga-tlv-catalogue-revised.docx --pages-package outputs/catalogue/interactive --destination "$env:TLV_CATALOGUE_BUILD/site"
python -B tests/test_pages_package.py --site "$env:TLV_CATALOGUE_BUILD/site" --negative-checks
```

Review the verified package before replacing the tracked `site/` snapshot. The packager refuses an occupied destination and validates an exact asset allowlist and checksums before installation. `release-manifest.json` identifies all public files, their hashes, dataset version and table-link mapping. `.github/workflows/pages.yml` validates the committed snapshot using only the Python standard library and deploys `site/` through pinned official GitHub actions. The runner needs no local data, R, Office or CGSpace connection. No working document is fetched by the deployment.

### Local analytical build and interactive preview

Open [the dashboard](outputs/catalogue/interactive/index.html) in a current browser. Keep its folder in the checkout so original figure/report download links resolve. The page uses local HTML/CSS/JavaScript and needs no R process or web service for ordinary use. The overview introduces all eight crops; African nightshade, Amaranth, Cowpea and Pumpkin are implemented. Each has seven report-aligned themes, with 57, 26, 42 and 71 distinct interactive views respectively. All entries appear by default, with compact chart typography, stable comparison scales and observation/entry details in hover, keyboard-focus and click/tap cards. Data table views group Emm/Ess beneath merged season headings and retain all source observations in expandable cells; CSV downloads keep the tidy record format. Main Tables 1–24 and 43–53, Supplementary Tables S1–S29 and S65–S78 plus shared S53, original Figures 1–52 and 114–151, accessible numerical equivalents and CSV/native-text SVG downloads remain linked. Chart filters select actual entries/sites/seasons; complete report tables and findings retain their explicitly stated full-study scope. Seasonal stalk protocols, variable plant sampling, unavailable IQRs and the recorded germination window remain explicit. Pumpkin distinguishes its direct Season 1 architecture and fruit-level seed records from later individual-plant/nested-seed measurements, and its absent Season 1 50% flowering assessment. Among-fruit and within-fruit seed variation remain separate. Cowpea keeps its separate leaflet/pod/peduncle/plant samples accessible, explains seasonal eye-colour choices, and retains the source-qualified maturity extreme with its calendar context. The desktop header, left navigation and filters stay visible while scrolling; mobile filters open from a compact summary.

Rebuild from the frozen release and exact current Word through the existing entry points, using an unoccupied destination:

```powershell
$env:TLV_CATALOGUE_BUILD = Join-Path $env:TEMP 'tlv-web-build'
Rscript --vanilla scripts/04-analysis/catalogue.R --web-prototype-evidence
python -B scripts/04-analysis/reorganize_catalogue.py --web-prototype --web-evidence "$env:TLV_CATALOGUE_BUILD/web-prototype-evidence.json" --source outputs/catalogue/revision/print-proof/vihiga-tlv-catalogue-revised.docx --destination "$env:TLV_CATALOGUE_BUILD/web-preview"
python -B tests/test_catalogue_web.py --prototype "$env:TLV_CATALOGUE_BUILD/web-preview" --evidence "$env:TLV_CATALOGUE_BUILD/web-prototype-evidence.json"
# Optional saved browser-review checks: append --interface-evidence <C239-review-folder> --review-evidence <C240-review-folder> --credits-evidence <C241-review-folder> --publication-evidence <C244-review-folder> --download-card-evidence <C245-review-folder>.
```

The private build requires the exact source Word and governed local data. Python requires the existing `lxml` dependency. Shared web helpers assemble the presentation; numerical summaries remain in R. A temporary-directory build can be verified there; install its five files together under `outputs/catalogue/interactive/` to resolve the report/figure links. No original figure regeneration or model fitting is involved. [C234 verification and remaining scope](implementations.md#c237-jute-mallow-dashboard-and-seven-crop-verification).

[C71](implementations.md#c71-public-facing-nightshade-prose-and-matched-table-borders) records the reader-facing African nightshade prose, complete overview/nursery narrative-coverage check and Table 9 borders copied from Table 8. The reusable Results writing standard is in [Brains](Brains.md#working-agreement).

[C87](implementations.md#c87-visible-setting-median-markers) retains that complete content and spacing while making the 36 setting-median ticks clearly visible over the diamonds in Figures 11/13. The C87 checkpoint Word is 1,222,001 bytes and 231 pages; all text, tables, comments, other figures and navigation are unchanged. The matching SVG/600 dpi PNG masters and future marker guidance are updated.

[C73](implementations.md#c73-african-nightshade-vegetative-integration-and-word-save-verification) records Section 3.2.3, its consolidated setting table, individual-blade and within-bed-variation figures, preserved owner arrangements and comments, and matching supplement. The C73 checkpoint Word is approximately 1.22 MB. A controlled Word-save test confirmed that manual saving can recreate PNG compatibility previews and uncompressed media; the SVG artwork remains unchanged. Reapply the shared lossless export at delivery.

[C75](implementations.md#c75-final-african-nightshade-vegetative-figure-refinement) completes the approved Section 3.2.3 presentation refinement: Figure 5 has grouped season/site labels, pale season bands and observed ranges, with all bed points and medians retained. The same Word remains SVG-only, with unchanged tables, narratives, comments and other figures.

[C77](implementations.md#c77-african-nightshade-flowering-integration) implements the approved Section 3.2.4: revised comparative prose, one two-panel Figure 6 and a complete S5 preserving the calendar dates and timing summaries from the three removed main tables. That checkpoint has a 228-page verified print and 24-page supplement.

[C79](implementations.md#c79-african-nightshade-fruit-integration) implements Section 3.2.5 with five complete crop-specific figures, two consolidated quantitative tables and matching S6/S7. Fruit ratios and their IQRs use two decimals. All 48 calendar medians and 120 quantitative setting summaries are preserved. The C79 checkpoint Word has a 229-page verified print, a 25-page supplement and 473 indexed exhibits. Earlier owner arrangements, all 13 comments, frozen data and the completed audit remain intact.

[C80](implementations.md#c80-purple-black-identification-swatch) refined Figure 9 with the owner-approved two-tone key for the single Purple black category. That checkpoint preserved the owner's saved text and formatting and remained about 1.2 MB after the shared SVG-only export. Only page 27 changed. The Section 3.2.6 architecture proposal was under review at that checkpoint.

Run `Rscript --vanilla scripts/04-analysis/catalogue.R` from the repository root to build the HTML and CSV from the frozen release. Keep `tlv_entry_summaries.csv` beside `tlv_catalogue.html` so the entry downloads resolve. Build the editable report and verification proofs in a separate temporary directory. The private editorial and verified reporting Word inputs are kept under `data/external/catalogue/`. All active builders are under `scripts/04-analysis/`. The [rebuild sequence](outputs/catalogue/revision/README.md#rebuild-the-written-report) lists the inputs, commands and print checks.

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
