# TLV data cleaning and harmonisation decisions

Last updated: 2026-10-20

This document is the authoritative record of confirmed cleaning and
harmonisation rules for the Vihiga TLV characterization dataset. Raw exports
must remain unchanged. Cleaning creates separate analysis-ready variables and
records every transformation.

## Source preservation and provenance

- Preserve every original source column and its value.
- Never overwrite a raw measurement during cleaning.
- Keep backend corrections in dated raw exports and retain the earlier exports
  outside Git for provenance.
- Use exact `survey_id`, source sheet or repeat table, field, repeat locator,
  and row UUID where available when documenting a record-level correction.
- Treat blank, zero, structural non-applicability, and a literal selected value
  such as `None` as different states.

## Germination audit and analysis unit

The field team confirmed that Emmaloba and Essunza used separate germination
batches. Within each location, the seedlings from one batch for a species-entry
were distributed across the field replicates.

The germination unit is therefore:

`season × location × species × entry`

Replicate is not part of the germination unit. Post-transplant stages continue
to use:

`season × location × species × entry × replicate`

Under this rule, the complete three-season design contains 3,510 logical stage
records, including 234 germination units. The verified exports contain all 234
germination units.

Season 2 contains 12 additional germination submissions from six Emmaloba
species-entry combinations recorded identically under replicates 1, 2, and 3.
Preserve the raw submissions, but retain one canonical logical series per
location and species-entry for analysis. Do not treat the copies as independent
replicates and do not average them as separate observations.

The daily germination values are cumulative totals. Derive final germination
percentage from the final or maximum valid cumulative count divided by the
number of seeds planted. Do not sum cumulative daily values.

## Confirmed units and trait meanings

### Pod width

- Source pod-width values are centimetres even where the XLSForm label or
  source field name indicates millimetres.
- Preserve the source column.
- Create a clean variable ending in `_cm`.
- Create a derived `_mm` variable only when a specific analysis or reporting
  requirement needs millimetres, using `_mm = _cm × 10`.

### Pumpkin seed length and width

- Source values are centimetres even where the source names end in `_mm`.
- Preserve the source columns with their original names and values.
- Create clean length and width variables ending in `_cm`.
- Create converted `_mm` variables only when an analysis specifically requires
  millimetres, using `_mm = _cm × 10`.

### African nightshade branching

- The trait is a branch count, not a length measurement.
- Use a count-labelled clean variable such as `plant_branch_count`.
- Do not apply any unit conversion.

## Repeat-derived calculated fields

Backend corrections to repeat rows do not automatically refresh stored parent
means in the FormShare export. For every trait with raw repeat measurements:

- treat the raw repeat rows as authoritative after source verification;
- recompute experimental-unit means from the valid repeat rows during cleaning;
- retain the stored exported mean for traceability, but do not use it as the
  cleaned analytical mean when it disagrees with the recomputation;
- record the declared sample count, observed valid repeat count, and the rule
  used for the denominator.

The 15 calculated-field mismatches in the 2026-10-20 audit are expected stale
derived values following confirmed repeat-row corrections. They are cleaning
actions, not new field-team correction requests.

## Season-specific form structures

- Season 1 inflorescence stalk length is a direct aggregate. Seasons 2 and 3
  contain individual stalk repeats. Compare seasons using the experimental-unit
  mean.
- Season 1 pumpkin laterals and main-vine length are direct aggregate values.
  Seasons 2 and 3 contain individual plant repeats. Compare seasons using the
  experimental-unit mean.
- Pumpkin seed dimensions in Season 1 are recorded at sampled-fruit level.
  Seasons 2 and 3 contain individual seeds nested within sampled fruits. Use an
  experimental-unit summary for cross-season comparison and retain the nested
  raw data where available.
- Spider plant pod dimensions are structurally not applicable in Season 1 and
  must not be coded as missing observations.
- Amaranth fruit-stage records are structurally not applicable and must not be
  treated as missing.
- African nightshade fruit curvature value `None` is an observed category
  meaning no curvature, not a blank value.

## Chronology

- Check sowing, flowering, fruiting, maturity, and harvest dates against the
  biologically expected order.
- A first selective or commercial harvest may occur before the date when more
  than 50 percent of plants reach fruit maturity. Do not flag that relationship
  alone as a hard chronology error.
- Correct dates only from paper records or another authoritative source.

## Outliers and unresolved values

- Statistical outlier rules generate review candidates, not automatic errors.
- Preserve every raw candidate until it is verified against the paper record.
- Label a value `Retain` only when the team explicitly confirms that it matches
  the source record or when a documented analytical decision closes the review.
- A plausible value without team confirmation remains `Pending source review`.
- Apply any confirmed correction in the backend where feasible, then verify it
  in a newly downloaded export.

The current unresolved record-level items are maintained in the separate team
confirmation checklist. Resolved backend edits are excluded from the team action
list but remain traceable in the dated audit and correction files kept outside
Git.

## Clean data publication rule

The analysis dataset and the publishable clean dataset are the same governed
output. It must be generated reproducibly from preserved raw exports, confirmed
record-level corrections, the rules in this document, and version-controlled
cleaning code.
