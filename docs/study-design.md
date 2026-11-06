# Study Design

## Study setting

The characterization study was conducted in two distinct locations in Vihiga County, Kenya:

- **Emmaloba**, Luanda Sub-county
- **Essunza**, Emuhaya Sub-county

The locations are analysed as two deliberately selected study locations. They should not be treated as a random sample representing every agroecological setting in Vihiga County.

## Field layout and replication

At each location, the TLV entries were planted in beds within one larger experimental plot. The plot was organized into three common spatial blocks, labelled as Replicates 1, 2, and 3. Each block contained one complete set of entries, with one bed per entry. Entries were randomly allocated to beds within each block.

The confirmed design is a randomized complete block design within each location and season:

- Each block contains all entries.
- The entry-by-block bed is the field experimental unit.
- Each entry therefore has three independently located replicate beds in every location-season.
- Replicate identifies common spatial block membership, not a soil treatment or a separate farm.
- Blocks help account for naturally occurring spatial heterogeneity, including possible slope or gradient effects.
- Entry positions were randomized separately in every season.
- The same entry did not remain in the same physical bed across seasons.
- Management was consistent across locations and seasons.

The team confirmed that all 39 entries formed the intended planted roster. The number written on the field sketch was illustrative and does not define the experimental roster. The expected design grid therefore uses the 39 entries in the deployed choice lists.

The precise randomization procedure, block boundaries, bed dimensions, spacing, orientation, and any available field maps should be preserved with the project metadata.

## Planting material across seasons

The same named entries were evaluated across the three seasons, but the seeds were regenerated because retaining one batch over the entire study period would have reduced viability. Consequently:

- entry identity is intended to remain consistent across seasons
- physical seed lots or regeneration batches may differ by season
- seed source, regeneration date, generation, harvest date, storage conditions, and batch identifier should be recovered where available
- an entry-by-season observation is not a repeated planting of the same physical seed batch

If seed batch is completely aligned with season, environmental season effects cannot be separated statistically from seed-lot or regeneration-batch effects. This is especially important when interpreting germination and establishment differences. If batch-level metadata vary within a season or are otherwise replicated, they can be represented explicitly in the models.

## Design dimensions

| Dimension | Levels |
|---|---:|
| Locations | 2 |
| Seasons | 3 |
| Species | 8 |
| Entries | 39 |
| Complete blocks per location-season | 3 |
| Location-season environments | 6 |

The design contains 234 expected seasonal field units:

`2 locations × 39 entries × 3 replicates = 234`

Across three seasons, there are 702 expected seasonal field units:

`234 field units × 3 seasons = 702`

Germination is collected once per location and entry, not independently in every field block. Per season the applicable logical stage counts are 78 germination, 234 vegetative, 234 inflorescence, 156 fruit, 234 seed and 234 post-harvest:

`1,170 per season × 3 seasons = 3,510 logical stage records`

The former 3,978 expectation incorrectly replicated germination across field blocks and is superseded by the confirmed batch design in [D02](data-cleaning-decisions.md#d02-germination-unit-duplicates-and-cumulative-semantics).

## Unit of analysis

The field-level experimental unit is the randomized bed:

`location × season × species × entry × replicate`

Here, `replicate` denotes the block containing the bed. Because entries were re-randomized in each season, this identifier must not be interpreted as one persistent physical bed followed longitudinally across seasons.

The logical post-transplant stage unit is:

`location × season × species × entry × replicate × stage`

Organ measurements are subsamples nested within their field stage; nested seeds also belong to a sampled fruit. Germination instead uses `location × season × species × entry`, with daily cumulative observations nested within that batch. Raw submissions can include duplicate copies and are not automatically independent analysis units.

Subsamples increase precision within a field unit, but they do not create additional independent field replicates.

## Stage framework

- Germination
- Vegetative
- Inflorescence
- Fruit
- Seed
- Post-harvest

The fruit stage is structurally inapplicable to amaranth in the deployed form. Question-level relevance within a submitted stage must also be respected when distinguishing missing values from structural non-applicability.

## Germination

The team confirmed separate tray batches for Emmaloba and Essunza in each season. Each location's entry batch supplied seedlings to its three field replicates. There are 78 canonical batches per season and 234 overall; no independent tray replication within a location-entry-season is established. Exact duplicate submissions are handled under D02, without averaging or duplicating analytical observations.

The form records cumulative germination from Day 1 through the reported number of days from sowing to last germination. Final germination percentage is based on the maximum cumulative number germinated divided by the number of seeds planted.

Quality checks should flag:

- decreases in a cumulative sequence
- counts greater than the number planted
- negative values
- implausibly repeated retrospective totals
- missing days within an otherwise observed sequence

## Season-specific measurement structure

The study constructs are comparable across seasons, but selected measurements were stored differently:

- Season 1 directly stores some aggregate values that are generated from nested repeats in Seasons 2 and 3.
- Season 1 inflorescence stalk length is a direct aggregate.
- Season 1 pumpkin plant architecture values are direct aggregates.
- Pumpkin seed dimensions use a shallower sampling hierarchy in Season 1 than in Seasons 2 and 3.
- Leaf observations are recorded at the individual repeated-measurement level in all seasons.
- Cowpea and Crotalaria pod dimensions include individual pod observations in Season 1.

Harmonization must create comparable field-unit summaries while retaining the source value, source variable, form version, and measurement granularity.

## Planned inferential scope

Analyses will be species-specific and entry-specific where sufficient within-species variation exists. Location, season, and their combination describe the six observed environments.

For field-unit summaries, block should be modelled as a random effect nested within location-season. For raw organ-level observations, leaves, fruits, pods, plants, or seeds are subsamples nested within the seasonal entry bed. No across-season random intercept for a persistent physical bed should be fitted because entry positions were re-randomized between seasons.

The data support analysis of:

- establishment and germination
- developmental phenology
- vegetative morphology
- flowering and reproductive descriptors
- fruit, pod, silique, and seed traits
- stability and environmental responsiveness
- mixed-type phenotypic diversity
- within-unit heterogeneity

The data do not directly support claims about nutritional composition, leaf biomass yield, disease resistance, consumer acceptability, or a universally superior variety.
