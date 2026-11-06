# Implementation record

This file records work actually performed. Planned tasks belong in `PLANS.md`; scientific/record-level cleaning rules belong in `docs/data-cleaning-decisions.md`. Future entries should state date, scope, changed paths, exact command or entry point, source versions, validation results, limitations and Git status.

## C1. Cloud reconciliation of November source uploads

Date: 2026-11-03. Environment: cloud workspace, **not the Windows checkout**.

Actions performed:

- Read the completed 13-item pending-confirmation workbook and the new three-season raw exports.
- Extracted the user-supplied Python sources from `02-audit.zip` into isolated scratch work without changing the uploaded archive or raw files.
- Executed the supplied `audit_tlv.main` engine against those exports with all germination scopes `entry-location` and the available Season 3 reference form/choice lists.
- Produced diagnostic JSON and a row-level reconciliation in scratch, not a replacement local repository or a delivered cleaned dataset.
- Verified the Mtere leaf record directly in the current and earlier raw export, including its row UUID and matching records across all seasons.
- Reconciled confirmed dates, germination and repeat counts, outlier responses, seed changes and calculated means.

### Verified current-source baseline

| Measure | Result |
| --- | ---: |
| Expected logical stage records | 3,510 |
| Observed logical stage records | 3,510 |
| Missing logical stage records | 0 |
| Unexpected records | 0 |
| Raw stage submissions | 3,522 |
| Raw source-confirmation integrity flags | 1 |
| Chronology violations | 0 |
| Repeat audits requiring review | 1 |
| Stored calculated-value mismatches | 22 |
| Formula-matching denominator conflicts | 2 |
| Raw germination submissions | 246 |
| Canonical germination units | 234 |
| Extra identical germination submissions | 12 |
| Exact duplicate germination units | 6 |
| Conflicting germination units | 0 |
| Statistical outlier candidate rows | 4 |
| Of those still labelled pending by the old script | 3 |

Per season: 78 germination, 234 vegetative, 234 inflorescence, 156 fruit, 234 seed and 234 post-harvest logical records, totaling 1,170. Raw main-table counts: 1,170 / 1,182 / 1,170. The extra 12 occur in Season 2. Four outlier rows are the confirmed 481, 1.6, 77 and 64; the old script only knows the earlier confirmation for 77.

The single raw integrity flag is the subsequently confirmed erroneous Season 2 Mtere leaf row. Its two stored leaf means still match the form's sum/declared-denominator formula despite that erroneous eleventh row; the two denominator-conflict checks are not two additional unresolved records.

The 22 mean mismatches comprise the earlier 15 plus four fruit-length means affected by corrected sample counts and three pumpkin seed means affected by corrected measurements. Cleaning must recompute them, not return them as new source questions.

### Limits of this execution

This was an audit-engine and diagnostic run. It was not an end-to-end invocation of the user's Windows `run_audit.py`, and a new final Excel audit workbook was not generated/delivered. The engine reads its reference form for the design grid; the Season 2 questionnaire path was supplied using the available later-season reference only for path validation, not as an independently verified exact deployed Season 2 form. The actual local instruments and environment still need inspection.

The latest explicit user confirmations after this run close the leaf and Pumpkin C interpretation questions, as recorded in the cleaning log. They do not alter the raw files or retroactively make this a cleaned-data validation run.

### Source fingerprints for matching local files

These identify the files uploaded for the verified rerun. They are not instructions to replace a newer validated local source. The `(1)` suffix on Season 1 is an upload filename, not a scientifically different season.

| Uploaded source | SHA-256 |
| --- | --- |
| `vihiga_tlv_characterization_s1_12122024(1).xlsx` | `19415cf4d65a8a805d97354aa86f1fc1e18a1873f62c6308eae41a39ce9bb924` |
| `vihiga_tlv_characterization_s2_12052025.xlsx` | `04efcdc5031cc1221d0a5b35df4040c88eb20aec4e80fedfefc1288452f6a394` |
| `vihiga_tlv_characterization_s3_24102025.xlsx` | `1b0b306f369bceb479dc54df9ce33041da405cdc816cc0652f191984184ee53c` |
| `TLV_Pending_Team_Confirmations_2026-10-20_completed.xlsx` | `64f03e2f7dd4642d979f865f49ffc205f8aa01fd39e45bc49399b00ece20af14` |
| `02-audit.zip` | `04209959bd427c59d2f011a1130b52c07bb761d609fbf3ca3dba346b8968bd32` |

The uploaded audit sources exactly match the corresponding delivered final v2 patch members:

| Source file | SHA-256 |
| --- | --- |
| `run_audit.py` | `163f634b1a88319fd12eee3a6ff4af233315b40478e77482d8e58c57677fece6` |
| `audit_tlv.py` | `2d3c7718e0326d84651b50b69761a2303ed266be666c0e68a55134bc0ae1cccb` |
| `build_audit_workbook.py` | `c87fc5343cced90b98542ab1085f307df236f48422688d07066adba0fe9c41e8` |
| Audit `README.md` | `828f01f95062538985f10c8e9af510b85278d8dc40bc51b1a9b2b6c970d7e8b7` |

## C2. Local-access diagnosis and handoff preparation

Date: 2026-11-04. Environment: cloud workspace.

Verified that this task was still running on Linux at `/workspace/scratch/a14cf7ad4ed5`, without access to the requested Windows repository path or a local desktop filesystem tool. Connected GitHub identity was `tosmartak`; a repository metadata request returned 404. Local Git credentials, author settings, branch, HEAD, remote and push access were not verified.

Reviewed the delivered cleaning-decision log, audit scripts/README, recovered original repository README, available audit/reconciliation evidence and targeted TLV conversation fragments. Created this handoff's `AGENTS.md`, `Brains.md`, `PLANS.md`, this implementation record, an updated cleaning-decision log and a new-task prompt. The full Analytic Plan Proposal transcript and the current local root/docs tree were not accessible. These gaps are explicit rather than filled with assumptions.

No Windows repository files were changed or deleted. No local cleanup, cleaning implementation, feature generation, dictionary, data freeze or manuscript analysis was completed here. No Git commit, push, PR or publication was performed. There is no verified local commit SHA to report for C1 or C2.

## C3. Local Phase 0 checkpoint

Date: 2026-11-04, Africa/Nairobi. Environment: actual Windows checkout, not cloud scratch. Phase 0 completed with the limitations below; no cleaning implementation, dictionary, data freeze or substantive analysis was attempted.

### Access and Git evidence

Both `Get-Location` and `git rev-parse --show-toplevel` resolve to:

`%USERPROFILE%\OneDrive - CGIAR\Documents\GitHub\vihiga-tlv-characterization`

- Branch: `main`; upstream: `origin/main`.
- Full HEAD: `600b8022ad04bbb9226a3729ea3e5221bcdce033`.
- Fetch/push URL: `https://github.com/tosmartak/vihiga-tlv-characterization.git`.
- `git rev-list --left-right --count 'HEAD...@{upstream}'`: 0 ahead / 0 behind against the cached upstream.
- `git -c credential.interactive=never ls-remote --heads origin main`: remote main also `600b8022ad04bbb9226a3729ea3e5221bcdce033`.
- Local author configuration, inherited from the existing user Git configuration: name `tosmartak`; email configured and inspected separately from authentication. The personal address is not repeated in project prose. No configuration changed.
- `gh api user --jq .login`: `tosmartak`. Separately, local `git credential fill` was captured in process memory and its resolved credential used for a read-only `/user` query: `tosmartak`. No token or credential values were displayed or written to disk. Credential-manager account enumeration returned no account names and was not treated as identity proof.
- Default restricted-network checks first failed DNS/network resolution; authorized read-only checks with network access succeeded. No push, dry-run push or write-permission test was used. Read access and identity do not establish write permission.

Pre-existing work at arrival: modified `docs/data-cleaning-decisions.md`; untracked `AGENTS.md`, `Brains.md`, `PLANS.md`, `implementations.md`. The cleaning log was read and compared with its committed predecessor; its new dispositions were preserved without modification. `AGENTS.md` was preserved unchanged. The other three handoff documents were updated in place. No staged changes existed and none were staged.

### Read, inventory and reconciliation

Read the root instructions, README, Brains, plan, implementation record and complete cleaning log before source edits. No applicable parent instructions were found. Inspected all Markdown under `docs/`, root governance files, audit entry point/README and relevant engine/validator code, instruments, metadata and tests. Tests and the three metadata destinations currently contain only placeholders; there is no existing cleaning or analysis entry point.

Read complete body text of `docs/Analytics plan - copied directly.docx` and `instruments/xlsforms/ODK_missing_data.docx`. The former preserves the report plus primary/conditional manuscript portfolio and candidate methods. The latter records historical form-change discussions, including colour options, repeat structures and phenology features; it is not a licence to add unmeasured traits. Both originals remain intact. Nine descriptor PDFs and two descriptor/roster workbooks were inventoried and retained; the PDFs were not fully reviewed for scientific content or rendered in this phase. Vine spinach's descriptor does not change the confirmed roster.

