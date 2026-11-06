# Contributing

This is a private collaborative research repository. Contributions should protect source data, preserve reproducibility, and leave an auditable record of analytical decisions.

## Working process

1. Preserve existing local edits and use a focused `codex/` branch for new implementation work when appropriate.
2. Make one logically related change at a time.
3. Run the relevant quality checks before committing.
4. Use a concise commit message that states the outcome.
5. Present a concrete milestone with changed paths, checks and privacy review. Follow the [approval rules](AGENTS.md#3-git-and-release-authority) for pushes and pull requests.
6. Obtain explicit approval before merging or publishing. Remote-setting changes also require approval.

Suggested branch names:

- `codex/source-contract`
- `codex/cleaning-features`
- `codex/entry-catalogue`

Suggested commit messages:

- `Add season-specific XLSForm registry`
- `Correct repeat-count audit rule`
- `Harmonise Season 1 stalk aggregates`
- `Add species-level descriptive tables`

## Data rules

- Never modify a source export in place.
- Never commit credentials, restricted GPS coordinates, or unapproved raw data.
- Record source-record corrections in a structured correction log.
- Apply corrections and transformations through scripts.
- Preserve source column names and values before creating standardized variables.
- Distinguish structural non-applicability, genuine biological non-occurrence, missing observation, and missing submission.
- Do not replace genuine crop or stage failure with a fabricated measurement.

## Analytical rules

- Analyse entries within species unless an explicitly justified cross-species comparison is being made.
- Match model complexity to the number of entries and observed environments.
- Preserve raw subsample data and propagate uncertainty.
- Document exclusions, transformations, unit conversions, outlier decisions, and model convergence.
- Regenerate tables and figures from code. Do not manually alter numerical results in Word, PowerPoint, or image files.

## Review checklist

- [ ] Source files and versions are documented.
- [ ] Raw data remain unchanged.
- [ ] Tests and data-quality checks pass.
- [ ] Exact cleaning rules are recorded in `docs/data-cleaning-decisions.md`; other decisions are linked from the owning document.
- [ ] Outputs can be regenerated from the documented workflow.
- [ ] No secrets or restricted data are included.
- [ ] README or method documentation is updated when needed.

