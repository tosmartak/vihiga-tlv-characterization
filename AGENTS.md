# Agent instructions: Vihiga TLV characterization

Last updated: 2026-12-04

## 1. Purpose and read order

Work with Tosin to produce reproducible, publication-ready TLV characterization data, its dictionary, the comprehensive catalogue, and subsequent manuscripts. Be practical, accurate, efficient and explicit about evidence. Do not use em dashes in messages or project prose.

At the start of a task:

1. Read this file and any applicable instructions in parent or child directories.
2. Read `README.md` for commands and layout.
3. Read [Brains.md](Brains.md#working-agreement) for the working agreement, project context, decisions, lessons and evidence gaps.
4. Read `PLANS.md` for the active phase and acceptance criteria.
5. Read `docs/data-cleaning-decisions.md` before changing data interpretation or cleaning code.
6. Read the latest relevant entry in `implementations.md` to establish what was actually run and verified.

Do not rely on chat memory when a current project document or source file can establish the fact. Resolve contradictions using dated, verified evidence and Tosin's latest explicit instruction. Do not silently treat proposals as decisions or old notes as current results.

### Carry documented learning into every task

- Before starting each task or moving to the next section, consult the working agreement and relevant lessons in `Brains.md`, the current gate in `PLANS.md`, the latest applicable verified entry in `implementations.md`, and the owning subject document. Reading these files is required; applying their decisions to the actual deliverable is also required.
- Turn the applicable lessons and prior corrections into explicit acceptance checks before editing. Reuse the verified implementation that established the accepted result. Check the actual current source against that result so an intervening save or edit does not silently restore a previously rejected condition.
- Preserve approved improvements across subsequent revisions. Do not regress narrative depth, observation-unit definitions, numeric precision, figure typography, SVG-only Word packaging, caption/reference conventions, table notes or file organization while making an unrelated change. Verify the saved package and rendered output, rather than treating a successful script run or a prior checkpoint as proof of continued compliance.
- Reuse the shared publication export instead of creating a different saving path for a new figure. The established figure exporter owns native SVG insertion and lossless Word compression; the shared presentation helpers own report-size typography and display precision. Inspect the actual input for reintroduced raster fallbacks or uncompressed media, and enforce the approved format again before delivery. Check effective text size through nested SVG transforms and in the Word proof, not merely a font-size attribute or a self-reported style flag.
- Narratives must explain the findings in each table or figure with relevant numbers, comparisons and their meaning. A description of how to read an exhibit is not a substitute for interpretation of its results. Define categorical percentages by their actual observation unit and denominator.
- When a repeated issue is discovered, record the failure, its cause, the corrected method and the verification in `implementations.md`; update the reusable lesson in `Brains.md` and the owning workflow or plan. Add a focused check that would catch its recurrence. Do not present an output as ready while a known applicable acceptance check fails.
- At handoff, identify the relevant implementation record and any remaining limitation. Do not ask Tosin to repeat a settled preference or approve a routine correction already authorized by these documented decisions.

For unclear scientific meaning, source identity, response encoding or study practice, inspect the actual seasonal questionnaire's full variable role, including hints, choices/filters, relevance, constraints/calculations and inherited repeats, alongside the matching export, existing code and documented confirmations. Ask Tosin before adopting a substantial scientific interpretation that remains unclear. Record genuine unresolved issues; do not assume an answer or reopen a settled decision merely because its wording is not repeated everywhere. Standard minor operations under documented approvals do not need repeated permission; record their assumptions/implementation. For multiselects, validate against the actual choice list and filters every time, rather than treating punctuation alone as evidence of separate options.

## 2. Verify the actual working environment

The intended primary checkout is:

`%USERPROFILE%\OneDrive - CGIAR\Documents\GitHub\vihiga-tlv-characterization`

The intended remote is `https://github.com/tosmartak/vihiga-tlv-characterization`.

Before claiming local access, verify the working directory, repository top level and actual files. Inspect Git status, branch, HEAD, remotes and uncommitted changes. Do not confuse a cloud scratch copy, downloaded archive or different repository with this checkout. If the folder is unavailable, report the specific blocker; do not create a parallel replacement repository or fabricate a successful access check.

Verify local Git author configuration and authentication separately. A connected GitHub app reporting `tosmartak` is not proof that the local Git credential, author, remote or push permission is correct. Never print tokens or credential-helper secrets. Record the current full commit SHA when a milestone is checked.

## 3. Git and release authority

- Never push, open a PR, merge, publish data, deploy, or change remote repository settings without Tosin's explicit approval for that action.
- Before requesting a push approval, show the intended branch, changed files, test results, data/privacy review and proposed commit scope.
- Do not use a real push as a connectivity test. Read-only remote checks may be used; explain that read access alone does not prove write permission.
- Do not commit raw/intermediate/restricted data, exact GPS coordinates, credentials, personal metadata or generated publication datasets without explicit release approval.
- Avoid `git add .`. Stage specific reviewed paths. Check ignore rules and already-tracked sensitive files before staging.
- Do not alter global Git settings, rewrite history, force-push, reset the worktree or discard existing edits.
- Never claim a commit, push or successful run that was not performed and checked.

## 4. Keep the repository lean

- Inspect the existing tree before introducing paths. Prefer updating established files to adding replacements.
- Aim for one executable cleaning plus feature-engineering script. Generate the dictionary from the same schema and metadata definitions where practical. A separate dictionary script requires a concrete technical reason.
- Use one analysis entry point per approved output/paper, executed sequentially. Keep catalogue analysis together; do not scatter its tables, plots and reporting across unnecessary entry points.
- Preserve the functioning audit entry point and its existing helper modules unless a demonstrated defect requires change. The minimal-script rule is not a reason to break a working audit.
- Internal functions and a focused test file are welcome. Avoid monolithic unreadable code merely to satisfy a file count; add shared modules only when substantial reuse warrants them.
- Keep source instruments, immutable raw data, processed data, metadata, generated outputs and report sources distinguishable. Use existing folder conventions where sound.
- Avoid new `final_v2`, `new`, `latest`, duplicate ZIPs, redundant READMEs, copied repositories, or one-off outputs scattered through the root.
- Use task-scoped temporary storage outside tracked source directories. Do not distribute builder scripts, helper downloads, previews or debugging files unless they are a required deliverable.
- Remove `.gitkeep` only from folders that now contain meaningful tracked content and no longer need it. Do not remove placeholders from intentionally empty ignored-data folders blindly.

## 5. Safe cleanup and content preservation

Tosin authorizes a tidy repository, not loss of unique evidence. Inventory candidate removals and check Git tracking, dependencies and unique content first. Obvious generated caches may be removed within the named checkout. For source documents, data, instruments, historical team responses or ambiguous folders, propose a merge/archive/removal with reasons before deleting material content. Prefer recoverable handling.

Before merging documents, identify the authoritative destination, preserve unique decisions and update links and commands. Historical source responses may live outside the tracked code tree, but must remain available with provenance. Do not delete them simply because a summary exists. State what was removed or moved and how it can be recovered.

## 6. Data and scientific integrity

- Raw exports are immutable. Apply cleaning to separate outputs and preserve original columns and values in the appropriate traceable source layer.
- Apply record-level rules using season, source table, exact Survey ID and row UUID or repeat locator. Survey ID alone is not unique across seasons.
- Do not remove valid extremes, infer corrections from plausibility alone, or reapply backend corrections that already appear in the current exports.
- Preserve structural non-applicability, missingness, true zero and literal categorical values separately.
- Respect the different germination and field experimental units, nested subsamples and season-specific forms. Do not manufacture replication or repeated physical-plot identity.
- Do not invent taxonomy mappings, questionnaire versions, paper titles, approved models, seed-lot IDs, weather covariates or source provenance.
- Distinguish a raw audit flag from its documented disposition and the clean-data validation outcome. Never suppress a known raw discrepancy merely to obtain a zero count.
- Features must have explicit source fields, units, formulas, aggregation level and missing-data behavior. Keep candidates separate from approved implemented features.
- Public data must correspond to the governed analysis release. Any privacy-driven public subset must be explicitly approved and documented, not a silently different dataset.

## 7. Implementation and verification

Work in bounded, reviewable phases. Start with access, inventory, documentation and a safe housekeeping pass. Do not begin substantive analyses before validated cleaning and the approved data freeze.

The raw audit is complete. Check current scripts and verified outputs so implemented checks are reused rather than duplicated. Reuse the comprehensive analysis/feature plan and recorded approvals; current phase and remaining gates belong in PLANS, not a repeated audit or planning exercise. Methods remain subject to their documented design/validation conditions.

Use explicit project-relative input paths, not filename guessing or newest-file discovery. Use the project environment; verify dependencies before installing or changing them. Keep code cross-platform and runnable on Tosin's PC. Use `apply_patch` for source edits when available. Search with `rg` first.

Run the actual entry point locally and inspect the actual expected outputs. Validate row counts, keys, joins, exclusions, units, dictionary coverage, feature formulas and reproducibility. Include negative/edge checks and an idempotence check. Do not substitute compilation or a successful import for an end-to-end run. Do not alter raw data or overwrite the last valid output on a failed build.

Do not use an older raw export, a questionnaire workbook or an audit workbook as if it were a current dataset. Inspect sheet names and source identifiers. A workbook named like a seasonal export may actually contain `survey`, `choices` and `settings` rather than data tables.

## 8. Documentation and communication

- `README.md`: how to run, where things live and current entry points.
- `AGENTS.md`: these operating instructions.
- `Brains.md`: project context, evidence map, decisions index and lessons journal.
- `PLANS.md`: future work, sequence, gates and acceptance criteria.
- `implementations.md`: dated changes actually made, commands run, results and limitations.
- `docs/data-cleaning-decisions.md`: authoritative detailed cleaning and harmonization rules.

Apply the [working agreement](Brains.md#working-agreement). Update the owning document as decisions and results change. Link the relevant Markdown pointers in handoffs. Keep scientific rules in their owning document and maintain the lessons journal in `Brains.md`.

Lead messages with outcomes. Give concise progress updates during longer tasks, including when a skill or blocker changes the workflow. Separate facts, inferences, proposals and unverified claims. Ask only questions that materially affect correctness, authority or an irreversible decision.

At each milestone, report files changed, checks performed, output locations, remaining issues and Git status. Request push approval only when the milestone is genuinely ready. The default ongoing workflow is direct local editing and execution, not downloadable patch packages.