The desktop chat tools located **Analytic Plan Proposal** (`6a6aea73-b60c-83ea-a5bc-956a52950ebc`) and returned its five most recent exchanges. A request for ten turns still returned five, `hasMore=false`, no older cursor. This is partial retrieval, not a full transcript review. The visible exchanges confirm the leaf/Pumpkin C dispositions and the handoff boundary. Tosin then explicitly clarified in this local chat: **three outputs including the catalogue/report**, not three journal manuscripts plus the catalogue. Updated the output register and reconciled the local Word portfolio into the existing analysis-plan Markdown, preserving provisional status of methods and titles.

Corrected stale 3,978 / 1,326 totals and field-replicate germination wording in current navigation/design prose. Annotated, rather than erased, the July historical decision's superseded totals. Corrected audit output filenames. Linked the distinct document owners. Removed generic instructions that could imply authorization to push or open a PR; no new configuration layer was introduced.

### Sources and instruments

All three `data/raw/vihiga_tlv_characterization_s[1-3]_*.xlsx` paths configured in `run_audit.py` contain `maintable` and repeat data, with main counts 1,170 / 1,182 / 1,170. Their SHA-256 values exactly match C1, including the S1 file without the upload suffix. All three audit Python files and audit README exactly match C1 hashes. The completed pending-confirmation workbook also matches C1 (`64f03e...20af14`). No raw files, source forms or audit code were modified.

All three local seasonal forms contain `survey`, `choices`, `settings`. The S2 form was independently inspected locally, resolving that cloud gap. S2/S3 survey and choices compare equal, while settings identify distinct seasons. Instrument hashes, row counts and provenance findings are maintained in `instruments/README.md`, not duplicated here.

S1 has 1,166 submissions under the December 12 xform ID and four Cowpea germination submissions under the December 4 ID. The historical December 4 filename contains version 12122024 and survey/choice definitions identical to current S1. This limits potential schema differences but does not prove the exact originally deployed December 4 instrument. Do not claim a fully deployment-verified dictionary until resolved or explicitly bounded. External lists validate the 8 species groups, 39 unique species-entry combinations, 3 blocks and 2 locations.

### Environment, commands and actual audit results

The system `python` is `C:\Python315\python.exe` (3.15.2) without project packages. Existing `.venv` records Python 3.12.8 at an unavailable Miniconda location; its launcher fails. Its installed packages were preserved and successfully imported using the app's bundled Python 3.12.14 with `PYTHONPATH` set only for the invoked process environment to `.venv/Lib/site-packages`. Imported versions and paths verified: NumPy 2.5.1, pandas 2.3.3, openpyxl 3.1.5, all from this project's existing packages and within `requirements.txt`. Bundled pandas 3.0.1 was not used. No packages were installed or settings changed globally.

Executed from the actual repository root:

```powershell
$env:PYTHONPATH = (Resolve-Path .\.venv\Lib\site-packages).Path
$env:PYTHONDONTWRITEBYTECODE = '1'
& "$env:USERPROFILE\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" -u .\scripts\02-audit\run_audit.py
```

Then executed the same entry point again with `runpy.run_path(..., run_name='__main__')` after capturing source/output digests in memory. Both complete runs generated and validated the actual expected JSON and Excel workbook successfully. The second run produced identical JSON bytes and identical uncompressed workbook package parts excluding volatile `docProps/core.xml`. All raw hashes remained unchanged.

| Diagnostic | Local result |
|---|---:|
| Expected / observed logical records | 3,510 / 3,510 |
| Raw stage submissions | 3,522 |
| Missing / unexpected | 0 / 0 |
| Raw integrity flags / repeat reviews | 1 / 1 |
| Chronology violations | 0 |
| Stale calculated summaries / denominator conflicts | 22 / 2 |
| Raw germination submissions / canonical units | 246 / 234 |
| Extra submissions / exact duplicate units / conflicts | 12 / 6 / 0 |
| Outlier candidate rows / old-script pending labels | 4 / 3 |

The known raw leaf flag remains intact; its clean disposition is D04. The three stale outlier review labels are dispositioned in D08, not new team questions. Local outputs:

- `data/interim/audit/audit_data.json`, SHA-256 `affa5659ce783b82fa39038c8a5375f1ef328d055f5e336bf75451a25ca46269`.
- `outputs/audits/tlv_completeness_integrity_audit_compatibility.xlsx`, reopened successfully with all 23 expected sheets. The existing validator checks package integrity, required sheets and compatibility constraints before atomic replacement.

Additional in-memory diagnostics passed: unique expected keys; 234 germination keys without replicate; literal `None` and zero preserved as observed values; export/form sheet distinction; exact leaf UUID/position/value match and diagnostic recomputation to ten valid leaves, means 7.78 and 2.59 cm. Negative checks confirmed rejection of invalid germination scope, mismatched seasonal path keys, missing source paths and a nonexistent workbook. These were checks of existing functionality, not a new cleaning pipeline. No new test files or feature outputs were created. `git diff --check`, local Markdown link-target checks, instrument-register hash assertions, unchanged audit-code hashes, prior-audit recovery verification and empty-index/cache checks passed. No em dashes were introduced.

### Keep, reconcile, remove and proposed archive inventory

| Material | Action and reason |
|---|---|
| Raw exports, forms including `old/`, choices, descriptor materials, functioning audit code | Keep untouched; scientific/source provenance or actual dependencies |
| Word analysis proposal | Reconcile its unique portfolio/method constraints into existing `docs/analysis-plan.md`; keep original as historical source |
| Root handoff documents | Update their assigned responsibilities; no extra journal or duplicate replacement documents |
| Backend checklist, blank/completed pending sheets, preliminary team-completed audit | Keep in current ignored `outputs/audits/`; unique responses/history. Possible later archive into an approved evidence store, only after path/content inventory and approval; nothing moved now |
| Prior generated JSON and compatibility workbook | Preserve before replacement in ignored `data/interim/phase0-recovery-20261104/` under original basenames; old summary has 8 integrity flags and 15 mean mismatches. These are historical generated outputs, not the new baseline |
| `scripts/01-ingest/.gitkeep`, `scripts/05-figures/.gitkeep`, `scripts/06-reporting/.gitkeep` | Remove obsolete one-byte tracked scaffolding after checking contents and references; no executable dependency. Their empty directories were removed |
| Empty untracked `config/`, ignored zero-byte `outputs/.gitkeep` | Remove; explicit paths are in entry points and outputs already has a tracked README |
| `scripts/02-audit/__pycache__/` | Remove the two inspected `.pyc` files and now-empty directory; disposable generated cache |
| Data, metadata, tests, harmonization and analysis placeholders | Keep intentionally useful structure; ignored data do not make their placeholders obsolete |
| Existing `.venv` | Keep its dependency inventory/packages; repair launcher in the next environment preflight |

The first attempt to back up generated outputs to the execution host's temporary directory failed with a filesystem permission error. Before audit replacement, the backup was successfully written to the ignored recovery directory above. No historical source evidence was lost. Deleted tracked placeholders can be recovered from HEAD; removed empty directories and bytecode are recreatable. No material/ambiguous source deletions or moves were performed.

### Data/privacy review and final scope

`git ls-files` shows no raw, interim, processed or external dataset tracked, only data READMEs/placeholders. `git check-ignore -v` confirms raw files, audit JSON/workbooks, `.env` and local config patterns are excluded. The new recovery directory is also ignored. `metadata/`, instruments and docs are not blanket-ignored, so future files there require deliberate field/content review before staging.

Raw main tables contain submitter and submission metadata plus latitude/longitude columns. No such observed values were copied to project prose or staged. Pattern screening of tracked text and Office XML found no credential-like tokens, email addresses or coordinate-like value pairs; this is a bounded screen, not a complete secret or history audit. Nine tracked Office documents have creator/last-editor properties, including the proposal, forms, historical forms, materials workbooks and ODK notes. They remain intact pending distribution/privacy review. PDF properties and all historic Git blobs were not exhaustively reviewed. No release approval is implied.

Files edited by this checkpoint: `README.md`, `CONTRIBUTING.md`, `Brains.md`, `PLANS.md`, this record, `docs/analysis-plan.md`, `docs/study-design.md`, `docs/repository-setup.md`, the historical audit decision annotation, `instruments/README.md`, `outputs/README.md`; three tracked placeholders deleted. The pre-existing cleaning-log edit and untracked AGENTS file remain part of Git status but were not authored or altered by this checkpoint.

Final state remains on the full HEAD above, with local documentation changes and three placeholder deletions, four handoff documents still untracked, nothing staged, committed, pushed, published or opened as a PR. No write access claim is made.

