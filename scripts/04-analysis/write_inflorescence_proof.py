"""Build and check the Inflorescence Results section against the governed release."""

import json
import re
from collections import Counter
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from statistics import mean, median, quantiles
from tempfile import TemporaryDirectory
from warnings import filterwarnings

from docx import Document
from docx.oxml.ns import qn
from docx.shared import RGBColor
from openpyxl import load_workbook
from PIL import Image, ImageDraw

from write_germination_proof import ORIGINAL_REPORT, OUT, public, worksheet, xml
from write_vegetative_proof import (
    HEAD, INK, MUTED, SETTINGS, SITES, VegetativeProof, font, groups, index, near, setting,
)

PROOF = OUT / "inflorescence-section.docx"
METRICS = ("date_first_flower_das", "date_50_flowering_das", "first_to_50_flowering_days")
DATES = ("date_first_flower", "date_50_flowering")
KEYS = ("species_group", "entry_name", "entry_id", "season", "location")
STALK_CROPS = {"Amaranth", "Ethiopian kales"}
COLOURS = {"Green": "4c874b", "Red": "a63f3e", "Purple": "674287", "Light-green": "92ba6f",
           "Mauve-pink": "b36e98", "Pale yellow": "f1db82", "Pink": "e497b4", "Violet": "7963a8",
           "White": "f8f8ed", "Yellow": "e0ae29"}


def calendar(value):
    if value is None:
        return None
    return value.date() if isinstance(value, datetime) else date.fromisoformat(str(value)[:10])


def survey_key(r):
    site = "EMM" if r["location"] == "Emmaloba" else "ESS"
    return f'{site}_{r["species_group"]}_{r["entry_name"]}_rep{r["block"]}_Inflorescence'


def verify_sources(ev):
    manifest = json.loads(Path("metadata/provenance/tlv_release_manifest.json").read_text(encoding="utf-8"))
    availability = groups(ev["availability"], lambda r: (r["season"], r["species_group"], r["question"]))
    answers = index(ev["answers"], ["bed_id", "question"])
    stalks = index(ev["stalk_beds"], ["bed_id"])
    samples = index(ev["stalk_samples"], ["bed_id", "sample_position"])
    crops = {r["species_group"] for r in ev["entries"]}
    source_notes = Path("docs/data-cleaning-decisions.md").read_text(encoding="utf-8")
    corrections = {}
    for line in source_notes.splitlines():
        m = re.search(r"Season (\d) \| `([^`]+)` \| `inflorescence\.(date_\w+)` \| direct field \| (\d{4}-\d\d-\d\d) → (\d{4}-\d\d-\d\d)", line)
        if m:
            season, survey, field, old, new = m.groups()
            corrections[int(season), survey, field] = calendar(old), calendar(new)
    date_dispositions = []
    for season, src in enumerate(manifest["source_versions"], 1):
        with load_book(src["form"]) as form:
            rows = worksheet(form, "survey")
            start = next(i for i, r in enumerate(rows) if r["name"] == "inflorescence")
            end = next(i for i, r in enumerate(rows[start+1:], start+1) if r["name"] == "inflorescence")
            roles = {r["name"]: r for r in rows[start:end] if r["name"] and r["type"] != "end repeat"}
            menus = groups(worksheet(form, "choices"), lambda r: r["list_name"])
        def crop_gate(role):
            return set(re.findall(r"crop_species\}\s*=\s*'([^']+)'", role["relevant"] or "")) or crops
        assert crop_gate(roles["inflorescence"]) == crops and str(roles["inflorescence"]["repeat_count"]) == "1"
        assert roles[DATES[0]]["hint"] == "First female flower in the case of pumpkin"
        assert roles[DATES[1]]["label"] == "Date at 50% flowering"
        assert all(roles[k]["type"] == "date" and roles[k]["required"] == "true" for k in DATES)
        assert crop_gate(roles[DATES[0]]) == crops
        assert crop_gate(roles[DATES[1]]) == (crops - {"Pumpkin"} if season == 1 else crops)
        if season == 1:
            assert roles["stalk_length"]["type"] == "decimal" and "stalk_details" not in roles
            assert crop_gate(roles["stalk_length"]) == STALK_CROPS
            assert "(cm)" in roles["stalk_length"]["label"] and roles["stalk_length"]["constraint"] == ". > 0"
        else:
            assert crop_gate(roles["inflorescence_stalk_sample"]) == STALK_CROPS
            assert roles["inflorescence_stalk_sample"]["constraint"] == ". > 0"
            assert roles["stalk_details"]["repeat_count"] == "${inflorescence_stalk_sample}"
            assert roles["stalk_details"]["relevant"] == "${inflorescence_stalk_sample} > 0"
            assert roles["stalk_position"]["calculation"] == "position(..)"
            assert "(cm)" in roles["sample_stalk_length"]["label"] and roles["sample_stalk_length"]["constraint"] == ". > 0"
            assert roles["stalk_length"]["calculation"] == "round((sum(${sample_stalk_length}) div ${inflorescence_stalk_sample}), 2)"
        assert set(ev["labels"]) == {n for n, r in roles.items() if r["type"].startswith("select_")}
        for q in ev["labels"]:
            role = roles[q]
            assert role["required"] == "true"
            assert role["type"].startswith("select_multiple ") == (q in ev["multiselect"])
            filters = re.findall(r"([a-z_]+_filter)\s*=", role["choice_filter"] or "")
            for crop in crops:
                eligible = crop in crop_gate(role)
                expected = {r["label"] for r in menus[role["type"].split()[1]]
                            if eligible and (not filters or crop in [r[f] for f in filters])}
                actual = availability[season, crop, q]
                assert actual and all(r["question_applicable"] == eligible for r in actual)
                assert {r["option"] for r in actual if r["offered"]} == expected
        with load_book(src["raw"]) as raw:
            inflo = groups(worksheet(raw, "inflorescence"), lambda r: r["survey_id"])
            repeats = groups(worksheet(raw, "stalk_details"), lambda r: r["survey_id"]) if season > 1 else {}
        for b in (r for r in ev["beds"] if r["season"] == season):
            sid, bid = survey_key(b), b["bed_id"]
            raw_rows = inflo[sid]
            assert len(raw_rows) == 1, (season, sid)
            source = raw_rows[0]
            for n in DATES:
                raw_value, clean = calendar(source[n]), calendar(b[n])
                if raw_value != clean:
                    assert corrections[season, sid, n] == (raw_value, clean)
                    date_dispositions.append((season, sid, n))
            for q in ev["labels"]:
                if (bid, q) in answers:
                    options = {r["option"] for r in availability[season, b["species_group"], q] if r["offered"]}
                    selected = source[q].split(",") if q in ev["multiselect"] else [source[q]]
                    assert len(selected) == len(set(selected)) and set(selected) <= options
                    assert set(selected) == set(answers[bid, q]["selected"])
                else:
                    assert source[q] in (None, "")
            if (bid,) not in stalks:
                continue
            r = stalks[bid,]
            if season == 1:
                assert float(source["stalk_length"]) == r["stalk_length_cm_mean"] == 1
            else:
                assert len(repeats[sid]) == int(source["inflorescence_stalk_sample"]) == 10
                for x in repeats[sid]:
                    near(float(x["sample_stalk_length"]), samples[bid, int(x["stalk_position"])]["stalk_length_cm"])
    return len(date_dispositions)


