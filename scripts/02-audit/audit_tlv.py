from __future__ import annotations

import json
import math
import os
import re
import tempfile
import warnings
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd


FILES: dict[str, Path] = {}
XLSFORMS: dict[str, Path] = {}
XLSFORM = Path()
SELECT_DIR = Path()
OUT = Path()
GERMINATION_SCOPE_BY_SEASON: dict[str, str] = {}

STAGE_ORDER = [
    "Germination",
    "Vegetative",
    "Inflorescence",
    "Fruit",
    "Seed",
    "Post Harvest",
]
SEASON_ORDER: list[str] = []


def configure_audit(
    *,
    season_exports: dict[str, str | Path],
    xlsforms: dict[str, str | Path],
    choice_lists_dir: str | Path,
    reference_xlsform_season: str,
    audit_json: str | Path,
    germination_scope_by_season: dict[str, str],
) -> None:
    """Configure and validate the paths supplied by run_audit.py."""
    global FILES, XLSFORMS, XLSFORM, SELECT_DIR, OUT, SEASON_ORDER
    global GERMINATION_SCOPE_BY_SEASON

    FILES = {season: Path(path) for season, path in season_exports.items()}
    XLSFORMS = {season: Path(path) for season, path in xlsforms.items()}
    SELECT_DIR = Path(choice_lists_dir)
    OUT = Path(audit_json)
    SEASON_ORDER = list(FILES)
    GERMINATION_SCOPE_BY_SEASON = dict(germination_scope_by_season)

    if set(FILES) != set(XLSFORMS):
        raise ValueError(
            "The season export names and XLSForm season names must match exactly."
        )
    if reference_xlsform_season not in XLSFORMS:
        raise ValueError(
            f"Reference XLSForm season {reference_xlsform_season!r} is not configured."
        )
    if set(GERMINATION_SCOPE_BY_SEASON) != set(FILES):
        raise ValueError(
            "The germination-scope seasons must match the configured exports."
        )
    invalid_scopes = {
        season: scope
        for season, scope in GERMINATION_SCOPE_BY_SEASON.items()
        if scope not in {"entry", "entry-location"}
    }
    if invalid_scopes:
        raise ValueError(
            "Germination scope must be 'entry' or 'entry-location': "
            f"{invalid_scopes}"
        )
    XLSFORM = XLSFORMS[reference_xlsform_season]

    required_paths = {
        **{f"{season} export": path for season, path in FILES.items()},
        **{f"{season} XLSForm": path for season, path in XLSFORMS.items()},
        "choice-list directory": SELECT_DIR,
    }
    missing = [f"{label}: {path}" for label, path in required_paths.items() if not path.exists()]
    if missing:
        joined = "\n  ".join(missing)
        raise FileNotFoundError(
            "Audit inputs were not found. Check the paths at the top of "
            "scripts/02-audit/run_audit.py:\n  "
            + joined
        )


def read_excel_quietly(path: Path, **kwargs):
    """Read a workbook while suppressing only FormShare's missing-style warning."""
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message=r"Workbook contains no default style.*",
            category=UserWarning,
            module=r"openpyxl\.styles\.stylesheet",
        )
        return pd.read_excel(path, **kwargs)


def excel_sheet_names_quietly(path: Path) -> list[str]:
    """Return workbook sheet names without repeating harmless style warnings."""
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message=r"Workbook contains no default style.*",
            category=UserWarning,
            module=r"openpyxl\.styles\.stylesheet",
        )
        with pd.ExcelFile(path) as workbook:
            return list(workbook.sheet_names)


