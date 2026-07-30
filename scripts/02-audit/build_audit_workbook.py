from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

import yaml
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.utils import get_column_letter


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "audit.yml"

COLORS = {
    "navy": "17324D",
    "teal": "0F766E",
    "green": "2E7D32",
    "light_green": "E8F5E9",
    "orange": "E67E22",
    "light_orange": "FFF3E0",
    "red": "C62828",
    "light_red": "FFEBEE",
    "purple": "6A1B9A",
    "light_purple": "F3E5F5",
    "blue": "1565C0",
    "light_blue": "E3F2FD",
    "grey": "5F6B76",
    "light_grey": "ECEFF1",
    "white": "FFFFFF",
    "border": "D6DEE5",
}

THIN_GREY = Side(style="thin", color=COLORS["border"])


def project_path(value: str | Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path


def load_config(config_path: str | Path) -> dict:
    path = Path(config_path)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    with path.open("r", encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def display_header(key: str) -> str:
    fixed = {
        "season_stage_id": "Season-stage ID",
        "survey_id": "Survey ID",
        "back_entry_priority": "Priority",
        "priority_reason": "Priority reason",
        "paper_record_status": "Paper record status",
        "field_team_outcome": "Field team outcome",
        "data_entry_completed": "Data entry completed",
        "completion_date": "Completion date",
        "team_notes": "Team notes",
        "s1_only": "S1 only",
        "s2_s3_not_s1": "S2/S3 not S1",
    }
    if key in fixed:
        return fixed[key]
    if re.match(r"^S[123]_", key):
        return key.replace("_", " ")
    return key.replace("_", " ").title()


def safe_value(value):
    if isinstance(value, (dict, list, tuple)):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return datetime.strptime(value, "%Y-%m-%d")
    return value


def safe_table_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "", name.replace(" ", "_"))
    if not cleaned or cleaned[0].isdigit():
        cleaned = "T_" + cleaned
    return cleaned[:240]


def status_rules(ws, cell_range: str) -> None:
    styles = [
        ("Missing", COLORS["light_red"], COLORS["red"]),
        ("Mismatch", COLORS["light_red"], COLORS["red"]),
        ("Review", COLORS["light_orange"], COLORS["orange"]),
        ("High", COLORS["light_red"], COLORS["red"]),
        ("Medium", COLORS["light_orange"], COLORS["orange"]),
        ("Observed", COLORS["light_green"], COLORS["green"]),
        ("Same", COLORS["light_green"], COLORS["green"]),
        ("N/A", COLORS["light_grey"], COLORS["grey"]),
        ("Duplicate", COLORS["light_purple"], COLORS["purple"]),
    ]
    first_cell = cell_range.split(":")[0]
    for text, fill, font in styles:
        ws.conditional_formatting.add(
            cell_range,
            FormulaRule(
                formula=[f'ISNUMBER(SEARCH("{text}",{first_cell}))'],
                fill=PatternFill("solid", fgColor=fill),
                font=Font(color=font, bold=text in {"Missing", "Mismatch", "High", "Review"}),
            ),
        )


def write_data_sheet(
    wb: Workbook,
    *,
    name: str,
    title: str,
    note: str,
    rows: list[dict],
    columns: list[str] | None = None,
    status_keys: list[str] | None = None,
    percent_keys: list[str] | None = None,
    number_keys: list[str] | None = None,
    date_keys: list[str] | None = None,
    editable_keys: list[str] | None = None,
):
    status_keys = status_keys or []
    percent_keys = percent_keys or []
    number_keys = number_keys or []
    date_keys = date_keys or []
    editable_keys = editable_keys or []
    if columns is None:
        columns = list(rows[0]) if rows else ["note"]

    ws = wb.create_sheet(name)
    ws.sheet_view.showGridLines = False
    last_col = get_column_letter(max(len(columns), 1))
    ws.merge_cells(f"A1:{last_col}1")
    ws["A1"] = title
    ws["A1"].fill = PatternFill("solid", fgColor=COLORS["navy"])
    ws["A1"].font = Font(color=COLORS["white"], bold=True, size=15)
    ws["A1"].alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 30
    ws.merge_cells(f"A2:{last_col}2")
    ws["A2"] = note
    ws["A2"].fill = PatternFill("solid", fgColor=COLORS["light_blue"])
    ws["A2"].font = Font(color=COLORS["navy"], italic=True, size=10)
    ws["A2"].alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[2].height = 33

    header_row = 4
    for index, key in enumerate(columns, start=1):
        cell = ws.cell(header_row, index, display_header(key))
        cell.fill = PatternFill("solid", fgColor=COLORS["teal"])
        cell.font = Font(color=COLORS["white"], bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = Border(bottom=THIN_GREY)
    ws.row_dimensions[header_row].height = 32

    if rows:
        for row_index, row in enumerate(rows, start=header_row + 1):
            for col_index, key in enumerate(columns, start=1):
                value = safe_value(row.get(key))
                cell = ws.cell(row_index, col_index, value)
                cell.alignment = Alignment(vertical="top", wrap_text=False)
                cell.border = Border(bottom=THIN_GREY)
                if key in date_keys and value is not None:
                    cell.number_format = "yyyy-mm-dd"
                elif key in percent_keys and value is not None:
                    cell.number_format = "0.0%"
                elif key in number_keys and value is not None:
                    cell.number_format = "#,##0.00"
                if key in editable_keys:
                    cell.fill = PatternFill("solid", fgColor=COLORS["light_orange"])

        end_row = header_row + len(rows)
        table = Table(
            displayName=safe_table_name(name + "_Table"),
            ref=f"A{header_row}:{last_col}{end_row}",
        )
        table.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium2",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False,
        )
        ws.add_table(table)
    else:
        end_row = header_row + 1
        ws.cell(end_row, 1, "No records")

    width_overrides = {
        "season_stage_id": 58,
        "survey_id": 58,
        "season": 12,
        "location": 14,
        "species": 22,
        "entry": 42,
        "stage": 18,
        "detail": 70,
        "reason": 75,
        "recommended_action": 70,
        "priority_reason": 55,
        "team_notes": 45,
        "column_names": 90,
        "harmonisation_rule": 80,
        "required_decision": 80,
        "interpretation": 55,
        "finding": 80,
        "implication": 75,
    }
    for index, key in enumerate(columns, start=1):
        letter = get_column_letter(index)
        width = width_overrides.get(key)
        if width is None:
            sampled = [display_header(key)]
            sampled.extend(
                str(ws.cell(row, index).value or "")
                for row in range(header_row + 1, min(end_row, header_row + 40) + 1)
            )
            width = min(max(max(map(len, sampled)) + 2, 11), 30)
        ws.column_dimensions[letter].width = width
        if key in status_keys and rows:
            status_rules(ws, f"{letter}{header_row + 1}:{letter}{end_row}")

    ws.freeze_panes = "E5" if len(columns) >= 4 else "A5"
    ws.auto_filter.ref = f"A{header_row}:{last_col}{end_row}"
    return ws, columns, header_row, end_row


def build_read_me(wb: Workbook, data: dict) -> None:
    ws = wb.create_sheet("Read_Me")
    ws.sheet_view.showGridLines = False
    ws.merge_cells("A1:H2")
    ws["A1"] = "TLV Characterization: Corrected Completeness and Integrity Audit"
    ws["A1"].fill = PatternFill("solid", fgColor=COLORS["navy"])
    ws["A1"].font = Font(color=COLORS["white"], bold=True, size=18)
    ws["A1"].alignment = Alignment(vertical="center")
    ws.merge_cells("A3:H3")
    ws["A3"] = (
        "Purpose: identify missing season-stage submissions and integrity issues "
        "before species-specific and entry-specific analysis."
    )
    ws["A3"].fill = PatternFill("solid", fgColor=COLORS["light_blue"])
    ws["A3"].font = Font(color=COLORS["navy"], italic=True)
    headings = ["Audit rule", "Finding", "Analytical implication"]
    for index, heading in enumerate(headings, start=1):
        cell = ws.cell(5, index, heading)
        cell.fill = PatternFill("solid", fgColor=COLORS["teal"])
        cell.font = Font(color=COLORS["white"], bold=True)
    for row_index, item in enumerate(data["notes"], start=6):
        ws.cell(row_index, 1, item["topic"])
        ws.cell(row_index, 2, item["finding"])
        ws.cell(row_index, 3, item["implication"])
        for col in range(1, 4):
            ws.cell(row_index, col).alignment = Alignment(wrap_text=True, vertical="top")
            ws.cell(row_index, col).border = Border(bottom=THIN_GREY)

    source_start = 7 + len(data["notes"])
    source_headings = [
        "Season",
        "Source file",
        "Main records",
        "Sheets",
        "First submission",
        "Last submission",
    ]
    for index, heading in enumerate(source_headings, start=1):
        cell = ws.cell(source_start, index, heading)
        cell.fill = PatternFill("solid", fgColor=COLORS["teal"])
        cell.font = Font(color=COLORS["white"], bold=True)
    for row_index, item in enumerate(data["source_inventory"], start=source_start + 1):
        values = [
            item.get("season"),
            item.get("file"),
            item.get("main_records"),
            item.get("sheets"),
            safe_value(item.get("submitted_min")),
            safe_value(item.get("submitted_max")),
        ]
        for col_index, value in enumerate(values, start=1):
            ws.cell(row_index, col_index, value)
            if col_index in (5, 6):
                ws.cell(row_index, col_index).number_format = "yyyy-mm-dd"

    warning_row = source_start + len(data["source_inventory"]) + 3
    ws.merge_cells(start_row=warning_row, start_column=1, end_row=warning_row, end_column=8)
    ws.cell(warning_row, 1).value = (
        "Interpretation rule: Missing means an expected digital submission is absent. "
        "It does not prove that the biological stage occurred or that a paper record exists. "
        "Record the verified outcome rather than creating an observation."
    )
    ws.cell(warning_row, 1).fill = PatternFill("solid", fgColor=COLORS["light_orange"])
    ws.cell(warning_row, 1).font = Font(color="7A3E00", bold=True)
    ws.cell(warning_row, 1).alignment = Alignment(wrap_text=True, vertical="center")
    ws.row_dimensions[warning_row].height = 55
    ws.column_dimensions["A"].width = 25
    ws.column_dimensions["B"].width = 88
    ws.column_dimensions["C"].width = 82
    for letter in ("D", "E", "F"):
        ws.column_dimensions[letter].width = 18
    ws.freeze_panes = "A6"


def build_dashboard(wb: Workbook, data: dict) -> None:
    ws = wb.create_sheet("Dashboard")
    ws.sheet_view.showGridLines = False
    ws.merge_cells("A1:L2")
    ws["A1"] = "TLV Characterization Data Readiness Dashboard"
    ws["A1"].fill = PatternFill("solid", fgColor=COLORS["navy"])
    ws["A1"].font = Font(color=COLORS["white"], bold=True, size=18)
    ws["A1"].alignment = Alignment(vertical="center")
    ws.merge_cells("A3:L3")
    ws["A3"] = (
        "Three-season completeness and integrity audit before species-specific "
        "and entry-specific analysis"
    )
    ws["A3"].fill = PatternFill("solid", fgColor=COLORS["light_blue"])
    ws["A3"].font = Font(color=COLORS["navy"], italic=True)

    summary = data["summary"]
    cards = [
        ("Expected records", summary["expected_records"], COLORS["light_blue"]),
        ("Observed records", summary["observed_records"], COLORS["light_green"]),
        ("Missing records", summary["missing_records"], COLORS["light_red"]),
        ("Overall completion", summary["completion_rate"], COLORS["light_orange"]),
        ("Germination missing", summary["germination_missing"], COLORS["light_red"]),
        (
            "Non-germination missing",
            summary["non_germination_missing"],
            COLORS["light_orange"],
        ),
        ("Within-season duplicates", summary["duplicate_records"], COLORS["light_purple"]),
        ("Integrity flags", summary["integrity_flags"], COLORS["light_orange"]),
    ]
    positions = [(5, 1), (5, 4), (5, 7), (5, 10), (9, 1), (9, 4), (9, 7), (9, 10)]
    for (label, value, fill), (row, col) in zip(cards, positions):
        ws.merge_cells(start_row=row, start_column=col, end_row=row, end_column=col + 2)
        ws.cell(row, col, label)
        ws.cell(row, col).fill = PatternFill("solid", fgColor=COLORS["teal"])
        ws.cell(row, col).font = Font(color=COLORS["white"], bold=True)
        ws.cell(row, col).alignment = Alignment(horizontal="center")
        ws.merge_cells(
            start_row=row + 1,
            start_column=col,
            end_row=row + 2,
            end_column=col + 2,
        )
        cell = ws.cell(row + 1, col, value)
        cell.fill = PatternFill("solid", fgColor=fill)
        cell.font = Font(color=COLORS["navy"], bold=True, size=18)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        if label == "Overall completion":
            cell.number_format = "0.0%"

    stage_rows = data["stage_summary"]
    start = 13
    for index, heading in enumerate(["Season-stage", "Expected", "Observed", "Missing"], start=1):
        cell = ws.cell(start, index, heading)
        cell.fill = PatternFill("solid", fgColor=COLORS["teal"])
        cell.font = Font(color=COLORS["white"], bold=True)
    for row_index, item in enumerate(stage_rows, start=start + 1):
        ws.cell(row_index, 1, f"{item['season']} | {item['stage']}")
        ws.cell(row_index, 2, item["expected"])
        ws.cell(row_index, 3, item["observed"])
        ws.cell(row_index, 4, item["missing"])

    chart = BarChart()
    chart.type = "bar"
    chart.style = 10
    chart.title = "Expected, observed and missing stage records"
    chart.height = 11
    chart.width = 18
    chart.add_data(
        Reference(ws, min_col=2, max_col=4, min_row=start, max_row=start + len(stage_rows)),
        titles_from_data=True,
    )
    chart.set_categories(
        Reference(ws, min_col=1, min_row=start + 1, max_row=start + len(stage_rows))
    )
    ws.add_chart(chart, "F13")
    ws.column_dimensions["A"].width = 30
    for letter in ("B", "C", "D"):
        ws.column_dimensions[letter].width = 13
    ws.freeze_panes = "A4"


def add_back_entry_validations(ws, columns: list[str], end_row: int) -> None:
    validations = {
        "paper_record_status": [
            "To check",
            "Paper record found",
            "No paper record",
            "Not applicable",
        ],
        "field_team_outcome": [
            "Back-enter",
            "Crop failed",
            "Stage not reached",
            "Not planted",
            "Record unavailable",
            "Other",
        ],
        "data_entry_completed": ["No", "Yes", "Not applicable"],
    }
    for key, values in validations.items():
        col = get_column_letter(columns.index(key) + 1)
        validation = DataValidation(
            type="list",
            formula1='"' + ",".join(values) + '"',
            allow_blank=True,
        )
        ws.add_data_validation(validation)
        validation.add(f"{col}5:{col}{end_row}")


def main(config_path: str | Path = DEFAULT_CONFIG) -> Path:
    config = load_config(config_path)
    json_path = project_path(config["audit_json"])
    output_path = project_path(config["audit_workbook"])
    with json_path.open("r", encoding="utf-8") as stream:
        data = json.load(stream)

    wb = Workbook()
    wb.remove(wb.active)
    build_read_me(wb, data)
    build_dashboard(wb, data)

    specs = [
        (
            "Correction_Summary",
            "Reassessment of the initially reported flags",
            "Every previous flag group was re-tested against the relevant season-specific XLSForm.",
            "correction_summary",
            ["previous_flag_group", "previous_count", "revised_conclusion", "reason"],
            ["revised_conclusion"],
            [],
            [],
            [],
            [],
        ),
        (
            "Stage_Completeness",
            "Stage completeness by season",
            "Expected counts reflect XLSForm stage applicability.",
            "stage_summary",
            ["season", "stage", "expected", "observed", "missing", "duplicates", "completion_rate"],
            [],
            ["completion_rate"],
            [],
            [],
            [],
        ),
        (
            "Species_Completeness",
            "Species-level completeness by season",
            "Use this view to plan species-specific and entry-specific analysis after back-entry.",
            "species_summary",
            ["season", "species", "expected", "observed", "missing", "completion_rate"],
            [],
            ["completion_rate"],
            [],
            [],
            [],
        ),
        (
            "Missingness_Matrix",
            "Compact missingness matrix",
            "One row per species × entry × location × replicate across all season-stage cells.",
            "missingness_matrix",
            None,
            None,
            [],
            [],
            [],
            [],
        ),
        (
            "Expected_Stage_Grid",
            "Complete expected-versus-observed season-stage grid",
            "All expected identifiers, including structurally applicable stages only.",
            "expected_grid",
            [
                "season_stage_id",
                "season",
                "location",
                "species",
                "entry",
                "replicate",
                "stage",
                "observed_count",
                "status",
                "back_entry_priority",
                "priority_reason",
            ],
            ["status"],
            [],
            [],
            [],
            [],
        ),
        (
            "Back_Entry_List",
            "Prioritized paper-record back-entry list",
            "P1 covers non-germination gaps. P2 covers the larger germination backlog. Orange columns are editable.",
            "back_entry",
            [
                "back_entry_priority",
                "season",
                "location",
                "species",
                "entry",
                "replicate",
                "stage",
                "season_stage_id",
                "paper_record_status",
                "field_team_outcome",
                "data_entry_completed",
                "completion_date",
                "team_notes",
            ],
            ["back_entry_priority", "data_entry_completed"],
            [],
            [],
            ["completion_date"],
            [
                "paper_record_status",
                "field_team_outcome",
                "data_entry_completed",
                "completion_date",
                "team_notes",
            ],
        ),
        (
            "Integrity_Flags",
            "Verified record-level and dataset-level integrity flags",
            "These are source-review actions, not automatic corrections.",
            "integrity_flags",
            [
                "severity",
                "season",
                "location",
                "species",
                "entry",
                "replicate",
                "stage",
                "survey_id",
                "area",
                "issue",
                "detail",
                "recommended_action",
            ],
            ["severity"],
            [],
            [],
            [],
            [],
        ),
        (
            "Repeat_Audit",
            "Raw repeat-table integrity audit",
            "Checks declared counts, observed rows, positions, missing columns, and blank raw measurements.",
            "repeat_audit",
            None,
            ["count_status", "position_status", "overall_status"],
            [],
            [],
            [],
            [],
        ),
        (
            "Calculation_Checks",
            "Recalculation of exported means from raw repeats",
            "Checks formulas and identifies denominator conflicts caused by repeat-row count differences.",
            "calculation_audit",
            None,
            ["status"],
            [],
            ["exported_value", "recomputed_value", "absolute_difference"],
            [],
            [],
        ),
        (
            "Germination_Diagnosis",
            "Cumulative germination sequence diagnosis",
            "Tests each observed series against the confirmed cumulative interpretation.",
            "germination_diagnosis",
            None,
            ["pattern", "curve_usability"],
            [],
            ["exported_pct", "recomputed_max_pct"],
            ["sowing_date"],
            [],
        ),
        (
            "Germination_Summary",
            "Germination pattern summary",
            "Counts observed germination records by season and pattern.",
            "germination_summary",
            None,
            ["pattern"],
            [],
            [],
            [],
            [],
        ),
        (
            "Chronology",
            "Cross-stage chronological ordering audit",
            "Checks dates from sowing through flowering, fruiting, maturity, and harvest.",
            "chronology",
            None,
            ["chronology_status"],
            [],
            [],
            [
                "sowing_date",
                "date_first_flower",
                "date_50_flowering",
                "fruiting_date",
                "maturity_date",
                "first_harvest_date",
                "last_harvest_date",
            ],
            [],
        ),
        (
            "Outlier_Candidates",
            "Robust measurement review candidates",
            "Possible transcription or unit issues, not confirmed errors.",
            "outlier_candidates",
            None,
            ["review_priority", "crosscheck_result"],
            [],
            ["value", "species_median"],
            [],
            [],
        ),
        (
            "Form_Version_Map",
            "Season-specific data structures and harmonisation rules",
            "Intentional XLSForm differences determine the correct analytical level and structural N/A coding.",
            "form_version_logic",
            ["trait_block", "Season 1", "Season 2", "Season 3", "harmonisation_rule"],
            [],
            [],
            [],
            [],
            [],
        ),
        (
            "Unit_Semantics",
            "Units and trait definitions requiring confirmation",
            "Do not convert or rename these variables until the intended unit or construct is confirmed.",
            "unit_semantics",
            None,
            ["crosscheck_result"],
            [],
            ["minimum", "median", "maximum"],
            [],
            [],
        ),
        (
            "Schema_Audit",
            "Cross-season export schema comparison",
            "A different schema can be a valid form-version difference rather than an error.",
            "schema_comparison",
            None,
            ["schema_status"],
            [],
            [],
            [],
            [],
        ),
        (
            "Schema_Inventory",
            "Detailed seasonal sheet inventory",
            "Rows, columns, and column names for every exported worksheet.",
            "schema_inventory",
            None,
            [],
            [],
            [],
            [],
            [],
        ),
        (
            "Duplicates",
            "Within-season duplicate identifiers",
            "Expected to be empty because FormShare controlled duplicate survey IDs.",
            "duplicates",
            None,
            ["status"],
            [],
            [],
            [],
            [],
        ),
        (
            "Unexpected_Records",
            "Observed records outside the expected design grid",
            "Unexpected identifiers require review before analysis.",
            "unexpected",
            None,
            ["issue"],
            [],
            [],
            [],
            [],
        ),
        (
            "Entry_Inventory",
            "Expected entry inventory by species",
            "The confirmed study roster contains 39 entries.",
            "expected_entry_inventory",
            None,
            [],
            [],
            [],
            [],
            [],
        ),
    ]

    for (
        name,
        title,
        note,
        data_key,
        columns,
        status_keys,
        percent_keys,
        number_keys,
        date_keys,
        editable_keys,
    ) in specs:
        rows = data.get(data_key, [])
        if name == "Missingness_Matrix" and rows:
            status_keys = [key for key in rows[0] if re.match(r"^S[123]_", key)]
        ws, used_columns, _, end_row = write_data_sheet(
            wb,
            name=name,
            title=title,
            note=note,
            rows=rows,
            columns=columns,
            status_keys=status_keys,
            percent_keys=percent_keys,
            number_keys=number_keys,
            date_keys=date_keys,
            editable_keys=editable_keys,
        )
        if name == "Back_Entry_List" and rows:
            add_back_entry_validations(ws, used_columns, end_row)
        if name == "Stage_Completeness" and rows:
            completion_col = get_column_letter(used_columns.index("completion_rate") + 1)
            ws.conditional_formatting.add(
                f"{completion_col}5:{completion_col}{end_row}",
                CellIsRule(
                    operator="lessThan",
                    formula=["0.8"],
                    fill=PatternFill("solid", fgColor=COLORS["light_red"]),
                ),
            )

    wb._sheets.insert(1, wb._sheets.pop(wb._sheets.index(wb["Dashboard"])))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_path)
    print(json.dumps({"audit_workbook": str(output_path)}, indent=2))
    return output_path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the formatted TLV audit workbook.")
    parser.add_argument(
        "--config",
        default=str(DEFAULT_CONFIG),
        help="Path to audit YAML configuration.",
    )
    args = parser.parse_args()
    main(args.config)