@contextmanager
def load_book(path):
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        yield book
    finally:
        book.close()


def verify_frozen(ev):
    with load_book("data/processed/tlv_analysis_ready.xlsx") as book:
        fields = index(worksheet(book, "field_units"), ["bed_id"])
        batches = index(worksheet(book, "germination"), ["batch_id"])
        status = index(worksheet(book, "field_question_status"), ["bed_id", "question"])
        selections = index(worksheet(book, "categorical_answers"), ["bed_id", "question"])
        samples = index(worksheet(book, "stalk_details"), ["sample_id"])
        stalks = index(worksheet(book, "stalk_summary"), ["bed_id"])
        stage = [r for r in worksheet(book, "assessment_coverage") if r["stage"].lower() == "inflorescence"]
    assert len(stage) == len(fields) == len(ev["beds"]) == 702
    assert all(r["expected"] and r["present"] for r in stage)
    assert {r["bed_id"] for r in ev["beds"]} == {k[0] for k in fields}
    answers = index(ev["answers"], ["bed_id", "question"])
    assert len(answers) == len(ev["answers"]) == 738
    for r in ev["beds"]:
        bid = r["bed_id"]
        field = fields[bid,]
        origin = batches[r["batch_id"],]
        assert all(r[k] == field[k] for k in (*KEYS, "block", "batch_id"))
        assert all(r[k] == origin[k] for k in KEYS)
        sowing = calendar(origin["sowing_date"])
        assert calendar(r["sowing_date"]) == sowing
        d1, d50 = (calendar(field[k]) for k in DATES)
        structural = r["season"] == 1 and r["species_group"] == "Pumpkin"
        assert (d50 is None) == structural and d1 is not None
        assert status[bid, DATES[0]]["status"] == "observed_valid"
        assert status[bid, DATES[1]]["status"] == ("structural_not_applicable" if structural else "observed_valid")
        assert tuple(calendar(r[k]) for k in DATES) == (d1, d50)
        expected = ((d1 - sowing).days, None if structural else (d50 - sowing).days,
                    None if structural else (d50 - d1).days)
        assert tuple(r[k] for k in METRICS) == tuple(field[k] for k in METRICS) == expected
        for q in ev["labels"]:
            if (bid, q) not in answers:
                assert status[bid, q]["status"] == "structural_not_applicable"
                continue
            assert status[bid, q]["status"] == "observed_valid"
            x = answers[bid, q]
            selected = json.loads(selections[bid, q]["selection_set"]) if q in ev["multiselect"] else [field[q]]
            assert x["state"] == " + ".join(sorted(selected)) and set(x["selected"]) == set(selected)
            assert all(x[k] == r[k] for k in ("season", "location", "species_group", "entry_name", "block"))
    groups_bed = groups(ev["beds"], lambda r: (r["entry_id"], *setting(r)))
    assert len(groups_bed) == len(ev["settings"]) == 234
    for row in ev["settings"]:
        b = groups_bed[row["entry_id"], *setting(row)]
        assert {r["block"] for r in b} == {1, 2, 3}
        for k in METRICS:
            x = [r[k] for r in b if r[k] is not None]
            stats = [len(x), median(x), min(x), max(x)] if x else [0, None, None, None]
            assert [row[k + "_" + n] for n in ("n", "median", "min", "max")] == stats
    assert len(samples) == len(ev["stalk_samples"]) == 1680
    assert len(stalks) == len(ev["stalk_beds"]) == 252
    for r in ev["stalk_samples"]:
        x = samples[r["sample_id"],]
        assert all(r[k] == x[k] for k in (*KEYS, "bed_id", "sample_position", "block"))
        near(r["stalk_length_cm"], x["stalk_length_cm"])
    stalk_rows = groups(ev["stalk_samples"], lambda r: r["bed_id"])
    for r in ev["stalk_beds"]:
        bid = r["bed_id"]
        x = stalks[bid,]
        assert all(r[k] == x[k] for k in (*KEYS, "bed_id", "measurement_basis", "stalk_length_cm_n_valid"))
        if r["season"] == 1:
            assert bid not in stalk_rows and r["stalk_length_cm_iqr"] is None
            assert r["measurement_basis"] == "direct_S1_aggregate" and x["stalk_length_cm_mean"] == 1
        else:
            z = [v["stalk_length_cm"] for v in stalk_rows[bid]]
            assert len(z) == r["stalk_length_cm_n_valid"] == 10 and r["measurement_basis"] == "repeated_samples"
            q1, _, q3 = quantiles(z, n=4, method="inclusive")
            for name, expected in (("mean", mean(z)), ("iqr", q3 - q1)):
                near(r["stalk_length_cm_" + name], expected)
                near(x["stalk_length_cm_" + name], expected)
    stalk_groups = groups(ev["stalk_beds"], lambda r: (r["entry_id"], *setting(r)))
    assert len(stalk_groups) == len(ev["stalk_settings"]) == 84
    for r in ev["stalk_settings"]:
        b = stalk_groups[r["entry_id"], *setting(r)]
        x = [v["stalk_length_cm_mean"] for v in b]
        assert r["n"] == len(x) == 3
        for k, fn in (("centre", median), ("low", min), ("high", max)):
            near(r[k], fn(x))
        if r["season"] > 1:
            near(r["spread"], median(v["stalk_length_cm_iqr"] for v in b))
        else:
            assert r["spread"] is None


