# Multi-season characterization of traditional leafy vegetables in Vihiga County, Kenya: Germination, phenology, and vegetative, reproductive, and seed traits

This project characterizes 39 traditional leafy vegetable entries across eight crop groups, two sites and three seasons in Vihiga County, Kenya. Observations collected during 2024–2026 cover nursery germination, developmental timing, vegetative and reproductive characteristics, and post-harvest seed traits.

- [Explore the interactive catalogue](https://tosmartak.github.io/vihiga-tlv-characterization/)
- [Browse the supporting tables](https://tosmartak.github.io/vihiga-tlv-characterization/#view=tables)
- [Download the complete supplementary tables PDF](https://tosmartak.github.io/vihiga-tlv-characterization/downloads/vihiga-tlv-catalogue-supplement-revised-print.pdf)

## About the catalogue

The catalogue provides a detailed reference for comparing crops and entries across sites and seasons. Crop chapters bring related characteristics together, with figures and tables showing both typical values and observed variation. A comparative synthesis examines patterns across the collection.

The online catalogue makes these findings easier to explore without searching through the full report. Users can select crops, entries, sites, seasons and characteristics, inspect interactive charts, view numerical tables and download the displayed data. The supporting-table library contains 95 supplementary tables and the main analytical tables, with direct links to individual tables. Original figures are available as native-text SVGs and 600 dpi PNGs.

The written catalogue is under team review. Its publication link will be added after publication on CGSpace. The complete supplementary tables are already available online and as a separate PDF.

## Study at a glance

| Component | Coverage |
|---|---|
| Locations | Emmaloba, Luanda Sub-county, and Essunza, Emuhaya Sub-county |
| Crop groups | African nightshade, Amaranth, Cowpea, Crotalaria, Ethiopian kales, Jute mallow, Pumpkin and Spider plant |
| Entries | 39 genebank accessions, named varieties and farmer-recognized or working types |
| Seasons | Three, giving six site–season settings |
| Field design | Randomized complete blocks, with three blocks per site and season |
| Field beds | 234 per season; 702 across the study |
| Nursery batches | 78 per season; 234 across the study |
| Assessments | Germination, vegetative, inflorescence, fruit, seed and post-harvest characteristics, as applicable to each crop |

Each field block contained one bed for every entry. The same bed was followed through field assessments within a season, and entries were randomized again in subsequent seasons. Seeds were regenerated between seasons.

A nursery batch supplied three field beds and represents one germination observation unit. Plants and organs sampled within a bed provide information about variation within that bed. These observation levels are retained separately in the data and summaries. Seasonal differences in sampling and measurement protocols are explained in the catalogue and supporting tables.

The term **entry** accommodates the different sources and types of planting material. Results describe characteristics observed in this collection; further evaluation is needed to establish performance for a particular production or use objective.

## Outputs and data availability

The project brings together:

- A comprehensive written catalogue and its interactive companion.
- Complete supplementary tables and reusable figure files.
- Cleaning, feature-engineering and analysis code, with data dictionaries and documented decisions.
- Two planned manuscripts addressing narrower questions on phenotypic diversity and consistency across environments, and germination dynamics.

The [analysis plan](docs/analysis-plan.md) sets out the questions, scope and methodological conditions for the catalogue and manuscripts.

The governed analysis dataset is version **1.0.0**. The cleaned, processed dataset and its documentation are intended for deposition on CGSpace. Permanent links and citation details will be added when available. Raw exports, local analytical datasets, audit workbooks, editable report drafts and the Excel dictionary are not distributed through this repository. The website uses its own bundled display data and operates independently of those local files or a future data-deposit link.

See the [data guide](data/README.md) for the dataset structure, identifiers, observation units and release files, and [data management](docs/data-management.md) for provenance and publication arrangements.

## Repository structure

| Path | Contents |
|---|---|
| `site/` | Published interactive catalogue, display data, figures, branding and supplementary PDF |
| `instruments/` | Seasonal XLSForms, choice lists and descriptor sources |
| `scripts/02-audit/` | Source-data audit |
| `scripts/03-harmonise/` | Integrated R cleaning, feature-engineering and dictionary build |
| `scripts/04-analysis/` | Catalogue analysis, figure export, report and website assembly |
| `tests/` | Data, analytical-output and publication-package checks |
| `docs/` | Study design, analysis plan, cleaning decisions and reporting documentation |
| `metadata/` | Dictionary structure, entry register and provenance metadata |
| `data/` | Data guide and local research inputs; analytical files are excluded from Git |
| `outputs/` | Locally generated analyses, reports and review files, excluded from Git |

## Reproducibility

Numerical analysis uses R. Python assembles the report and interactive presentation from the analytical outputs. The cleaning workflow generates the candidate dataset, engineered features and matching dictionary together.

Rebuilding the analyses requires the governed local datasets and report inputs described in the [data guide](data/README.md). These inputs are not included in the repository. R and package versions are recorded in [renv.lock](renv.lock); Python dependencies are listed in [requirements.txt](requirements.txt). Restore the R environment with `renv::restore()` before running the analytical workflow.

### Cleaning and catalogue analysis

Run from the repository root with the project dependencies available:

```powershell
$env:LC_ALL = 'C'
$env:LANG = 'C'
Rscript --vanilla scripts/03-harmonise/clean_tlv.R --candidate
Rscript --vanilla tests/test_clean_tlv.R
Rscript --vanilla scripts/04-analysis/catalogue.R
```

Candidate cleaning outputs are written to `outputs/clean-candidate/`. The frozen version 1.0.0 remains the analytical baseline. Corrections are applied through code to separate outputs; source exports remain unchanged.

The [cleaning decisions](docs/data-cleaning-decisions.md), [study design](docs/study-design.md) and [audit guide](scripts/02-audit/README.md) document the source interpretation and checks.

### Interactive catalogue build

Use a fresh build directory and the reviewed local Word inputs:

```powershell
$env:TLV_CATALOGUE_BUILD = Join-Path $env:TEMP 'tlv-catalogue-build'
New-Item -ItemType Directory -Force -Path $env:TLV_CATALOGUE_BUILD | Out-Null

Rscript --vanilla scripts/04-analysis/catalogue.R --web-prototype-evidence
python -B scripts/04-analysis/reorganize_catalogue.py --web-prototype --web-evidence "$env:TLV_CATALOGUE_BUILD/web-prototype-evidence.json" --source outputs/catalogue/revision/print-proof/vihiga-tlv-catalogue-revised.docx --destination "$env:TLV_CATALOGUE_BUILD/web-preview"
python -B tests/test_catalogue_web.py --prototype "$env:TLV_CATALOGUE_BUILD/web-preview" --evidence "$env:TLV_CATALOGUE_BUILD/web-prototype-evidence.json"
```

The builder reads the main catalogue and separate supplementary Word with independent source checks. R supplies the numerical summaries; the browser filters and displays them. Existing source figures are retained. Install a verified preview's presentation files and its complete `assets/` directory together under `outputs/catalogue/interactive/` before packaging it for publication.

### GitHub Pages package

The deployed website is the checked-in `site/` directory. Its package can be validated without local research datasets, R or Office:

```powershell
python -B tests/test_pages_package.py --site site --negative-checks
```

To package a verified local dashboard, use the same entry point and an unoccupied destination:

```powershell
python -B scripts/04-analysis/reorganize_catalogue.py --source outputs/catalogue/revision/print-proof/vihiga-tlv-catalogue-revised.docx --pages-package outputs/catalogue/interactive --destination "$env:TLV_CATALOGUE_BUILD/site"
python -B tests/test_pages_package.py --site "$env:TLV_CATALOGUE_BUILD/site" --negative-checks
```

The packager checks the asset list and file hashes before creating the output. `site/release-manifest.json` records the publication files, dataset version and table links. The [Pages workflow](.github/workflows/pages.yml) validates the committed package and publishes only `site/`. The public package includes its supplementary PDF and requires no connection to the local working documents.

## Documentation and contributions

- [Study design](docs/study-design.md)
- [Analysis plan](docs/analysis-plan.md)
- [Data guide](data/README.md)
- [Instrument register](instruments/README.md)
- [Cleaning decisions](docs/data-cleaning-decisions.md)
- [Written catalogue content map](docs/catalogue-report-map.md)
- [Implementation and verification record](implementations.md)
- [Contribution guidelines](CONTRIBUTING.md)

## Implementation, funding and citation

The study was implemented by the Alliance of Bioversity International and CIAT, with funding from Biovision Foundation.

The written catalogue and cleaned, processed dataset are awaiting formal publication. Their preferred citations, permanent links and licensing details will be added with those releases.