def write_json_safely(path: Path, payload: dict) -> None:
    """Write validated JSON without leaving a partial file after interruption."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_handle = tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        prefix=f".{path.stem}_",
        suffix=".json",
        dir=path.parent,
        delete=False,
    )
    temp_path = Path(temp_handle.name)
    try:
        with temp_handle:
            json.dump(payload, temp_handle, ensure_ascii=False)
        with temp_path.open("r", encoding="utf-8") as stream:
            json.load(stream)
        os.replace(temp_path, path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


def clean(v):
    if isinstance(v, (list, tuple)):
        return [clean(value) for value in v]
    if isinstance(v, dict):
        return {str(key): clean(value) for key, value in v.items()}
    if pd.isna(v):
        return None
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, np.generic):
        return v.item()
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def records(df: pd.DataFrame):
    return [{str(k): clean(v) for k, v in row.items()} for row in df.to_dict("records")]


def key_cols(df):
    return ["plot", "crop_species", "crop_variety", "crop_variety_rep", "stage"]


def add_flag(flags, *, season, survey_id, location, species, entry, replicate, stage,
             area, issue, severity, detail, action):
    flags.append(
        {
            "season": season,
            "survey_id": survey_id,
            "location": location,
            "species": species,
            "entry": entry,
            "replicate": clean(replicate),
            "stage": stage,
            "area": area,
            "issue": issue,
            "severity": severity,
            "detail": detail,
            "recommended_action": action,
        }
    )


def is_blank(v):
    return pd.isna(v) or (isinstance(v, str) and not v.strip())


def parse_date(v):
    if is_blank(v):
        return pd.NaT
    return pd.to_datetime(v, errors="coerce")


def contiguous_positions(series):
    vals = pd.to_numeric(series, errors="coerce").dropna().astype(int).tolist()
    if not vals:
        return False
    return sorted(vals) == list(range(1, len(vals) + 1))


def robust_outliers(df, value_col, species_col="species"):
    out = []
    for species, g in df.groupby(species_col, dropna=False):
        x = pd.to_numeric(g[value_col], errors="coerce")
        valid = x.dropna()
        if len(valid) < 20:
            continue
        med = float(valid.median())
        mad = float((valid - med).abs().median())
        q1, q3 = valid.quantile([0.25, 0.75])
        iqr = float(q3 - q1)
        if mad > 0:
            mask = (x - med).abs() > 8 * 1.4826 * mad
            method = "8 robust SD from species median"
        elif iqr > 0:
            mask = (x < q1 - 4 * iqr) | (x > q3 + 4 * iqr)
            method = "outside 4 IQR fences"
        else:
            continue
        for idx in g.index[mask.fillna(False)]:
            out.append((idx, med, method))
    return out


def main(
    *,
    season_exports: dict[str, str | Path],
    xlsforms: dict[str, str | Path],
    choice_lists_dir: str | Path,
    reference_xlsform_season: str,
    audit_json: str | Path,
    germination_scope_by_season: dict[str, str],
) -> dict:
    configure_audit(
        season_exports=season_exports,
        xlsforms=xlsforms,
        choice_lists_dir=choice_lists_dir,
        reference_xlsform_season=reference_xlsform_season,
        audit_json=audit_json,
        germination_scope_by_season=germination_scope_by_season,
    )
    varieties = pd.read_csv(SELECT_DIR / "crop_variety.csv")
    plots = pd.read_csv(SELECT_DIR / "plot.csv")
    reps = pd.read_csv(SELECT_DIR / "crop_variety_rep.csv")
    choices = read_excel_quietly(XLSFORM, sheet_name="choices").fillna("")
    survey = read_excel_quietly(XLSFORM, sheet_name="survey").fillna("")

    locations = plots["label"].astype(str).tolist()
    rep_values = reps["label"].astype(int).tolist()
    entry_rows = varieties[["label", "choice_filter"]].rename(
        columns={"label": "entry", "choice_filter": "species"}
    )

    stage_choice = choices.loc[choices["list_name"].eq("stage")].copy()
    filter_col = {
        "Amaranth": "amaranth_filter",
        "African Nightshade": "african_nightshade_filter",
        "Cowpea": "cowpea_filter",
        "Crotalaria": "crotalaria_filter",
        "Ethiopian kales": "ethiopian_kales_filter",
        "Jute mallow": "jute_mallow_filter",
        "Pumpkin": "pumpkin_filter",
        "Spider plant": "spiderplant_filter",
    }
    applicable = {}
    for species, col in filter_col.items():
        applicable[species] = stage_choice.loc[stage_choice[col].eq(species), "label"].tolist()

    expected_rows = []
    for season in SEASON_ORDER:
        germination_scope = GERMINATION_SCOPE_BY_SEASON[season]
        for _, er in entry_rows.iterrows():
            species = er["species"]
            entry = er["entry"]
            for stage in applicable[species]:
                if stage == "Germination":
                    germination_locations = (
                        locations if germination_scope == "entry-location" else [""]
                    )
                    for location in germination_locations:
                        expected_rows.append(
                            {
                                "season": season,
                                "location": location,
                                "species": species,
                                "entry": entry,
                                "replicate": "",
                                "stage": stage,
                                "audit_unit": (
                                    "Season × location × species × entry"
                                    if germination_scope == "entry-location"
                                    else "Season × species × entry"
                                ),
                            }
                        )
                    continue

                for location in locations:
                    for replicate in rep_values:
                        expected_rows.append(
                            {
                                "season": season,
                                "location": location,
                                "species": species,
                                "entry": entry,
                                "replicate": replicate,
                                "stage": stage,
                                "audit_unit": (
                                    "Season × location × species × entry × replicate"
                                ),
                            }
                        )

    expected = pd.DataFrame(expected_rows)

    def expected_stage_id(row) -> str:
        if row["stage"] == "Germination":
            parts = [row["season"], "Germination"]
            if row["location"]:
                parts.append(row["location"])
            parts.extend([row["species"], row["entry"]])
            return "|".join(parts)
        return (
            f"{row['season']}|{row['location']}|{row['species']}|{row['entry']}|"
            f"rep{row['replicate']}|{row['stage']}"
        )

    expected["season_stage_id"] = expected.apply(expected_stage_id, axis=1)

    books = {}
    observed_frames = []
    source_inventory = []
    schema_rows = []
    duplicate_rows = []
    flags = []

    for season, path in FILES.items():
        sheet_names = excel_sheet_names_quietly(path)
        # Preserve literal choice labels such as "None". Pandas' default NA
        # vocabulary otherwise converts that valid category to a missing value.
        books[season] = {
            sheet: read_excel_quietly(
                path,
                sheet_name=sheet,
                keep_default_na=False,
            )
            for sheet in sheet_names
        }
        mt = books[season]["maintable"].copy()
        mt["season"] = season
        observed_frames.append(mt)
        source_inventory.append(
            {
                "season": season,
                "file": path.name,
                "main_records": len(mt),
                "sheets": len(sheet_names),
                "submitted_min": clean(pd.to_datetime(mt["_submitted_date"], errors="coerce").min()),
                "submitted_max": clean(pd.to_datetime(mt["_submitted_date"], errors="coerce").max()),
                "xform_ids": ", ".join(sorted(mt["_xform_id_string"].dropna().astype(str).unique())),
            }
        )
        for sheet, df in books[season].items():
            schema_rows.append(
                {
                    "season": season,
                    "sheet": sheet,
                    "rows": len(df),
                    "columns": len(df.columns),
                    "column_names": ", ".join(map(str, df.columns)),
                }
            )
        dups = mt.loc[mt.duplicated(["survey_id"], keep=False)].copy()
        for _, r in dups.iterrows():
            duplicate_rows.append(
                {
                    "season": season,
                    "survey_id": r["survey_id"],
                    "location": r["plot"],
                    "species": r["crop_species"],
                    "entry": r["crop_variety"],
                    "replicate": clean(r["crop_variety_rep"]),
                    "stage": r["stage"],
                }
            )

    observed = pd.concat(observed_frames, ignore_index=True)
    observed_key = observed.rename(
        columns={
            "plot": "location",
            "crop_species": "species",
            "crop_variety": "entry",
            "crop_variety_rep": "replicate",
        }
    )
    observed_key["replicate"] = pd.to_numeric(
        observed_key["replicate"], errors="coerce"
    ).astype("Int64")

    post_observed = observed_key.loc[observed_key["stage"].ne("Germination")]
    post_counts = (
        post_observed.groupby(
            ["season", "location", "species", "entry", "replicate", "stage"],
            dropna=False,
        )
        .size()
        .rename("observed_count")
        .reset_index()
    )

    germination_counts = []
    germination_observed = observed_key.loc[observed_key["stage"].eq("Germination")]
    for season in SEASON_ORDER:
        season_rows = germination_observed.loc[
            germination_observed["season"].eq(season)
        ]
        scope = GERMINATION_SCOPE_BY_SEASON[season]
        group_columns = ["season", "species", "entry", "stage"]
        if scope == "entry-location":
            group_columns.insert(1, "location")
        counts = (
            season_rows.groupby(group_columns, dropna=False)
            .size()
            .rename("observed_count")
            .reset_index()
        )
        if scope == "entry":
            counts["location"] = ""
        counts["replicate"] = ""
        germination_counts.append(
            counts[
                [
                    "season",
                    "location",
                    "species",
                    "entry",
                    "replicate",
                    "stage",
                    "observed_count",
                ]
            ]
        )

    obs_counts = pd.concat([post_counts, *germination_counts], ignore_index=True)
    grid = expected.merge(
        obs_counts,
        on=["season", "location", "species", "entry", "replicate", "stage"],
        how="left",
    )
    grid["observed_count"] = grid["observed_count"].fillna(0).astype(int)
    grid["status"] = np.select(
        [
            grid["observed_count"].eq(0),
            grid["stage"].eq("Germination") | grid["observed_count"].eq(1),
        ],
        ["Missing", "Observed"],
        default="Duplicate",
    )
    grid["observed"] = grid["observed_count"].gt(0)
    grid["extra_submissions"] = (grid["observed_count"] - 1).clip(lower=0)
    grid["back_entry_priority"] = np.where(
        grid["status"].ne("Missing"),
        "",
        np.where(grid["stage"].eq("Germination"), "P2", "P1"),
    )
    grid["priority_reason"] = np.where(
        grid["status"].ne("Missing"),
        "",
        np.where(
            grid["stage"].eq("Germination"),
            "No germination series found for this location-specific species-entry unit",
            "Missing non-germination stage; closes a catalogue and cross-stage gap",
        ),
    )

    expected_keys = set(
        tuple(x)
        for x in expected[
            ["season", "location", "species", "entry", "replicate", "stage"]
        ].itertuples(index=False, name=None)
    )
    unexpected = []
    for _, r in observed_key.iterrows():
        if r["stage"] == "Germination":
            location = (
                r["location"]
                if GERMINATION_SCOPE_BY_SEASON[r["season"]] == "entry-location"
                else ""
            )
            k = (
                r["season"],
                location,
                r["species"],
                r["entry"],
                "",
                r["stage"],
            )
        else:
            k = (
                r["season"],
                r["location"],
                r["species"],
                r["entry"],
                int(r["replicate"]),
                r["stage"],
            )
        if k not in expected_keys:
            unexpected.append(
                {
                    "season": r["season"],
                    "survey_id": r["survey_id"],
                    "location": r["location"],
                    "species": r["species"],
                    "entry": r["entry"],
                    "replicate": clean(r["replicate"]),
                    "stage": r["stage"],
                    "issue": "Observed identifier is outside expected design grid",
                }
            )

    stage_summary = (
        grid.groupby(["season", "stage"], sort=False)
        .agg(
            expected=("status", "size"),
            observed=("observed", "sum"),
            missing=("status", lambda x: (x == "Missing").sum()),
            extra_submissions=("extra_submissions", "sum"),
        )
        .reset_index()
    )
    stage_summary["completion_rate"] = stage_summary["observed"] / stage_summary["expected"]
    stage_summary["season_order"] = stage_summary["season"].map(
        {x: i for i, x in enumerate(SEASON_ORDER)}
    )
    stage_summary["stage_order"] = stage_summary["stage"].map(
        {x: i for i, x in enumerate(STAGE_ORDER)}
    )
    stage_summary = stage_summary.sort_values(["season_order", "stage_order"]).drop(
        columns=["season_order", "stage_order"]
    )

    species_summary = (
        grid.groupby(["season", "species"], sort=False)
        .agg(
            expected=("status", "size"),
            observed=("observed", "sum"),
            missing=("status", lambda x: (x == "Missing").sum()),
        )
        .reset_index()
    )
    species_summary["completion_rate"] = (
        species_summary["observed"] / species_summary["expected"]
    )

    # One row per field experimental unit. Germination has a separate coverage
    # table because it is recorded before transplanting and is not a bed-level stage.
    field_expected = expected.loc[expected["stage"].ne("Germination")]
    base_units = field_expected[
        ["location", "species", "entry", "replicate"]
    ].drop_duplicates()
    matrix = base_units.copy()
    for season in SEASON_ORDER:
        for stage in [x for x in STAGE_ORDER if x != "Germination"]:
            col = f"{season.replace('Season ', 'S')}_{stage.replace(' ', '_')}"
            subset = grid.loc[
                grid["season"].eq(season) & grid["stage"].eq(stage),
                ["location", "species", "entry", "replicate", "status"],
            ]
            matrix = matrix.merge(
                subset.rename(columns={"status": col}),
                on=["location", "species", "entry", "replicate"],
                how="left",
            )
            matrix[col] = matrix[col].fillna("N/A")
    status_cols = [c for c in matrix.columns if c.startswith("S")]
    matrix["missing_stages"] = (matrix[status_cols] == "Missing").sum(axis=1)
    matrix["observed_stages"] = (matrix[status_cols] == "Observed").sum(axis=1)

    required_by_stage = {
        "Germination": {
            "*": ["sowing_date", "no_seeds_planted", "days_sow_first_gen", "days_sow_last_gen"]
        },
        "Vegetative": {
            "*": ["no_leaf_sample"],
            "African Nightshade": ["growth_habit", "spines", "leaf_blade_lobes", "leaf_blade_color"],
            "Amaranth": ["growth_habit", "branching_index", "leaf_shape"],
            "Cowpea": ["growth_habit", "stem_color", "leaf_color", "leaf_shape"],
            "Crotalaria": ["stem_color", "leaf_color", "leaf_shape"],
            "Ethiopian kales": ["growth_habit", "lodging", "leaf_color", "leaf_shape", "leaf_division"],
            "Jute mallow": ["stem_color", "leaf_color"],
            "Pumpkin": ["growth_habit", "stem_shape", "tendril", "leaf_color"],
            "Spider plant": ["stem_color", "plant_type", "leaf_color"],
        },
        "Inflorescence": {
            "*": ["date_first_flower", "date_50_flowering"],
            "Amaranth": ["inflorescence_stalk_sample", "stalk_color"],
            "Ethiopian kales": [
                "inflorescence_stalk_sample",
                "stalk_color",
                "flower_branching_habit",
            ],
            "Cowpea": ["flower_color"],
            "Crotalaria": ["flower_color"],
            "Pumpkin": ["flowering_time", "flower_color", "sex_type"],
            "Spider plant": ["flower_color"],
        },
        "Fruit": {
            "*": ["gps", "fruiting_date", "maturity_date"],
            "African Nightshade": [
                "first_harvest_date",
                "last_harvest_date",
                "fruit_lb_ratio",
                "fruit_curvature",
                "fruit_color",
                "fruit_color_dist",
                "fruit_color_phy_ripe",
                "fruit_flavor",
                "no_fruit_slq_sample",
                "no_plant_pod_frt_sample",
            ],
            "Cowpea": [
                "pod_color",
                "no_pod_sample",
                "no_peduncle_sample",
                "no_plant_pod_frt_sample",
            ],
            "Crotalaria": [
                "pod_color",
                "pod_shattering",
                "no_pod_sample",
                "no_plant_pod_frt_sample",
            ],
            "Ethiopian kales": [
                "silique_shattering",
                "silique_color",
                "no_fruit_slq_sample",
            ],
            "Jute mallow": ["fruit_shape", "fruit_color", "no_fruit_slq_sample"],
            "Pumpkin": [
                "first_harvest_date",
                "fruit_set",
                "fruit_shape",
                "fruit_surface",
                "no_plant_pod_frt_sample",
            ],
            "Spider plant": [
                "pod_shattering",
                "no_fruit_slq_sample",
                "no_pod_sample",
            ],
        },
        "Seed": {
            "Amaranth": ["seed_shattering", "no_plant_sample"],
            "African Nightshade": ["no_plant_sample"],
            "Cowpea": ["seed_shape", "eye_color"],
            "Crotalaria": ["no_pod_frt_slq_seed_sample"],
            "Ethiopian kales": ["no_plant_sample", "no_pod_frt_slq_seed_sample"],
            "Jute mallow": ["no_plant_sample"],
            "Pumpkin": [
                "fruit_rib_shape",
                "flesh_color",
                "flesh_moisture",
                "flesh_flavor",
                "flesh_texture",
                "no_pod_frt_slq_seed_sample",
            ],
            "Spider plant": ["no_plant_sample"],
        },
        "Post Harvest": {
            "*": ["seed_color", "seed_wt_1000"],
            "African Nightshade": ["seed_size"],
        },
    }

    # Main-stage required field completeness.
    for season, book in books.items():
        mt = book["maintable"]
        meta = mt.set_index("survey_id")
        for stage in STAGE_ORDER:
            sheet_name = stage.lower().replace(" ", "_")
            if sheet_name not in book:
                continue
            sdf = book[sheet_name]
            for _, r in sdf.iterrows():
                sid = r["survey_id"]
                if sid not in meta.index:
                    add_flag(
                        flags,
                        season=season,
                        survey_id=sid,
                        location=None,
                        species=None,
                        entry=None,
                        replicate=None,
                        stage=stage,
                        area="Linkage",
                        issue="Orphan stage row",
                        severity="High",
                        detail=f"{sheet_name} row has no matching maintable survey_id",
                        action="Verify identifier and reconnect the row to the correct main record.",
                    )
                    continue
                m = meta.loc[sid]
                species = m["crop_species"]
                fields = required_by_stage.get(stage, {}).get("*", []) + required_by_stage.get(
                    stage, {}
                ).get(species, [])
                # Season 1 legitimately used an earlier form structure.
                # Apply its own relevance and input types rather than treating
                # later-season repeat fields as missing.
                if season == "Season 1" and stage == "Inflorescence":
                    if species == "Pumpkin":
                        fields = [x for x in fields if x != "date_50_flowering"]
                    if species in {"Amaranth", "Ethiopian kales"}:
                        fields = [
                            "stalk_length" if x == "inflorescence_stalk_sample" else x
                            for x in fields
                        ]
                if season == "Season 1" and stage == "Fruit":
                    if species == "Pumpkin":
                        fields = [
                            x for x in fields if x != "no_plant_pod_frt_sample"
                        ] + ["no_of_laterals", "main_vine_length"]
                    if species == "Spider plant":
                        fields = [x for x in fields if x != "no_pod_sample"]
                for field in fields:
                    if field not in sdf.columns:
                        add_flag(
                            flags,
                            season=season,
                            survey_id=sid,
                            location=m["plot"],
                            species=species,
                            entry=m["crop_variety"],
                            replicate=m["crop_variety_rep"],
                            stage=stage,
                            area="Schema",
                            issue="Required field absent from season export schema",
                            severity="High",
                            detail=f"Expected field '{field}' is not present in sheet '{sheet_name}'.",
                            action="Confirm the form version/export structure and recover the field from the original submission or paper record.",
                        )
                    elif is_blank(r[field]):
                        add_flag(
                            flags,
                            season=season,
                            survey_id=sid,
                            location=m["plot"],
                            species=species,
                            entry=m["crop_variety"],
                            replicate=m["crop_variety_rep"],
                            stage=stage,
                            area="Required field",
                            issue="Applicable required measurement is blank",
                            severity="High",
                            detail=f"'{field}' is required by the XLSForm relevance logic for {species}.",
                            action="Check the paper record and back-enter the missing value; do not infer it.",
                        )

    repeat_specs = [
        {
            "name": "germination_details",
            "parent": "germination",
            "declared": "days_sow_last_gen",
            "position": "day_position",
            "measures": ["no_germinated"],
            "species": None,
        },
        {
            "name": "leaf_details",
            "parent": "vegetative",
            "declared": "no_leaf_sample",
            "position": "leaf_position",
            "measures": ["leaf_sample_length", "leaf_sample_width"],
            "species": None,
        },
        {
            "name": "stalk_details",
            "parent": "inflorescence",
            "declared": "inflorescence_stalk_sample",
            "position": "stalk_position",
            "measures": ["sample_stalk_length"],
            "species": {"Amaranth", "Ethiopian kales"},
        },
        {
            "name": "fruit_slq_details",
            "parent": "fruit",
            "declared": "no_fruit_slq_sample",
            "position": "fruit_slq_position",
            "measures": ["fruit_slq_sample_length"],
            "species": {"African Nightshade", "Ethiopian kales", "Jute mallow", "Spider plant"},
        },
        {
            "name": "pod_details",
            "parent": "fruit",
            "declared": "no_pod_sample",
            "position": "pod_position",
            "measures": ["pod_sample_length", "pod_sample_width"],
            "species": {"Cowpea", "Crotalaria", "Spider plant"},
        },
        {
            "name": "peduncle_details",
            "parent": "fruit",
            "declared": "no_peduncle_sample",
            "position": "peduncle_position",
            "measures": ["peduncle_sample_pods"],
            "species": {"Cowpea"},
        },
        {
            "name": "plant_pod_frt_details",
            "parent": "fruit",
            "declared": "no_plant_pod_frt_sample",
            "position": "plant_pod_frt_position",
            "measures": [],
            "species": {"African Nightshade", "Cowpea", "Crotalaria", "Pumpkin"},
        },
        {
            "name": "plant_details",
            "parent": "seed",
            "declared": "no_plant_sample",
            "position": "plant_position",
            "measures": ["plant_sample_height"],
            "species": {
                "Amaranth",
                "African Nightshade",
                "Ethiopian kales",
                "Jute mallow",
                "Spider plant",
            },
        },
        {
            "name": "pod_frt_slq_seed_details",
            "parent": "seed",
            "declared": "no_pod_frt_slq_seed_sample",
            "position": "pod_frt_slq_seed_position",
            "measures": ["pod_frt_slq_sample_seeds"],
            "species": {"Crotalaria", "Ethiopian kales", "Pumpkin"},
        },
    ]
    repeat_audit = []
    for season, book in books.items():
        mt = book["maintable"].set_index("survey_id")
        for spec in repeat_specs:
            if spec["parent"] not in book:
                continue
            parent = book[spec["parent"]]
            if season == "Season 1" and spec["name"] == "stalk_details":
                repeat_audit.append(
                    {
                        "season": season,
                        "repeat_table": spec["name"],
                        "survey_id": "",
                        "location": "",
                        "species": "Amaranth; Ethiopian kales",
                        "entry": "",
                        "replicate": "",
                        "stage": "Inflorescence",
                        "declared_n": None,
                        "observed_n": None,
                        "count_status": "Not applicable: direct aggregate in Season 1",
                        "position_status": "Not applicable",
                        "blank_measurements": None,
                        "missing_columns": "",
                        "overall_status": "Valid form-version difference",
                    }
                )
                continue
            if spec["declared"] not in parent.columns:
                # Schema-level record, once per affected season/repeat.
                repeat_audit.append(
                    {
                        "season": season,
                        "repeat_table": spec["name"],
                        "survey_id": "",
                        "location": "",
                        "species": "",
                        "entry": "",
                        "replicate": "",
                        "stage": spec["parent"].replace("_", " ").title(),
                        "declared_n": None,
                        "observed_n": None,
                        "count_status": "Not auditable: declared count field absent",
                        "position_status": "Not auditable",
                        "blank_measurements": None,
                        "overall_status": "Schema issue",
                    }
                )
                continue
            child = book.get(spec["name"], pd.DataFrame(columns=["survey_id"]))
            for _, pr in parent.iterrows():
                sid = pr["survey_id"]
                if sid not in mt.index:
                    continue
                m = mt.loc[sid]
                species = m["crop_species"]
                if spec["species"] is not None and species not in spec["species"]:
                    continue
                if (
                    season == "Season 1"
                    and spec["name"] == "plant_pod_frt_details"
                    and species == "Pumpkin"
                ):
                    continue
                if (
                    season == "Season 1"
                    and spec["name"] == "pod_details"
                    and species == "Spider plant"
                ):
                    continue
                declared = pd.to_numeric(pd.Series([pr[spec["declared"]]]), errors="coerce").iloc[0]
                cg = child.loc[child["survey_id"].eq(sid)] if "survey_id" in child else child.iloc[0:0]
                observed_n = len(cg)
                count_status = (
                    "Match"
                    if pd.notna(declared) and int(declared) == observed_n
                    else "Mismatch"
                )
                pos_status = (
                    "Contiguous"
                    if observed_n and spec["position"] in cg and contiguous_positions(cg[spec["position"]])
                    else ("No rows" if observed_n == 0 else "Non-contiguous")
                )
                measures = list(spec["measures"])
                if spec["name"] == "plant_pod_frt_details":
                    measures = (
                        ["plant_sample_no_of_laterals", "plant_sample_main_vine_length"]
                        if species == "Pumpkin"
                        else ["plant_sample_pod_frts"]
                    )
                if spec["name"] == "fruit_slq_details":
                    if species in {"African Nightshade", "Ethiopian kales"}:
                        measures.append("fruit_slq_sample_width")
                    if species in {"African Nightshade", "Jute mallow"}:
                        measures.append("fruit_sample_weight")
                blank_measurements = 0
                missing_cols = []
                for c in measures:
                    if c not in cg.columns:
                        missing_cols.append(c)
                    else:
                        blank_measurements += int(cg[c].isna().sum())
                overall = "Pass"
                if count_status != "Match" or pos_status not in {"Contiguous"} or blank_measurements or missing_cols:
                    overall = "Review"
                repeat_audit.append(
                    {
                        "season": season,
                        "repeat_table": spec["name"],
                        "survey_id": sid,
                        "location": m["plot"],
                        "species": species,
                        "entry": m["crop_variety"],
                        "replicate": clean(m["crop_variety_rep"]),
                        "stage": m["stage"],
                        "declared_n": clean(declared),
                        "observed_n": observed_n,
                        "count_status": count_status,
                        "position_status": pos_status,
                        "blank_measurements": blank_measurements,
                        "missing_columns": ", ".join(missing_cols),
                        "overall_status": overall,
                    }
                )
                if overall == "Review":
                    add_flag(
                        flags,
                        season=season,
                        survey_id=sid,
                        location=m["plot"],
                        species=species,
                        entry=m["crop_variety"],
                        replicate=m["crop_variety_rep"],
                        stage=m["stage"],
                        area=f"Repeat: {spec['name']}",
                        issue="Repeat-table count, position, or measurement inconsistency",
                        severity="High" if count_status != "Match" or blank_measurements else "Medium",
                        detail=(
                            f"Declared={clean(declared)}, observed={observed_n}, "
                            f"positions={pos_status}, blank measurements={blank_measurements}, "
                            f"missing columns={', '.join(missing_cols) or 'none'}."
                        ),
                        action="Compare the raw repeat rows with the paper form and correct only from source records.",
                    )

        # Nested seed details.
        outer_name = "pod_frt_slq_seed_details"
        if outer_name in book:
            outer = book[outer_name]
            nested = book.get("seeds_details")
            if season == "Season 1":
                repeat_audit.append(
                    {
                        "season": season,
                        "repeat_table": "seeds_details",
                        "survey_id": "",
                        "location": "",
                        "species": "Pumpkin",
                        "entry": "",
                        "replicate": "",
                        "stage": "Seed",
                        "declared_n": None,
                        "observed_n": None,
                        "count_status": "Not applicable: one seed-dimension value per sampled fruit in Season 1",
                        "position_status": "Not applicable",
                        "blank_measurements": None,
                        "overall_status": "Valid form-version difference",
                    }
                )
            elif "no_seeds_to_sample" not in outer.columns or nested is None:
                repeat_audit.append(
                    {
                        "season": season,
                        "repeat_table": "seeds_details",
                        "survey_id": "",
                        "location": "",
                        "species": "Pumpkin",
                        "entry": "",
                        "replicate": "",
                        "stage": "Seed",
                        "declared_n": None,
                        "observed_n": None,
                        "count_status": "Not auditable: legacy schema or nested table absent",
                        "position_status": "Not auditable",
                        "blank_measurements": None,
                        "overall_status": "Schema issue",
                    }
                )
            else:
                for _, orow in outer.iterrows():
                    sid = orow["survey_id"]
                    if sid not in mt.index or mt.loc[sid, "crop_species"] != "Pumpkin":
                        continue
                    outer_id = orow["pod_frt_slq_seed_details_rowid"]
                    declared = pd.to_numeric(pd.Series([orow["no_seeds_to_sample"]]), errors="coerce").iloc[0]
                    ng = nested.loc[
                        nested["pod_frt_slq_seed_details_rowid"].eq(outer_id)
                        & nested["survey_id"].eq(sid)
                    ]
                    count_status = (
                        "Match"
                        if pd.notna(declared) and int(declared) == len(ng)
                        else "Mismatch"
                    )
                    pos_status = (
                        "Contiguous"
                        if len(ng) and contiguous_positions(ng["seed_position"])
                        else ("No rows" if len(ng) == 0 else "Non-contiguous")
                    )
                    blanks = int(
                        ng[["sample_seed_length_mm", "sample_seed_width_mm"]].isna().sum().sum()
                    ) if len(ng) else 0
                    status = "Pass" if count_status == "Match" and pos_status == "Contiguous" and not blanks else "Review"
                    m = mt.loc[sid]
                    repeat_audit.append(
                        {
                            "season": season,
                            "repeat_table": "seeds_details",
                            "survey_id": sid,
                            "location": m["plot"],
                            "species": m["crop_species"],
                            "entry": m["crop_variety"],
                            "replicate": clean(m["crop_variety_rep"]),
                            "stage": m["stage"],
                            "declared_n": clean(declared),
                            "observed_n": len(ng),
                            "count_status": count_status,
                            "position_status": pos_status,
                            "blank_measurements": blanks,
                            "outer_repeat_id": clean(outer_id),
                            "overall_status": status,
                        }
                    )
                    if status == "Review":
                        add_flag(
                            flags,
                            season=season,
                            survey_id=sid,
                            location=m["plot"],
                            species=m["crop_species"],
                            entry=m["crop_variety"],
                            replicate=m["crop_variety_rep"],
                            stage=m["stage"],
                            area="Repeat: seeds_details",
                            issue="Nested pumpkin seed-repeat inconsistency",
                            severity="High",
                            detail=f"Outer sample {outer_id}: declared={clean(declared)}, observed={len(ng)}, positions={pos_status}, blanks={blanks}.",
                            action="Recover the individual seed measurements from the paper record.",
                        )

    repeat_audit_df = pd.DataFrame(repeat_audit)

    # Recompute form-calculated means from raw repeats and compare with exported values.
    calc_specs = [
        ("vegetative", "leaf_details", "no_leaf_sample", "leaf_sample_length", "leaf_length_cm"),
        ("vegetative", "leaf_details", "no_leaf_sample", "leaf_sample_width", "leaf_width_cm"),
        ("inflorescence", "stalk_details", "inflorescence_stalk_sample", "sample_stalk_length", "stalk_length"),
        ("fruit", "fruit_slq_details", "no_fruit_slq_sample", "fruit_slq_sample_length", "fruit_slq_length_cm"),
        ("fruit", "fruit_slq_details", "no_fruit_slq_sample", "fruit_slq_sample_width", "fruit_slq_width_cm"),
        ("fruit", "fruit_slq_details", "no_fruit_slq_sample", "fruit_sample_weight", "fruit_slq_weight_g"),
        ("fruit", "pod_details", "no_pod_sample", "pod_sample_length", "pod_length_cm"),
        ("fruit", "pod_details", "no_pod_sample", "pod_sample_width", "pod_width_mm"),
        ("fruit", "peduncle_details", "no_peduncle_sample", "peduncle_sample_pods", "peduncle_pods"),
        ("fruit", "plant_pod_frt_details", "no_plant_pod_frt_sample", "plant_sample_pod_frts", "plant_pod_frts"),
        ("fruit", "plant_pod_frt_details", "no_plant_pod_frt_sample", "plant_sample_no_of_laterals", "no_of_laterals"),
        ("fruit", "plant_pod_frt_details", "no_plant_pod_frt_sample", "plant_sample_main_vine_length", "main_vine_length"),
        ("seed", "plant_details", "no_plant_sample", "plant_sample_height", "plant_height_cm"),
        ("seed", "plant_details", "no_plant_sample", "plant_sample_width", "plant_width_cm"),
        ("seed", "plant_details", "no_plant_sample", "plant_sample_branching", "plant_branching_cm"),
        ("seed", "pod_frt_slq_seed_details", "no_pod_frt_slq_seed_sample", "fruit_sample_length", "fruit_length_cm"),
        ("seed", "pod_frt_slq_seed_details", "no_pod_frt_slq_seed_sample", "fruit_sample_width", "fruit_width_cm"),
        ("seed", "pod_frt_slq_seed_details", "no_pod_frt_slq_seed_sample", "frt_sample_weight_g", "fruit_weight_g"),
        ("seed", "pod_frt_slq_seed_details", "no_pod_frt_slq_seed_sample", "pod_frt_slq_sample_seeds", "pod_frt_slq_seeds"),
    ]
    calculation_audit = []
    for season, book in books.items():
        mt = book["maintable"].set_index("survey_id")
        for parent_name, child_name, declared_col, raw_col, calc_col in calc_specs:
            if parent_name not in book or child_name not in book:
                continue
            parent = book[parent_name]
            child = book[child_name]
            if (
                declared_col not in parent.columns
                or calc_col not in parent.columns
                or raw_col not in child.columns
            ):
                continue
            for _, pr in parent.iterrows():
                sid = pr["survey_id"]
                if sid not in mt.index:
                    continue
                declared = pd.to_numeric(
                    pd.Series([pr[declared_col]]), errors="coerce"
                ).iloc[0]
                exported = pd.to_numeric(
                    pd.Series([pr[calc_col]]), errors="coerce"
                ).iloc[0]
                raw = pd.to_numeric(
                    child.loc[child["survey_id"].eq(sid), raw_col], errors="coerce"
                )
                if pd.isna(declared) or declared <= 0 or raw.notna().sum() == 0:
                    continue
                recomputed = round(float(raw.fillna(0).sum() / declared), 2)
                difference = (
                    abs(float(exported) - recomputed) if pd.notna(exported) else np.nan
                )
                denominator_conflict = int(declared) != int(len(raw))
                if pd.isna(exported) or difference > 0.011:
                    status = "Formula mismatch"
                elif denominator_conflict:
                    status = "Formula matches, denominator conflict"
                else:
                    status = "Match"
                m = mt.loc[sid]
                calculation_audit.append(
                    {
                        "season": season,
                        "survey_id": sid,
                        "location": m["plot"],
                        "species": m["crop_species"],
                        "entry": m["crop_variety"],
                        "replicate": clean(m["crop_variety_rep"]),
                        "stage": m["stage"],
                        "calculated_variable": calc_col,
                        "raw_variable": raw_col,
                        "declared_denominator": clean(declared),
                        "raw_rows": int(len(raw)),
                        "nonmissing_raw_values": int(raw.notna().sum()),
                        "repeat_count_matches_denominator": not denominator_conflict,
                        "exported_value": clean(exported),
                        "recomputed_value": recomputed,
                        "absolute_difference": clean(difference),
                        "status": status,
                    }
                )
                # Keep derived-value mismatches in Calculation_Checks. They are
                # cleaning actions, not separate source-confirmation flags.
                # Repeat-count conflicts and suspicious raw measurements are
                # independently surfaced in Repeat_Audit and Outlier_Candidates.

    # Pumpkin seed dimensions use two legitimate form structures:
    # Season 1 records one dimension value per sampled fruit, while Seasons 2
    # and 3 nest individual seed measurements within each sampled fruit.
    for season, book in books.items():
        if "seed" not in book or "pod_frt_slq_seed_details" not in book:
            continue
        mt = book["maintable"].set_index("survey_id")
        parent = book["seed"]
        outer = book["pod_frt_slq_seed_details"]
        nested = book.get("seeds_details")
        for _, pr in parent.iterrows():
            sid = pr["survey_id"]
            if sid not in mt.index or mt.loc[sid, "crop_species"] != "Pumpkin":
                continue
            og = outer.loc[outer["survey_id"].eq(sid)]
            if season == "Season 1":
                denominator = pd.to_numeric(
                    pd.Series([pr.get("no_pod_frt_slq_seed_sample", "")]),
                    errors="coerce",
                ).iloc[0]
                pairs = [
                    ("frt_sample_seed_length_mm", "frt_seed_length_mm"),
                    ("frt_sample_seed_width_mm", "frt_seed_width_mm"),
                ]
                source = og
                basis = "one value per sampled fruit"
            else:
                if nested is None or "no_seeds_to_sample" not in og.columns:
                    continue
                denominator = pd.to_numeric(
                    og["no_seeds_to_sample"], errors="coerce"
                ).sum(min_count=1)
                source = nested.loc[nested["survey_id"].eq(sid)]
                pairs = [
                    ("sample_seed_length_mm", "frt_seed_length_mm"),
                    ("sample_seed_width_mm", "frt_seed_width_mm"),
                ]
                basis = "individual seeds nested within sampled fruits"
            for raw_col, calc_col in pairs:
                if raw_col not in source.columns or calc_col not in pr:
                    continue
                raw = pd.to_numeric(source[raw_col], errors="coerce")
                exported = pd.to_numeric(
                    pd.Series([pr[calc_col]]), errors="coerce"
                ).iloc[0]
                if pd.isna(denominator) or denominator <= 0 or raw.notna().sum() == 0:
                    continue
                recomputed = round(float(raw.fillna(0).sum() / denominator), 2)
                difference = (
                    abs(float(exported) - recomputed) if pd.notna(exported) else np.nan
                )
                denominator_conflict = int(denominator) != int(len(raw))
                if pd.isna(exported) or difference > 0.011:
                    status = "Formula mismatch"
                elif denominator_conflict:
                    status = "Formula matches, denominator conflict"
                else:
                    status = "Match"
                m = mt.loc[sid]
                calculation_audit.append(
                    {
                        "season": season,
                        "survey_id": sid,
                        "location": m["plot"],
                        "species": m["crop_species"],
                        "entry": m["crop_variety"],
                        "replicate": clean(m["crop_variety_rep"]),
                        "stage": m["stage"],
                        "calculated_variable": calc_col,
                        "raw_variable": raw_col,
                        "declared_denominator": clean(denominator),
                        "raw_rows": int(len(raw)),
                        "nonmissing_raw_values": int(raw.notna().sum()),
                        "repeat_count_matches_denominator": not denominator_conflict,
                        "exported_value": clean(exported),
                        "recomputed_value": recomputed,
                        "absolute_difference": clean(difference),
                        "status": status,
                        "calculation_basis": basis,
                    }
                )
                # As above, form-stored pumpkin means are retained for
                # traceability and recomputed during cleaning from the correct
                # season-specific raw sampling hierarchy.
    calculation_audit_df = pd.DataFrame(calculation_audit)

    # Germination pattern diagnosis.
    germ_rows = []
    for season, book in books.items():
        if "germination" not in book:
            continue
        mt = book["maintable"].set_index("survey_id")
        parent = book["germination"]
        details = book.get("germination_details", pd.DataFrame(columns=["survey_id"]))
        for _, r in parent.iterrows():
            sid = r["survey_id"]
            if sid not in mt.index:
                continue
            m = mt.loc[sid]
            g = details.loc[details["survey_id"].eq(sid)].copy()
            if "day_position" in g:
                g = g.sort_values("day_position")
            vals = pd.to_numeric(g.get("no_germinated", pd.Series(dtype=float)), errors="coerce").dropna().tolist()
            planted = pd.to_numeric(pd.Series([r["no_seeds_planted"]]), errors="coerce").iloc[0]
            days_first = pd.to_numeric(pd.Series([r["days_sow_first_gen"]]), errors="coerce").iloc[0]
            days_last = pd.to_numeric(pd.Series([r["days_sow_last_gen"]]), errors="coerce").iloc[0]
            exported_pct = pd.to_numeric(pd.Series([r["germination_perc"]]), errors="coerce").iloc[0]
            diffs = np.diff(vals) if len(vals) > 1 else np.array([])
            max_v = max(vals) if vals else np.nan
            sum_v = sum(vals) if vals else np.nan
            final_v = vals[-1] if vals else np.nan
            if not vals:
                classification = "No daily values"
                dynamics = "Unusable"
            elif len(vals) == 1:
                classification = "Single-day series"
                dynamics = "Endpoint only"
            elif all(v == 0 for v in vals):
                classification = "All-zero series"
                dynamics = "Endpoint only; verify"
            elif len(set(vals)) == 1:
                classification = "Constant repeated total"
                dynamics = "Endpoint usable; dynamics unusable"
            elif np.all(diffs >= 0) and final_v == max_v:
                classification = "Cumulative non-decreasing"
                dynamics = "Full curve potentially usable"
            elif np.any(diffs < 0) and pd.notna(planted) and sum_v <= planted:
                classification = "Daily increments plausible"
                dynamics = "Full curve usable only as incremental counts"
            else:
                classification = "Mixed/inconsistent pattern"
                dynamics = "Endpoint only pending source verification"
            calc_pct = max_v / planted * 100 if vals and pd.notna(planted) and planted > 0 else np.nan
            germ_rows.append(
                {
                    "season": season,
                    "survey_id": sid,
                    "location": m["plot"],
                    "species": m["crop_species"],
                    "entry": m["crop_variety"],
                    "replicate": clean(m["crop_variety_rep"]),
                    "sowing_date": clean(parse_date(r["sowing_date"])),
                    "seeds_planted": clean(planted),
                    "days_to_first": clean(days_first),
                    "days_to_last": clean(days_last),
                    "repeat_rows": len(g),
                    "first_value": clean(vals[0]) if vals else None,
                    "final_value": clean(final_v),
                    "max_value": clean(max_v),
                    "sum_values": clean(sum_v),
                    "daily_values": [clean(value) for value in vals],
                    "exported_pct": clean(exported_pct),
                    "recomputed_max_pct": clean(calc_pct),
                    "pattern": classification,
                    "curve_usability": dynamics,
                    "day_count_match": bool(pd.notna(days_last) and int(days_last) == len(g)),
                    "first_le_last": bool(
                        pd.notna(days_first) and pd.notna(days_last) and days_first <= days_last
                    ),
                    "max_le_planted": bool(
                        pd.notna(max_v) and pd.notna(planted) and max_v <= planted
                    ),
                }
            )
            if classification in {"Mixed/inconsistent pattern", "All-zero series"}:
                add_flag(
                    flags,
                    season=season,
                    survey_id=sid,
                    location=m["plot"],
                    species=m["crop_species"],
                    entry=m["crop_variety"],
                    replicate=m["crop_variety_rep"],
                    stage="Germination",
                    area="Germination",
                    issue="Germination sequence requires source verification",
                    severity="High",
                    detail=f"Pattern={classification}; daily values={vals}.",
                    action="Confirm whether the paper record contains cumulative totals or daily increments and correct the digital sequence accordingly.",
                )
            elif classification == "Daily increments plausible":
                add_flag(
                    flags,
                    season=season,
                    survey_id=sid,
                    location=m["plot"],
                    species=m["crop_species"],
                    entry=m["crop_variety"],
                    replicate=m["crop_variety_rep"],
                    stage="Germination",
                    area="Germination",
                    issue="Pattern suggests daily increments rather than intended cumulative totals",
                    severity="Medium",
                    detail=f"Sequence decreases, but sum={clean(sum_v)} does not exceed planted={clean(planted)}.",
                    action="Verify against the paper record before deciding whether to convert increments to cumulative totals.",
                )
            if not (pd.notna(days_last) and int(days_last) == len(g)):
                add_flag(
                    flags,
                    season=season,
                    survey_id=sid,
                    location=m["plot"],
                    species=m["crop_species"],
                    entry=m["crop_variety"],
                    replicate=m["crop_variety_rep"],
                    stage="Germination",
                    area="Germination",
                    issue="Daily repeat count does not equal days to last germination",
                    severity="High",
                    detail=f"days_sow_last_gen={clean(days_last)}; observed repeat rows={len(g)}.",
                    action="Recover the missing/excess daily row(s) from the paper record.",
                )
            if pd.notna(calc_pct) and (
                pd.isna(exported_pct) or abs(float(exported_pct) - float(calc_pct)) > 0.01
            ):
                add_flag(
                    flags,
                    season=season,
                    survey_id=sid,
                    location=m["plot"],
                    species=m["crop_species"],
                    entry=m["crop_variety"],
                    replicate=m["crop_variety_rep"],
                    stage="Germination",
                    area="Calculated fields",
                    issue="Exported germination percentage does not match max cumulative count",
                    severity="High",
                    detail=f"Exported={clean(exported_pct)}; recomputed={clean(calc_pct)}.",
                    action="Use the raw cumulative sequence and number planted to recompute the percentage after source verification.",
                )

    germ_df = pd.DataFrame(germ_rows)
    germ_summary = (
        germ_df.groupby(["season", "pattern"], dropna=False)
        .size()
        .rename("records")
        .reset_index()
        if len(germ_df)
        else pd.DataFrame(columns=["season", "pattern", "records"])
    )

    def germination_signature(row) -> tuple:
        return (
            str(row.get("sowing_date")),
            str(row.get("seeds_planted")),
            str(row.get("days_to_first")),
            str(row.get("days_to_last")),
            tuple(row.get("daily_values") or []),
            str(row.get("exported_pct")),
        )

    germination_coverage = []
    conflicting_germination_units = []
    expected_germination = expected.loc[expected["stage"].eq("Germination")]
    for _, expected_row in expected_germination.iterrows():
        matches = germ_df.loc[
            germ_df["season"].eq(expected_row["season"])
            & germ_df["species"].eq(expected_row["species"])
            & germ_df["entry"].eq(expected_row["entry"])
        ].copy()
        if expected_row["location"]:
            matches = matches.loc[matches["location"].eq(expected_row["location"])]

        submissions = len(matches)
        if submissions == 0:
            duplicate_status = "No submission"
            action = "Locate or enter one germination series for this logical unit."
        elif submissions == 1:
            duplicate_status = "Single submission"
            action = "No duplicate action required."
        else:
            signatures = {
                germination_signature(row)
                for row in matches.to_dict("records")
            }
            if len(signatures) == 1:
                duplicate_status = "Exact logical duplicates"
                action = (
                    "Retain one canonical record in the analysis dataset and document "
                    "the excluded duplicate survey IDs."
                )
            else:
                duplicate_status = "Conflicting distinct series"
                action = (
                    "Do not collapse automatically. Confirm whether these represent "
                    "separate germination batches or identify the canonical series."
                )
                conflicting_germination_units.append(expected_row.to_dict())

        germination_coverage.append(
            {
                "germination_unit_id": expected_row["season_stage_id"],
                "season": expected_row["season"],
                "location_scope": expected_row["location"],
                "species": expected_row["species"],
                "entry": expected_row["entry"],
                "audit_unit": expected_row["audit_unit"],
                "coverage_status": "Observed" if submissions else "Missing",
                "submission_count": submissions,
                "extra_submissions": max(submissions - 1, 0),
                "duplicate_status": duplicate_status,
                "survey_ids": "; ".join(matches["survey_id"].astype(str)),
                "recorded_locations": "; ".join(
                    sorted(set(matches["location"].astype(str)))
                ),
                "recorded_replicates": "; ".join(
                    sorted(set(matches["replicate"].astype(str)))
                ),
                "sowing_dates": "; ".join(
                    sorted(set(matches["sowing_date"].astype(str)))
                ),
                "recommended_action": action,
            }
        )

    if conflicting_germination_units:
        conflict_counts = Counter(
            row["season"] for row in conflicting_germination_units
        )
        detail = "; ".join(
            f"{season}: {count}" for season, count in conflict_counts.items()
        )
        add_flag(
            flags,
            season="; ".join(conflict_counts),
            survey_id="",
            location="",
            species="Multiple",
            entry="",
            replicate=None,
            stage="Germination",
            area="Germination unit",
            issue="Multiple distinct germination series occur within the configured logical unit",
            severity="High",
            detail=f"Conflicting season-entry units: {detail}.",
            action=(
                "Confirm the season-specific germination batch structure before "
                "selecting or aggregating a series."
            ),
        )

    # Chronology at seasonal experimental-unit level.
    date_rows = {}
    for season, book in books.items():
        mt = book["maintable"].set_index("survey_id")
        for stage_sheet, fields in {
            "germination": ["sowing_date"],
            "inflorescence": ["date_first_flower", "date_50_flowering"],
            "fruit": [
                "fruiting_date",
                "maturity_date",
                "first_harvest_date",
                "last_harvest_date",
            ],
        }.items():
            if stage_sheet not in book:
                continue
            for _, r in book[stage_sheet].iterrows():
                sid = r["survey_id"]
                if sid not in mt.index:
                    continue
                m = mt.loc[sid]
                uid = (
                    season,
                    m["plot"],
                    m["crop_species"],
                    m["crop_variety"],
                    int(m["crop_variety_rep"]),
                )
                date_rows.setdefault(
                    uid,
                    {
                        "season": season,
                        "location": m["plot"],
                        "species": m["crop_species"],
                        "entry": m["crop_variety"],
                        "replicate": int(m["crop_variety_rep"]),
                    },
                )
                for field in fields:
                    if field in r:
                        date_rows[uid][field] = parse_date(r[field])
    chronology = []
    comparisons = [
        ("sowing_date", "date_first_flower"),
        ("sowing_date", "date_50_flowering"),
        ("sowing_date", "fruiting_date"),
        ("sowing_date", "maturity_date"),
        ("sowing_date", "first_harvest_date"),
        ("sowing_date", "last_harvest_date"),
        ("date_first_flower", "date_50_flowering"),
        ("date_50_flowering", "fruiting_date"),
        ("fruiting_date", "maturity_date"),
        ("first_harvest_date", "last_harvest_date"),
    ]
    for row in date_rows.values():
        violations = []
        for a, b in comparisons:
            av, bv = row.get(a, pd.NaT), row.get(b, pd.NaT)
            if pd.notna(av) and pd.notna(bv) and av > bv:
                violations.append(f"{a} ({av.date()}) after {b} ({bv.date()})")
        out = {k: clean(v) for k, v in row.items()}
        out["chronology_status"] = "Review" if violations else "Pass"
        out["violations"] = "; ".join(violations)
        chronology.append(out)
        if violations:
            add_flag(
                flags,
                season=row["season"],
                survey_id="",
                location=row["location"],
                species=row["species"],
                entry=row["entry"],
                replicate=row["replicate"],
                stage="Cross-stage",
                area="Chronology",
                issue="Developmental dates are not in expected order",
                severity="High",
                detail="; ".join(violations),
                action="Check the dates against the paper records and correct transcription errors only.",
            )
    chronology_df = pd.DataFrame(chronology)

    # Schema comparison across seasons.
    schema_df = pd.DataFrame(schema_rows)
    all_sheet_names = sorted(set(schema_df["sheet"]))
    schema_comparison = []
    for sheet in all_sheet_names:
        season_cols = {}
        for season in SEASON_ORDER:
            if sheet in books[season]:
                season_cols[season] = set(map(str, books[season][sheet].columns))
            else:
                season_cols[season] = set()
        union = set.union(*season_cols.values()) if season_cols else set()
        common = set.intersection(*season_cols.values()) if season_cols else set()
        schema_comparison.append(
            {
                "sheet": sheet,
                "present_s1": sheet in books["Season 1"],
                "present_s2": sheet in books["Season 2"],
                "present_s3": sheet in books["Season 3"],
                "common_columns": len(common),
                "union_columns": len(union),
                "s1_only": ", ".join(sorted(season_cols["Season 1"] - season_cols["Season 2"] - season_cols["Season 3"])),
                "s2_s3_not_s1": ", ".join(sorted((season_cols["Season 2"] & season_cols["Season 3"]) - season_cols["Season 1"])),
                "schema_status": "Same" if all(season_cols[s] == season_cols[SEASON_ORDER[0]] for s in SEASON_ORDER) else "Different",
            }
        )

    # Robust measurement outliers, clearly labelled as review candidates, not errors.
    quantitative_tables = {
        "leaf_details": ["leaf_sample_length", "leaf_sample_width"],
        "stalk_details": ["sample_stalk_length"],
        "fruit_slq_details": ["fruit_slq_sample_length", "fruit_slq_sample_width", "fruit_sample_weight"],
        "pod_details": ["pod_sample_length", "pod_sample_width"],
        "peduncle_details": ["peduncle_sample_pods"],
        "plant_pod_frt_details": [
            "plant_sample_pod_frts",
            "plant_sample_no_of_laterals",
            "plant_sample_main_vine_length",
        ],
        "plant_details": ["plant_sample_height", "plant_sample_width", "plant_sample_branching"],
        "pod_frt_slq_seed_details": [
            "fruit_sample_length",
            "fruit_sample_width",
            "frt_sample_weight_g",
            "pod_frt_slq_sample_seeds",
            "frt_sample_seed_length_mm",
            "frt_sample_seed_width_mm",
        ],
        "seeds_details": ["sample_seed_length_mm", "sample_seed_width_mm"],
    }
    outlier_rows = []
    for season, book in books.items():
        mt = book["maintable"].set_index("survey_id")
        for table, cols in quantitative_tables.items():
            if table not in book:
                continue
            df = book[table].copy()
            df["species"] = df["survey_id"].map(
                lambda x: mt.loc[x, "crop_species"] if x in mt.index else None
            )
            for col in cols:
                if col not in df.columns:
                    continue
                for idx, med, method in robust_outliers(df, col):
                    r = df.loc[idx]
                    sid = r["survey_id"]
                    if sid not in mt.index:
                        continue
                    m = mt.loc[sid]
                    locator_columns = [
                        name
                        for name in df.columns
                        if name.endswith("_rowid") or name.endswith("_position")
                    ]
                    repeat_locator = "; ".join(
                        f"{name}={clean(r[name])}"
                        for name in locator_columns
                        if not is_blank(r[name])
                    )
                    outlier_rows.append(
                        {
                            "season": season,
                            "table": table,
                            "survey_id": sid,
                            "location": m["plot"],
                            "species": m["crop_species"],
                            "entry": m["crop_variety"],
                            "replicate": clean(m["crop_variety_rep"]),
                            "stage": m["stage"],
                            "variable": col,
                            "value": clean(r[col]),
                            "repeat_locator": repeat_locator,
                            "row_uuid": clean(r.get("rowuuid", "")),
                            "species_median": med,
                            "rule": method,
                            "same_record_values": ", ".join(
                                str(clean(x))
                                for x in pd.to_numeric(
                                    df.loc[df["survey_id"].eq(sid), col],
                                    errors="coerce",
                                ).dropna().tolist()
                            ),
                            "interpretation": "Pending contextual cross-check",
                        }
                    )

    probable_decimal = {
        ("plant_sample_height", 1002.0),
        ("leaf_sample_length", 67.0),
        ("leaf_sample_length", 44.9),
        ("leaf_sample_width", 45.0),
        ("leaf_sample_width", 44.3),
        ("leaf_sample_width", 13.0),
        ("sample_seed_length_mm", 7.9),
    }
    source_review = {
        ("leaf_sample_width", 7.9),
        ("leaf_sample_width", 5.1),
        ("leaf_sample_width", 5.2),
        ("plant_sample_pod_frts", 1114.0),
        ("sample_seed_length_mm", 15.0),
        ("sample_seed_width_mm", 1.9),
    }
    verified_retain = {
        (
            "Season 3",
            "ESS_Cowpea_Elanda_rep3_Fruit",
            "plant_pod_frt_details",
            "plant_sample_pod_frts",
            77.0,
        ),
    }
    for row in outlier_rows:
        key = (row["variable"], float(row["value"]))
        decision_key = (
            row["season"],
            row["survey_id"],
            row["table"],
            row["variable"],
            float(row["value"]),
        )
        if decision_key in verified_retain:
            row["crosscheck_result"] = "Verified against paper record"
            row["review_priority"] = "Retain"
            row["recommended_action"] = (
                "Retain unchanged. The field team confirmed that this value "
                "matches the paper record."
            )
        elif key in probable_decimal:
            row["crosscheck_result"] = "Probable transcription or decimal-place error"
            row["review_priority"] = "P1"
            row["recommended_action"] = (
                "Verify this exact measurement against the paper record before analysis."
            )
        elif key in source_review:
            row["crosscheck_result"] = "Source review still warranted"
            row["review_priority"] = "P2"
            row["recommended_action"] = (
                "Retain provisionally and verify against the paper record or measurement unit."
            )
        else:
            row["crosscheck_result"] = "Source review still warranted"
            row["review_priority"] = "P2"
            row["recommended_action"] = (
                "Retain provisionally and verify against the paper record. "
                "Only an explicit source confirmation can close this review."
            )
        row["interpretation"] = row["crosscheck_result"]

    # Confirmed study semantics. The XLSForm labels are retained as source
    # metadata, while the clean dataset will use the confirmed analytical names.
    unit_semantics = []
    pod_parts = []
    for season, book in books.items():
        if "pod_details" not in book:
            continue
        vals = pd.to_numeric(book["pod_details"].get("pod_sample_width"), errors="coerce")
        vals = vals.dropna()
        if len(vals):
            pod_parts.append(vals)
            unit_semantics.append(
                {
                    "variable_family": "Pod width",
                    "season": season,
                    "xlsform_unit_or_label": "mm",
                    "records_or_values": int(len(vals)),
                    "minimum": float(vals.min()),
                    "median": float(vals.median()),
                    "maximum": float(vals.max()),
                    "crosscheck_result": "Confirmed: centimetres",
                    "reason": "The field team confirmed that all pod-width measurements were taken in centimetres; the XLSForm mm label is incorrect.",
                    "required_decision": "Keep raw values unchanged and use a cm-labelled variable in the clean dataset. Convert into a separate mm field only if required.",
                }
            )
    seed_specs = {
        "Season 1": (
            "pod_frt_slq_seed_details",
            "frt_sample_seed_length_mm",
            "frt_sample_seed_width_mm",
        ),
        "Season 2": ("seeds_details", "sample_seed_length_mm", "sample_seed_width_mm"),
        "Season 3": ("seeds_details", "sample_seed_length_mm", "sample_seed_width_mm"),
    }
    for season, (sheet, lcol, wcol) in seed_specs.items():
        if sheet not in books[season]:
            continue
        lvals = pd.to_numeric(books[season][sheet].get(lcol), errors="coerce").dropna()
        wvals = pd.to_numeric(books[season][sheet].get(wcol), errors="coerce").dropna()
        if len(lvals):
            unit_semantics.append(
                {
                    "variable_family": "Pumpkin seed length and width",
                    "season": season,
                    "xlsform_unit_or_label": "mm",
                    "records_or_values": int(len(lvals)),
                    "minimum": float(lvals.min()),
                    "median": float(lvals.median()),
                    "maximum": float(lvals.max()),
                    "crosscheck_result": "Confirmed: centimetres",
                    "reason": (
                        f"Length median={lvals.median():.2f} and width median={wvals.median():.2f}. "
                        "The field team confirmed that pumpkin seed dimensions were measured in centimetres."
                    ),
                    "required_decision": "Keep raw values unchanged and use cm-labelled clean variables. Any remaining value of 15.0 must still be corrected or verified as a record-level issue.",
                }
            )
    unit_semantics.append(
        {
            "variable_family": "African nightshade plant branching",
            "season": "All seasons",
            "xlsform_unit_or_label": "Plant branching (cm)",
            "records_or_values": "",
            "minimum": "",
            "median": "",
            "maximum": "",
            "crosscheck_result": "Confirmed: branch count",
            "reason": "The field team confirmed that this variable records the number of branches; the cm label is incorrect.",
            "required_decision": "Use a count-labelled variable in the clean dataset and data dictionary. Do not apply a length conversion.",
        }
    )

    flags_df = pd.DataFrame(flags)
    if len(flags_df):
        sev_order = pd.Categorical(
            flags_df["severity"], categories=["Critical", "High", "Medium", "Low"], ordered=True
        )
        flags_df = flags_df.assign(_sev=sev_order).sort_values(
            ["_sev", "season", "species", "entry", "replicate", "stage"]
        ).drop(columns="_sev")

    # Field-team back-entry list includes all missing stages. Issue flags stay on separate sheet.
    back_entry = grid.loc[grid["status"].eq("Missing")].copy()
    back_entry["paper_record_status"] = "To check"
    back_entry["field_team_outcome"] = ""
    back_entry["data_entry_completed"] = "No"
    back_entry["completion_date"] = ""
    back_entry["team_notes"] = ""
    back_entry["_replicate_sort"] = pd.to_numeric(
        back_entry["replicate"], errors="coerce"
    ).fillna(0)
    back_entry = back_entry.sort_values(
        [
            "back_entry_priority",
            "season",
            "species",
            "entry",
            "location",
            "_replicate_sort",
            "stage",
        ]
    ).drop(columns="_replicate_sort")

    form_version_logic = [
        {
            "trait_block": "Vegetative leaf dimensions",
            "Season 1": "Individual leaf rows in leaf_details; mean calculated by form",
            "Season 2": "Individual leaf rows in leaf_details; mean calculated by form",
            "Season 3": "Individual leaf rows in leaf_details; mean calculated by form",
            "harmonisation_rule": "Raw leaves and experimental-unit means are comparable across all seasons.",
        },
        {
            "trait_block": "Inflorescence stalk length",
            "Season 1": "Direct decimal aggregate/mean in stalk_length; no stalk_details repeat",
            "Season 2": "Number sampled plus individual stalk_details; mean calculated by form",
            "Season 3": "Number sampled plus individual stalk_details; mean calculated by form",
            "harmonisation_rule": "Use stalk_length for three-season mean analysis; within-unit variability is available only for Seasons 2–3.",
        },
        {
            "trait_block": "Pumpkin date at 50% flowering",
            "Season 1": "Structurally not applicable",
            "Season 2": "Required direct date",
            "Season 3": "Required direct date",
            "harmonisation_rule": "Treat Season 1 as structural N/A, not missing.",
        },
        {
            "trait_block": "Pumpkin laterals and main-vine length",
            "Season 1": "Direct aggregate values; no pumpkin plant repeat",
            "Season 2": "Individual plants in plant_pod_frt_details; means calculated by form",
            "Season 3": "Individual plants in plant_pod_frt_details; means calculated by form",
            "harmonisation_rule": "Use no_of_laterals and main_vine_length for three-season mean analysis; raw plant variation is available only for Seasons 2–3.",
        },
        {
            "trait_block": "Spider plant pod dimensions",
            "Season 1": "no_pod_sample and pod_details structurally not applicable",
            "Season 2": "Individual pod_details rows; means calculated by form",
            "Season 3": "Individual pod_details rows; means calculated by form",
            "harmonisation_rule": "Do not flag Season 1 as missing; analyse pod dimensions for Seasons 2–3 only.",
        },
        {
            "trait_block": "Cowpea and Crotalaria pod dimensions",
            "Season 1": "Individual pod_details rows; means calculated by form",
            "Season 2": "Individual pod_details rows; means calculated by form",
            "Season 3": "Individual pod_details rows; means calculated by form",
            "harmonisation_rule": "Raw pod rows and means are comparable. Treat recorded widths as centimetres despite the source mm label.",
        },
        {
            "trait_block": "Pumpkin seed dimensions",
            "Season 1": "One length/width value per sampled fruit in pod_frt_slq_seed_details",
            "Season 2": "Individual seeds nested within each sampled fruit in seeds_details",
            "Season 3": "Individual seeds nested within each sampled fruit in seeds_details",
            "harmonisation_rule": "Use the exported fruit-level/overall mean for three-season comparison; do not pool raw values as if they share the same sampling level. Treat dimensions as centimetres.",
        },
        {
            "trait_block": "African nightshade fruit curvature",
            "Season 1": "Valid selected category: None",
            "Season 2": "Valid selected category: None",
            "Season 3": "Valid selected category: None",
            "harmonisation_rule": "Code as the observed category 'None' (no curvature), never as missing.",
        },
    ]

    summary = {
        "expected_records": int(len(grid)),
        "observed_records": int(grid["observed"].sum()),
        "raw_stage_submissions": int(len(observed)),
        "missing_records": int((grid["status"] == "Missing").sum()),
        "completion_rate": float(grid["observed"].mean()),
        "duplicate_records": int(len(duplicate_rows)),
        "unexpected_records": int(len(unexpected)),
        "non_germination_missing": int(
            ((grid["status"] == "Missing") & (grid["stage"] != "Germination")).sum()
        ),
        "germination_missing": int(
            ((grid["status"] == "Missing") & (grid["stage"] == "Germination")).sum()
        ),
        "integrity_flags": int(len(flags_df)),
        "high_flags": int((flags_df["severity"] == "High").sum()) if len(flags_df) else 0,
        "medium_flags": int((flags_df["severity"] == "Medium").sum()) if len(flags_df) else 0,
        "chronology_violations": int(
            (chronology_df.get("chronology_status", pd.Series(dtype=str)) == "Review").sum()
        ),
        "repeat_rows_audited": int(len(repeat_audit_df)),
        "repeat_reviews": int(
            (repeat_audit_df.get("overall_status", pd.Series(dtype=str)) == "Review").sum()
        ),
        "calculated_values_checked": int(len(calculation_audit_df)),
        "calculated_value_mismatches": int(
            (
                calculation_audit_df.get("status", pd.Series(dtype=str))
                == "Formula mismatch"
            ).sum()
        ),
        "calculated_denominator_conflicts": int(
            (
                calculation_audit_df.get("status", pd.Series(dtype=str))
                == "Formula matches, denominator conflict"
            ).sum()
        ),
        "germination_records": int(len(germ_df)),
        "germination_extra_submissions": int(
            sum(row["extra_submissions"] for row in germination_coverage)
        ),
        "germination_exact_duplicate_units": int(
            sum(
                row["duplicate_status"] == "Exact logical duplicates"
                for row in germination_coverage
            )
        ),
        "germination_conflicting_units": int(len(conflicting_germination_units)),
        "germination_curve_usable": int(
            (germ_df.get("curve_usability", pd.Series(dtype=str)) == "Full curve potentially usable").sum()
        ),
        "outlier_candidates": int(len(outlier_rows)),
        "outlier_source_reviews": int(
            sum(x.get("review_priority") in {"P1", "P2"} for x in outlier_rows)
        ),
    }

    notes = [
        {
            "topic": "Expected design",
            "finding": f"{len(grid):,} logical stage records are expected under the configured season-specific germination scope. Fruit is structurally not applicable to Amaranth.",
            "implication": "Germination is audited at its pre-transplant unit; post-transplant stages remain location-by-replicate records. Blank Amaranth fruit cells are N/A, not missing.",
        },
        {
            "topic": "Taxonomy",
            "finding": "Taxonomic selections are accepted as confirmed by the study team.",
            "implication": "The audit does not relabel or correct species/entry names.",
        },
        {
            "topic": "Germination semantics",
            "finding": "The daily series is cumulative. The field team confirmed separate germination batches for Emmaloba and Essunza, with each location batch distributed across field replicates.",
            "implication": "Assess germination at season × location × species × entry. Ignore replicate for completeness and treat exact repeated replicate submissions as logical duplicates.",
        },
        {
            "topic": "Duplicates",
            "finding": "FormShare is expected to prevent within-season duplicate survey IDs.",
            "implication": "The audit still tests uniqueness and reports any exceptions.",
        },
        {
            "topic": "Season schema",
            "finding": "Season 1 legitimately used direct aggregate or shallower sampling structures for selected traits, while Seasons 2 and 3 added individual repeats.",
            "implication": "These are valid form-version differences. Harmonise at the experimental-unit mean for three-season analysis and retain raw within-unit variability only where collected.",
        },
        {
            "topic": "African nightshade curvature",
            "finding": "The literal selected category 'None' is present for African nightshade across all seasons.",
            "implication": "It means no fruit curvature and must be retained as an observed category, not interpreted as blank or missing.",
        },
        {
            "topic": "Priority coding",
            "finding": "P1 is assigned to missing post-transplant stages; P2 to missing location-specific germination units.",
            "implication": "Back-entry lists expect one germination series per location, species, and entry, without repeating it across field replicates.",
        },
        {
            "topic": "Outliers",
            "finding": "Robust species-level outlier rules are used only to generate review candidates.",
            "implication": "No value should be deleted or changed without checking source records and biological plausibility.",
        },
        {
            "topic": "Confirmed trait semantics",
            "finding": "Pod width and pumpkin seed dimensions were measured in centimetres. African nightshade plant branching is a branch count.",
            "implication": "Clean-data names and metadata must use the confirmed units and construct while preserving the original raw export values.",
        },
    ]

    correction_summary = [
        {
            "previous_flag_group": "African nightshade fruit_curvature blank",
            "previous_count": 36,
            "revised_conclusion": "Removed",
            "reason": "All 36 records contain the valid selected category 'None', meaning no curvature.",
        },
        {
            "previous_flag_group": "Season 1 inflorescence_stalk_sample absent",
            "previous_count": 84,
            "revised_conclusion": "Removed",
            "reason": "Season 1 directly records stalk_length as an aggregate/mean; the stalk sample count and repeat were added later.",
        },
        {
            "previous_flag_group": "Season 1 pumpkin date_50_flowering blank",
            "previous_count": 30,
            "revised_conclusion": "Removed",
            "reason": "The Season 1 XLSForm makes this field structurally inapplicable to Pumpkin.",
        },
        {
            "previous_flag_group": "Season 1 pumpkin no_plant_pod_frt_sample blank",
            "previous_count": 29,
            "revised_conclusion": "Removed",
            "reason": "Season 1 directly records aggregate no_of_laterals and main_vine_length.",
        },
        {
            "previous_flag_group": "Season 1 pumpkin plant repeat mismatch",
            "previous_count": 29,
            "revised_conclusion": "Removed",
            "reason": "The pumpkin plant repeat is not part of the Season 1 form structure.",
        },
        {
            "previous_flag_group": "Season 1 spider plant no_pod_sample blank",
            "previous_count": 18,
            "revised_conclusion": "Removed",
            "reason": "Spider plant pod_details are structurally inapplicable in the Season 1 XLSForm.",
        },
        {
            "previous_flag_group": "Season 1 spider plant pod repeat mismatch",
            "previous_count": 18,
            "revised_conclusion": "Removed",
            "reason": "The Spider plant pod repeat is not part of the Season 1 form structure.",
        },
        {
            "previous_flag_group": "Maturity date after first harvest",
            "previous_count": 2,
            "revised_conclusion": "Removed as a hard chronology error",
            "reason": "First commercial or selective harvest may legitimately precede the date when more than 50% of plants reach fruit maturity.",
        },
        {
            "previous_flag_group": "Current record-level integrity flags",
            "previous_count": int(len(flags_df)),
            "revised_conclusion": "Calculated dynamically",
            "reason": (
                f"The current exports produce {len(flags_df)} flags. "
                "Use the Integrity_Flags sheet for the current record-level list; "
                "do not rely on a historical hard-coded count."
            ),
        },
        {
            "previous_flag_group": "New cross-form semantic checks",
            "previous_count": 3,
            "revised_conclusion": "Resolved",
            "reason": "The team confirmed centimetres for pod width and pumpkin seed dimensions, and branch count for African nightshade branching.",
        },
        {
            "previous_flag_group": "Bed-level germination completeness",
            "previous_count": 702,
            "revised_conclusion": "Replaced",
            "reason": "The team confirmed separate batches by location. Germination is audited once per season × location × species × entry, rather than for every field replicate.",
        },
    ]

    output = {
        "summary": summary,
        "notes": notes,
        "correction_summary": correction_summary,
        "source_inventory": source_inventory,
        "stage_summary": records(stage_summary),
        "species_summary": records(species_summary),
        "expected_grid": records(
            grid[
                [
                    "season_stage_id",
                    "audit_unit",
                    "season",
                    "location",
                    "species",
                    "entry",
                    "replicate",
                    "stage",
                    "observed_count",
                    "extra_submissions",
                    "status",
                    "back_entry_priority",
                    "priority_reason",
                ]
            ]
        ),
        "missingness_matrix": records(matrix),
        "back_entry": records(back_entry),
        "duplicates": duplicate_rows,
        "unexpected": unexpected,
        "integrity_flags": records(flags_df) if len(flags_df) else [],
        "repeat_audit": records(repeat_audit_df),
        "calculation_audit": records(calculation_audit_df),
        "germination_diagnosis": records(germ_df),
        "germination_coverage": records(pd.DataFrame(germination_coverage)),
        "germination_summary": records(germ_summary),
        "chronology": records(chronology_df),
        "form_version_logic": form_version_logic,
        "unit_semantics": unit_semantics,
        "schema_comparison": schema_comparison,
        "schema_inventory": records(schema_df),
        "outlier_candidates": outlier_rows,
        "expected_entry_inventory": records(
            entry_rows.groupby("species", sort=False)
            .agg(entries=("entry", "count"))
            .reset_index()
        ),
    }
    write_json_safely(OUT, output)
    return summary
