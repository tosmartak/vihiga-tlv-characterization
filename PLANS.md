# Project plan: Vihiga TLV characterization

Updated 2026-11-06. Scientific freeze v1.0.0 is approved. The [data guide](data/README.md) identifies the local files and [C16](implementations.md#c16-scientific-freeze-v100) records the approval. The next decision is the scope of the catalogue kickoff.

## Output register

| Sequence | Output | Current status |
| --- | --- | --- |
| 1 | Shared governed clean data, engineered features and data dictionary | Scientific baseline v1.0.0 approved on 2026-11-06 |
| 2 | Comprehensive characterization catalogue/report | First substantive analytical deliverable; title and context in `Brains.md` |
| 3 | Primary phenotypic diversity/stability manuscript | Provisional topic recovered; finalize the local analysis plan before modelling |
| 4 | Germination dynamics/establishment manuscript | Conditional proposal; evaluate batch-level data and distinct contribution |
| Scope confirmed | Catalogue and two manuscripts | Confirmed on 2026-11-04 |

Use separate analysis scripts for distinct approved papers/outputs, not separate cleaning pipelines. Each consumes the same validated frozen clean release.

The three-output portfolio is a working programme, not a fixed set of titles, questions or models. Review its boundaries through the comprehensive plan and subsequent clean-data review; do not invent an extra manuscript or force the conditional paper.

## Phase 0. Establish the real local workspace and tidy the project

Checkpoint completed locally on 2026-11-04, with bounded limitations recorded in C3: full historic chat unavailable, Season 1 deployment provenance incomplete, and the project environment launcher needs repair. All nondependent onboarding work is complete. Historical sources remain intact. Review this checkpoint before implementing cleaning.

### Access and state

- Demonstrate access to the primary Windows checkout named in `AGENTS.md`.
- Read applicable agent instructions, root README, `Brains.md`, this plan, `implementations.md` and all relevant existing `docs/` content.
- Inspect Git status including untracked files, current branch, HEAD, remote URL, tracking/upstream and ahead/behind state. Review rather than overwrite unpushed or uncommitted user changes.
- Verify local author settings and authenticated identity without exposing credentials. Treat connector authentication, repository visibility and local Git access as separate facts. Do not push as a test.
- Inventory scripts, source data, exact deployed forms, choices, correction evidence, documentation, tests and generated outputs. Confirm the three current data files really contain data tables.

### Minimal housekeeping

Produce a concise keep/merge/remove inventory. Retain unique scientific content, source records, deployed instruments and functional audit code. Remove verified disposable caches and unused generated artifacts within scope. Propose any material or ambiguous deletion first and use recoverable handling. Remove obsolete placeholders only where safe.

Do not impose a new folder tree on a sound existing tree. Prefer:

- Existing `data/raw`, `data/processed` and minimal temporary/interim storage.
- Existing `instruments/xlsforms` and `instruments/choice-lists`.
- Existing `metadata` for dictionary/provenance where appropriate.
- Existing `scripts/02-audit` unchanged as the raw audit entry point.
- One cleaning plus feature-engineering entry point in the existing harmonization/cleaning area.
- One analysis entry point per approved output in the existing analysis area.
- Bounded output directories by purpose and existing report/manuscript source directories.

The old starter-tree's empty ingest, figure, reporting, configuration or external-data scaffolding is not automatically necessary. Keep it only where it serves an actual dependency, source or approved near-term task. Do not delete meaningful tests, governance or GitHub configuration merely because they do not execute data cleaning.

### Documentation reconciliation

Update the root README to current commands, outputs and status. Replace stale expected-record totals and any statement implying stable physical plots across seasons. Establish distinct document responsibilities from `AGENTS.md`. Reconcile this handoff with existing files; merge rather than duplicate unique decisions.

Inspect the full Analytic Plan Proposal chat if tools permit. Otherwise request the transcript while continuing nondependent onboarding and cleaning design. Recover paper scope before creating manuscript-specific model scaffolding. Record source provenance and uncertain approvals.

**Acceptance.** Verify the checkout, preserve existing work and source evidence, document safe cleanup and link the authoritative records. Record outstanding access, planning and form gaps in the checkpoint.

## Phase 1. Fix the source and metadata contract

- Preserve the documented compatible Python fallback for the completed audit; its broken `.venv` can be repaired when needed for that workflow. Prepare the approved R project library/startup instead of making Python-environment repair a prerequisite to new cleaning. Do not silently change the audit dependencies.
- Record exact current input paths, workbook/sheet structure, source xform IDs and SHA-256 checksums. Use `implementations.md`'s earlier hashes as comparison evidence, not a rule that rejects a newer verified export.
- Use the locally inspected Season 1, 2 and 3 questionnaires and external choice lists. Resolve the four Season 1 Cowpea germination submissions under the older xform ID: the `old/04122024` filename contains settings version 12122024 and definitions identical to the current S1 form. This bounds the gap but does not establish exact deployment provenance. See `instruments/README.md`.
- Build a controlled 39-entry register with source spellings and separate optional display labels. No automatic taxonomic corrections.
- Record entry/context metadata availability through the existing [data-management register specification](docs/data-management.md#supporting-metadata-availability); preserve accepted taxonomy and distinguish unavailable evidence from a negative finding.
- Define table keys, observation grain and allowed join cardinalities before joins. Include season in submission keys, and parent fruit plus seed position/UUID in nested seed keys.
- Define trait applicability by season and species from XLSForm relevance and confirmed exceptions. Use [D07](docs/data-cleaning-decisions.md#d07-dates-identifiers-and-categorical-values) for categorical encoding and evidence-based missingness distinctions; do not invent reasons for blanks.
- Set a stable release schema and naming rules. Preserve source columns in a traceable layer; clean variable names reflect actual semantics. Do not promise every raw field belongs in a single public wide file.

**Acceptance:** unambiguous sources and key contracts; explicit form-version gaps; no guessed labels or units; privacy review of candidate publication columns. Missing forms can be recorded while development proceeds, but block a claim of a fully instrument-verified dictionary.

### Language and build architecture approved

Use **R for cleaning, feature engineering, dictionary generation, catalogue and manuscript work**. The Python audit has its own dependencies and a documented fallback in the [README](README.md#reproducible-workflow). The comparison below records the basis for the R workflow.

| Option | Assessment for this project |
| --- | --- |
| R for all new work | Selected for the planned statistical methods, graphs and tables and a common set of definitions |
| Python cleaning, R analysis | Technically viable, but introduces two active new environments and cross-language type/metadata handoffs without an existing cleaner to justify that overhead |
| Python for all new work | Considered during workflow selection. The statistical and reporting plan uses R |

Read-only local preflight found R 4.6.1 at `C:/Program Files/R/R-4.6.1/bin/Rscript.exe`, with the R 4.6 user library already containing the main data-handling/testing/graphics packages. A file-based UTF-8 preflight loaded them and read current raw/form sheets while preserving literal `None`. The initial bare PATH check had not found this installation. Use an explicit/project-controlled library and startup; the inherited Unix-style locale needs neutralizing for Windows. These were process-only checks, not global setting changes.

The project library is set up with `renv` and uses `openxlsx2` for styled workbooks. Setup and package versions are recorded in [C10](implementations.md#c10-integrated-r-cleaning-features-and-dictionary-build) and `renv.lock`. Add modelling packages when the selected methods require them.

Executable structure in the existing folders:

- One `scripts/03-harmonise/clean_tlv.R` entry point, with internal functions and shared schema/metadata definitions, generates the clean linked tables, supported deterministic features, dictionary and processing/release records in one build.
- One R entry point per output under `scripts/04-analysis`, run sequentially after the approved freeze. No separate plot-only or dictionary pipeline, and no duplicate Python cleaner.
- A focused verification file is justified for source-specific rules, formulas, joins and failure/idempotence behavior. No new generic framework or folder scaffolding is needed.

The integrated build produces the clean Excel dataset and its R companion, the matching dictionary, a restricted processing record and the release manifest. Locations and table relationships are in the [data guide](data/README.md). Preserve the distinct bed, batch, sample, fruit and seed observation units. [Data management](docs/data-management.md#dictionary-and-analysis-ready-output-design) owns the dictionary and delivery specification.

### Comprehensive analysis and feature-specification gate before cleaning

The completed pre-cleaning review maps deployed questions and export columns to analytical use or provenance, defines the approved feature families and specifies the three outputs. [C6](implementations.md#c6-xlsform-hints-and-recorded-germination-window) records the corrected source interpretations for flowering, maturity and the germination window. The analysis plan preserves the conditions for later inferential methods.

For each analysis, specify its question, intended output, species and entries, outcome scale, observational unit, usable seasons, coverage, limitations and required features. For a shared feature, specify its inputs, units, formula, grouping, weighting, sample-size requirement, applicability, missing-data behavior and dictionary description. Record source facts, confirmed decisions and unresolved questions separately. Finalize methods after design checks and diagnostics.

Reuse existing audit checks and results. Its species-level median/IQR outlier calculations are not unit-level descriptive features, and its form-formula comparisons are not cleaned analytical summaries. Do not add a second audit, reinterpret its completed baseline, or treat all named candidate features as approved implementations.

**Gate status.** The 45-family scope, timing rule and R workflow were approved on 2026-11-05. The build implements supported cleaning and deterministic features, including type-7 quantiles and the documented fruit weighting. The provenance manifest tracks features reserved for analysis. Model fitting and substantive analysis follow the approved freeze.

### Implemented cleaning contract

The approved cleaning scope is implemented in `scripts/03-harmonise/clean_tlv.R`. The build uses shared metadata to generate the dictionary and writes outputs to the locations in the [data guide](data/README.md).

| Output role | Grain and key | Current expected coverage |
|---|---|---|
| Field-unit summaries | season + location + species + entry + block | 702 units, with stage-specific applicability and source-summary traceability |
| Germination batches | season + location + species + entry | 234 canonical batches; map all 246 raw submissions |
| Daily germination curves | batch + observed day | Preserve observed cumulative values and interval status; no invented follow-up |
| Necessary organ/fruit/seed repeats | seasonal stage + repeat locator/UUID; nested seeds also include sampled fruit | Preserve actual observation levels and season differences |
| Restricted provenance/exclusions | season + source file/table + Survey ID + UUID/locator | Map all sources and duplicates; one confirmed leaf exclusion |
| Dictionary, QC and release manifest | every output column / rule / file | Same definitions as processing; exact coverage and source/output hashes |

Resolve join cardinalities before implementation: one stage submission to many repeat observations; one fruit to many seed observations; many raw germination submissions to one canonical batch only after exact-equivalence checks. A stage summary joins to a field unit many-to-one; a batch can link to three field units without creating independent germination observations.

Start feature review with keys, valid-sample summaries, supported event-date durations and final germination percentage. Each needs source fields, units, denominator, observation grain and missing-data behavior in the shared definitions. Threshold timing, mean germination time, ratios and nested-seed weighting remain explicit specification choices. No imputation or model-specific scaling belongs in shared cleaning by default. The full candidate list and validation gates remain below.

## Phase 2. Implement one cleaning and feature-engineering entry point

Use one R executable script with well-named internal functions and explicit project-relative inputs; do not create a parallel Python cleaner.

The script should:

1. Validate inputs and schema, preserve source provenance and load literal categories without accidental NA coercion.
2. Apply only confirmed cleaning rules from `docs/data-cleaning-decisions.md`.
3. Exclude the single confirmed erroneous leaf UUID from cleaned repeat data only, asserting its complete compound identity and expected pre-exclusion values.
4. Reconcile and recompute derived summaries using valid repeat counts and the correct species/season nesting. Preserve source summaries and calculation status.
5. Canonicalize exact duplicate germination submissions deterministically, with a mapping to all raw submissions. Do not average duplicates or collapse locations.
6. Harmonize clean units, categories, dates and true structural N/A without blind value conversion, imputation, winsorization or outlier deletion.
7. Produce clean repeat-level and unit/batch-level data where scientifically necessary. Preserve the nested seed hierarchy rather than flattening it away.
8. Engineer approved common features, dictionary metadata and bounded machine-readable QC/provenance outputs.
9. Save validated outputs atomically so failures cannot replace a good release with incomplete files.

No need for another audit ZIP, artificial zero raw-flag count or generic configuration framework. If retained outlier decisions need machine-readable input, use one small targeted decision table or existing metadata structure instead of repeating hard-coded decisions in multiple scripts.

### Approved feature scope and staged implementation

The approved definitions live in [the analysis plan's shared feature contracts](docs/analysis-plan.md#shared-feature-contracts): F01-F33 and G01-G12 specify source fields, formulas, units, grains, weighting, applicability and missing behavior. Account for all 45 families. Implement supported deterministic cleaning/features now; identify analysis-only families, unavailable inputs and genuinely non-applicable outputs with explicit reasons rather than inventing values. Model-adjusted estimates, scaling, clusters and rankings stay in their later analysis entry points. Additional useful deterministic features may be added after source/overlap/redundancy checks and documentation; a new scientific interpretation, correction or selection objective needs consultation.

Run three implementation passes: (1) source-faithful keys, harmonization and approved dispositions against each XLSForm's full roles; (2) feature coverage, usefulness, nonredundancy, formula/grain/missing rules and dictionary generation from the same definitions; (3) independent output/dictionary checks, meaningful edge/negative cases, source immutability and repeat-run equivalence. Stage and validate the complete artifact set before replacing a last-good build; a failed build must not leave an apparently valid mixed release.

Apply approved typing, naming, choice handling, recalculations, deduplication, exclusions and deterministic features. Document assumptions and implementation. Follow the [working agreement](Brains.md#working-agreement) and [approval rules](AGENTS.md) for changes that affect the scientific interpretation or release.

### Validation gates

- Raw source hashes unchanged after processing.
- Exactly one targeted erroneous leaf row excluded for the current source snapshot, no other rows removed by that rule; reapplication is controlled rather than silently double-dropping.
- The affected clean leaf unit has ten valid rows, with means 7.78 cm and 2.59 cm for the verified current source values. Recheck before hard-coding as a new-source test.
- All remaining repeat-count discrepancies are either resolved or explicitly dispositioned. Known stale parent summaries are replaced by verified clean recomputations, not new arbitrary values.
- Exactly 234 germination batch units and 702 seasonal field units for the complete current design; 3,510 logical applicable stage records. A wide field table need not itself have 3,510 rows.
- The 12 extra Season 2 germination submissions map to six duplicate units; no conflicting curves within a canonical batch.
- Keys unique at each stated grain; all joins have checked cardinality and no lost/orphan records.
- Correct units, valid literal `None`, correct structural N/A and no new silent missingness.
- Features tested on first/middle/last groups and boundary cases: zero germination, missing dates/counts, irregular days, nonpositive denominators, partial subsamples and nested samples.
- Re-running from unchanged inputs produces identical substantive outputs with fixed order and explicit handling of volatile timestamps.

**Acceptance:** real end-to-end local run plus focused tests passes; QC distinguishes raw flags from clean dispositions; unresolved scientific exceptions surfaced, not hidden.

## Phase 3. Generate and verify the publication data dictionary

Generate it from the same schema/metadata definitions during cleaning if practical. A separate script is allowed only if integration is genuinely unsuitable, with the reason documented.

The eight-column Excel dictionary and the JSON companion use the same definitions. The Excel file uses matching sheet names and inline choices. The JSON companion carries the source references and R table mapping. [Data management](docs/data-management.md#dictionary-and-analysis-ready-output-design) owns the specification.

Test exact dictionary coverage for every released column, no stale dictionary-only variables, consistent types/units and fully described engineered fields. Include relational keys and the distinction between public analysis data and restricted source provenance. Do not release enumerator identities, original account metadata or exact coordinates by default.

**Acceptance:** column-to-dictionary checks pass and form metadata is verified or its limits are explicit. A prettier workbook does not substitute for complete semantics.

## Phase 4. Freeze a governed shared data release

Create a compact manifest/provenance record in an established metadata location with source/output hashes, schema version, decisions version, dependency/environment versions, commands, QC results and code commit. Avoid one new document per run. Keep volatile run logging distinguishable from reproducible data content.

Reconcile row exclusions, duplicates and confirmed corrections to the release. Record approval for the scientific freeze and follow the [approval rules](AGENTS.md#3-git-and-release-authority) for publication or a GitHub push. The same governed release supports the analyses and publication. Document any approved privacy-specific view.

**Acceptance:** clean data and dictionary reproducible, documented, validated and approved as the analysis baseline. No raw data or sensitive generated files staged accidentally.

**Readiness review, 2026-11-06.** The current files match the verified C14 build. The reconciliation and dictionary checks in C10 through C14 cover the scientific validation gate. [C15](implementations.md#c15-scientific-freeze-readiness-and-proposed-github-checkpoint) identifies the exact candidate and the proposed private GitHub scope. Record approval of the baseline, its version and date, and the commit containing the verified build. The bounded Season 1 form provenance gap and recorded germination endpoint remain part of the analysis documentation. Public release has separate approval and packaging requirements.

**Freeze decision, 2026-11-06.** The verified dataset and matching dictionary are approved as scientific baseline v1.0.0. The [manifest](metadata/provenance/tlv_release_manifest.json) links their fingerprints to the build commit. The approved private GitHub checkpoint contains project code, documentation and non-sensitive metadata. The datasets, audit files and Excel dictionary remain in the governed workspace.

## Phase 5. Build the catalogue first

Before executing the catalogue or either manuscript, follow [the saved literature-to-analysis instructions](docs/analysis-plan.md#using-the-saved-comparison-when-analysis-starts), including the existing concrete adaptations, primary-source rechecks for selected methods and a recorded final method/display disposition. The comparison is saved in the plan; no recovery from chat or temporary helper files is required.

One catalogue analysis entry point should generate the appropriate species and entry profiles, tables and figures from the frozen release, without manual spreadsheet edits. Establish table/figure and narrative structure before producing a large pile of outputs.

Cover establishment, phenology, vegetative morphology, reproductive traits, seed characteristics and post-harvest traits where measured. Show observation coverage, season/location patterns and useful variability. Separate raw subsample variation from field-replicate variation. Preserve the meaning of single-entry species and structural exceptions.

Report descriptive findings clearly and provide uncertainty only where the design supports it. Do not introduce all manuscript methods merely because they are possible. Review comparability, denominators, units, taxonomy display, cross-references and figure labels before drafting the full catalogue.

**Acceptance:** catalogue tables/figures are fully scripted, species/entry detail retained, units and n correct, narrative source-traceable, substantive review completed. Then request the milestone push approval.

## Phase 6. Execute manuscript analyses sequentially

For the primary manuscript, finalize the research questions, estimands, trait families, blocking/random effects, entry-environment structure, distributional models, uncertainty and multiplicity approach before execution. Use the recovered candidate methods only where appropriate. Document diagnostics and sensitivity analyses; do not treat seed-lot regeneration or six observed environments as a stronger design than they are.

For the conditional germination manuscript, verify curve follow-up, seed denominators, batch independence, within-species entry numbers, zero germination and censoring/threshold definitions. Link batch-level germination to field outcomes only with explicit hierarchy; linking a batch to three field replicates does not create three germination replicates. Confirm that its question is distinct from the catalogue and primary manuscript.

The output count is resolved: catalogue/report plus two manuscripts, the germination manuscript conditional. Any future additional manuscript requires a new explicit scope decision.

**Acceptance for each paper:** approved analysis plan, same frozen release, reproducible models/tables/figures, supported claims and verified reporting. Separate review and push approval at each milestone.

## Immediate next-task boundary

**Proposed catalogue kickoff for approval.** Confirm the catalogue questions and table and figure sequence from the [chapter blueprint](docs/analysis-plan.md#catalogue-questions-and-chapter-blueprint). Apply the [saved literature comparison](docs/analysis-plan.md#using-the-saved-comparison-when-analysis-starts) to the methods selected for the first sections. Then establish one R entry point that verifies the frozen fingerprints and generates C01 and C02 for review. This first pass covers the entry register, study design, trait applicability, assessment coverage and sampling depth. Extend the catalogue to later chapters after checking that the first outputs preserve the correct units and denominators.
