# Statistical Analysis Plan

**Status:** Placeholder for the version-controlled statistical analysis plan.

The plan will be finalized after:

1. paper-record back-entry and verification
2. rerun of the completeness and integrity audit
3. unit and variable-definition confirmation
4. season-specific schema harmonization
5. creation of the analysis-ready data freeze

The final plan should specify, by species and trait:

- estimand and unit of analysis
- outcome definition and measurement scale
- fixed and random effects
- location, season, and location-by-season treatment
- replicate structure
- entry-by-environment effects
- transformations and distributional family
- subsample aggregation or hierarchical treatment
- structural missingness and genuine crop failure
- outlier and exclusion rules
- multiple-testing control
- model diagnostics
- uncertainty reporting
- tables and figures

Candidate analysis families include continuous, count, proportion, ordinal, nominal, time-to-event, mixed-type multivariate, and stability analyses. Model complexity must reflect the number of entries available within each species.

## Confirmed design terms

- Analyses will primarily be conducted within species, with entry-specific estimates where more than one entry is available.
- Location and season describe the six observed location-season environments.
- The field design is a randomized complete block design within each location-season.
- Block is nested within location-season and should normally be represented as a random nuisance effect.
- The seasonal entry-by-block bed is the field experimental unit.
- Raw organ observations are subsamples within a bed and must not be counted as independent field replicates.
- Entry positions were re-randomized every season, so there is no persistent physical bed to model as a repeated-measures subject across seasons.
- Entry-by-environment effects will be examined where the number of entries and observed data support them.

For one summarized continuous outcome within a species, a starting model is conceptually:

`outcome ~ entry * location * season + (1 | location:season:block)`

For raw organ-level observations, an additional seasonal-bed random intercept is required to preserve the subsampling hierarchy:

`outcome ~ entry * location * season + (1 | location:season:block) + (1 | location:season:block:entry)`

These are starting structures rather than automatic final models. Outcome distribution, estimand, convergence, sparse cells, and biological interpretation will determine the final specification.

## Seed-regeneration constraint

The same named entries were retained, but seeds were regenerated across the study rather than planting one unchanged physical seed lot in all three seasons. Seed-lot and regeneration metadata should therefore be added to the entry-season register before modelling.

If each season corresponds to a different unreplicated seed batch, apparent season effects, including germination differences, represent the combined influence of growing conditions and batch or regeneration history. They should not be attributed exclusively to weather or season.
