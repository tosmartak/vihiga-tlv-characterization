# Brains: Vihiga TLV characterization

Updated 2026-11-06. This file records project context, established decisions and working lessons. [C16](implementations.md#c16-scientific-freeze-v100) records the scientific freeze and [C12](implementations.md#c12-clean-excel-dataset-and-matching-dictionary) explains the Excel and R handoff. Earlier checkpoints cover [local setup](implementations.md#c3-local-phase-0-checkpoint), [planning additions](implementations.md#c4-approved-planning-additions-and-questionnaire-cross-checks), the [analysis plan review](implementations.md#c5-comprehensive-analysis-plan-three-pass-review) and the [XLSForm recheck](implementations.md#c6-xlsform-hints-and-recorded-germination-window).

## 1. Purpose and document boundaries

Our goal is a publication-ready characterization resource for traditional leafy vegetables in Vihiga County, Kenya, followed by a comprehensive catalogue and focused manuscripts. The same governed dataset supports analysis and publication.

Use the project Markdown files as the starting point for each task and as pointers in each handoff. [README](README.md) is the entry point. [AGENTS](AGENTS.md) governs working and approval boundaries. [PLANS](PLANS.md) records the current phase and next gate. [Implementations](implementations.md) records executed work and checks. [Cleaning decisions](docs/data-cleaning-decisions.md) owns scientific cleaning rules. [Analysis plan](docs/analysis-plan.md) owns questions, proposed methods and feature definitions. [Data guide](data/README.md) explains the dataset and dictionary.

### Working agreement

- Work as a collaborator. Check the relevant documents, evidence, code and actual outputs first. Anticipate what the next reader or analyst will need and bring forward a concrete recommendation when a choice matters. Carry settled decisions forward. Ask about genuinely unresolved scientific choices or actions that require approval.
- Keep the workflow simple and efficient. Reuse verified decisions, definitions and entry points. Produce one dependable version of each deliverable in the expected place and format. Excel is the primary reader-facing dataset, with the same data available in R. Use the XLSForm names where they correspond to collected records and explain combined or calculated sheets in plain language.
- Review each deliverable as a new reader would. Open the actual files and check that names, definitions, units, questionnaire rules, denominators and joins match the data. Recompute important derived quantities where a targeted check adds confidence. Distinguish what was measured from what was calculated or inferred. Resolve presentation and scientific ambiguities before handoff.
- Write project documents in the project team's voice, as material the owner can use directly. Use direct wording for decisions and instructions. Keep personal references for attribution that matters or for explicit agent instructions. Keep internal review status and processing detail in the working records.
- Update the owning Markdown document as work progresses and link to it from related guides and handoffs. Close each milestone by checking that the documented status, commands and deliverable links match what was verified. Keep temporary helpers outside the project and remove only verified disposable files.

### Evidence precedence

1. The latest explicit project confirmation, including clearly recorded verbal field-team clarification.
2. The latest identified raw export plus its exact deployed form and external choices, interpreted using those confirmations.
3. Dated completed team-response sheets and verified audit/reconciliation results.
4. Current approved project documentation and tested code.
5. Older documentation, provisional proposals and retrieved chat summaries.

Do not erase a contradiction. Record which source supersedes which, why and when. An audit warning can be correctly generated from a raw export yet already have a confirmed cleaning disposition.

### Project and dataset title

The project and published dataset share the title approved on 2026-11-06. The [README heading](README.md) is the authoritative wording and supplies the title for the generated workbook and release metadata. The catalogue and manuscripts have separate working titles.

## 2. Study context and units

The study has three seasons, two locations and 39 species-entry combinations. Emmaloba is in Luanda Sub-county and Essunza in Emuhaya Sub-county, Vihiga County; the sites represent different local environments/AEZs. Do not infer elevation, soil, weather or AEZ codes without supporting files.

The confirmed roster is:

| Source species group | Entries |
| --- | ---: |
| African Nightshade | 2 |
| Amaranth | 13 |
| Cowpea | 4 |
| Crotalaria | 4 |
| Ethiopian kales | 1 |
| Jute mallow | 7 |
| Pumpkin | 5 |
| Spider plant | 3 |
| Total | 39 |

These are source group labels, not a new taxonomic classification. Tosin confirmed the taxonomy; preserve accession/name spellings and use a controlled entry register. Do not automatically spell-correct names used in Survey IDs. The neutral term **entry** covers genebank accessions, named varieties and farmer-recognized types.

Earlier design clarifications recovered from the TLV conversation describe three common spatial blocks/replicates at each location, containing the entries randomized within each block. Entries were re-randomized each season and seed lots regenerated. A natural gradient was possible; comparable areas were intended. A sketch mentioning 35 varieties was illustrative, not the confirmed roster. Reconcile this description with the local `docs/study-design.md`, rather than silently retaining the older README's looser randomized-bed wording.

The primary field observational unit is season × location × species × entry × replicate. Leaves, pods, fruits, plants and seeds sampled within it are subsamples, not independent field replicates. Identical replicate labels across seasons do not establish the same physical bed, plant, randomization or seed lot. A logical linking code must not be described as longitudinal physical-plot identity without a map that establishes it.

There are six observed location-season environments. A species with a single entry cannot support within-species entry comparisons, and small entry sets constrain complex multivariate and stability analyses.

### Germination has a different unit

Antony ultimately confirmed **separate batches for Emmaloba and Essunza within each season**. Each location's species-entry tray batch supplied seedlings to its field replicates. Germination is therefore season × location × species × entry, with replicate excluded. It must not be collapsed across locations, copied into three independent germination observations or compared as if field replication existed at the tray level. Details and duplicate handling belong in the cleaning log.

General stage sequence: germination, vegetative, inflorescence, fruit, seed, post-harvest. Amaranth fruit-stage records are structurally not applicable. Variable-level applicability also depends on species and deployed season-specific forms.

## 3. The publication programme: what is established and what is not

### First output: comprehensive catalogue/report

Provisional title, explicitly carried forward by Tosin:

**Multi-season characterization of traditional leafy vegetables in Vihiga County, Kenya: Establishment, phenology, morphology, reproductive characteristics, and seed traits**

This is the detailed species- and entry-level catalogue, not merely a short paper or pooled set of species averages. The earlier README envisaged institutional publication and CGSpace. Establishment, phenology, vegetative morphology, reproductive traits, seed traits and post-harvest traits should be presented where actually measured, with comparability and sample coverage clear.

### Recovered manuscript proposals

The old README and retrieved TLV chat fragments identify:

1. **Developmental-stage-resolved phenotypic diversity and stability of traditional leafy vegetable entries across three seasons in western Kenya**: provisional primary manuscript.
2. **Multi-season germination dynamics and establishment stability of traditional leafy vegetable germplasm in western Kenya**: provisional conditional manuscript, dependent on germination series quality, sampling structure and an adequate distinct question.

The exact titles above remain earlier assistant proposals, not final user-approved titles. On 2026-11-04 Tosin explicitly confirmed that **three papers means these three outputs, including the catalogue/report**. On 2026-11-05 Tosin emphasized that this is a working portfolio whose questions, boundaries and methods remain provisional. The germination manuscript remains conditional; no extra paper is added to meet a count. Output questions and candidate methods are maintained in `docs/analysis-plan.md`.

### Analytic Plan Proposal: explicit retrieval limitation

The user specifically requested detailed review of the project chat titled **Analytic Plan Proposal**. Several targeted retrieval attempts recovered July 2026 TLV decisions and the old README, but not a complete transcript of that named chat. Consequently, this file is a comprehensive reconstruction of the available evidence, **not certification that every message in that other chat was read**.

Phase 0 found the named chat through the desktop app and read all five exchanges exposed by `read_thread`, from the final leaf confirmation through the handoff. Asking for ten turns still returned five, `hasMore=false` and no cursor. Earlier transcript access remains unavailable. The local `docs/Analytics plan - copied directly.docx` was read in full as body text and reconciled into `docs/analysis-plan.md`, with the original preserved. These sources and Tosin's clarification support the current programme without certifying full chat recovery.

On 2026-11-05 Tosin supplied an earlier-chat extract covering analytical architecture, interpretation issues, the output portfolio and initial design questions. It was compared with later decisions, actual questionnaires/choices, exports and code before approved additions. The new source fills part of the retrieval gap, not the entire historic transcript. C4 records its provenance and the bounded checks. Detailed additions live in D06/D07 of the cleaning log, the analysis-plan decision menu, the existing data-management metadata specification and the pre-cleaning gate in `PLANS.md`.

### Analysis ideas recovered, not a blanket execution mandate

Retrieved earlier assistant text suggested species/entry descriptions; distribution-appropriate mixed models; entry × environment reaction norms/variance components; species-specific Gower/PCoA; developmental-stage block integration; stable/validated clustering; trait-family multiplicity control and uncertainty around comparisons. These are candidate methods requiring design checks, diagnostics and scope approval, not a requirement to run every technique.

Use continuous, count, ordinal, nominal and germination outcomes according to their measurement scale and replication. Avoid treating ordinal category codes as continuous measurements automatically. Do not pool non-comparable traits across species. Large multivariate models, rank claims or stability/breeding interpretations must be justified by the available entry numbers and six observed environments.

The programme must not claim nutritional superiority, consumer preference, disease resistance, causal management effects or overall agronomic superiority from outcomes that were not measured. Regenerated seed lots and observed environment differences must not be misrepresented as a clean causal test of environmental effects alone.

## 4. Audit history and the current analytical starting point

The raw audit and approved cleaning and feature engineering have been completed locally. The clean Excel and R datasets and the matching dictionary are ready for release review. [C12](implementations.md#c12-clean-excel-dataset-and-matching-dictionary) records the verified handoff. The scientific freeze is the next gate in [PLANS](PLANS.md). Candidate analysis methods remain subject to the design and diagnostic checks in the analysis plan.

The latest verified local rerun found full logical completeness and one repeat-count flag, matching the November-upload baseline. Counts, fingerprints and execution evidence are in C1/C3 of `implementations.md`. C4 performs only the bounded source checks needed for documentation, without changing or rerunning the audit. Detailed dispositions are in the cleaning log.

Important historical states:

- Original 3,978 expected stage records assumed three germination replicates and is superseded.
- The intermediate 3,393 expectation used one germination batch across both sites and is superseded.
- The final site-specific germination design expects 3,510 logical stage records.
- An apparent 1,170 missing records came from the wrong Season 3 export. Regenerating that export resolved it with the old identifier logic. No choice-label normalization patch was needed.
- The October count of 23 integrity flags included 15 stale calculated summaries and eight source-confirmation issues. The delivered revision separated derived checks from source-confirmation flags.
- The October 13-item team list was eight integrity questions plus five outlier questions. It is now a resolved/dispositioned record, not a fresh list to send to the team.
- November verification found 22 stale derived summaries. Seven additions followed verified count/seed edits; this is not seven newly discovered source errors.
- The final leaf-row exclusion was confirmed after that rerun; it is applied only during cleaning because the backend could not remove the row.

Do not confuse full stage-record coverage with complete values in every trait. Structural applicability, valid denominators, observed samples and feature availability still need clean-data checks.

## 5. Instrument and implementation facts that prevent repeat mistakes

The available source workbooks named `Vihiga TLV Characterization 12122024_01.xlsx` and the project-source `vihiga_tlv_characterization_s3_24102025.xlsx` are **XLSForms** containing `survey`, `choices`, `settings`. The separate November upload with the latter basename is a **data export** containing `maintable` and repeat tables. Match contents, not filename alone.

The cloud run lacked an independently checked Season 2 form. Local Phase 0 located and inspected all three named seasonal forms; S2 and S3 survey/choice definitions match, while settings differ. The audit still uses only its Season 3 reference for design-grid logic, so successful execution is not full dictionary verification. Four S1 Cowpea germination submissions carry the older December 4 xform ID. The locally named older December 4 workbook has version 12122024 and definitions identical to current S1, leaving a bounded exact-deployment provenance gap. See `instruments/README.md` for hashes and inspected structure.

The broad phrase 'Season 1 contains only aggregates' is wrong. Individual leaf rows and pod rows for applicable species exist in Season 1. Selected blocks differ: stalks, pumpkin vine/laterals, pumpkin seed nesting and structural traits. Use the explicit harmonization matrix in the cleaning log and verify it against deployed forms.

Do not trust old form-stored means after repeat-row edits. The user accepts recomputation. Even a value that still matches the form's sum/declared-count formula can be analytically wrong when an erroneous repeat remains in the sum.

The November uploaded `02-audit.zip` matches the delivered final v2 patch's three Python scripts and audit README byte-for-byte. Their hashes are in `implementations.md`. Subsequent scratch-only identifier/chronology changes were drafted when the Survey ID column appeared absent, then cancelled when Tosin found it hidden. Those changes were **not delivered as the accepted audit package**. Do not silently promote modified scratch files into the local baseline or claim their stricter identifier gate is already installed.

The working audit command remains `python .\scripts\02-audit\run_audit.py`. Explicit path settings, not a new YAML configuration layer, are the user's preferred approach. Preserve functioning Excel compatibility: simple formatted ranges, no unnecessary advanced objects, validated atomic save, and suppression only of the known harmless missing-style warning.

## 6. Local workspace status

Intended checkout: `%USERPROFILE%\OneDrive - CGIAR\Documents\GitHub\vihiga-tlv-characterization`.

Intended repository: `https://github.com/tosmartak/vihiga-tlv-characterization`, private.

Cloud checkpoints C1/C2 could not access Windows. Local checkpoint C3 now verifies this exact working directory and Git root, branch `main`, full HEAD `600b8022ad04bbb9226a3729ea3e5221bcdce033`, and the intended remote. A read-only remote query matched that HEAD; cached upstream comparison is 0 ahead / 0 behind. Local Git's resolved credential and GitHub CLI independently authenticated as `tosmartak`. Author name/email settings were inspected separately. None of these checks tested write permission.

The pre-existing cleaning-log edit and four untracked handoff files were preserved. Raw data, current audit code and the completed follow-up workbook match C1 hashes. The actual audit entry point ran locally with the existing project packages using the app's compatible Python because `.venv` points to a missing original interpreter. See README for the working fallback and C3 for validation and cleanup. Direct local work is now established. No commit, push, PR or publication occurred.

## 7. Lessons journal

| Lesson | Required practice |
| --- | --- |
| A selected primary folder is not evidence that this task can read it | Show actual working directory and checkout contents before claiming local work |
| Same Survey ID recurs across seasons | Always include season; repeat corrections also use table and UUID |
| Form and export can share a basename | Inspect sheet names and xform metadata before parsing |
| Tray germination is not a field replicate | Use the confirmed batch-level key; never inflate germination sample size |
| Different sites can have distinct germination series | Preserve location; do not collapse distinct sowing dates/curves |
| A raw flag can have a confirmed cleaning remedy | Keep raw evidence and attach a disposition rather than suppressing the flag |
| Plausible extremes are not automatically source-verified | Require explicit confirmation before closing review; retain confirmed extremes |
| Backend repeat corrections leave stale parent calculations | Recompute from validated samples, preserving source means |
| Broad schema summaries can be misleading | Harmonize field by field and respect genuine structural N/A |
| Repeat row IDs may run opposite to sample positions | Match explicit position and UUID; never assume displayed row order equals sample number |
| Statistics must respect the sampling hierarchy | Do not pool subsamples or duplicate germination batches as independent replicates |
| An earlier assistant draft is not an implemented feature | Verify delivered files, actual code, hashes and execution results |
| Missing download links previously obstructed handoffs | Verify that requested artifacts exist and provide explicit links; local work thereafter avoids routine packages |
| 'Three papers' and 'report plus two manuscripts' are not automatically equivalent | Recover the plan and resolve the output register explicitly |
| Project folders can sprawl | Reuse entry points and owning docs; inventory before deletion and keep a single lessons journal |
| A checked-in command can select a broken or wrong interpreter | Verify the interpreter and imported package paths; preserve existing dependencies before repairing an environment |
| An ignored outputs folder can contain unique team evidence | Distinguish generated workbooks from historical responses before cleanup |
| Punctuation is not the definition of a multiselect option | Resolve each response against the seasonal question, choices and filters; preserve atomic labels such as Brown and tan |
| An absent repeated explanation is not an unresolved design decision | Read the established unit/key hierarchy and confirmations before asking; do not ask Tosin to reconfirm the seasonal-bed design or location-specific germination batches |
| Germination repeat count deliberately ends at the declared last event | Use the XLSForm's sowing-to-last-event window and Tosin's clarification; a terminal increase is not evidence of incomplete recording. Do not invent extra monitoring days or eventual capacity |
| A nonblank calculated zero does not establish a measured applicable trait | Follow the actual child question, ancestor relevance and species filters when defining analytical availability |
| A label-only inventory omits operative instructions | Read every XLSForm hint alongside labels, types, choices, filters, ancestor relevance, repeats, constraints and calculations before asking. Source group placement does not override explicit measurement timing |
| A matching category label does not establish equal seasonal measurement opportunity | Compare every choice code and species-filter cell, including single-selects. Changed options can confound apparent descriptor plasticity with form version |
| A successful Excel import can still misread explicit empty export cells | Check actual cell values and missingness against an independent reader; restore only XML-proved empty coordinates, never a global replacement of a suspicious string |
| An R public-network prompt is not a dependency-download requirement | Keep the local build free of incoming services and firewall changes; use the restored project library. Outbound package restoration is a separate operation |

Append future lessons here only when they change future practice. Execution details belong in `implementations.md`; exact value corrections belong in the cleaning log.

## 8. Evidence map and remaining gaps

Cloud evidence includes retrieved July 2026 TLV fragments, the original README recovered as `libfile_b623c02948c4819195aa1e14f5ed9b07`, delivered cleaning decisions and November source/audit evidence. The older backend-correction checklist supplies D09's historical register. Local C3 adds the actual root/docs tree, source hashes and workbook sheets, deployed-form candidates and choices, complete body text of both local Word notes, script/dependency inspection, the actual audit run, Git checks and Tosin's output-scope clarification. C4 adds the user-supplied earlier-chat extract, questionnaire/choice/export checks and the latest pre-cleaning planning instruction, while retaining later confirmed design and cleaning decisions.

Limitations that must not disappear during handoff:

- No full transcript of **Analytic Plan Proposal** was recovered; the supplied earlier-chat extract and recent accessible exchanges are now indexed in C4.
- Exact provenance of the earlier Season 1 xform remains bounded but incomplete, as described in the instrument register. S2 is now locally inspected.
- The local clean dataset and dictionary are available. See [C12](implementations.md#c12-clean-excel-dataset-and-matching-dictionary) for the Excel and R handoff and [PLANS](PLANS.md) for the scientific-freeze gate.
- The historical correction register preserves earlier source decisions; it is not a licence to reapply edits to already corrected exports.

The source-role plan covers 131 fields across 380 seasonal instances, all eight groups and 39 entries, and 45 approved feature families. [D02](docs/data-cleaning-decisions.md#d02-germination-unit-duplicates-and-cumulative-semantics) owns the implemented germination timing rule. C6 records source timing and the eight choice and filter differences. [C12](implementations.md#c12-clean-excel-dataset-and-matching-dictionary) records the handoff of 702 beds and 234 batches across 29 linked tables with 702 dictionary definitions. The manifest tracks 34 implemented and 11 analysis-stage feature families. See [PLANS](PLANS.md) for the scientific-freeze gate.
