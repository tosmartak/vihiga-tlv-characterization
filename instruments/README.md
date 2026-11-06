# Data Collection Instruments

Store exact deployed instruments here:

- `xlsforms/`: season-specific XLSForm workbooks
- `choice-lists/`: external CSV choice lists used by the forms

Do not overwrite an instrument version after deployment. Record:

- form title
- version number
- deployment period
- seasons using the form
- external files required
- known storage-granularity differences
- checksums

Where possible, extract external choice lists from ZIP archives and commit the CSV files directly so changes can be reviewed as text.

## Local inspection on 2026-11-04

All three named seasonal workbooks contain `survey`, `choices`, `settings`, not exported observations. Corresponding files under `data/raw/` contain `maintable` and repeat tables. Form filenames alone do not establish deployment identity.

| XLSForm path under `xlsforms/` | Settings version | Survey / choice rows | SHA-256 |
|---|---|---|---|
| `vihiga_tlv_characterization_s1_12122024.xlsx` | 12122024 | 153 / 284 | `ff445fc9fef9fb9be5c207697dd06cb8c111e33fddb593311fafd898c5c54428` |
| `vihiga_tlv_characterization_s2_12052025.xlsx` | 12052025 | 164 / 288 | `8a547598bc1ebc128631d51ef7d6712b968971e56925560c4b9043ba8b9b1046` |
| `vihiga_tlv_characterization_s3_24102025.xlsx` | 24102025 | 164 / 288 | `962177617d780eb40b8a794526994747e425f778810b16a01469dbb47ea57587` |

The Season 2 and 3 survey and choices definitions compare equal; their settings identify different seasons and versions. Individual leaf repeats exist in all three. S1 stalk length and pumpkin vine/laterals are direct measurements, while later forms use repeats and calculated summaries. Later forms collect pumpkin 50% flowering and nested seed measurements. The scientific handling remains in [D06](../docs/data-cleaning-decisions.md#d06-season-specific-applicability-and-harmonization).

Raw S1 has 1,166 submissions under `vihiga_tlv_characterization_12122024` and four Cowpea germination submissions under `vihiga_tlv_characterization_04122024`. S2 and S3 each use their matching seasonal xform ID throughout. The older file `old/Vihiga TLV Characterization 04122024.xlsx` actually declares version 12122024; its survey and choices equal the current S1 definitions. Preserve it, but do not claim this proves the exact originally deployed December 4 form. The November 19 form is another historical source, not a replacement current instrument.

External choice lists contain eight species groups, 39 entries, three replicate labels and two locations. The species link is `choice_filter` in `crop_variety.csv`. Preserve source spellings. `materials/` includes nine descriptor PDFs, including Vine spinach, plus two source workbooks; this does not add Vine spinach to the confirmed eight-group roster. `xlsforms/ODK_missing_data.docx` records historical requested form changes and phenology features. Interpret its proposals against the actual seasonal forms, not as a new instruction to alter raw data.

Tracked Office source files contain creator/last-editor properties. Preserve immutable originals now; review document metadata and any approved distribution copies before release. Full source fingerprints and run evidence are indexed in [C1/C3](../implementations.md).

