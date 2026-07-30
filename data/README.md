# Data Directory

The contents of `raw/`, `interim/`, `processed/`, and `external/` are ignored by Git by default.

- `raw/`: exact immutable ODK or FormShare exports and repeat tables
- `interim/`: temporary outputs created during import, audit, and correction
- `processed/`: harmonized and analysis-ready datasets
- `external/`: approved weather, soil, and remote-sensing inputs

Do not place credentials or undocumented manual corrections in this directory.

Each approved data freeze should have a checksum, correction-log version, data-dictionary version, script commit, and intended output recorded in the source or freeze register.