Next bounded phase: environment preflight and source/key/privacy contract, then one cleaning/features/dictionary entry point. The proposed compact schema is in Phase 1 of `PLANS.md`. The full older chat and exact S1 deployment remain evidence limitations; no additional paper-scope question remains. Scientific freeze and release still require explicit approval.

## C4. Approved planning additions and questionnaire cross-checks

Date: 2026-11-05, Africa/Nairobi. Scope: documentation only, following Tosin's approval of the earlier-chat comparison and latest instruction to plan analyses/features before cleaning. The actual checkout remains on `main` at full HEAD `600b8022ad04bbb9226a3729ea3e5221bcdce033`, with the intended remote and pre-existing uncommitted changes preserved. No new local authentication or remote-write test was needed for this bounded local review.

### Source and implementation comparison

Read current root instructions, README, Brains, PLANS, cleaning decisions, C3 and relevant study-design/data-management/analysis documentation. Compared proposed additions against `run_audit.py`, `audit_tlv.py`, `build_audit_workbook.py` and the audit README. The only executable project workflow is still the established audit. Its existing key/completeness, repeat, calculation, germination, chronology, unit and outlier checks were not rewritten or duplicated.

The user supplied an earlier-chat extract as a local text attachment, SHA-256 `aebafe395979befef3c87989def5f3a20ec37c7b185690b6a775b87d26149bd8`. It includes sections 2–5 and the final recommendation, covering architecture, interpretation issues, output proposals and initial design questions. This supplements the local Word portfolio and accessible recent chat exchanges; it is not the full historic transcript. Later confirmed decisions take precedence, including the 3,510-record design, cumulative germination, location-specific batches, taxonomy acceptance and cleaning dispositions.

Before document edits, captured SHA-256 values in session memory for 61 existing files: tracked/untracked project files plus the three explicit raw inputs and current audit JSON/workbook. Source checks used read-only Python standard-library ZIP/XML extraction, not workbook editing or a new saved script. Inspected the named seasonal forms' survey/choices/settings and matching raw tables. No packages were installed and no pipeline entry point was run.

### Findings supporting the additions

- All three seasonal forms have eight multiselect questions: the fields/stages now listed in D07. Across their 24 season-field combinations, inspected 1,926 nonblank answers; 229 contain multiple options. Checked the observed labels against the actual seasonal lists, applicable species relevance and all species choice-filter columns used by those questions. No unmatched observed option was found. The inspected lists have unique codes/labels within each targeted list and no comma inside an atomic option.
- Current exports store these responses as labels, with commas between multiple selections. Brown and tan is one seed-colour option; Grey black,Cream and Grey,Black,Cream have different two-/three-option meanings. The later forms add Light-green to stalk colour. These facts justify source-aware parsing and dictionary rules; they do not authorize an unconditional comma split for future sources or an unreviewed cross-season recoding.
- Confirmed the flesh-texture specification/control questions are in different stage groups in every inspected form, with code 5 meaning Other (specify). Each export contains 30 texture responses, all Smooth (firm), and no Other; the specification field is blank throughout. D06 records a questionnaire limitation with no affected Other response in this snapshot. No new audit flag or team correction request was created.
- Existing code computes species-level median/IQR for outlier screening, and form-formula comparisons using declared denominators. It does not deliver the proposed cleaned within-unit median/IQR summaries or an analysis release. Their planning treatment is now explicit without changing those audit computations. Raw subsample tables support future unit summaries, while aggregate-only S1 blocks retain the previously documented limits.
- Existing audit evidence already establishes complete logical stage coverage and distinguishes known structural exceptions. New missingness documentation separates submission/value status and evidence for biological causes, without inferring crop failure or labelling every blank a new problem.
- `data/external/` contains only its placeholder. A bounded raw-column screen found no explicit rainfall/temperature/soil/management, seed-lot/batch, replacement or failure fields. Metadata availability remains to be established from the existing records and Tosin; no claim that external/paper evidence does not exist was made.

### Established study units retained

Tosin correctly pointed out that the proposed within-season bed-continuity question repeated established design. Verified the prior committed `docs/study-design.md` and README as well as current documents: the randomized seasonal entry-by-block bed is the field unit, and stage adds the assessment level. Tosin reaffirmed the same-bed interpretation. Removed the redundant pending question/subsection and PLANS task rather than reopening this settled point. `docs/study-design.md` is byte-for-byte unchanged from the start of C4.

The existing distinction is preserved: 702 seasonal field beds across six environments; 234 location-specific germination batches supplying their location's three field replicates; 246 raw germination submissions including 12 extra copies across six S2 units. Within-season stage linkage does not create repeated physical-bed identity across re-randomized seasons. Organ observations remain subsamples, and duplicate germination submissions do not supply independent replication. The new lessons entry requires checking documented confirmations before asking Tosin to reconfirm an established design.

### Documentation changes and next gate

- `AGENTS.md`: questionnaire/choice/filter and existing-evidence checks before interpretation; ask Tosin about genuinely unresolved scientific meaning without reopening settled decisions; preserve the completed audit; plan before cleaning.
- `docs/data-cleaning-decisions.md`: D06's source-verified flesh-texture limitation; D07's choice-aware multiselect representation and evidence-based missingness distinctions. Existing record dispositions and the audit baseline remain intact.
- `PLANS.md`: median/IQR as candidate within-unit features, cross-links to the owning encoding/metadata rules, and the comprehensive analysis/feature-specification gate before cleaning. No automatic approval of all features, quantile rules or weighting conventions.
- `docs/analysis-plan.md`: provisional response-family menu, stage/multiselect weighting decisions, limits on between-species inference, conditional ranking uncertainty and output overlap. The three-output portfolio remains a working programme. This update does not claim to complete the comprehensive trait-level plan or approve models.
- `docs/data-management.md`: extend existing entry/provenance specifications to record evidence availability, access restrictions and accepted taxonomy provenance, without adding duplicate registers.
- `README.md` and `Brains.md`: current sequence and source/decision pointers; Brains retains the single lessons journal rather than copying detailed scientific rules.

The next scientific task will be guided by Tosin: comprehensively review actual questions, choices and observed data to agree analysis questions and the needed source/formula/grain/units/applicability/missingness specifications before cleaning implementation. Model fitting and substantive analyses still follow validated cleaning and the approved freeze. No cleaning, feature generation, dictionary build, freeze or comprehensive analysis execution was performed here.

Verification: source/script/audit-output hashes compared with the start-of-C4 snapshot; local Markdown file and heading links checked; no em dashes introduced; `git diff --check` and unchanged/empty staging checks performed. Only the eight Markdown files listed above, including this implementation record, were changed by C4. No new files, deletions or moves were introduced in this checkpoint. All pre-existing local changes and placeholder deletions remain; nothing was staged, committed, pushed, published or opened as a PR.

## C5. Comprehensive analysis plan: three-pass review

