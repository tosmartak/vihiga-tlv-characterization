# Data Management

**Published outcome, C246.** The current repository and reviewed history are public. The [HTTPS catalogue](https://tosmartak.github.io/vihiga-tlv-characterization/) publishes the approved 370-file snapshot, browser-ready observations and unchanged supplementary PDF. Website release `78312cd16480bb2e6d04de7f42f0297229850c68` identifies the exact package. All 370 resources are available and the hosted PDF retains its approved checksum. The deployment exposes no analytical Excel/RDS dataset, dictionary, audit output or editable Word document. Dataset v1.0.0 and local frozen files are unchanged; later cleaned/processed-data deposition and final print URLs remain separate.

**Public release authority, C246, 2026-12-21.** The owner approves public visibility of the current repository including reviewed history, and Pages publication following package verification and both review passes. Publish only the `site/` folder as web content. The browser-ready `data.js` values were already approved for website publication before the cleaned/processed-data deposit. The complete supplementary PDF is now an approved public web asset, copied unchanged into `site/downloads/`; earlier statements that PDFs remain local describe the private research checkpoint and do not prohibit this publication copy. The main catalogue Word/PDF, editable supplement, analytical Excel/RDS datasets, Excel dictionary and audit outputs remain local. No history rewriting or raw-data release is authorized. [C246](../implementations.md#c246-public-repository-and-github-pages-publication).

**C245, 2026-12-21:** The owner authorizes the reviewed 39-path commit/push to private origin/main. Generated datasets, audit outputs, Word/PDF files and the Excel dictionary remain local. This authorization does not change repository visibility or enable Pages. The unpublished catalogue uses a retained Publication forthcoming hash-placeholder link with navigation prevented; replace its destination with the permanent catalogue URL after publication. C244's non-clickable presentation is superseded. The supplementary PDF download and later cleaned/processed-data deposit remain as approved. [C245 verification](../implementations.md#c245-publication-link-cards-and-approved-private-checkpoint).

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

### Confirmed website and deposition sequence, 2026-12-21

The owner confirms that the website may be public before the later institutional deposit of the cleaned, processed data. Raw exports are not the intended public dataset. Add the permanent data-deposit link to README and the website once available. This resolves the release-timing choice in the assessment below; no live CGSpace connection is needed for website operation.

The unpublished catalogue Word is not offered as a website download. Use the retained Publication forthcoming hash-placeholder link clarified in C245, then replace its destination with the published CGSpace catalogue link when available. The complete supplementary PDF remains downloadable meanwhile. Preserve the editable Word documents locally. The working catalogue has been renamed to `vihiga-tlv-catalogue-revised.docx` without changing its contents. Discard superseded report editions instead of creating new archives; retain true source inputs and current scientific evidence. No Word/supplement content is removed from the current documents at this stage.

### Public repository assessment, 2026-12-21

The hosting decision is GitHub Pages, on an owner-confirmed GitHub Free account. The remaining choice is whether to publish the current research repository or keep it private and publish a separate website repository. This assessment does not authorize a visibility change, new repository, commit, push, history rewrite or deployment.

**Different public surfaces.** A public GitHub Pages site exposes the deployed HTML, scripts, figures, tables and data delivered to visitors. This holds even if its analytical source repository remains private. The current dashboard payload contains all 702 field-bed rows, 234 nursery batches, 1,706 daily observations and 32 collections of sampled-organ/plant records. It is more detailed than the visible chart summaries. Publishing it is therefore a release of those bundled observations under either repository architecture. If institutional deposition should be the first formal data release, coordinate that deposition before or alongside the website launch.

Making the current repository public additionally exposes its committed files, reachable history, commit attribution and repository collaboration records. A private folder or branch cannot provide a separate confidentiality boundary inside a public repository. Files that have never been committed do not become public merely because the repository changes visibility. Conversely, adding an already committed file to `.gitignore` or deleting its current copy does not remove historical copies. Public forks and downloads cannot reliably be recalled by subsequently changing the repository back to private. [GitHub visibility guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/managing-repository-settings/setting-repository-visibility).

**Actual current inventory.** Live GitHub main matches local HEAD `ae90921de4c9493e9896e71f70f087dca695f8bd`. The remote has one branch, no tags, issues, pull requests, workflow runs or Actions artifacts; wiki is disabled. Main has ten commits and 65 current paths. Its reachable history contains 82 distinct paths and 92 distinct file blobs. No raw/interim/processed datasets or generated analytical/audit outputs were found in that committed history. A focused credential-signature scan of extracted text found no high-confidence credential patterns. This is a bounded check, not a guarantee that every secret or metadata issue is absent.

The current committed content nevertheless includes `AGENTS.md`, `Brains.md`, `PLANS.md`, `implementations.md`, a copied analytical-planning Word document, a historical team questionnaire-change Word document, nine descriptor PDFs and seven descriptor/questionnaire workbooks. The Word documents include provisional paper strategy and historical team discussions; they are not interchangeable with the current approved analysis plan or final Methods. Eight Office-file blobs contain creator/editor metadata, and the nine PDFs contain author metadata. No Office comments, tracked revisions or embedded media were found in the inspected file versions. Sharing rights, appropriate attribution and acceptability of these working records require an explicit release decision. Existing raw/intermediate files and the completed audit are not reopened or changed by this review.

The remote repository is still at the scientific-freeze checkpoint. The completed catalogue/dashboard and twenty files under the analysis source directory remain uncommitted locally, alongside other documented working changes. Changing visibility alone would not publish that current code or website. Both publication routes still need a reviewed release package, correct GitHub Pages project-subpath links and a deployment workflow. The separately generated Excel dictionary is untracked and is not protected by a blanket ignore rule; continue staging only explicitly approved paths.

| Consideration | Current research repository made public | Private research repository and public website repository |
|---|---|---|
| Website and bundled display observations | Public | Public |
| Committed analytical code and research history | Public | Retained privately unless separately released |
| Inspection and independent reanalysis | Stronger once released data, code and environment are linked | Website exploration is public; full independent reanalysis still requires a public code release |
| Working notes and historical documents | Public unless an explicitly approved history strategy prevents their exposure | Can remain in the private working history |
| Maintenance | One public research-and-website project, with local/private working material kept outside public commits | Two repositories and an explicit release/synchronization process |
| Future changes | Each public push needs release-aware staging | Website package is released separately; private research development can continue |

**Recommended direction for the publication programme.** A reviewed public research repository is a good long-term fit for transparent methods, reusable software and linked publications. It can coexist with a governed institutional dataset deposit without committing raw or restricted data to GitHub. This recommendation is conditional on approval of the historical notes/source documents and completion of release preparation. The alternative public website-only repository remains useful if the dashboard must launch before the research history is ready to share. If historical content is not approved for disclosure, a separately approved curated public research release is also possible; do not silently rewrite or force-push the existing history to achieve it.

**Data, code and website have complementary roles.** Use the approved institutional deposit for a versioned data package, dictionary, report and complete supplementary PDF, with its persistent identifier. Use GitHub for the matching code/environment release and reusable methods. Use Pages for exploration and direct supporting-table links. Record which code commit/release reproduces which deposited data version. CGSpace describes and links research outputs, including datasets, and some records point to files on other platforms. Its CIAT collection also points to CIAT Dataverse as a primary data repository. Confirm the actual file-hosting/deposition route with the institutional repository team rather than inventing a DOI or assuming every file is stored directly on CGSpace. [CGSpace scope](https://cgspace.cgiar.org/info/about), [CIAT dataset collection](https://cgspace.cgiar.org/collections/2a163c94-922c-44fe-a518-bf45ce6bf773).

The public catalogue analysis can be reproducible from the approved clean data release without automatically exposing restricted raw exports. State that boundary accurately: rerunning a raw-data audit or cleaning stage may still require authorized raw-data access. Raw data, precise coordinates, internal team material and embargoed manuscript work are separate release decisions, not automatic consequences of sharing the catalogue code. A public repository can release the catalogue pipeline first while unpublished work remains outside public commits.

No repository `LICENSE` or `CITATION.cff` is currently present. Public visibility permits inspection and GitHub forking but is not equivalent to an explicit software reuse licence. Formal print citation/licensing metadata remains deferred as agreed; deciding reuse permissions for a public software release is a separate question, with no licence selected here. Do not assume a later data/report licence covers software, source instruments or partner artwork. [GitHub licensing guidance](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository).

**Decision still required.** Select and approve the repository strategy after reviewing the specific historical material above. If the current history is accepted for public release, prepare its reader-facing documentation, code/data release links, explicit public file scope and Pages package, then present the exact visibility/push/deployment actions for approval. If any existing historical file must remain confidential, resolve that history boundary before switching visibility. The approved supplementary PDF/direct-link sequence is unchanged; no Word or evidence removal occurs during this assessment.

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
