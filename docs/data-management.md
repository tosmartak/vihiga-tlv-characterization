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

## Supporting metadata availability

Extend the existing entry/provenance records rather than creating a parallel register. For accession provenance, retain the material category (accession, named variety, farmer-recognized type or working label), available source/accession references, collection information where documented, and the evidence underlying the accepted taxonomic identification. Preserve source spellings and the documented taxonomy confirmation. A missing verification document is not evidence that an accepted identification is wrong, and collection locality is not automatically the evaluation-site locality.

For each location-season, record whether rainfall, temperature, soil and management records exist, their coverage, provenance, units and access restrictions. Use available / confirmed unavailable / not yet established with a supporting source or confirmation; do not label information unavailable merely because it was not found in this checkout. Link the existing seed-lot and study-design records rather than duplicating their fields or reopening settled design clarifications. Protect personal metadata and precise collection/evaluation coordinates under the established release rules.

The bounded 2026-11-05 check found only `.gitkeep` under `data/external/` and no explicit rainfall, temperature, soil, management, seed-lot/batch, replacement or failure fields in the inspected raw-table column names. This does not establish that no external or paper records exist. Confirm availability before adding covariates or assigning biological causes to missing values. The documented seasonal-bed design, location-specific germination batches and management consistency remain established facts; documentary availability is a separate issue.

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

## Dictionary and analysis-ready output design

The data dictionary is a standalone reference for researchers using the dataset. The integrated R build generates Excel and JSON from the same reader-facing definitions, delivered tables and seasonal form rules. Choices appear beside each variable as arrays. Internal feature planning, build verification and review status belong in the provenance manifest and execution record.

### One definition source, useful human and machine views

Generate the dictionary from the same R schema/feature definitions and seasonal XLSForm/choice metadata used to build data. A variable is documented because it exists in a delivered table, not because its name appeared in an earlier proposal. Generate a styled `metadata/data-dictionary/tlv_dictionary.xlsx` and matching `tlv_dictionary.json`; these are two views of one metadata object, not independently maintained documents. JSON preserves structured types, choices, conditional availability and relationships for automated checks and non-Excel users. The Excel workbook is the readable review/use format.

The Excel **Data Dictionary** sheet has eight columns. The JSON companion retains technical source references and the R-to-Excel name mapping.

| Column | Essential content |
| --- | --- |
| `sheet` | Exact tab name in the clean Excel workbook. Overview describes what each row represents and how sheets link |
| `variable` | Exact machine-readable column name, stable and unique within its table |
| `description` | Definition of the measured or derived quantity in plain language, including its subject, timing or denominator where needed |
| `type` | Text, Date, Integer, Decimal or Boolean. Describe JSON encoding, category ordering and interpretation in Logic or Notes |
| `unit` | Actual analytical unit, with any source-unit discrepancy explained once in Notes; not inferred from a misleading field suffix |
| `choices` | Complete allowed values inline as a valid JSON array, for example `["Poor", "Medium", "Good"]`; values and types match the delivered column, with seasonal/species restrictions explained in Logic |
| `logic` | For collected variables, translate XLSForm relevance, conditional responses, repeat gates and constraints into readable rules. For derived variables, explain inputs, calculation, aggregation, weighting and when the value is undefined |
| `notes` | Material exceptions, approved decisions or limitations that an analyst needs; combine comments/notes, omit routine repetition and internal debugging history |

The structured metadata distinguishes source fields, measurement role, biological timing, choices and missingness. Logic explains calculations and collection rules in the Excel dictionary.

### Excel workbook: two purposeful sheets

1. **Overview** introduces the study, observation units, data conventions and source references. The table guide explains what each row represents, lists row counts and primary keys, and describes relationships and contents.
2. **Data Dictionary** defines each delivered table and variable pair. Filters and frozen identifiers support navigation. Definitions distinguish measurement or derivation, applicability and interpretation. The workbook and JSON carry the same definitions and table guide.

The earlier separate Choices sheet is replaced by the inline `choices` cell, not retained as an additional navigation requirement. The machine-readable dictionary likewise attaches choices and their conditional metadata to each variable. Internal source definitions can still be reused by the generator so repeated codebooks are consistent; users do not need to locate an external choice-set reference.

