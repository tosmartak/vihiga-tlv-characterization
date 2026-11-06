# Repository Setup

**Current status, 2026-11-04:** The repository already exists at the primary checkout in `AGENTS.md`. Do not create or clone a replacement. Identity, remote, HEAD and read-only authentication were checked in [C3](../implementations.md#c3-local-phase-0-checkpoint). This document retains initial setup recommendations as reference; no remote setting or publication action is authorized by those recommendations. Current local commands are in the root README.

## Recommended repository identity

**Name**

`vihiga-tlv-characterization`

**Description**

Reproducible data management, quality assurance, and multi-season phenotypic analysis of 39 traditional leafy vegetable entries evaluated in randomized complete blocks across two locations in Vihiga County, Kenya.

**Topics**

```text
traditional-leafy-vegetables
plant-phenotyping
crop-characterization
germplasm
agrobiodiversity
multi-environment-trial
germination
kenya
vihiga
odk
xlsform
reproducible-research
data-quality
mixed-models
```

## Recommended creation route

Create an empty private repository so the starter files can be committed without reconciling two unrelated initial commits.

### GitHub web interface

1. Create a new repository under the appropriate personal or organizational owner.
2. Enter `vihiga-tlv-characterization`.
3. Add the recommended description.
4. Select **Private**.
5. Do not initialize it with a README, `.gitignore`, or licence.
6. Create the repository.
7. Clone it into the local GitHub projects folder.
8. Copy the contents of this starter pack into the cloned folder.

### GitHub CLI alternative

From the parent folder where the local repository should be created:

```powershell
gh auth status
gh repo create tosmartak/vihiga-tlv-characterization --private --description "Reproducible data management, quality assurance, and multi-season phenotypic analysis of 39 traditional leafy vegetable entries evaluated in randomized complete blocks across two locations in Vihiga County, Kenya." --clone
Set-Location vihiga-tlv-characterization
```

After copying the starter files:

```powershell
git status
git add README.md requirements.txt .gitignore .gitattributes
git commit -m "Initialize TLV characterization repository"
```

The example above is historical initialization guidance, not the current task. Stage specific reviewed paths only. Review `git status` and `git diff --cached` before every commit. Follow the [approval rules](../AGENTS.md#3-git-and-release-authority) for pushes, pull requests, merges, publication and remote settings. Never push to test connectivity.

## Files to place first

| Material | Destination | Notes |
|---|---|---|
| Season-specific XLSForms | `instruments/xlsforms/` | Preserve exact deployed versions |
| External select CSVs | `instruments/choice-lists/` | Extract from ZIP so text changes are visible |
| Corrected audit script | `scripts/02-audit/` | Include dependencies and run instructions |
| Corrected audit workbook | `outputs/audits/` locally; keep outside Git | Contains record-level audit information |
| Study and decision notes | `docs/` | Use dated decision records |
| Entry and provenance metadata | `metadata/entry-register/` and `metadata/provenance/` | Exclude restricted fields |
| Raw seasonal exports | Approved research-data store or local `data/raw/` | Ignored by Git by default |

## Placeholder files

Git tracks files, not empty folders. `.gitkeep` is an ordinary empty file used by
convention so an otherwise empty directory appears in the repository. Git does
not give the filename any special behaviour.

Delete a `.gitkeep` after a normal tracked file has been added to the same
folder. Examples include:

- delete `scripts/02-audit/.gitkeep` after the audit scripts exist
- delete `instruments/choice-lists/.gitkeep` after the CSV files are committed
- delete `instruments/xlsforms/.gitkeep` after the XLSForms are committed

Keep a `.gitkeep` in an intentionally empty directory whose real contents are
ignored by Git, if retaining that visible folder is useful. The current
`data/raw`, `data/interim`, `data/processed`, and `data/external` directories are
examples. Their data files are ignored, so `.gitkeep` remains the only tracked
file that preserves each subdirectory.

## What `.gitattributes` does

`.gitattributes` gives Git file-type-specific handling rules:

- text files use consistent LF line endings in the repository, reducing noisy
  differences between Windows and Linux
- CSV, YAML, JSON, Markdown, Python, R, and similar files are treated as text
- Excel, Word, PowerPoint, PDF, and ZIP files are treated as binary

Keep this file. It does not store data, credentials, or project settings.

## What belongs in `config/`

There is no current configuration-file dependency. The entry points use explicit project-relative paths. The unused empty `config/` directory need not be retained. A future configuration file is warranted only by a concrete need, such as:

- project-relative input and output paths
- season labels and form-version mappings
- the reference XLSForm used for stage applicability
- analysis parameters that the team intentionally wants to version

## Repository settings

Recommended initial settings:

- Restrict access to named project collaborators.
- Give write access only to members who need to push code or documentation.
- Protect `main` from force pushes and deletion.
- Require pull requests for changes to data corrections, harmonization rules, analysis code, or publication results.
- Enable Issues.
- Enable secret scanning and dependency alerts where available.
- Do not enable GitHub Pages while the repository contains restricted or unpublished material.

## Initial labels

- `data-quality`
- `data-completion`
- `data-governance`
- `harmonization`
- `analysis`
- `documentation`
- `report`
- `manuscript`
- `decision-needed`
- `blocked`

## Initial milestones or issues

1. Complete paper-record back-entry and verification.
2. Rerun the final completeness and integrity audit.
3. Lock the source-file register and data dictionary.
4. Resolve units and remaining variable-definition questions.
5. Produce the harmonized analysis-ready dataset.
6. Approve the statistical analysis plan.
7. Generate the detailed species and entry catalogue.
8. Complete the primary manuscript.
9. Apply the germination-manuscript quality gate.
10. Prepare approved data and code release materials.

## Licence decision

Do not select a licence during repository creation. A public code licence does not automatically cover data, instruments, reports, or institutional materials. The team should first confirm ownership and approval, then choose separate licences where necessary.

## Versioning

Use:

- semantic versions for stable analytical code or public releases, such as `v0.1.0`
- named data-freeze tags, such as `analysis-freeze-v1.0`
- dates and checksums in the source-file register
- GitHub Releases only for approved, documented milestones
