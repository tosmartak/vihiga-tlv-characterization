# Data cleaning and harmonization decisions

Updated: 2026-11-05. This supersedes the delivered 2026-10-20 log where later confirmed decisions differ. It is the authoritative detailed rulebook; `Brains.md` indexes the context and lessons, `PLANS.md` specifies future implementation, and `implementations.md` records actual runs.

Status: rules and remaining raw discrepancy are confirmed. The integrated R cleaner has produced a local candidate; scientific freeze and publication approval remain pending. See [C10](../implementations.md#c10-integrated-r-cleaning-features-and-dictionary-build) for actual verification.

## D01. Preserve sources and correction provenance

Raw exports are immutable. Backend corrections are represented by newer dated exports, with earlier versions preserved outside the tracked code tree. Preserve original source columns and values in a traceable source layer. Do not overwrite a historical export or silently replace exported means with clean values in that source layer.

Record source checksum, season, source table, Survey ID, field, repeat locator and UUID where available for a rule. Survey ID alone repeats across seasons. Nested seed identity also needs the parent sampled fruit. Do not identify a row solely by Excel row number or displayed row order.

A confirmed backend correction already present in the current export is an assertion/provenance item, not an instruction to edit it again. Reject ambiguous or mismatched target identities rather than broad string replacement. Do not infer corrections from biological plausibility alone.

### Empty export cells during R import

The current FormShare exports contain shared-string cells with an empty XML value (`<v/>`). In local checks, readxl 1.6.0 interpreted some as shared-string index zero, producing the text `surveyid` in otherwise empty measurement cells. The integrated R importer restores missingness only at coordinates whose source worksheet XML explicitly contains that empty shared-string value. It does not replace matching text elsewhere or alter a workbook. Record counts of restored empty cells by season/table, and verify the imported cells independently against the source workbook. This is an import-representation rule, not a new biological correction or audit disposition.

## D02. Germination unit, duplicates and cumulative semantics

Confirmed by Antony: Emmaloba and Essunza had separate germination tray/batch series for each season/species/entry. Within location, the batch supplied seedlings to all field replicates.

- Germination key: season × location × species × entry, replicate excluded.
- Field-stage key: season × location × species × entry × replicate.
- Expect 78 germination units per season, 234 across three seasons.
- Keep the two sites' distinct curves/sowing dates. Do not collapse them to one series or treat copies linked to field replicates as independent tray replication.
- Season 2 has six Emmaloba units each entered under replicates 1, 2 and 3: 12 additional submissions. The verified series are exact logical duplicates. Preserve raw submissions; select one canonical series with a deterministic rule, preferably the verified replicate-1 series when present, and retain the source-submission mapping. Compare full series/seed denominator/sowing date before deduplication. If new exports contain conflicts, stop that group's deduplication and report them; do not pick arbitrarily.
- Daily `no_germinated` values are cumulative counts, not daily increments. Final germination percentage is `100 * max(valid cumulative no_germinated) / seeds planted`, with a positive valid denominator. Do not sum the cumulative values.
- If daily increments are engineered, derive them from ordered verified cumulative observations, with explicit baseline and irregular/missing-day handling. Do not hide a decrease by clipping it to zero. Thresholds, mean time and censoring definitions belong in the feature specification before implementation.

### Recorded germination window from the XLSForms

All three inspected forms have the same germination structure: required `sowing_date`, `no_seeds_planted`, `days_sow_first_gen` and `days_sow_last_gen`; `germination_details.repeat_count = ${days_sow_last_gen}`; and `day_position = position(..)`. Thus daily records run from Day 1 after sowing through the declared last germination day. The form computes `germination_perc = (max(${no_germinated}) div ${no_seeds_planted}) * 100`. Retain the previously confirmed cumulative interpretation despite the generic daily question label. The executable constraint permits zero, although its human-readable error message inconsistently says zero is forbidden; zeros must not be invalidated on that message alone.

The 2026-11-05 review confirmed that trays were watched. The recorded series covers sowing to last germination and defines the observation window for analysis. A terminal increase is consistent with the designed endpoint, not evidence of incomplete data or a reason to reopen the completed audit. Use recorded final germination percentage, actual seeds sown and observed timing. No additional zero-event monitoring period is recorded in these fields, so do not invent one, infer seed viability/dormancy, or claim independently documented administrative censoring. This is an analytical scope limit, not an unanswered prerequisite to catalogue summaries. More restrictive full-curve population/asymptote methods remain conditional on their assumptions and available evidence.

### Approved declared-versus-curve timing handling

This handling was approved on 2026-11-05. Retain the declared first-germination day in the traceable source layer, derive the first positive day separately from the validated cumulative series, and flag disagreements when both quantities are available. Use the curve-derived quantity for analyses explicitly defined from that series. If a necessary value is unavailable, retain a missing/unknown comparison status rather than assigning false agreement.

The identified current case is S1 `ESS_Amaranth_Livokoi_rep1_Germination`, parent UUID `fcf82da2-9247-48ce-b831-1da382e3f3b0`: declared first day 2; cumulative counts 0,0,25,76 on days 1-4; curve-derived first positive day 3. Keep the batch and every daily count. Do not shift the series, invent day-2 germination or overwrite the declared field. The rule does not establish which source entry reflects the true biological first event and does not change the completed audit's issue count. Record both definitions, the flag and their provenance in the generated dictionary. A source-value correction would require separate evidence/approval.

The local candidate implements this approved rule. G03 in the analysis plan owns the related analytical definitions and sensitivity implications; C10 records the output checks. This does not change the raw audit or authorize a source-value overwrite.

## D03. Confirmed units and trait meaning

| Trait | Clean interpretation | Required handling |
| --- | --- | --- |
| Pod width | Centimetres, despite erroneous mm label/name | Create a clean `_cm` variable; preserve source |
| Pumpkin seed length and width | Centimetres, despite source names ending `_mm` | Create clean `_cm` variables; preserve source |
| African nightshade plant branching | Number of branches, not a length | Use a count-labelled clean variable; no length conversion |

Create a converted `_mm` variable only if a specific analysis or reporting requirement needs it, using `_mm = _cm * 10`. Do not multiply the existing source values or rewrite every historical unit field. Source-field naming errors are metadata issues, not proof that measurements are wrong.

## D04. Confirmed erroneous leaf-repeat exclusion

User and field team confirmation, 2026-11-03:

| Component | Exact target |
| --- | --- |
| Season | Season 2 |
| Source table | `leaf_details` |
| Survey ID | `ESS_Jute mallow_Mtere 010983_rep1_Vegetative` |
| Row UUID | `304ccb01-75a4-47ef-afb7-b71045fd3de5` |
| `leaf_details_rowid` in verified export | 1 |
| `leaf_position` | 11 |
| Source length and width | 1.000 cm and 1.000 cm |
| Disposition | Exclude this one row from cleaned analysis repeats; preserve raw row and exclusion provenance |
| Valid declared count | 10, unchanged |

The backend could not delete the row. The raw audit should continue flagging 11 observed versus 10 declared; this has a resolved cleaning disposition, not a need to change the declared count to 11 or suppress the raw audit.

Assert the compound identity and source values before exclusion. For the verified current export, exactly one row is removed and ten valid leaves remain. Their clean means are 7.78 cm length and 2.59 cm width. The raw stored values 7.88 and 2.69 include the erroneous 1/1 row in a sum divided by 10 and must not be carried forward as clean means. Do not apply this rule to the same Survey ID in Seasons 1 or 3.

## D05. Recompute summaries from valid samples

Backend repeat edits and declared-count edits did not refresh stored parent means. Recompute all repeat-derived analytical summaries, not just the currently flagged examples. Keep exported values for traceability and record declared count, observed count, valid count, exclusion count, denominator and aggregation basis.

For ordinary unit means, use verified valid observations; missing measurements are not zero. A mismatch between declared and valid observed samples must be resolved or explicitly dispositioned before claiming a final mean. Counts that have been source-verified should agree after known exclusions. Use numerical tolerances suited to source precision, not arbitrary broad equality.

For nested seeds, retain fruit and seed levels, define weighting explicitly and do not pool different sampling levels across seasons as independent observations. Do not infer within-fruit variation for Season 1 where individual seed repeats were not collected.

The latest verified raw audit has 22 calculated-value mismatches, versus 15 in October. Seven additions are four fruit-length summaries after verified declared-count changes and three pumpkin seed summaries after corrected dimensions. These are cleaning tasks. The two formula-matching denominator conflicts concern the single erroneous leaf record in D04.

## D06. Season-specific applicability and harmonization

| Trait block | Season 1 | Seasons 2 and 3 | Analytical treatment |
| --- | --- | --- | --- |
| Vegetative leaf dimensions | Individual `leaf_details` rows exist | Individual leaf rows exist | Recompute unit means from verified leaves in all seasons; do not label all S1 leaves aggregate-only |
| Inflorescence stalk length | Direct aggregate/mean `stalk_length`; no stalk repeat | Individual `stalk_details` | Compare unit means; within-unit stalk variation only where observed |
| Pumpkin 50% flowering date | Structurally not applicable under audited form | Direct date collected | No imputed S1 date or missing-record flag for structural absence |
| Pumpkin laterals/main vine | Direct aggregate values | Individual `plant_pod_frt_details` repeats | Harmonize at unit means; do not invent S1 individual plant rows |
| Spider plant pod dimensions | Structurally not applicable | Individual pod measurements | Analyse supported seasons; structural absence is not failed collection |
| Cowpea/Crotalaria pod dimensions | Raw pod rows and means | Raw pod rows and means | Recompute unit means; apply D03 units |
| Pumpkin seed dimensions | One dimension value per sampled fruit | Individual seeds nested in sampled fruits | Harmonize a stated unit-level estimand; preserve hierarchy and D03 units |
| Amaranth fruit stage | Not applicable | Not applicable | No expected fruit-stage records |
| African nightshade fruit curvature `None` | Valid selected response | Valid selected response | Preserve as observed no-curvature category, not missing |

Verify this matrix against the exact local deployed instruments. The raw Season 1 metadata includes two xform IDs; resolve any relevant differences before claiming full dictionary coverage. Do not generalize a selected trait-block difference to the entire season.

### Pumpkin flesh-texture specification field

Questionnaire/export cross-check on 2026-11-05: all three inspected seasonal forms place `os_flesh_texture` (Specify other flesh texture) in the Fruit group, with relevance `${flesh_texture} = '5'`. The controlling `flesh_texture` question is in the separate Seed group and applies to Pumpkin; its choice 5 is Other (specify). Preserve this cross-stage form limitation in dictionary metadata. The forms alone do not establish what every deployed screen displayed.

Each current export has 30 recorded texture responses, all Smooth (firm), and no Other response; `fruit.os_flesh_texture` is entirely blank. Thus there is no affected Other response requiring a new source query in this snapshot. Do not classify all specification blanks as missing required measurements or invent descriptions. If a later source contains Other without a specification, preserve the selected category and missing detail, and confirm the meaning before assigning a scientific interpretation. This addition does not change the completed audit.

## D07. Dates, identifiers and categorical values

- Derive phenology from event dates, not submission timestamps, which can reflect back-entry.
- Validate sowing, first/50% flowering, fruiting, maturity and harvest relationships where actually measured/applicable.
- A selective/commercial first harvest can precede the date when more than half of plants reach fruit maturity. That relation alone is not a hard chronology error.
- Years can cross calendar boundaries. Do not force all events into the nominal season-label year.
- Use explicit per-season field and germination keys. Same entry/block label across re-randomized seasons is not proof of the same physical plot or plant.
- Distinguish true zero, blank, literal `None`, excluded/invalid and structural N/A. Do not apply pandas' default NA vocabulary blindly to categorical source labels.
- Preserve nominal, ordinal and multiselect semantics from choices. Do not change taxonomic/accession identifiers without a confirmed controlled mapping.

### XLSForm hints define measurement meaning and timing

Correction to the initial C5 planning review, checked directly in all three seasonal XLSForms on 2026-11-05: the per-question inventory had omitted `hint`. All 22 named fields carrying hints, 66 season-field instances, were subsequently reviewed in full. A questionnaire interpretation must combine label, hint, type, choices, filters, ancestor relevance, repeat count and calculation. Group placement alone does not establish measurement timing. The project review confirmed that measurements could be recorded in a different questionnaire section.

| Fields or domain | Source-defined meaning and handling |
| --- | --- |
| `date_first_flower` | Hint: First female flower in the case of pumpkin. Use first female flowering for Pumpkin; no male/female inference is needed from the generic label or sex-type answer |
| `no_leaf_sample`, `leaf_sample_length`, `leaf_sample_width` | Jute leaf measurements at 50% flowering; Amaranth on the 6th or 8th leaf; Cowpea/Spider plant leaflets; Nightshade blade. Kale wording differs between the leaf-length hint and counter/width hints, so retain the leaf/blade source wording rather than inventing different organs. Repeat `leaf_position` is the sampled-row locator, not proof of the leaf's position on its plant |
| `no_plant_sample`, `plant_sample_height`, `plant_sample_width` | Jute measurements at 50% flowering even though stored under Seed; do not call them maturity/seed-stage plant dimensions |
| `plant_sample_branching` | Hint: number of primary branches. This supports D03's count interpretation; no conversion from the erroneous cm label |
| `fruiting_date` | When 50% of plants have pods/siliques/fruits; not first fruiting |
| `maturity_date` | Colour change of the pod/silique/fruit in over 50% of plants. This deployed definition applies to the question's relevant crops, including kale; do not substitute the older printed 90% harvest-ready threshold |
| `first_harvest_date` | For Pumpkin, harvesting at commercial stage; separate from the maturity colour-change threshold |
| `GPS` | Measured exactly in front of where the entry is planted; retain restrictions. This is not proof of a mapped row/column spatial design |
| `no_fruit_slq_sample`, `fruit_slq_sample_length`, `fruit_slq_sample_width`, `fruit_sample_length`, `fruit_sample_width` | General hints name fruits versus siliques, but actual question/repeat relevance determines which crops each field measures. A generic hint mentioning Pumpkin does not activate the fruit-stage repeat where relevance excludes it; its measured fruit dimensions are under the applicable Seed repeat |
| `plant_sample_pod_frts` | Nightshade fruits; Cowpea/Crotalaria pods |
| `no_pod_frt_slq_seed_sample`, `pod_frt_slq_sample_seeds` | Crotalaria pod seeds, kale silique seeds, Pumpkin fruit seeds |
| `fruit_rib_shape` | Observe in cross-section |
| `seed_color` | Primary seed-coat colour for Ethiopian kale and Pumpkin. Preserve actual multiselect responses and choice availability; do not invent a recoding that collapses valid selections |

`sex_type` is separately a Pumpkin-only `select_one sex_type`. The choices explicitly map 1 to Monoecious and 7 to Dioecious; current exports record Dioecious in all 90 applicable assessments. Preserve this unambiguous recorded label as an invariant descriptor. The form does not establish a biological reinterpretation or authorize changing it to Monoecious. Do not treat it as a varying explanatory trait or use it to override the first-female-flower hint. Biological validation, if pursued for publication, is a separate targeted matter, not a blocker to recording the observed category.

### Questionnaire-led multiselect representation

For each season, identify the question's actual type, stage/group relevance, choice list, choice codes/labels and any species filters before interpreting its export. Match the source representation to that exact metadata every time; never infer multiselect status merely because text contains a comma, space, hyphen or the word and. Retain the original response and its provenance. Resolve unmatched tokens, non-unique mappings or other differences with the project lead before recoding or engineering features.

The 2026-11-05 bounded source check found eight `select_multiple` fields in each form: vegetative `stem_color` and `leaf_blade_color`; inflorescence `stalk_color` and `flower_color`; fruit `fruit_color`, `silique_color` and `pod_color`; post-harvest `seed_color`. Current nonblank exports use choice labels, with commas separating multiple selected labels. All observed labels checked against their seasonal lists and species filters matched, and those atomic options contain no commas. This supports interpretation of this snapshot, not a universal delimiter rule for future exports.

For example, seed colour Brown and tan is one listed option; Grey black,Cream contains two options; Grey,Black,Cream contains three different options. These must not be conflated. Later forms also add the stalk-colour option Light-green, so cross-season coding must respect option availability.

Represent validated selections as separate option indicators or an equivalent linked selection table, with code/label mappings in the dictionary. Decide the final storage representation in the pre-cleaning feature specification. For an eligible option within an observed valid answer, distinguish selected from not selected. A blank answer is not an all-zero selection vector; an option not offered under that season/species logic is not an observed negative response. Preserve missingness and non-applicability separately. Do not treat a combined response string as a new nominal category or calculate means of ordinal category codes.

### Complete seasonal choice and species-filter differences

C6 compared every choice row, including single-selects and species-filter columns, between S1 and S2/S3. S2/S3 definitions match. Four options were added and four existing options gained species availability. These are source-version differences, not correction instructions or evidence of biological change.

| Choice list/code | S1 | S2/S3 | Analytical consequence |
| --- | --- | --- | --- |
| `eye_color` 6, Cream-white | Not offered | Offered to Cowpea | S1 Eye absent and later Cream-white answers must not automatically be interpreted as an environmental change or recoded into one state |
| `fruit_color_phy_ripe` 10, Purple | Not offered | Offered to Nightshade | Do not equate S1 Mixture with either newly available colour |
| `fruit_color_phy_ripe` 11, Purple-Green | Not offered | Offered to Nightshade | Full-state agreement across S1/later forms is instrument-limited |
| `stalk_color` 9, Light-green | Not offered | Offered to kale | S1 absence of this option is not an observed negative |
| `stalk_color` 8, Purple | Offered to kale, not Amaranth | Also offered to Amaranth | Amaranth colour responsiveness needs this version restriction |
| `seed_color` 13, Black | Not offered to Jute | Also offered to Jute | Retain source-specific availability even if the added option is unobserved |
| `seed_color` 18, Dark brown | Not offered to Jute | Also offered to Jute | Same restriction; a zero count does not erase a questionnaire change |
| `seed_color` 25, Cream | Not offered to Crotalaria | Also offered to Crotalaria | Compare eligible answered records/options, not a false common all-zero indicator |

All observed biological categorical answers in the inspected snapshot matched their seasonal choice labels and species filters: 1,854 answered questions per season across 41 fields, 5,562 total, including the previously checked eight multiselects. This is a bounded interpretation cross-check, not a new audit baseline. Preserve the original response strings; no unmatched value or biological correction is inferred. Store option-availability metadata and a comparison-eligibility status before stability, agreement, distances or identification keys. Instrument version is confounded with season and cannot statistically identify the biological cause of a changed recorded category.

### Evidence for missingness and assessment status

Keep submission presence, value availability and any known biological cause distinguishable. The semantic distinctions below are approved safeguards; final field names/codes belong in the feature/dictionary specification, not in guessed source values.

| Distinction | Evidence needed and handling |
|---|---|
| Observed response, including meaningful zero or literal None | Preserve the recorded value and the meaning established by the question/choices |
| Structurally not applicable or option not offered | Establish from the matching seasonal form's relevance and choice filters, plus confirmed exceptions |
| Applicable value absent versus assessment explicitly not performed | A blank establishes an absent value; a reason such as not assessed requires a source statement or documented project confirmation |
| Stage assessment not submitted | Use the existing expected-grid/submission evidence; do not infer crop failure from this status |
| Confirmed crop/unit failure | Requires an identified source or documented project confirmation, including the unit/stage concerned; do not manufacture measurements or imply every later trait is zero |
| Excluded/invalidated value or impossible derivation | Link the exact approved disposition or missing/invalid prerequisite; preserve the source |
| Unknown reason | Retain uncertainty and confirm the source evidence before assigning a scientific cause |

Current logical stage completeness is already established by the audit. These distinctions support later trait-level coverage and interpretation; they do not reopen completed back-entry work or assert that crop failures occurred.

## D08. Final dispositions of the 13 pending-team issues

Source: completed `TLV_Pending_Team_Confirmations_2026-10-20_completed.xlsx`, November export reconciliation, and the subsequent project confirmations for the leaf record and Pumpkin C. The team's sheet still shows `Backend corrected = No` throughout; later exports and documented project confirmation establish the actual implemented state. Do not treat that unrevised checkbox alone as proof that corrections are still outstanding.

| Issue | Season and exact Survey ID | Decision and state |
| --- | --- | --- |
| TLV-P01 | S2 `ESS_Jute mallow_Corchorus trilocularis GBK 010984M1_rep1_Germination` | Day 9 cumulative value 8 corrected to 80; verified in new export |
| TLV-P02 | S2 `ESS_Jute mallow_Mtere 010983_rep1_Vegetative` | Ten valid leaves confirmed; erroneous position-11 row excluded during cleaning only, per D04 |
| TLV-P03 | S2 `EMM_Pumpkin_Pumpkin A_rep2_Inflorescence` | First flowering 2025-07-18; 50% flowering 2025-08-26; verified in export |
| TLV-P04 | S3 `ESS_Pumpkin_Cucurbita moschota GBK 054172M1_rep1_Fruit` | Fruiting date 2026-01-26, not 2025-01-26; verified |
| TLV-P05 | S3 `ESS_Spider plant_Cleome gynandra GBK 028542M1_rep2_Fruit` | Declared fruit/silique sample count 3; three rows verified |
| TLV-P06 | S3 `EMM_Spider plant_Red stem SP_rep1_Fruit` | Declared count 7; seven rows verified |
| TLV-P07 | S3 `ESS_Spider plant_Red stem SP_rep1_Fruit` | Declared count 4; four rows verified |
| TLV-P08 | S3 `ESS_Spider plant_Red stem SP_rep3_Fruit` | Declared count 2; two rows verified |
| TLV-P09 | S2 `ESS_Crotalaria_Crotalaria ochroleuca GBK 054083M1_rep2_Fruit` | 481 pods explicitly source-confirmed; retain unchanged |
| TLV-P10 | S3 `EMM_Jute mallow_Corchorus trilocularis GBK 010984M1_rep1_Fruit` | Fruit weight 1.6 explicitly source-confirmed; retain unchanged |
| TLV-P11 | S3 `ESS_Cowpea_Elanda_rep3_Fruit` | 64 pods explicitly source-confirmed; retain unchanged; 77 in same record was already confirmed |
| TLV-P12 | S3 `ESS_Pumpkin_Cucurbita moschota GBK 054172M1_rep3_Seed` | Seed length 7.9 corrected to 1.7 cm; no 7.9 remains and valid lengths range 1.3–1.8 cm in reviewed export |
| TLV-P13 | S3 `ESS_Pumpkin_Pumpkin C_rep3_Seed` | User confirmed dimensions had been interchanged and backend was resolved; verbal explanation omitted from team sheet. Accept corrected export; no blanket swap or further global overwrite |

### Pumpkin C clarification: preserve the actual corrected export

The project review confirmed verbally relayed field-team evidence that the initially flagged 1.9 figures were corrected to 1.4 and 1.5 and the dimension interchange was resolved. The reviewed current raw record contains seed widths 0.3–1.0 cm and lengths 1.4–1.9 cm, not a rule that all widths become 1.4/1.5 cm. The old/new complete row-level export needed to map each verbal figure to every UUID was not available here. Preserve the corrected current measurements; do not invent a row mapping or apply another length/width swap. Record the verbal confirmation as its evidence. A future differing export requires exact comparison, not replay of the narrative numbers.

### Explicit verified-retain rows

Statistical extremeness alone never closes review. These records now have actual source confirmation:

| Season | Survey ID | Table/field | Value | Row UUID |
| --- | --- | --- | ---: | --- |
| S2 | `ESS_Crotalaria_Crotalaria ochroleuca GBK 054083M1_rep2_Fruit` | `plant_pod_frt_details.plant_sample_pod_frts` | 481 | `f70adf5e-5831-42fd-a401-dab18a31ce27` |
| S3 | `EMM_Jute mallow_Corchorus trilocularis GBK 010984M1_rep1_Fruit` | `fruit_slq_details.fruit_sample_weight` | 1.6 | `2a9f5cce-5cd0-4c24-8a9c-842c119d499a` |
| S3 | `ESS_Cowpea_Elanda_rep3_Fruit` | `plant_pod_frt_details.plant_sample_pod_frts` | 64 | `20147861-65c1-43ef-93c6-d977c8becf21` |
| S3 | `ESS_Cowpea_Elanda_rep3_Fruit` | `plant_pod_frt_details.plant_sample_pod_frts` | 77 | `0ad50564-e92f-414d-a811-832f0fa1ea68` |

The delivered audit script only encodes 77 as verified retain, so the other three remain labelled pending by that script. This is a stale decision-status rule, not a reason to query the team again or delete confirmed observations. Incorporate the dispositions in cleaning/QC while preserving the raw audit baseline. New unconfirmed candidates remain reviewable.

## D09. Historical confirmed backend-correction register

Source: `TLV_Backend_Correction_Checklist.xlsx`, `Confirmed edits` sheet, 33 listed field/measurement edits. These preserve the earlier source-verification decisions before the final 13-item follow-up. The project review records that the confirmed backend edits were applied and the exports replaced. Treat these as historical assertions to reconcile, not an unconditional transformation to rerun against current data. Repeat-position descriptions are inherited from that checklist; resolve actual UUIDs before any future amendment rather than assuming row IDs equal positions.

| Reference | Season | Survey ID | Source table/field | Locator | Earlier value → confirmed value |
| --- | --- | --- | --- | --- | --- |
| H01 | Season 2 | `EMM_African Nightshade_Solanum scabrum GBK 054177M1_rep2_Fruit` | `fruit.first_harvest_date` | direct field | 2025-10-24 → 2025-08-24 |
| H02 | Season 2 | `EMM_Cowpea_Sword-like leaves_rep3_Inflorescence` | `inflorescence.date_50_flowering` | direct field | 2025-08-12 → 2025-07-13 |
| H03 | Season 2 | `EMM_Cowpea_Sword-like leaves_rep3_Fruit` | `fruit.fruiting_date` | direct field | 2025-07-13 → 2025-08-12 |
| H04 | Season 2 | `ESS_Jute mallow_Corchorus tridens GBK 010918M1_rep1_Inflorescence` | `inflorescence.date_50_flowering` | direct field | 2025-09-29 → 2025-08-29 |
| H05 | Season 2 | `ESS_Pumpkin_Cucurbita pepo GBK 054190M1_rep3_Inflorescence` | `inflorescence.date_50_flowering` | direct field | 2025-09-14 → 2025-09-10 |
| H06 | Season 2 | `ESS_Pumpkin_Cucurbita pepo GBK 054190M1_rep3_Fruit` | `fruit.fruiting_date` | direct field | 2025-09-10 → 2025-09-17 |
| H07 | Season 2 | `EMM_Pumpkin_Pumpkin A_rep2_Inflorescence` | `inflorescence.date_50_flowering` | direct field | 2025-09-26 → 2025-08-26 |
| H08 | Season 2 | `ESS_Spider plant_Cleome gynandra GBK 028542M1_rep2_Fruit` | `fruit.fruiting_date` | direct field | 2025-07-06 → 2025-08-06 |
| H09 | Season 3 | `ESS_Amaranth_Amaranthus viridis GBK 054144M1_rep1_Inflorescence` | `inflorescence.date_50_flowering` | direct field | 2025-04-21 → 2025-11-21 |
| H10 | Season 3 | `ESS_Amaranth_Amaranthus viridis GBK 054144M1_rep2_Inflorescence` | `inflorescence.date_first_flower` | direct field | 2026-11-18 → 2025-11-18 |
| H11 | Season 3 | `EMM_Cowpea_Wakamba_rep2_Fruit` | `fruit.maturity_date` | direct field | 2025-11-10 → 2025-12-10 |
| H12 | Season 3 | `ESS_Jute mallow_Corchorus trilocularis GBK 010984M1_rep1_Fruit` | `fruit.fruiting_date` | direct field | 2025-03-15 → 2025-12-09 |
| H13 | Season 3 | `EMM_Jute mallow_Red stem JM_rep3_Fruit` | `fruit.fruiting_date` | direct field | 2025-11-01 → 2025-12-01 |
| H14 | Season 3 | `EMM_Pumpkin_Pumpkin C_rep3_Inflorescence` | `inflorescence.date_50_flowering` | direct field | 2026-01-16 → 2025-12-16 |
| H15 | Season 2 | `EMM_Crotalaria_Crotalaria ochroleuca GBK 054083M1_rep1_Germination` | `germination_details.no_germinated` | day 6 | 18 → 48 |
| H16 | Season 1 | `EMM_Jute mallow_Red stem JM_rep3_Seed` | `plant_details.plant_sample_height` | plant 3 | 1002 → 100.2 |
| H17 | Season 2 | `EMM_Amaranth_Essunza 3 (shinny black)_rep3_Vegetative` | `leaf_details.leaf_sample_length` | leaf 10 | 67 → 6.7 |
| H18 | Season 2 | `ESS_Amaranth_Amaranthus hypochodriacus GBK 021157M1_rep3_Vegetative` | `leaf_details.leaf_sample_length` | leaf 10 | 44.9 → 14.9 |
| H19 | Season 2 | `ESS_Amaranth_Amaranthus caudatas GBK 034644M1_rep3_Vegetative` | `leaf_details.leaf_sample_width` | leaf 9 | 45 → 4.5 |
| H20 | Season 2 | `ESS_Jute mallow_Corchorus trilocularis GBK 010984M1_rep2_Vegetative` | `leaf_details.leaf_sample_width` | leaf 4 | 7.9 → 2.9 |
| H21 | Season 2 | `EMM_Pumpkin_Pumpkin B_rep1_Vegetative` | `leaf_details.leaf_sample_width` | leaf 3 | 44.3 → 14.3 |
| H22 | Season 2 | `ESS_Crotalaria_Mioma_rep2_Fruit` | `plant_pod_frt_details.plant_sample_pod_frts` | plant 7 | 788 → 188 |
| H23 | Season 2 | `EMM_Pumpkin_Cucurbita moschota GBK 054172M1_rep2_Seed` | `seeds_details.sample_seed_length_mm` | outer row 2, seed 14 | 15 → 1.5 |
| H24 | Season 3 | `EMM_Crotalaria_Crotalaria ochroleuca GBK 054083M1_rep2_Vegetative` | `leaf_details.leaf_sample_width` | leaf 8 | 5.1 → 1.2 |
| H25 | Season 3 | `EMM_Crotalaria_Crotalaria ochroleuca GBK 054083M1_rep2_Vegetative` | `leaf_details.leaf_sample_width` | leaf 9 | 5.2 → 1.6 |
| H26 | Season 3 | `ESS_Crotalaria_Crotalaria ochroleuca GBK 054083M1_rep3_Vegetative` | `leaf_details.leaf_sample_width` | leaf 3 | 13 → 1.3 |
| H27 | Season 3 | `EMM_Cowpea_Wakamba_rep2_Fruit` | `peduncle_details.peduncle_sample_pods` | peduncle 1 | 7 → 4 |
| H28 | Season 3 | `EMM_Cowpea_Wakamba_rep3_Fruit` | `peduncle_details.peduncle_sample_pods` | peduncle 4 | 9 → 5 |
| H29 | Season 3 | `EMM_Cowpea_Wakamba_rep3_Fruit` | `peduncle_details.peduncle_sample_pods` | peduncle 7 | 8 → 4 |
| H30 | Season 3 | `ESS_Crotalaria_Crotalaria ochroleuca GBK 054083M1_rep2_Fruit` | `plant_pod_frt_details.plant_sample_pod_frts` | plant 2 | 1114 → 114 |
| H31 | Season 3 | `ESS_Crotalaria_Crotalaria lanceolata GBK 054123M1_rep1_Seed` | `pod_frt_slq_seed_details.pod_frt_slq_sample_seeds` | sample 7 | 303 → 163 |
| H32 | Season 3 | `ESS_Crotalaria_Crotalaria lanceolata GBK 054123M1_rep3_Seed` | `pod_frt_slq_seed_details.pod_frt_slq_sample_seeds` | sample 1 | 250 → 150 |
| H33 | Season 3 | `ESS_Crotalaria_Crotalaria lanceolata GBK 054123M1_rep3_Seed` | `pod_frt_slq_seed_details.pod_frt_slq_sample_seeds` | sample 2 | 304 → 164 |

## D10. Analysis and publication release

The clean release is the common analytical foundation and intended publishable data resource. Generate it reproducibly with the dictionary, decisions and provenance. Publication still requires approval for identifiers, personal/source metadata, exact coordinates, licensing and institutional permissions. Keep restricted provenance separately where required, with a documented relation to the public release.

The pipeline must report remaining unresolved source issues, documented raw flags with cleaning dispositions, and clean-data validation separately. Current known issues have source decisions; completion of these rules is demonstrated by tests and actual outputs, not by declaring the raw audit empty.