Subsequent correction, 2026-11-05: [C6](#c6-xlsform-hints-and-recorded-germination-window) identifies the omitted hint column, supersedes the pending-question status below, upgrades the full variable-role reconciliation and broadens the literature/feature review. C5 remains the historical record of the initial work, not the final claim of source completeness.

Date: 2026-11-05, Africa/Nairobi. Scope: Tosin requested a deep pre-cleaning analysis plan, sequentially covering the comprehensive catalogue/report and two proposed manuscripts, using actual instruments, choices, data and documented decisions, with three passes and relevant published comparisons. The primary checkout was verified locally on `main`, full HEAD `600b8022ad04bbb9226a3729ea3e5221bcdce033`, with the intended remote and prior local edits preserved. No commit, staging, push, PR or publication was requested or performed. Existing C3 authentication evidence remains separate from this local documentation task; no write-permission test was made.

### Evidence inspected and read-only execution

Read the operating instructions and current README, Brains, PLANS, cleaning decisions, implementation history, study design, metadata and instrument documentation. Compared the earlier Word portfolio and supplied chat extract against later confirmed design/cleaning rules and the functioning audit scripts. Inspected all three current raw exports, matching seasonal XLSForms and external choice lists, retained crop descriptor PDFs, historical form context, descriptor/materials workbooks, ODK change notes and available team-response evidence. These are instrument/source inspections, not a new audit or cleaned analysis.

Before edits, captured hashes for 65 existing project/source/audit-output files in session memory. Task-scoped inspection and documentation-check helpers were written outside the repository. They are internal review aids, not new executable project entry points or deliverables. Read-only openpyxl/pypdf inspection used bundled Python 3.12.14 without installing dependencies or editing source workbooks/PDFs. No audit, cleaning, dictionary or analysis pipeline was run. `Rscript` was not found on PATH; R is only a proposed future analysis dependency, not claimed to be installed or absent everywhere.

The source inventory contains 122/129/129 non-group question/calculation nodes in S1/S2/S3, a union of 131 table-field nodes, and 41 deployed biological categorical questions. Identifier-group fields map to export `maintable`; form `GPS` maps to `gps`. All export columns were reconciled to deployed fields or 22 distinct export metadata/locator names, including table-specific row IDs. All species/entry groups are retained; no traits were invented from unused choice lists or historical templates. Raw nonblank/support profiles are explicitly distinguished from validated sample sizes and substantive findings.

### Three passes and resulting documentation

1. Source-to-topic pass: inspect wording, relevance/ancestors, repeat hierarchy, choice filters and observed support; map every deployed question to a catalogue topic, candidate feature, provenance role or explicit restriction. This identified literal 50% fruiting semantics, source-generated zeros outside child applicability, direct-versus-repeat season differences and nested seed support, without changing existing corrections.
2. Question-to-method/literature pass: inspect five full primary studies/frameworks for design, methods, tools and figure/table structure, plus a crop-specific Cleome paper with clearly limited publisher access. Verify the two older methodological references on factor-analytic models and MGIDI. Link each adaptation to the present design rather than importing unmeasured yield, molecular, temperature or preference outcomes.
3. Coverage/contradiction pass: reconcile all 131 nodes and export columns, all earlier method proposals, eight species groups/39 entries and three output boundaries. Challenge pseudoreplication, endpoint/censoring assumptions, sparse/invariant categories, ordination/cluster support, seed-history confounding, weighting and formula edge behavior. The plan records the bounded stopping criterion, not a claim that every conceivable future question is exhausted.

`docs/analysis-plan.md` now contains the 12-chapter catalogue blueprint and standardized 39-entry card specification; species-specific P1 panels and questions/estimands; conditional P2 tiers; figure/table registers and paper narrative/discussion directions; 32 F-series and 11 G-series candidate feature families with source/formula/unit/grain/missing rules; coding/measurement safeguards; primary-source comparisons with direct links; every earlier proposal's disposition; and the field/categorical coverage appendices. Definitions and methods remain provisional pending Tosin's review and later clean-data diagnostics.

Updated README, Brains and PLANS to point to this proposal and its review gate. Replaced PLANS' shorter duplicate feature-definition menu with a link to the owning contract, preserving unique requirements there. Brains retains the single lessons journal. No new repository documentation file or analysis script was introduced, and no detailed scientific rules were copied into AGENTS.

### Protocol questions and limits

After checking available evidence, sent three focused question groups to Tosin: germination monitoring after the last recorded event; Pumpkin sex scoring and first-flower definition; and crop-specific printed measurement timing versus ODK placement/thresholds. They remain pending in the analysis plan's Q-U1 to Q-U3 register. No interpretation was assumed. The seasonal-bed continuity and site-specific batch units were retained as settled, not asked again.

All 234 canonical germination curves end with an increase, which motivates the bounded follow-up question and conditional paper gate. It is not a new raw-data correction or proof of an invalid experiment. Printed/form terminology discrepancies similarly remain interpretation gates, not automatic corrections or a reopening of the completed audit. Full historic chat recovery and exact earlier S1 deployment provenance remain the existing bounded evidence limitations.

### Verification and handoff

Read-only inventory checks matched all 131 distinct deployed nodes to exactly one appendix destination, reconciled every raw export column and confirmed 43 uniquely numbered feature contracts. Checked all 44 local file/heading links across the five edited documents, with no missing target or heading, and checked for em dashes. `git diff --check` passed and staging remained empty. Focused source comparisons also verified the quoted published software names/versions. No model or data-processing tests were appropriate because executable project code was not changed.

Compared the 65-file start-of-task hash snapshot after edits: only `docs/analysis-plan.md`, README, Brains, PLANS and this implementation record changed; all 60 other baseline files remained byte-identical. This includes current raw inputs, instruments, audit scripts/README, historical evidence and existing audit JSON/workbook. The cleaning log and study-design document were unchanged during C5. No repository file was added, deleted or moved in this task; the pre-existing edits, four untracked root handoff documents and three placeholder deletions remain preserved.

The milestone is a prepared proposal ready for Tosin's review, not an approved analysis freeze or feature implementation. Next: resolve the dependent protocol items, review output questions/features and complete the existing source/privacy/environment preflight before cleaning. Final Git state remains `main` on the full HEAD above with documentation work unstaged; nothing committed, pushed, published or opened as a PR.

## C6. XLSForm hints and recorded germination window

Date: 2026-11-05, Africa/Nairobi. Scope expanded during the same task: reconcile Tosin's responses to the C5 questions, then perform his requested full variable-role/feature-plan recheck against every seasonal XLSForm and broaden manuscript comparisons. The verified checkout remains `main` at full HEAD `600b8022ad04bbb9226a3729ea3e5221bcdce033`, intended remote unchanged. The 65-file start-of-C6 hash snapshot is separate from C5's earlier snapshot; existing work remains unstaged and preserved. No staging, commit, push, PR, publication, installation or project pipeline execution was authorized or performed.

### Error acknowledged and source interpretation corrected

The C5 per-question extraction omitted `hint` although the loaded source workbook retained it. As a result, the initial claim of complete interpretation was too strong and the Pumpkin first-flower/Jute/maturity questions were unnecessary. The historical C5 record remains intact; this entry supersedes its pending-question status and records the correction explicitly.

All three forms specify first female flowering for Pumpkin; Jute leaf and plant height/breadth measurement at 50% flowering; and maturity as reproductive-unit colour change in over 50% of plants. Pumpkin first harvest is commercial-stage harvest. Other hints clarify primary-branch counts, leaf/leaflet/blade and sampled seed-bearing units, cross-sectional fruit ribs and primary seed-coat colour. These are now owned in D07 with source-driven applicability, rather than inferred from storage-stage headings or older printed thresholds. All 22 hinted fields, 66 seasonal instances, were reviewed, including generic hints whose species lists are narrowed by actual relevance.

Tosin clarified that trays were watched and records cover sowing to last germination. Direct XLSForm checks show required sowing/N/first/last fields, `germination_details.repeat_count=${days_sow_last_gen}`, `day_position=position(..)` and final percentage calculated as max cumulative/N. The endpoint's positive increment is therefore consistent with the recording design, not evidence of missing plateau rows. D02 and P2 now use the recorded window without requiring invented extra monitoring days or making eventual-capacity/viability claims. Curve models remain provisional and must target supported recorded events rather than assume an administrative censoring process.

The Pumpkin sex-type choices explicitly map 1 to Monoecious and 7 to Dioecious. All 90 applicable raw answers are Dioecious. The plan retains this observed invariant, excludes it as a varying predictor and does not invent a biological correction. Its code does not override the first-female-flower hint. Q-U1 to Q-U3 now record source definitions/dispositions, not pending general prerequisites.

### Complete seasonal variable-role reconciliation

Inspected all 13 survey columns, all choices/filter columns, external CSVs and settings. Read labels and hints together with type, requiredness, appearances, constraints/messages, calculation, parameters, relevance and inherited repeat controls. Reconciled 122/129/129 named question/calculation instances, 380 total, into 131 table-field nodes; 15/17/17 container instances and matching end markers; and three unnamed percentage-display notes. All referenced field names resolve within each form. Parameters are blank; display codes do not introduce a biological scale/timing rule.

Appendix A was upgraded in place with seasonal survey-row locators, parent paths, local gates, hints, constraints, raw calculation formulas, repeat-controller roles and option-filter restrictions. Its container ledger makes ancestor controls explicit. Compared S1 versus S2/S3 field definitions and distinguished substantive type/repeat/applicability/formula changes from display-only differences; S2/S3 definitions match. Checked all 41 biological categorical questions against actual seasonal labels/species filters: 1,854 nonblank answers per season, 5,562 total, with no unmatched value. External-list and stage responses also matched permitted source codes/labels and species filters across 17,610 field-response instances, preserving source/display aliases.

The complete choice comparison found four added options and four modified species-filter availabilities. D07 now owns all eight differences, including Cowpea Cream-white eyes, Nightshade Purple/Purple-Green ripe fruit, kale Light-green stalks, Amaranth Purple stalk availability, Jute Black/Dark brown seeds and Crotalaria Cream seeds. Recorded Eye absent/Mixture states are not silently equated with later options or interpreted as environmental plasticity. Form version is confounded with season; option-availability/comparison metadata is required.

Read-only germination comparison reconfirmed 78 canonical batches per season, no conflicting duplicate units, exact Day 1 through declared-last sequences, cumulative monotonicity and formula-matching percentages for all 234. One first-day pair differs: S1 Essunza Amaranth Livokoi declares day 2 but its day-1-to-4 curve is 0,0,25,76. G03 preserves both declared and curve-derived quantities; no source correction or change to the completed audit issue count was made. This is an explicitly recorded feature-definition distinction, not a claim that the true biological first event is known from contradictory fields.

### Features, paper stories and literature broadened

Reviewed every proposed family against actual inputs, units, measurement role, hierarchy, applicability, weighting and missing behavior. Added F33 comparison eligibility and G12 observed germination span, giving 45 proposed families. Expanded F11 to a correctly paired plant height/canopy-breadth ratio and F23 to an optional paired counted-seeds/kg-whole-fruit definition, with no seed-yield, allocation, viable-seed or same-lot claim. Added a feature-to-story sufficiency table spanning all three outputs. These are proposals, not implemented or newly approved features.

Replaced storage-stage assumptions in domain integration with biological trait domains and actual measurement timing; germination stays a different-unit supplementary domain. P2's joint display now includes recorded final fraction versus MGT/conditional median for all positive-event batches, with all-sown T50 reach status separate. Earlier timing questions are closed as source interpretations; scientific feature/method approval and later diagnostics still apply.

Expanded the targeted comparison to 14 studies/frameworks, plus Meyer and MGIDI methodological references. Eight have full methods and figure/table descriptions inspected, including the three additional Blalogoe 2020, Sogbohossou 2019 and Kiébre 2026 studies. Six are explicitly limited-access primary abstract/preview/snippet sources; no unavailable software, replication or figure contents are invented. The plan links each useful analysis/display idea to our question, feature or figure/table ID and records why unmeasured yield, nutrients, molecular markers, temperatures, viability tests, legal DUS claims or excessive rankings cannot be imported. This is a broader targeted comparison, not a systematic review or guaranteed novelty claim.

Only existing owning documents are updated: analysis plan, cleaning decisions, README, Brains, PLANS and this execution record. No new repository document, analysis entry point or processed data was created. Read-only inspection/check helpers remain task-scoped outside source directories. The working audit code, outputs and raw evidence are not changed or rerun.

### Verification and current boundary

Checked every one of the 380 seasonal question instances against its enriched appendix row, including exact source-row locator and all 66 nonblank hints, 97 constraint instances and 94 calculation instances. Verified 131 unique question destinations, 45 unique feature-family definitions and 14 comparative literature rows. Checked all 53 local file/heading links across the six edited documents, no missing links/headings, no em dashes, and passing `git diff --check`. Small hand-check examples verified increment/MGT/final-fraction/span definitions, an unreached all-sown threshold, mean-ratio versus ratio-mean, unequal nested fruit weighting and the two distinct seed-density units. These are specification checks, not a claim that the cleaning features or models have been implemented.

Compared all 65 start-of-C6 file hashes: exactly the six named documentation files changed; the other 59 files are byte-identical, with none missing. Raw inputs, instruments, existing audit code/README/output files, study design and preserved historical evidence remain unchanged. Final staging is empty, all pre-existing edits/deletions/untracked handoff files are preserved, and HEAD remains the full SHA recorded above. No commit, push, PR or release occurred.

The corrected plan is ready for Tosin's scientific review of questions, feature choices and provisional methods. Source-resolved timing questions are no longer blockers. Recorded sex coding and the declared-versus-curve first-day pair are preserved without biological/value corrections. The actual clean-data build, dictionary, validated freeze and sequential analyses still require the existing review and implementation gates; no additional analysis or audit phase has been silently started.

## C7. Saved literature use and first-germination clarification

Date: 2026-11-05, Africa/Nairobi. Tosin asked whether comparative literature records and implementation instructions were saved, and requested the exact first-day discrepancy, its consequences and low-impact cleaning options. Verified the actual checkout, `main`, full HEAD `600b8022ad04bbb9226a3729ea3e5221bcdce033`, intended remote and existing worktree state. Read the owning plan/decisions and C6; captured a fresh 65-file hash snapshot before edits. No Git author/authentication or remote-write claim is inferred from this local task.

Confirmed that the 14-source comparison, two additional methodological references, source URLs/access limits, concrete adaptations and output/feature/figure/table destinations are already saved in `docs/analysis-plan.md`. Clarified that these are saved comparative records, not an archive of full article PDFs. Added an explicit analysis-start workflow in the same plan and linked it from PLANS before catalogue execution: reuse the saved adaptations; reopen primary methods/software sources actually selected; do not infer inaccessible details; record adopted/adapted/omitted choices in the existing execution log. No new reference folder or duplicate literature document was created.

Re-read the current S1 raw `germination` and daily tables for `ESS_Amaranth_Livokoi_rep1_Germination`, parent UUID `fcf82da2-9247-48ce-b831-1da382e3f3b0`: sowing 2024-10-12, N=81, declared first day 2, last day 4, cumulative daily counts 0,0,25,76. Expanded G03's explanatory note to distinguish one affected batch from its two timing values, show daily increments 0,0,25,51, and separate observed evidence from unknown biological truth.

Proposed future handling is explicit: preserve declared day 2 and all raw counts; derive a separately named first-positive-curve day 3 and a disagreement flag; use curve-derived quantities in analyses defined from the series, without silently correcting a source claim. The observed span is one day versus a declared two-day span. Recorded final percentage remains 76/81, and curve-derived MGT/thresholds are unchanged by preserving the declaration rather than overwriting it. Proposed sensitivity is limited to first-day/span conclusions when material. These are clarified proposals, not a newly approved correction, new audit issue total, deletion of a batch or implementation of cleaning.

Changed only analysis-plan.md, PLANS.md and this record. No raw/form/audit files or cleaning rules were edited, and no project pipeline was run. All pre-existing edits, deletions and untracked handoff documents remain preserved; no staging, commit, push, PR or publication occurred.

Verification: all 54 local file/heading links across the current six-document check passed; 131 unique question destinations and 45 feature-family definitions remain intact; no em dashes; `git diff --check` passed and staging is empty. The fresh 65-file comparison found exactly the three documentation changes above, with the other 62 files byte-identical. The first-day explanation was checked against the actual source tables, not only the prior summary.

## C8. Approved feature scope and implementation-choice assessment

Date: 2026-11-05, Africa/Nairobi. Tosin explicitly approved the 45 feature families, their cleaning purpose and the proposed declared-versus-curve timing handling. He authorized routine minor cleaning decisions without repeated permission, requested documentation of assumptions and consultation for substantial scientific changes, and asked to agree programming language/build/dictionary decisions before implementation. This task records the approvals and prepares that final decision; it does not start the cleaner or generate a dataset/dictionary.

Verified the actual checkout, `main`, full HEAD `600b8022ad04bbb9226a3729ea3e5221bcdce033`, intended remote and preserved worktree edits. Read the owning project instructions, context, plan, cleaning decisions, data-management requirements and latest execution record. Captured a fresh 65-file hash snapshot before documentation edits. No local Git credential or remote-write claim was inferred or retested.

### R versus Python: actual environment and recommendation

The earlier PATH-only check did not establish absence of R. Bounded installed-location inspection found `C:/Program Files/R/R-4.6.1/bin/Rscript.exe`, R 4.6.1 (2026-06-24 ucrt), and the existing R 4.6 user library. Initial vanilla queries saw only the system library and inherited invalid Unix-style `C.UTF-8` locale settings. Direct package metadata inspection and a file-based preflight with the explicit user library resolved the misleading initial package-absence result. No user/global profile, environment variable setting or installed library was modified.

The successful read-only preflight used process-scoped startup settings, `LC_CTYPE=.UTF-8` resolving to `English_Kenya.utf8`, and reported UTF-8 support true. It loaded readxl 1.6.0, dplyr 1.2.1, tidyr 1.3.2, stringr 1.6.0, tibble 3.3.1, digest 0.6.39, jsonlite 2.0.0, testthat 3.3.2, ggplot2 4.0.3 and writexl 2.0.1. It read the named S1 raw germination sheet (78 rows), the S1 survey (153 nonempty definition rows in the earlier probe), and preserved all 12 literal None fruit-curvature responses. This is a dependency/import check, not a cleaned dataset, substantive analysis or end-to-end build. The helper R file is task-scoped outside the repository in the existing review-temporary directory.

`renv` and `openxlsx2` were not found in the inspected R 4.6 user library; existing writexl is available for basic Excel writing. Candidate analysis packages have mixed availability; glmmTMB, FactoMineR, drcte and metan were not found in that library, while lme4/ordinal metadata were present. Do not claim these were all load-tested or install them all now. Model-specific dependencies can be selected at their analysis gate. No package, R runtime or global configuration was installed/updated.

Recommended decision, pending Tosin's explicit approval: R for every new cleaning/features/dictionary and catalogue/manuscript entry point, preserving the completed Python audit and its compatible fallback unchanged. The Python cleaner was never implemented, so there is no working cleaner to port. A hybrid is feasible but adds two new active environments and type/metadata handoffs without a compelling current benefit. No language-speed benchmark or claim that Python cannot make good figures is implied.

### Concrete build and dictionary design prepared for review

PLANS now contains the language comparison, explicit proposed R entry point in existing `scripts/03-harmonise`, one R entry per output in `scripts/04-analysis`, project-environment setup, minimal necessary dependencies, lean output roles, multipass sequence and the distinction between routine and substantial decisions. Only after the requested approval should the project environment be initialized and the integrated build implemented. The old Python-environment repair is not a new R-work prerequisite.

Data-management owns the proposed dictionary: nine useful Variables columns (table, variable, label, type, unit, choices, logic, source, notes), with related explanatory columns merged without losing semantics. A single Excel workbook has Overview, Variables and Choices; a matching JSON object provides structured machine-readable metadata. Overview owns table grain/keys, common conventions, release/coverage summary and shared source pointers; Choices owns reusable code/label/availability sets. Existing `data/README.md` can carry additional use/join explanations without a new general README. Both generated dictionary formats come from the same metadata used in cleaning, not manual workbook edits.

The lean output proposal is an RDS bundle of linked clean tables, a restricted processing/provenance bundle, the dictionary XLSX/JSON pair and a compact release manifest, using existing folders. Portable CSV views can be exported from those same validated objects for exchange/release rather than maintained through another cleaner. Preserve biologically useful constants and correct sampling grains; avoid raw/clean/debug column duplication in the main analytical tables. Access/licence/identifier status is recorded accurately and publication remains separately governed.

Consulted primary/official [FAIR guidance](https://www.go-fair.org/fair-principles/), [readxl documentation](https://readxl.tidyverse.org/reference/read_excel.html), [renv documentation](https://rstudio.github.io/renv/articles/renv.html), [openxlsx2 documentation](https://janmarvin.github.io/openxlsx2/) and [ggplot2 export documentation](https://ggplot2.tidyverse.org/reference/ggsave.html). These support explicit import typing, reproducible dependencies, machine/human metadata and suitable output tooling; they do not mandate nine spreadsheet columns or establish public FAIR compliance for an internal build. No dictionary workbook or example dataset was generated during this assessment.

### Approval recorded without prematurely executing features

D02 now owns the approved declared-versus-curve rule and exact S1 target; no source value was overwritten. The analysis plan and PLANS distinguish approved family scope from conditional analysis-only results: supported deterministic features are built during cleaning; fitted estimates, ordinations, clustering/ranking and other model-dependent families stay deferred to their analysis stage. The build must account for all 45 families with reasons/status, not fabricate unsupported values to claim completion. Type-7 quantiles and documented nested-fruit weighting remain within the approved feature definitions.

The user authorizes useful nonredundant deterministic additions after checking actual source roles and overlap; substantial new interpretations/corrections still require consultation. Existing biological corrections, outlier dispositions, zero/missing distinctions, option availability and raw immutability remain in force. AGENTS was narrowed to persistent operating practice rather than stale next-phase instructions; Brains, README and the owning documents now show the actual approved scope and remaining implementation-choice gate.

Changed only AGENTS, README, Brains, PLANS, analysis-plan, data-cleaning-decisions, data-management and this execution record. No raw/form/audit script/output was changed, no new repository file/folder created, and no cleaning, feature engineering, dictionary build, analysis, freeze, installation, staging, commit, push or PR was performed. All prior worktree edits and placeholder deletions remain preserved. The decision now requested is approval of the concrete R workflow and compact dictionary/output design, not renewed approval of the 45 families or minor routine cleaning.

Verification: all 57 local file/heading links across the eight edited documents passed, with no em dashes; 131 unique question destinations and 45 feature-family definitions remain intact. `git diff --check` passed and staging is empty. The 65-file start-of-C8 comparison found exactly those eight documentation changes, all other 57 files byte-identical and none missing. HEAD remains the full SHA above. R evidence is limited to the actual runtime/package/import/UTF-8 checks described here; no claim of a successful cleaning or workbook build is made.

## C9. R approval and inline dictionary choices

Date: 2026-11-05, Africa/Nairobi. Tosin approved the R workflow and directed that allowed choices appear beside each variable as arrays rather than in a separate Choices sheet. Adopted that simplification while retaining type, availability, selection and missingness semantics. Verified the actual checkout, `main`, full HEAD `600b8022ad04bbb9226a3729ea3e5221bcdce033`, existing worktree edits and current owning documents; captured a fresh 65-file pre-edit hash snapshot.

Data-management now specifies two workbook sheets, Overview and Variables, with the existing nine useful columns. Choices contains complete inline JSON arrays of actual allowed delivered values, such as ["Poor", "Medium", "Good"], not merely observed values or external choice-set links. Numeric/logical codes retain their actual types; any necessary code-label mapping, single/multiple-selection behavior, seasonal/species option restrictions and genuine ordinal interpretation remain in the same row's Logic/Notes. Literal None/Mixture and missing/unavailable/unselected states remain distinct. The array itself does not imply a multi-select column or an ordinal scale. Blank Choices means not applicable for unrestricted variables, not an empty allowed-value set. The JSON metadata embeds choice definitions with each variable too; internal generator definitions may still be reused for consistency.

Updated PLANS, analysis-plan, README and Brains to record approved R, adopted inline-choice layout and settled pre-build decisions. Renamed the active architecture/design headings and updated links. The completed Python audit stays unchanged; the next implementation task is the integrated R cleaning/features/dictionary build under the existing rules and scientific/release gates, without asking for the same approvals again. No R package, environment, cleaner, data output or workbook was created in this dictionary-design clarification turn.

No new repository file/folder was introduced. Only data-management, PLANS, analysis-plan, README, Brains and this execution record changed; existing edits/deletions/untracked files remain preserved. No raw/instrument/audit changes, staging, commit, push, PR or publication occurred. C8 remains the historical assessment; its three-sheet proposal is superseded by this user-directed two-sheet design.

Verification: all 57 local file/heading links passed, with 131 unique question destinations and 45 feature-family definitions unchanged; no em dashes; `git diff --check` passed and staging is empty. The 65-file comparison found exactly the six documentation changes above, with 59 other files byte-identical and none missing. No claim is made that a generated dictionary has already passed array/data validation; those checks belong to the integrated build.

## C10. Integrated R cleaning, features and dictionary build

Date: 2026-11-05, Africa/Nairobi. Tosin authorized implementation after approving R, all 45 feature families, the declared/curve timing rule and the two-sheet dictionary with inline choices. Work took place in the actual primary Windows checkout on `main`, HEAD `600b8022ad04bbb9226a3729ea3e5221bcdce033`, with the intended origin and every pre-existing edit/deletion preserved. Local Git author settings were inspected separately. Authentication/write access was not retested or inferred. No staging, commit, push, PR, merge, scientific freeze or publication was performed.

### Environment and the Windows Security interruption

Created the project `renv.lock`, activation support/settings and ignored project library. Hydrated available packages from the existing R 4.6 library and installed the missing renv 1.3.1, openxlsx2 1.30 and Rcpp 1.1.2 through the authorized dependency setup. The first restricted download could not resolve the package host; the network-enabled setup completed. No global package library, R profile, Windows setting or firewall rule was changed. The cleaner loads the project library explicitly, checks required versions against the lockfile and never installs packages or starts a network service.

Tosin reported a Windows Security prompt naming an R frontend and confirmed selecting Cancel. Incoming public-network access is not required for this local build. The exact executable/trigger was not captured, so no specific component is asserted to have caused that prompt. Package restoration uses outbound downloads and is separate from an incoming firewall exception. Work continued using local dependencies without requesting a firewall exception.

R 4.6.1 was executed through `C:/Program Files/R/R-4.6.1/bin/Rscript.exe`, with process-only `LC_ALL=C`, `LANG=C` and UTF-8 character handling. Restricted execution misreported local OneDrive files as unreadable and denied ordinary temporary-file renames; normal local-file execution resolved this. These restrictions were not evidence that Cancel had prevented downloads or invalidated source data.

### Integrated implementation and artifacts

Added one executable entry point, `scripts/03-harmonise/clean_tlv.R`, and one focused check file, `tests/test_clean_tlv.R`. Internal functions read pinned sources, reconcile full seasonal roles/choices and external entry labels, construct stable relational keys, apply the exact D04 exclusion, verify/deduplicate germination copies, derive deterministic features, generate both dictionary views, validate and install artifacts with backup/rollback. No second cleaning or dictionary builder was added. Read-only independent verification/render helpers live in task temporary storage outside the repository and are not dependencies of the pipeline.

The local candidate contains 29 linked tables: 39 controlled entries; 702 seasonal field beds; 234 germination batches and 1,706 recorded daily intervals; valid organ/plant/seed samples with recomputed summaries; nested fruit/seed summaries; categorical sets/indicators and availability/status tables. Single-select values occur once in field_units. Empty Other specifications have a typed empty table and documented disposition. Main analytical tables omit exact GPS/account/enumerator fields; immutable raw files and the restricted processing bundle own source lineage.

Artifacts use existing folders:

| Path | Role |
| --- | --- |
| `data/processed/tlv_analysis_ready.rds` | Typed analytical tables |
| `data/interim/tlv_processing_record.rds` | Restricted mappings, comparisons, counts, full form roles, assumptions and QC |
| `metadata/data-dictionary/tlv_dictionary.xlsx` | Overview and Variables; 702 definitions in nine columns with inline JSON choices |
| `metadata/data-dictionary/tlv_dictionary.json` | Equivalent structured definitions, typed arrays, table/feature coverage |
| `metadata/provenance/tlv_release_manifest.json` | Candidate status, source/code/rule/environment/output hashes and validation |

Dictionary definitions and processing share metadata. Every delivered column is covered once per table, with no dictionary-only variables. Allowed arrays include unobserved permitted values and retain seasonal/species restrictions. Genuine ordered descriptors retain textual levels and nominal Mixture states, never averaged codes; Amaranth branching remains nominal. Full source roles retain hints, controls and other operational attributes without copying administrative columns into analytical tables.

All 45 families have explicit destinations: 34 deterministic/metadata families implemented; 11 deferred, namely F09, F25-F32, G09 and G11. The implemented F24 part is coverage, not adjusted environmental estimates. Within-fruit seed variation is S2/S3 only; S1 seed/stalk/architecture direct values do not acquire invented n or dispersion. Bed seed summaries use equal fruit weighting. No model, ordination, ranking, imputation or uncalibrated anatomical area was fitted/invented.

### Source-resolved implementation findings

The importer exposed a FormShare/readxl representation issue: explicit empty shared-string XML cells were read as index-zero text `surveyid`. D01 now owns the narrow coordinate-based empty-cell rule. Independent openpyxl inspection confirmed 305,814 imported raw/form cells, with no value or missingness differences after treating 27 CRLF/LF hint representations as equivalent. Raw/instrument files remain byte-identical; no scientific source value was replaced by this rule.

The exact S2 leaf row was excluded, leaving 7,020 valid leaves and ten per bed; target clean means are 7.78 and 2.59 cm. All current sample counters reconcile after that exclusion. Twenty-four clean-versus-stored summary differences comprise the existing 22 stale calculations and the two excluded-leaf means. This does not change the completed audit totals or suppress raw flags. Confirmed extremes are retained by exact UUID; existing backend corrections are governed by current fingerprints and not re-applied.

The 246 raw germination submissions map to 234 canonical batches, with 12 verified copies excluded from independent counting. The S1 Livokoi declaration remains day 2, its first positive recorded curve day remains 3 and its disagreement flag is true. Final fraction/counts are unchanged; no event is shifted or invented. All-sown T50/T90 are reached by 207/78 batches respectively. Unreached thresholds retain missing endpoints and explicit status.

Full field/form reconciliation validates 5,562 single/multiple descriptor answers; the clean multiselect answer table has 1,926 sets and 9,870 available-option indicators. Literal categories and offered-but-unselected states remain distinct from missing/unavailable. Final status review distinguishes a question absent from a seasonal form, a source calculation replacing a direct question, and an actually absent stage. D06's source-control limitation is restricted to Pumpkin, not unrelated crops. No new scientific query or substantial source correction was needed.

### Verification and completion boundary

Commands used from the checkout root are the README's full Rscript path with `--vanilla scripts/03-harmonise/clean_tlv.R` and `--vanilla tests/test_clean_tlv.R`. Development guards stopped incomplete inventory/type states before output installation. One development run ended with a trailing parse error after a live source edit, despite validated generated artifacts; that run is not counted as successful end-to-end execution. The final saved source is held fixed during completion/repeat checks.

Focused checks cover zero germination, no-event conditional quantities, unreached thresholds, irregular intervals, invalid denominators/count decreases/duplicate days, n=0/1, type-7 quantiles, exact approved timing disagreement, atomic multiselect labels/invalid combinations, unsupported predicate syntax and dictionary omissions/orphans. An injected failure on the second artifact installation exercises prior replacement plus two restorations, asserting all original test-file hashes unchanged. This uses an isolated task-owned temporary fixture, not the real artifacts.

Both workbook sheets have been rendered and visually reviewed; headers, filters, frozen identifiers, wrapping and row sizing are verified. Excel and JSON definitions/choices agree; output hashes are independently checked. No claim is made about native Excel interaction beyond the file/read-back/render checks. Long rules remain complete in cells and JSON and can be read through an expanded formula bar.

Final closeout: two uninterrupted executions of the final saved entry point completed with exit 0, followed by the final focused checks with exit 0. Code SHA-256 was unchanged at `e966e72e238931dfe83f4ba65a5c45e9c630b747d7c882088c97127591940ca6`. Repeat-build data-content SHA-256 was identical at `2f625eb3f8da7d2b516cccbe516077ef4ad0970591d5087a90fd84910f070f7e`, and dictionary-content SHA-256 at `d2bc7f1f37ddd70ffb7bd3f73af3fd9c7302737da7f80136f41651dbab07bebf`. The analytical RDS, restricted processing RDS and dictionary JSON were byte-identical across those runs. Workbook container bytes differed, while Excel read-back and the dictionary's scientific content were identical; workbook byte identity is not claimed. Each manifest verifies the artifacts actually written and the final code/rules/plan/lock fingerprints.

Independent verification after the repeat again passed all 305,814 source cells and the two-sheet/nine-column/702-definition Excel-JSON comparison. All 67 checked local documentation links passed; 131 question destinations and 45 feature definitions remain intact. No em dashes were introduced, `git diff --check` passed and staging is empty. The 65-file start-of-build comparison found exactly eight owning-document changes (README, data/README, Brains, PLANS, analysis-plan, data-cleaning-decisions, data-management and this record), with 57 other files byte-identical and none missing. This includes unchanged raw exports, current/historical instruments, external choices, audit scripts/results and team-response evidence.

New source/environment files are the integrated R entry point, focused R check file, renv.lock and renv activation/settings/ignore support. Generated artifacts are the five listed above; data/library/staging contents remain ignored, and generated metadata is unstaged. Existing worktree edits and placeholder deletions remain preserved. No unique source evidence or ambiguous folder was removed, and no global software/firewall setting was altered.

The candidate is ready for Tosin's review. Scientific-freeze approval is still required before catalogue execution. The earlier four S1 Cowpea deployment-ID provenance limit remains explicit; no missing historical form, weather covariate, seed-lot identity or public-release permission is fabricated.

## C11. Researcher-facing data dictionary

On 2026-11-06, Tosin requested a standalone publication-facing dictionary. The previous workbook mixed variable documentation with internal review and feature-planning material, exposed raw form expressions and left derived measures such as synchrony inadequately interpreted. The revision replaces those elements with a study and table guide on Overview and 702 definitions on Data Dictionary. The table guide covers 29 tables and identifies the observation unit, row count, primary key, relationships and contents of each. The manifest remains the internal feature and build register.

The Data Dictionary sheet uses Description and the storage types Text, Date, Integer, Decimal and Boolean. It documents JSON encoding in Logic for the text field that stores multiple selections. Collected variables use the three pinned seasonal forms for crop and stage relevance, required responses, conditional follow-ups, sample-count gates, constraints and choices. The source column identifies the contributing fields or calculation inputs. For multiple-selection data, the linked choice_availability table resolves exact combinations of question, crop, season and option. Derived rows describe the quantity, inputs, denominator, weighting and conditions that make a value undefined. Synchrony includes a three-seed worked example. The germination guide retains the earlier Cowpea deployment-version limitation from C10.

The R entry point now sources `scripts/03-harmonise/dictionary_metadata.R` as its reader-facing metadata module. Excel and JSON use the same definitions. The manifest records dictionary version 2.0.0 and hashes both R files. `README.md`, `data/README.md`, `PLANS.md` and `docs/data-management.md` describe the revised workbook and separate the table guide from project tracking. The deliverable remains `metadata/data-dictionary/tlv_dictionary.xlsx`, with `tlv_dictionary.json` as its machine-readable counterpart.

The final integrated build ran from the primary checkout using `Rscript --vanilla scripts/03-harmonise/clean_tlv.R` and exited successfully. The existing focused regression checks passed. Independent read-back matched all 702 workbook definitions and all 29 table guide rows to JSON, checked public terminology and confirmed source and output fingerprints. Both sheets were rendered and visually reviewed. Synchrony and entropy were independently recomputed from the daily counts for all 234 batches. The clean RDS, restricted processing RDS and completed audit outputs matched their C10 SHA-256 fingerprints byte for byte. The raw and form fingerprints also matched.

Two compilations from the same clean tables and seasonal form inputs produced identical definitions and matched the installed JSON. The documentation check passed all 68 local links and retained the 131 question destinations and 45 feature definitions. `git diff --check` passed.

The work is local on `main` at `600b8022ad04bbb9226a3729ea3e5221bcdce033`. The source revision and regenerated metadata are in the worktree. Git staging is empty.

## C12. Clean Excel dataset and matching dictionary

On 2026-11-06, Tosin requested the clean Excel dataset and a simpler connection between the workbook, questionnaire and dictionary. The preceding delivery stored the clean data only in RDS. The integrated build now writes `data/processed/tlv_analysis_ready.xlsx` as the primary reader-facing dataset and retains `data/processed/tlv_analysis_ready.rds` as its R companion. Both formats are generated from the same validated tables.

Excel opens on `field_units`, which combines the five field assessment stages at one row per bed. The germination and sampled-record tabs use eleven corresponding repeat names from the seasonal XLSForms, including `germination`, `germination_details` and `leaf_details`. Calculated summary and supporting sheets have descriptive names. The dictionary uses the exact Excel tab names in its Sheet column and guide. Technical field references and the mapping to R table names are in the version 3 JSON dictionary. The release manifest carries the same name mapping. Updated the build, dictionary metadata module, README, data guide and data-management specification.

The normal R entry point completed successfully. Its Excel read-back checked column names, dimensions, missingness and every value against the R tables, allowing for spreadsheet decimal precision. An independent workbook reader checked 755,339 data cells across 29 sheets, all 702 dictionary definitions, and the eleven repeat names against the deployed XLSForms. Checks covered native dates, numeric cells, Booleans, plain text and the absence of formulas and error cells. A repeat export produced identical sheet contents. The RDS dataset, processing record and completed audit outputs matched their preceding SHA-256 fingerprints. Existing focused regression checks passed and both workbooks were visually reviewed.

The two dataset formats and matching dictionary are prepared for release review. The current branch is `main` at `600b8022ad04bbb9226a3729ea3e5221bcdce033`. Git staging is empty. Scientific freeze and publication approval remain pending.

## C13. Working agreement and project housekeeping

On 2026-11-06, the project review confirmed the Excel-first handoff and requested an explicit working agreement. Added it to Brains and linked it from AGENTS, README and PLANS. It covers collaborative decisions, efficient reuse, reader-focused review of actual deliverables, owner-voice documentation and continuous updates to the owning Markdown records. Corrected older status statements in Brains and PLANS that still described the build as pending or RDS-only.

Revised the README workflow and current project guides to use the team's voice. Updated CONTRIBUTING, the repository setup guide, the data-management guide, the analysis plan and the cleaning decisions where personal references or stale handoff details distracted from the instruction. Dated implementation records retain attribution. The README title remains the existing project title pending a wording decision for the project and dataset release.

Removed the ignored `renv/staging` bootstrap directory after checking its resolved location, Git tracking and contents. Each of its 76 files, totalling 3,489,992 bytes, matched a file in the active `renv` library byte for byte. The active library loaded the required build packages after cleanup. Retained the historical audit recovery copies and team-response evidence because they support earlier decisions and comparisons.

Verified the three raw and XLSForm source pairs and all five generated artifacts against the C12 manifest. Both completed audit outputs match their prior hashes. The manifest retains its build-time analysis-plan and cleaning-rule fingerprints. This checkpoint records the subsequent editorial updates and involved no dataset rebuild. Documentation checks covered local links, 131 question destinations and 45 feature definitions. Git staging is empty on `main` at `600b8022ad04bbb9226a3729ea3e5221bcdce033`.

## C14. Approved project and dataset title

The project and dataset title was approved on 2026-11-06. The [README heading](README.md) records the exact wording. Brains, PLANS and the data guide point to it. The catalogue and manuscripts retain their separate working titles.

The integrated R build now uses the README heading in both Excel workbook title properties, the dictionary Overview, the JSON dictionary and the release manifest. The normal build completed successfully. Independent read-back matched the exact title at each location, and the rendered Overview displayed it in full. All 755,339 Excel data cells matched the C12 content fingerprint, and the R dataset, processing record and audit outputs matched their previous file fingerprints. The documentation check passed all local links and retained the 131 question destinations and 45 feature definitions.

The local worktree is on `main` at `600b8022ad04bbb9226a3729ea3e5221bcdce033` with empty Git staging. This checkpoint records the title approval. The scientific freeze and release approvals are tracked in [PLANS](PLANS.md).

## C15. Scientific-freeze readiness and proposed GitHub checkpoint

On 2026-11-06, reviewed [Phase 4](PLANS.md#phase-4-freeze-a-governed-shared-data-release) against C10 through C14. The existing checks cover the approved leaf exclusion, exact duplicate germination mappings, recomputed means, observation units and joins, derived features, dictionary coverage and Excel/R equivalence. C11 independently recalculated synchrony and entropy for all 234 batches. C12 checked all 702 definitions and 755,339 Excel data cells and confirmed that repeat exports have identical contents. C14 verified the approved title and unchanged data content. The four earlier Season 1 Cowpea germination deployment IDs remain a documented provenance limit. Germination results describe the recorded observation window.

Checked the current 10 source and choice inputs, five build definitions and five deliverables against the C14 manifest. Both completed audit files matched their prior fingerprints. These checks identify the exact previously validated candidate without another build or audit. Its data-content SHA-256 is `2f625eb3f8da7d2b516cccbe516077ef4ad0970591d5087a90fd84910f070f7e`. The manifest records schema and dictionary versions, environment, cleaning rules, code and output hashes. Its build-time Git HEAD predates the commit that will contain the cleaner. Upon freeze approval, record a freeze version and date, this candidate's file hashes and the actual commit containing the matching build.

Proposed commit scope is the 27 reviewed paths in the current worktree, excluding the Excel dictionary workbook:

- Project and operating documents: `AGENTS.md`, `Brains.md`, `PLANS.md`, `implementations.md`, `README.md`, `CONTRIBUTING.md`, `data/README.md`, the six changed documents under `docs/`, `instruments/README.md` and `outputs/README.md`.
- Reproducible build: `scripts/03-harmonise/clean_tlv.R`, `scripts/03-harmonise/dictionary_metadata.R`, `tests/test_clean_tlv.R`, `renv.lock`, `renv/.gitignore`, `renv/activate.R` and `renv/settings.json`.
- Non-sensitive generated documentation: `metadata/data-dictionary/tlv_dictionary.json` and `metadata/provenance/tlv_release_manifest.json`.
- Existing scaffold removals: `scripts/01-ingest/.gitkeep`, `scripts/05-figures/.gitkeep` and `scripts/06-reporting/.gitkeep`.

Reviewed the proposed text paths for common credential markers, checked the dictionary's restricted-field exclusions and replaced workstation-account paths in the operating documents with profile-relative references or descriptions. The Excel dictionary carries a local creator account in its file properties and stays local for this checkpoint. Raw and cleaned datasets, restricted processing records, audit outputs and installed libraries stay in the governed workspace. Public packaging requires its separate metadata, privacy, licence and release review under [data management](docs/data-management.md#publication-release).

Read-only GitHub checks confirmed that `tosmartak/vihiga-tlv-characterization` is private, its default branch is `main`, and the active GitHub CLI account reports repository administration access. The live `origin/main` tip and local HEAD both resolve to `600b8022ad04bbb9226a3729ea3e5221bcdce033`. The Git author configuration was checked separately. This review left staging empty. The pending decisions are approval of the verified scientific baseline and authorization to commit and push the scoped checkpoint to private `origin/main`.

## C16. Scientific freeze v1.0.0

On 2026-11-06, Tosin approved the exact C15 candidate as the scientific analysis baseline and authorized committing and pushing the specified 27 paths to private `origin/main`. Scientific version 1.0.0 records the verified C14 dataset and dictionary with data-content SHA-256 `2f625eb3f8da7d2b516cccbe516077ef4ad0970591d5087a90fd84910f070f7e`. All 20 source, build-definition and deliverable fingerprints matched before recording the freeze. The exact workbook and RDS files remain in the governed local workspace.

The freeze preserves the observed germination window and the bounded provenance limit for the four earlier Season 1 Cowpea submissions. The analysis plan and cleaning decisions remain the build-time definitions identified by the manifest. README, PLANS and the data guide record the current approval status. The manifest retains the original build-time Git HEAD and records the separate commit containing the verified code and definitions.

Build commit `a8c2464ea86c86c7e303dcca223cdae4a105a8c4` contains the reviewed code and documents. The cleaner, dictionary module, cleaning rules and analysis plan matched their build fingerprints byte for byte in Git. The R lockfile matched after Git newline normalization. The generated `renv` bootstrap retains its original whitespace and passed the R parse check. The freeze manifest is recorded in a follow-up commit so it can cite the actual build commit.

The approved scope keeps raw and processed data, audit files, the restricted processing record and the Excel dictionary local. Read-only checks confirmed the private destination and matching starting `main` tip. The next proposed step is the catalogue kickoff in [PLANS](PLANS.md#immediate-next-task-boundary), beginning with the C01 and C02 design and coverage outputs after approval.