TIMING_READ = {
    "African Nightshade": "The two entries reversed site order together. First flowering was earlier at Emmaloba in Seasons 1 and 3 and earlier at Essunza in Season 2. At Emmaloba in Season 2, Broad leaves reached first flowering on Day 68 and Solanum scabrum GBK 054177M1 on Day 77 by the bed medians. At Essunza in that season both medians were Day 59. The entry contrast therefore depended on which site was compared.",
    "Amaranth": "All 13 entries first flowered earlier at Emmaloba in Season 1 and earlier at Essunza in Season 2. Season 3 split the entries by direction. Amaranthus cruentus GBK 043257M1 had the latest first-flowering median in five of six settings. At Emmaloba in Season 2 its median was Day 106, with bed dates from Day 100 to Day 106. The next latest entry median was Day 71. The separation persisted at 50% flowering, although the median same-bed interval for A. cruentus was four days there.",
    "Cowpea": "Wakamba and Sword-like leaves switched from earlier first flowering at Emmaloba in Season 1 to earlier first flowering at Essunza in Seasons 2 and 3. Elanda and Injofu started earlier at Essunza in all three seasons. In Season 2 at Essunza, Sword-like leaves had the earliest first and 50% flowering medians, on Days 43 and 47. Its paired interval had a median of four days, compared with eight days for Elanda in that setting.",
    "Crotalaria": "All four entries first flowered earlier at Emmaloba in Season 1 and at Essunza in Season 2. In Season 3 they split two each way. Milulu spanned Day 61 to Day 88 by the first-flowering medians, both at Emmaloba, and moved from earliest among the four entries there in Season 1 to latest in Season 2. In Season 3 at Emmaloba, Crotalaria lanceolata GBK 054123M1 started six days ahead of Milulu by the medians, yet both reached 50% flowering on Day 80.",
    "Ethiopian kales": "The sole entry had a median first-flowering day of 100 at Essunza in Season 1, 48 days later than at Emmaloba. The other five setting medians spanned Days 52 to 60. At Essunza in Season 1, the three beds reached first flowering on Days 97 to 100 and 50% flowering on Days 106 to 116. The 48-day site contrast therefore describes a specific season. The later site contrasts were four days and one day in the opposite direction.",
    "Jute mallow": "The seven entry medians at Emmaloba in Season 1 span six days for first flowering and nine days for the paired intervals. At Essunza in Season 2, Corchorus tridens GBK 010918M1 had the latest first-flowering median (Day 84) and a four-day median interval. Green stem started earlier (Day 68) but took a median of 14 days to reach the later threshold on the same bed. Timing to onset and timing from onset distinguish different aspects of development.",
    "Pumpkin": "Cucurbita pepo GBK 054190M1 had the earliest and latest first female flowering medians in the crop, Days 48 and 129, both at Emmaloba in different seasons. In Season 2 at that site, its first female flowering dates ranged from Days 102 to 130 across three beds. Its paired interval median was five days, compared with 22 days for Pumpkin C in the same setting. Only Seasons 2 and 3 contribute to comparisons of the later threshold.",
    "Spider plant": "All three entries first flowered earlier at Emmaloba in every season. The site lead was 16 to 26 days in Season 1 and two to eight days in Season 3. At Emmaloba in Season 1, the bed medians put Cleome gynandra GBK 028542M1 at first flowering seven days before Red stem, but at 50% flowering 12 days after it. Their median same-bed intervals were 23 and four days. An early first flower did not guarantee an early 50% date in this setting.",
}