Inline choices must be complete and unambiguous:

- Use actual delivered values, not only the values observed in this snapshot. Do not shorten a list with an ellipsis. Strings use double quotes; numeric/logical allowed values retain their actual types. If a delivered variable uses codes, explain the code-to-label mapping in the same row's Logic or Notes rather than presenting labels as if they were stored values.
- The array lists possible values. It does not mean an answer can select every value or that the data column itself stores an array. Logic must state single-select, multi-select or the actual indicator/linked-selection representation. For an eligible binary indicator, 0/1 or false/true meanings and unknown/unavailable status must be explicit.
- Explain crop and season restrictions beside each single-response variable. In the linked multiple-selection tables, define the question and option fields and specify the exact join to `choice_availability` for permitted combinations. This preserves option restrictions without repeating the complete crop-by-season matrix in a spreadsheet cell.
- Preserve atomic labels such as Brown and tan or Grey black, and literal None/Mixture categories. JSON commas delimit possible values; they do not redefine an atomic source label. Missing values are explained separately and are not invented string choices such as NA.
- Array order alone does not assert an ordinal ranking or equal spacing. Explain real ordering in Type/Logic, and preserve unordered special states. For continuous or other unrestricted variables, a blank Choices cell means not applicable, not no valid observations; the JSON metadata uses an explicit non-applicable value rather than an empty permitted-value set.

Keep arrays and Logic wrapped and readable, with suitable column widths and without shrinking text to hide long lists. Common conventions belong in Overview once, while variable-specific restrictions remain beside the variable. Validate each inline array and its values/types against the generated metadata and XLSForm-derived rules.

Do not copy every raw export/ODK technical field into the analyst's tables. Keep UUID lineage, original summaries, source submission metadata, exclusions/duplicate maps and detailed processing exceptions in the restricted processing record, with stable joins. Keep scientifically informative invariant descriptors for the catalogue. Wholly unused triggered-text fields need a recorded source/coverage disposition rather than dozens of empty display columns; preserve any actual specified response and its trigger. Avoid raw/clean/calculation/status copies of every variable in the main analytical table when the source layer or linked processing record already owns them.

### Data and provenance artifacts

The clean Excel workbook is the primary dataset for inspection and publication preparation. The RDS companion contains the same rows and columns. The integrated R build writes both from the same validated tables and checks Excel read-back before installing the artifacts. Excel uses the corresponding XLSForm names for germination and sample repeats. The combined field-bed and calculated summary sheets have descriptive names explained in the dictionary. Restricted processing records stay in `data/interim/`. See [data-use instructions](../data/README.md).

Use existing `data/README.md` for reusable data-use instructions, joins, common missingness/status rules and build/release pointers beyond the dictionary. Keep exact scientific rules in the cleaning log, future tasks in PLANS and execution history in implementations. Do not create another general README or duplicate the whole analysis plan in workbook notes. A compact manifest in existing `metadata/provenance/` links the source/output hashes, schema/decision versions, actual script hashes, environment, validation results and release identity. Git HEAD and uncommitted script state must not be confused.

### FAIR-oriented acceptance criteria

The [FAIR principles](https://www.go-fair.org/fair-principles/) motivate machine-readable metadata, explicit identifiers/relationships, meaningful vocabularies, documented provenance and an explicit use licence/access condition. They do not prescribe a bloated spreadsheet or make an unpublished internal build automatically FAIR-compliant. Record accurate access/licence status now; persistent public identifiers, repository deposition and release permission are addressed at the governed publication stage, not invented during cleaning.

Verify every output column has exactly the appropriate definition, types/units and allowed values agree with data, source/choice references resolve, formulas/weighting are testable, every table has documented grain/keys, and ordinary readers can distinguish zero, structural non-applicability, unanswered and excluded values. Check Excel/JSON content equivalence and read the workbook back after generation. The two germination first-day definitions and their disagreement flag must be clearly distinct. Do not write an extra explanatory column when an existing well-defined field already answers the question. Table/feature coverage checks must account for model-dependent families as deferred to analysis, rather than claim that fitted results exist before the freeze.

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
