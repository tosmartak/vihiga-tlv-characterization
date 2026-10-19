from __future__ import annotations

from pathlib import Path

from audit_tlv import main as generate_audit_data
from build_audit_workbook import main as build_workbook


# Edit only these paths when source filenames change. All paths are relative to
# the repository root.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

SEASON_EXPORTS = {
    "Season 1": PROJECT_ROOT
    / "data/raw/vihiga_tlv_characterization_s1_12122024.xlsx",
    "Season 2": PROJECT_ROOT
    / "data/raw/vihiga_tlv_characterization_s2_12052025.xlsx",
    "Season 3": PROJECT_ROOT
    / "data/raw/vihiga_tlv_characterization_s3_24102025.xlsx",
}

XLSFORMS = {
    "Season 1": PROJECT_ROOT
    / "instruments/xlsforms/vihiga_tlv_characterization_s1_12122024.xlsx",
    "Season 2": PROJECT_ROOT
    / "instruments/xlsforms/vihiga_tlv_characterization_s2_12052025.xlsx",
    "Season 3": PROJECT_ROOT
    / "instruments/xlsforms/vihiga_tlv_characterization_s3_24102025.xlsx",
}

CHOICE_LISTS_DIR = PROJECT_ROOT / "instruments/choice-lists"
REFERENCE_XLSFORM_SEASON = "Season 3"

# Germination occurs before field transplanting. "entry" means one logical
# germination series per season × species × entry, regardless of the location
# and replicate recorded on the submission. Use "entry-location" only for a
# season confirmed to have separate germination batches for each location.
GERMINATION_SCOPE_BY_SEASON = {
    "Season 1": "entry",
    "Season 2": "entry",
    "Season 3": "entry",
}

AUDIT_JSON = PROJECT_ROOT / "data/interim/audit/audit_data.json"
AUDIT_WORKBOOK = (
    PROJECT_ROOT
    / "outputs/audits/tlv_completeness_integrity_audit_compatibility.xlsx"
)


def main() -> None:
    print("Running TLV completeness and integrity audit...")
    summary = generate_audit_data(
        season_exports=SEASON_EXPORTS,
        xlsforms=XLSFORMS,
        choice_lists_dir=CHOICE_LISTS_DIR,
        reference_xlsform_season=REFERENCE_XLSFORM_SEASON,
        audit_json=AUDIT_JSON,
        germination_scope_by_season=GERMINATION_SCOPE_BY_SEASON,
    )
    workbook_path = build_workbook(AUDIT_JSON, AUDIT_WORKBOOK)
    print(
        "Audit complete.\n"
        f"  Expected records: {summary['expected_records']:,}\n"
        f"  Observed records: {summary['observed_records']:,}\n"
        f"  Missing records:  {summary['missing_records']:,}\n"
        f"  Integrity flags:  {summary['integrity_flags']:,}\n"
        f"  Workbook: {workbook_path}"
    )


if __name__ == "__main__":
    main()