def timing_plot(path, entries, summaries, crop):
    """Show independent event centres and bed ranges, with sites on distinct lanes."""
    width, plot_left, panel, step = 1640, 426, 395, 83
    plot_top, axis_y = 65, 65 + len(entries) * step
    image = Image.new("RGB", (width, axis_y + 76), "white")
    draw = ImageDraw.Draw(image)
    body, small, strong = font(27), font(26), font(30, True)
    vals = [r[k + "_" + edge] for entry in summaries.values() for r in entry.values()
            for k in METRICS[:2] for edge in ("min", "max") if r[k + "_n"]]
    tick = 10 if max(vals) - min(vals) <= 50 else 20
    low, high = min(vals) // tick * tick, (max(vals) + tick - 1) // tick * tick
    for i, e in enumerate(entries):
        y = plot_top + step * i
        if i % 2 == 0:
            draw.rectangle((0, y, width - 1, y + step - 1), fill="#eff5f0")
        label = public(e)
        if draw.textlength(label, font=body) > 327:
            a, b = label.rsplit(" GBK ", 1)
            label = a + "\nGBK " + b
        draw.multiline_text((3, y + step // 2), label, font=body, fill=INK, anchor="lm", spacing=2)
        draw.text((403, y+21), "EM", font=small, fill=MUTED, anchor="rm")
        draw.text((403, y+61), "ES", font=small, fill=MUTED, anchor="rm")
    for season in (1, 2, 3):
        left = plot_left + (season - 1) * panel
        def px(v):
            return left + (panel - 48) * (v - low) / (high - low)
        draw.text((left + (panel - 48) / 2, 22), f"Season {season}", font=strong, fill=INK, anchor="mt")
        for d in range(low, high + 1, tick):
            x = px(d)
            draw.line((x, plot_top, x, axis_y), fill="#d5e1d8", width=2)
            draw.text((x, axis_y+8), str(d), font=small, fill=MUTED, anchor="mt")
        for i, entry in enumerate(entries):
            for j, site in enumerate(SITES):
                r = summaries[entry][season, site]
                y = plot_top + step * i + 20 + j * 40
                for k, name in enumerate(METRICS[:2]):
                    if not r[name + "_n"]:
                        continue
                    c = ("#176453", "#685689")[k]
                    a, m, b = (px(r[name + "_" + v]) for v in ("min", "median", "max"))
                    h = y + (k*2 - 1)*8
                    draw.line((a, h, b, h), fill=c, width=3)
                    for x in (a, b):
                        draw.line((x, h-4, x, h+4), fill=c, width=2)
                    if k:
                        draw.polygon([(m,h-7),(m+7,h),(m,h+7),(m-7,h)], fill="white", outline=c, width=3)
                    else:
                        draw.ellipse((m-6,h-6,m+6,h+6), fill=c)
    draw.text((1010, axis_y+68), "Days after sowing", font=body, fill=INK, anchor="ms")
    image.save(path)


def timing_cell(row, metric):
    if not row[metric + "_n"]:
        return "Not asked"
    m, lo, hi = [row[metric + "_" + stat] for stat in ("median", "min", "max")]
    return f"{m}[{lo}–{hi}]"


def site_summary(p, crop, names, z, continued):
    subject = public(crop) + (" continued" if continued else "")
    p.heading(subject + " flowering values", 2 if len(names) <= 2 else 1, new=len(names) > 2)
    p.ref("Table", " gives the medians and bed ranges for both flowering events and their paired interval.")
    rows = []
    for entry in names:
        for label, k in zip(("First", "50%", "Gap"), METRICS, strict=True):
            rows.append([public(entry) if k == METRICS[0] else "", label,
                         *[timing_cell(z[entry][st], k) for st in SETTINGS]])
    p.table(f"Flowering dates and paired intervals for {subject}",
            ["Entry", "Metric", *HEAD], rows, [28, 12.5, 22.25, 22.25, 22.25, 22.25, 22.25, 22.25],
            "Values show the median followed by the observed minimum and maximum in brackets across three beds. First and 50% are days after sowing. "
            "Gap is days between events on the same bed. EM = Emmaloba. ES = Essunza." +
            (" First = first female flower. Not asked identifies the 50% date and resulting interval unavailable under the Season 1 form." if crop == "Pumpkin" else ""))
    table = p.doc.tables[-1]
    margins = xml("tblCellMar")
    for side in ("left", "right"):
        margins.append(xml(side, w=40, type="dxa"))
    table._tbl.tblPr.append(margins)
    for i, row in enumerate(table.rows[1:]):
        for cell in row.cells:
            shade = cell._tc.tcPr.find(qn("w:shd"))
            shade.set(qn("w:fill"), "F3F7F4" if (i // 3) % 2 == 0 else "FFFFFF")
            cell.paragraphs[0].paragraph_format.keep_with_next = i % 3 != 2


def site_differences(p, crop, names, z, continued):
    subject = public(crop) + (" continued" if continued else "")
    p.ref("Table", " shows how much earlier or later each entry reached first flowering at Emmaloba compared with Essunza.")
    rows = []
    for e in names:
        vals = [z[e][s, SITES[0]][METRICS[0]+"_median"] - z[e][s, SITES[1]][METRICS[0]+"_median"] for s in (1,2,3)]
        rows.append([public(e), *[f"{d:+d}" if d else "0" for d in vals]])
    p.table(f"Site differences in first flowering for {subject}",
            ["Entry", "Season 1 (days)", "Season 2 (days)", "Season 3 (days)"],
            rows, [76, 32, 33, 33],
            "Emmaloba median minus Essunza median. Each site median uses three beds. Negative values indicate earlier flowering at Emmaloba." +
            (" First flowering refers to the first female flower." if crop == "Pumpkin" else ""))


def intro(p, ev, crops):
    p.para("VIHIGA TLV CATALOGUE  /  RESULTS", "Caption")
    p.para("Inflorescence and flowering", "Title")
    p.para("The same entry could reach first flowering earlier at one site in one season and earlier at the other site in the next. The first-flowering date and the time from first to 50% flowering also describe different parts of development. The dates, paired intervals, flower colours and inflorescence stalk measurements below retain the site, season and measurement basis of each observation.")
    p.heading("Flowering records and how to read them", 2)
    p.para("Day 0 is the recorded sowing date of the corresponding crop entry’s nursery batch at that site in that season. The field bed is the observation unit. The forms asked for the first flower and the date at 50% flowering. For pumpkin the first date refers to the first female flower. The later-season 50% question uses the general wording, “Date at 50% flowering.” The Season 1 pumpkin form did not ask that question.")
    complete = [r for r in ev["settings"] if r[METRICS[2] + "_n"]]
    differing = sum(r[METRICS[2] + "_median"] != r[METRICS[1] + "_median"] - r[METRICS[0] + "_median"]
                    for r in complete)
    p.para("The paired interval subtracts the first date from the 50% date on each bed before taking the median across beds. "
           f"This gave a different result from subtracting the two event medians in {differing} of {len(complete)} entry-by-setting summaries. "
           "Each summary uses the three beds for one entry, site and season. The minimum and maximum describe the observed spread of those beds.")
    p.ref("Table", " shows where all dates and paired intervals were available.")
    rows = []
    for crop in crops:
        r = [b for b in ev["beds"] if b["species_group"] == crop]
        rows.append([public(crop), len(r)//18, len(r), *[sum(b[m] is not None for b in r) for m in METRICS]])
    rows.append(["All crops", 39, 702, 702, 672, 672])
    p.table("Flowering records by crop and event",
            ["Crop", "Entries", "Beds", "First date", "50% date", "Paired intervals"], rows,
            [47, 17, 17, 28, 28, 37],
            "Counts of beds. Pumpkin has 30 Season 1 beds on which the 50% date was outside the questionnaire. All eligible beds had both dates.")
    p.para("The signed site difference subtracts the Essunza median from the Emmaloba median for the same entry in the same season. Each site median summarizes its three beds. Calendar dates and individual bed records are available in the searchable companion.", "Caption")


def timing_section(p, ev, crops):
    for crop in crops:
        g = groups((r for r in ev["settings"] if r["species_group"] == crop), lambda r: r["entry_name"])
        z = {e: {setting(r): r for r in rows} for e, rows in g.items()}
        names = sorted(z)
        chunks = [names[:6], names[6:]] if len(names) > 7 else [names]
        with TemporaryDirectory(dir=OUT) as tmp:
            chart = Path(tmp) / "flowering.png"
            for i, subset in enumerate(chunks):
                p.heading(public(crop) + (" flowering continued" if i else " flowering"), new=True)
                if i == 0:
                    p.para(TIMING_READ[crop])
                p.ref("Figure", " places the two flowering events on the same sowing-aligned scale for each site and season.")
                timing_plot(chart, subset, z, crop)
                p.figure(chart, f"Flowering dates by entry and setting for {public(crop)}" + (" continued." if i else "."),
                         "Green circle = first flower. Purple diamond = 50% flowering. Symbols mark the median of three beds and each capped line gives their observed minimum and maximum. EM = Emmaloba. ES = Essunza." +
                         (" First flower refers to the first female flower. The Season 1 form did not ask for the 50% date." if crop == "Pumpkin" else ""))
                site_differences(p, crop, subset, z, bool(i))
                site_summary(p, crop, subset, z, bool(i))


DESCRIPTOR_READ = {
    "Amaranth": "Green was recorded alone in 148 of 234 beds, Green with Red in 32, Red alone in 30 and Purple alone in 24. Purple was offered in Seasons 2 and 3, so the three-season counts describe the recorded responses under changing choice lists. Livokoi was the only amaranth entry with different colour sets among the three beds within one setting. At Essunza in Season 3, two beds recorded Green with Red and one recorded Green alone.",
    "Cowpea": "Elanda was Mauve-pink on all 18 beds. Injofu and Wakamba each recorded Mauve-pink on nine beds, with Violet and White respectively on their other nine. Sword-like leaves was the only entry with a joint colour response, Violet with White, in six of its 18 beds. The other 12 recorded Mauve-pink.",
    "Crotalaria": "Yellow alone was recorded on all 72 beds across the four entries and six settings. Other colours were offered in every season. The common flower-colour score provided no distinction among the entries in this collection.",
    "Ethiopian kales": "All 18 beds recorded Intermediate stalk branching. Both sites recorded Green in Season 1. Light-green was first offered in Season 2 and was recorded on all six beds that season. In Season 3, Emmaloba recorded Light-green and Essunza recorded Green. The Season 3 site contrast uses the same set of choices at both sites.",
    "Pumpkin": "All 15 beds at Essunza in Season 1 were Pale yellow. At Emmaloba that season only Cucurbita pepo GBK 054190M1 was Pale yellow, on its three beds. All 60 beds in Seasons 2 and 3 were Yellow. The same choices were offered throughout, and the difference was concentrated in one site-season. Morning and Dioecious were recorded on all 90 beds. Dioecious is the selected questionnaire category. Its biological interpretation requires plant-level verification of flower sexes and their distribution.",
    "Spider plant": "All 54 beds recorded White together with either Pink or Purple. Cleome gynandra GBK 028542M1 was always Pink with White and Red stem was always Purple with White, each on 18 beds. Tall broad leaves was Pink with White on 15 beds and Purple with White on three. The shared White selection alone cannot show these entry differences.",
}


def colour_key(p, code):
    para = p.para("", "Caption")
    for i, (state, short) in enumerate(code.items()):
        if i:
            para.add_run("   |   ")
        for hue in state.split(" + "):
            color = para.add_run("□" if hue == "White" else "■")
            color.font.color.rgb = RGBColor.from_string("657167" if hue == "White" else COLOURS[hue])
        para.add_run(f" {short} {state}")


def descriptor_section(p, ev, crops):
    g = groups(ev["answers"], lambda r: r["species_group"])
    p.heading("Flower and stalk descriptors", new=True)
    p.para("Five questionnaire descriptors apply to six crops. African nightshade and jute mallow contributed flowering dates, and their forms had no applicable flower or stalk descriptor in this section. A colour set records the options selected together for a single bed. The tables count full response sets so the same bed contributes once to each descriptor.")
    p.ref("Table", " lists the choices available in each questionnaire period. The only changes were to stalk colour.")
    av = groups([r for r in ev["availability"] if r["offered"]],
                lambda r: (r["species_group"], r["question"], r["season"]))
    rows = []
    for crop in crops:
        for q in ev["labels"]:
            menus = [sorted(r["option"] for r in av[crop, q, s]) for s in (1, 2, 3)]
            if not menus[0]:
                assert all(not m for m in menus)
                continue
            assert menus[1] == menus[2]
            rows.append([public(crop), ev["labels"][q], ", ".join(menus[0]),
                         "Same choices" if menus[0] == menus[1] else "Season 1 choices plus " + ", ".join(sorted(set(menus[1]) - set(menus[0])))])
    p.table("Seasonal choice availability for flower and stalk descriptors",
            ["Crop", "Descriptor", "Season 1 choices", "Seasons 2 and 3 choices"], rows, [27, 39, 63, 45],
            "The choices shown were offered under the crop filters. Offered choices and recorded responses are separate quantities.")
    for crop in crops:
        if crop not in g:
            continue
        by_q = groups(g[crop], lambda r: r["question"])
        p.heading(public(crop) + (" recorded stalk traits" if crop in STALK_CROPS else " recorded flower traits"),
                  new=crop not in {"Crotalaria", "Pumpkin"})
        p.para(DESCRIPTOR_READ[crop])
        shared = [[ev["labels"][q], v[0]["state"], f"{len(v)}/{len(v)}"]
                  for q, v in by_q.items() if len({r["state"] for r in v}) == 1]
        if shared:
            p.ref("Table", " shows the recorded states shared across all entries and settings of this crop.")
            p.table(f"Shared recorded responses for {public(crop)}", ["Descriptor", "Response", "Beds with response"],
                    shared, [76, 58, 40], "Each count covers all three seasons and both sites.")
        for q in by_q:
            v = by_q[q]
            states = sorted({r["state"] for r in v})
            if len(states) == 1:
                continue
            code = {v: f"C{i}" for i, v in enumerate(states, 1)}
            colour_key(p, code)
            by_entry = groups(v, lambda r: (r["entry_name"], *setting(r)))
            entries = sorted({r["entry_name"] for r in v})
            rows = []
            for entry in entries:
                cells = []
                for st in SETTINGS:
                    ct = Counter(r["state"] for r in by_entry[entry, *st])
                    assert sum(ct.values()) == 3
                    cells.append("\n".join(f"{code[s]} {n}/3" for s, n in sorted(ct.items())))
                rows.append([public(entry), *cells])
            p.ref("Table", " gives the observed response sets and bed counts for each entry and setting.")
            p.table(f"{ev['labels'][q]} by entry and setting for {public(crop)}",
                    ["Entry", *HEAD], rows, [57, 19.5, 19.5, 19.5, 19.5, 19.5, 19.5],
                    "Counts are out of three beds. EM = Emmaloba. ES = Essunza. " +
                    " · ".join(f"{short} = {state}" for state, short in code.items()) + ".")


def stalk_section(p, ev):
    p.heading("Inflorescence stalk length", new=True)
    p.para("The forms collected stalk length for amaranth and Ethiopian kales. Season 1 supplied one direct centimetre value per bed. The source shows 1.00 cm on all 78 amaranth beds and all six Ethiopian kales beds. The direct values are retained as recorded. Their uniformity and their separation from the later repeated observations leave their measurement interpretation unresolved.")
    p.para("In Seasons 2 and 3, each bed supplied ten individual stalk lengths. The bed mean gives one summary per bed. The within-bed interquartile range describes the central half of those individual stalk lengths. Three bed means contribute to each setting median. Each setting table also gives the median of the three within-bed interquartile ranges.")
    p.ref("Table", " separates the direct values from the later bed means and gives the observed spread on each measurement basis.")
    by_season = groups(ev["stalk_beds"], lambda r: (r["species_group"], r["season"]))
    rows = []
    for (crop, season), b in sorted(by_season.items()):
        x = [r["stalk_length_cm_mean"] for r in b]
        rows.append([public(crop), season, "Direct bed value" if season == 1 else "Mean of ten stalks",
                     len(x), "No repeats" if season == 1 else 10*len(x),
                     f"{median(x):.2f}", f"{min(x):.2f} to {max(x):.2f}"])
    p.table("Stalk lengths and measurement support by crop and season",
            ["Crop", "Season", "Basis", "Beds", "Stalk repeats", "Median (cm)", "Bed range (cm)"],
            rows, [30, 15, 31, 14, 22, 24, 38],
            "For Season 1 the range and median describe direct bed records. For Seasons 2 and 3 they describe the bed means.")
    p.para("The amaranth median across beds was 69.78 cm in Season 2 and 50.55 cm in Season 3. The two observed ranges overlap from 42.53 to 125.68 cm. The six Ethiopian kales bed means in each season had disjoint ranges, 45.03 to 54.95 cm in Season 2 and 55.14 to 66.97 cm in Season 3. These contrasts use the same repeat-based protocol in both seasons.")
    p.heading("Site differences under the repeat protocol", 2, new=True)
    p.para("Emmaloba had longer median stalks for eight of 13 amaranth entries in Season 2 and 12 of 13 in Season 3. The median of the 13 signed differences was 1.14 cm in Season 2 and 19.40 cm in Season 3. Amaranthus dubius GBK 032298M1 had the longest entry median at Emmaloba in both seasons, and its median exceeded the Essunza median by more than 50 cm in each. The single Ethiopian kales entry had a small contrast in opposite directions, with Emmaloba 3.71 cm shorter in Season 2 and 1.61 cm longer in Season 3.")
    p.ref("Figure", " shows the size and direction of each entry’s site difference in the two seasons with repeated stalk measurements.")
    with TemporaryDirectory(dir=OUT) as tmp:
        chart = Path(tmp) / "stalks.png"
        stalk_site_plot(chart, ev)
        p.figure(chart, "Site differences in repeat-based stalk length for amaranth and Ethiopian kales.",
                 "Each point is the Emmaloba setting median minus the Essunza setting median. Each setting median uses three bed means of ten stalks each. Positive values indicate longer stalks at Emmaloba. The dashed line indicates zero difference.")
    for crop in ("Amaranth", "Ethiopian kales"):
        z = groups((r for r in ev["stalk_settings"] if r["species_group"] == crop), lambda r: r["entry_name"])
        names = sorted(z)
        p.heading(public(crop) + " stalk length by entry and setting", new=True)
        p.para("The two Season 1 settings each had three direct records of 1.00 cm for every entry in this crop. The four later settings below use the repeat protocol.")
        if crop == "Ethiopian kales":
            p.para("At Emmaloba in Season 3, the three bed means spanned 1.58 cm, while the typical within-bed interquartile range was 4.60 cm. The narrow range among bed means still allowed variation among individual stalks.")
        p.ref("Table", " gives the centre and spread of stalk length in each later setting for every entry.")
        rows = []
        for e in names:
            by_st = {setting(r): r for r in z[e]}
            cells = []
            for st in SETTINGS[2:]:
                a = by_st[st]
                cells.append(f'{a["centre"]:.2f}\n{a["low"]:.2f}–{a["high"]:.2f}\nIQR {a["spread"]:.2f}')
            rows.append([public(e), *cells])
        p.table(f"Repeat-based stalk lengths by setting for {public(crop)}",
                ["Entry", *HEAD[2:]], rows, [48, 31.5, 31.5, 31.5, 31.5],
                "Values are centimetres. Each cell shows the median and then the minimum–maximum of three bed means. "
                "IQR is the median of the three within-bed interquartile ranges of ten stalks each. EM = Emmaloba. ES = Essunza.")


def stalk_site_plot(path, ev):
    entries = groups([r for r in ev["stalk_settings"] if r["season"] > 1], lambda r: r["entry_name"])
    rows = []
    for name, values in sorted(entries.items(), key=lambda item: (item[1][0]["species_group"], item[0])):
        z = {setting(r): r["centre"] for r in values}
        rows.append((public(name), [z[s, SITES[0]] - z[s, SITES[1]] for s in (2, 3)]))
    max_delta = max(abs(d) for _, values in rows for d in values)
    limit = (int(max_delta) // 20 + 1) * 20
    w, step, top = 1640, 53, 78
    bottom = top + len(rows)*step
    img = Image.new("RGB", (w, bottom + 100), "white")
    d = ImageDraw.Draw(img)
    normal, small, bold = font(28), font(26), font(30, True)
    for i, (name, _) in enumerate(rows):
        y = top + step*i
        if i % 2 == 0:
            d.rectangle((0, y, w, y+step-1), fill="#eff5f0")
        d.text((4, y+step//2), name, font=normal, fill=INK, anchor="lm")
    for j, season in enumerate((2, 3)):
        left = 580 + 530*j
        def px(x):
            return left + (x + limit) * 470 / (2*limit)
        d.text((px(0), 28), f"Season {season}", font=bold, fill=INK, anchor="mt")
        for tick in range(-limit, limit+1, 20):
            x = px(tick)
            if tick == 0:
                for y in range(top, bottom, 14):
                    d.line((x,y,x,min(y+7,bottom)), fill="#58736a", width=3)
            else:
                d.line((x,top,x,bottom), fill="#d5e1d8", width=2)
            d.text((x, bottom+12), str(tick), font=small, fill=MUTED, anchor="mt")
        for i, (_, values) in enumerate(rows):
            x, y = px(values[j]), top + i*step + step//2
            d.ellipse((x-8,y-8,x+8,y+8), fill="#176453")
    d.text((1078, bottom+76), "Emmaloba minus Essunza (cm)", font=normal, fill=INK, anchor="ms")
    img.save(path)


def main():
    filterwarnings("ignore", message="Workbook contains no default style")
    ev = json.loads((OUT / "inflorescence-evidence.json").read_text(encoding="utf-8"))
    assert ev["freeze"] == "1.0.0"
    verify_frozen(ev)
    reconciled = verify_sources(ev)
    crops = list(dict.fromkeys(r["species_group"] for r in ev["entries"]))
    assert set(crops) == set(TIMING_READ)
    p = VegetativeProof("Inflorescence and flowering", "flower")
    intro(p, ev, crops)
    timing_section(p, ev, crops)
    descriptor_section(p, ev, crops)
    stalk_section(p, ev)
    p.heading("Reading flowering alongside later development", 2)
    p.para("First flowering marks the recorded onset. The 50% date shows when flowering was more widely expressed, and the paired interval records the time between them within the bed. These measures help distinguish entries that start early from those that progress quickly after onset. Fruit development and harvest add later events for the crops and seasons where those stages were recorded.")
    baseline = ORIGINAL_REPORT
    identities = {(c.author, c.initials) for c in Document(baseline).comments}
    assert len(identities) == 1
    author, initials = identities.pop()
    p.doc.add_comment(p.doc.paragraphs[1].runs,
                      text="Update exhibit numbering after integration with the catalogue.",
                      author=author, initials=initials)
    p.doc.core_properties.title = "Inflorescence and flowering"
    with TemporaryDirectory(dir=OUT) as tmp:
        candidate = Path(tmp) / PROOF.name
        p.doc.save(candidate)
        tables, refs = p.verify_saved(candidate)
        candidate.replace(PROOF)
    print(f"Verified 702 field beds, 672 paired intervals, 738 descriptor responses, 252 stalk beds and 1,680 stalk repeats. Reconciled {reconciled} source date differences.")
    print(f"Reopened the saved proof and verified all cells in {tables} tables and {refs} native caption references.")


if __name__ == "__main__":
    main()
