# Data Directory

**Publication sequence, 2026-12-21.** The planned institutional deposit contains the approved cleaned, processed dataset and documentation. Raw exports remain restricted under the existing release rules. The interactive catalogue may be published first; add the permanent dataset link here, in the project README and on the website when deposited. The website uses its own bundled display data and does not require access to the local Excel/RDS files or a live repository connection. This sequence does not change the frozen data or authorize a new raw-data release.

The contents of `raw/`, `interim/`, `processed/`, and `external/` are ignored by Git by default.

- `raw/`: exact immutable ODK or FormShare exports and repeat tables
- `interim/`: temporary outputs created during import, audit, and correction
- `processed/`: harmonized and analysis-ready datasets
- `external/`: approved weather, soil, and remote-sensing inputs

Do not place credentials or undocumented manual corrections in this directory.

Each approved data freeze should have a checksum, correction-log version, data-dictionary version, script commit, and intended output recorded in the source or freeze register.

## Frozen analysis baseline v1.0.0

Use the approved [project title](../README.md) as the dataset title in publication metadata.

Start with the local clean Excel workbook at `data/processed/tlv_analysis_ready.xlsx`. Open `field_units` for the field beds or `germination` for the batches. The integrated [R entry point](../scripts/03-harmonise/clean_tlv.R) generates both dataset formats and their documentation together. Run commands are in the [root README](../README.md#reproducible-workflow).

| Artifact | Use |
| --- | --- |
| `processed/tlv_analysis_ready.xlsx` | Clean dataset in Excel with 29 tabs, including 702 field beds and 234 germination batches |
| `processed/tlv_analysis_ready.rds` | The same 29 tables in R format |
| `interim/tlv_processing_record.rds` | Restricted source mappings, exact exclusion, duplicate comparison/selection, counters, original/recomputed summaries, full form roles, assumptions and validation |
| `../metadata/data-dictionary/tlv_dictionary.xlsx` | Sheet guide and variable definitions keyed to the clean workbook's tab names |
| `../metadata/data-dictionary/tlv_dictionary.json` | Structured definitions, source field references and the mapping between Excel sheets and R tables |
| `../metadata/provenance/tlv_release_manifest.json` | Source, build and output fingerprints, environment, validation and freeze approval |

Version 1.0.0 was approved as the scientific analysis baseline on 2026-11-06. Use the file fingerprints in the [manifest](../metadata/provenance/tlv_release_manifest.json) to identify this dataset before analysis. The cleaning command requires `--candidate` and writes to `outputs/clean-candidate/`. Compare any new candidate with the frozen files before considering a new release. Public packaging and release follow the [data-management requirements](../docs/data-management.md#publication-release).

## Using the tables

The dictionary's Overview explains what each Excel row represents and how the sheets join. Its Data Dictionary sheet lists columns under their Excel tab names. Repeat tabs such as `leaf_details` and `germination_details` use the corresponding XLSForm section names. `field_units` combines the five field assessment stages into one row per bed. Summary tabs contain calculated statistics.

In R, load `readRDS("data/processed/tlv_analysis_ready.rds")` from the repository root. The names below refer to that version. The JSON dictionary maps each name to its Excel sheet.

- `entries.entry_id` is the controlled 39-entry source/display crosswalk, not a taxonomic revision or seed-lot register.
- `field_units.bed_id` identifies a seasonal bed shared across field stages. `environment_id` is location-season; `block` is one of three common spatial blocks within it. Re-randomization prevents interpreting the same block-entry label as a physical bed across seasons.
- `germination_batches.batch_id` joins many-to-one to the three field beds it supplied. `germination_days` has one row per recorded batch-day interval. Never duplicate batches into independent field replicates.
- Each `*_samples` table retains its own organ/plant grain. Join it many-to-one to `field_units`; do not join two sample tables by bed alone to manufacture paired organs or repeated plants. `fruit_slq_samples` and `pod_samples` are separate source blocks.
- `seed_samples.parent_fruit_id` joins to `seed_bearing_unit_samples.sample_id`. The importer uses the exported fruit row ID within the submission, not the displayed sample position. `seed_fruit_summary` retains direct S1 fruit-level values and later within-fruit summaries. `seed_summary` gives equal weight to sampled fruits. S1 within-fruit n/dispersion is unknown, not one seed or zero variance.
- Each `*_summary` uses valid observations after the one approved leaf exclusion. `n_valid=0` has missing summaries; n=1 has undefined SD/quartiles/IQR. S1 direct stalk/architecture values have no fabricated sample n or distribution. Ratios average the correctly paired measurements; rectangular products are explicitly proxies, not measured area.
- Single-select descriptors occur once in `field_units`. `categorical_answers` stores validated multiselect sets as JSON arrays; `categorical_selections` stores available-option indicators. TRUE means selected, FALSE means offered but unselected, NA means an eligible unanswered question. Unoffered/inapplicable options have no indicator row. Use `choice_availability` and `field_question_status` to establish the denominator.
- `assessment_coverage` includes structural absence of Amaranth Fruit. `field_question_status` separates observed answers, unanswered eligible questions, structural question non-applicability, absent stage, question absent from the seasonal form, generated source field and Pumpkin's D06 cross-stage specification limitation. A direct S1 field becoming a later calculation is not a missing later assessment. Literal None/Mixture is not missing; calculated structural zero is not evidence of a measurement.

Germination daily counts are cumulative; increments use a zero baseline at sowing and ordered recorded intervals. Final recorded fraction is not viability or eventual capacity. All-sown and recorded-germinant threshold intervals have distinct names and reach status; unreached endpoints stay missing. The approved S1 declaration of first day 2 and curve-derived first positive day 3 are both retained with the disagreement flag. No observation days or counts are shifted or added.

The provenance manifest tracks all 45 planned feature families. The workbook documents the variables delivered in the data. Full analytical contracts and cleaning rules are maintained in [the analysis plan](../docs/analysis-plan.md) and [cleaning decisions](../docs/data-cleaning-decisions.md).

## Validation and reproducibility

The build checks pinned raw/form hashes, seasonal roles/choices, unique keys and join cardinalities, all sample counters, units and types, confirmed retained extremes, exact exclusion, germination derivations, full dictionary coverage and Excel/JSON read-back. Restricted records distinguish the unchanged raw audit from 24 clean-versus-stored summary differences: 22 documented stale calculations plus the two means affected by the excluded leaf. Failed generation does not replace the preceding valid artifacts.

Use manifest content hashes to compare reproducible data/dictionary content. Manifest run time and workbook ZIP/core timestamps may change between runs; those are not changes in scientific content. Actual execution, independent import checks, negative/edge checks and repeat-build evidence are in [C10](../implementations.md#c10-integrated-r-cleaning-features-and-dictionary-build). Four older S1 Cowpea germination deployment IDs retain the bounded form-provenance limit recorded in the instrument register.

