"""Write the Vegetative Results proof from the frozen catalogue evidence."""

import json
import math
import re
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path
from statistics import mean, median, quantiles, stdev
from tempfile import TemporaryDirectory

from docx import Document
from docx.oxml.ns import qn
from openpyxl import load_workbook
from PIL import Image, ImageDraw, ImageFont

from write_germination_proof import ORIGINAL_REPORT, OUT, Proof, public, worksheet

SITES = ("Emmaloba", "Essunza")
SETTINGS = [(s, site) for s in (1, 2, 3) for site in SITES]
HEAD = [f"S{s}\n{'EM' if site == 'Emmaloba' else 'ES'}" for s, site in SETTINGS]
INK, MUTED = "#18352E", "#47655C"
SITE_COLOURS = ("#176453", "#A15123")
LEVELS = ("organs", "beds", "settings")
LEVEL_COLOURS = ("#176453", "#BD8B40", "#625588")
PROOF = OUT / "vegetative-section.docx"


class VegetativeProof(Proof):
    def __init__(self, title="Vegetative characteristics", bookmark_prefix="veg"):
        super().__init__(title, bookmark_prefix)
        self.expected_tables = []

    def table(self, title, headers, rows, widths, note=""):
        self.expected_tables.append([[str(value) for value in row] for row in [headers, *rows]])
        super().table(title, headers, rows, widths, note)

    def verify_saved(self, path):
        saved = Document(path)
        assert [[[cell.text for cell in row.cells] for row in table.rows]
                for table in saved.tables] == self.expected_tables
        root = saved.element
        bookmarks = {node.get(qn("w:name")) for node in root.xpath(".//w:bookmarkStart")}
        instructions = [node.get(qn("w:instr")).split() for node in root.xpath(".//w:fldSimple")]
        refs = Counter(parts[1] for parts in instructions if parts[0] == "REF")
        captions = Counter(parts[1] for parts in instructions if parts[0] == "SEQ")
        assert captions == self.n
        assert set(refs) == bookmarks
        assert sum(refs.values()) == sum(self.n.values())
        assert len(saved.inline_shapes) == self.n["Figure"]
        return len(saved.tables), sum(refs.values())

CATEGORICAL = {
    "African Nightshade": "Both entries shared every recorded vegetative state across their 36 beds. These four scores therefore offer no distinction between the two entries in this collection.",
    "Amaranth": "Erect was recorded in 233 of 234 beds. The exception was one bed of Amaranthus dubius GBK 032298M1 at Emmaloba in Season 3. Branching varied more. Beds within a setting always agreed for branching, although three entries changed branching response across settings. The categories describe the recorded branching pattern.",
    "Cowpea": "Elanda was Twining on all 18 beds, and the other three entries were Erect on all 54. Elanda was Ovate on all three Essunza beds in Seasons 1 and 3 and Ovate lanceolate in the other four settings. The pooled counts are 6 of 18 Ovate and 12 of 18 Ovate lanceolate. The setting matrix preserves that difference.",
    "Crotalaria": "All entries were scored Lineate for leaf shape. Stem colour distinguished consistently Green Crotalaria ochroleuca GBK 054083M1 from consistently Greenish-purple Milulu. Crotalaria lanceolata GBK 054123M1 was Greenish-purple at both sites in Season 1 and Green in later seasons. Mioma changed to Green at Essunza in Season 3.",
    "Ethiopian kales": "All five applicable responses agreed across the 18 beds of the sole entry. The recorded Obovate shape and Lyrate division describe different aspects of the sampled material. The six settings describe variation within this entry.",
    "Jute mallow": "All 126 beds were scored Green for leaf colour. Stem colour separated the consistently Green stem entry from the consistently Red purple Red stem entry. The one Green + Red purple answer was recorded together on one Corchorus trilocularis GBK 010984M1 bed at Emmaloba in Season 1.",
    "Pumpkin": "Angular stems and tendrils recorded as Present were shared across 90 beds. Pumpkin B was always Green and Pumpkin C always Dark green. Pumpkin A was Light green in five settings and Green at Essunza in Season 1. Bushy dominated the growth-habit observations.",
    "Spider plant": "Tall broad leaves was consistently Upright. Cleome gynandra GBK 028542M1 and Red stem were consistently Spread. Stem colour was recorded as Green + Purple on 51 of 54 beds, so the combination is widely shared and does not by itself distinguish these entries.",
}

QUANTITATIVE = {
    "African Nightshade": "The entries overlap broadly in blade size. The medians of the 18 bed means were 9.00 cm and 9.89 cm for length and 7.02 cm and 7.42 cm for breadth for Broad leaves and Solanum scabrum GBK 054177M1 respectively. The recorded name Broad leaves does not identify the broader entry by these pooled measurements. Setting-level differences account for 69.1% of the within-entry sum of squares for length.",
    "Amaranth": "Livokoi and Amaranthus spinosus GBK 054186M1 had short leaves in these observations, with medians of bed means of 5.50 cm and 6.04 cm. Their observed length ranges overlap. Amaranthus cruentus GBK 043257M1 had longer bed means, all above 10 cm. Amaranthus viridis GBK 054144M1 had comparatively broad leaves for their length, with a median bed ratio of 1.39, compared with 2.20 for A. cruentus.",
    "Cowpea": "Sword-like leaves had narrower leaflets in every observed bed. Its bed-mean breadth ranged from 1.41 to 2.18 cm, below 2.68 to 8.01 cm for the other entries combined. Lengths overlap. The consistently Lineate category and the narrow breadth measurements describe the same broad form distinction at different observation levels.",
    "Crotalaria": "Although all entries were Lineate, the measured geometry varied. Crotalaria lanceolata GBK 054123M1 had a median bed ratio of 5.21, compared with 3.63 for C. ochroleuca GBK 054083M1. Their bed ratios overlap, and the breadth ranges overlap across all four entries. The recorded class is therefore coarser than the paired measurements.",
    "Ethiopian kales": "In Season 2 at Emmaloba, all 30 breadth values were 0.20 to 0.60 cm across three beds. Essunza breadths in the same season were 5.10 to 10.00 cm. Source agreement establishes what was recorded. The unusually narrow measurements remain unresolved. Their effect is shown by the separate sensitivity result, and all six settings remain in the principal evidence.",
    "Jute mallow": "The paired measurements were specified at 50% flowering. Mtere 010983 and Mtere 011002 had median bed lengths of 9.23 and 7.45 cm, with overlapping ranges. The seven entries' breadth ranges also overlap. The median bed ratios for the Green stem and Red stem entries were 2.72 and 2.65, so the consistent difference in their stem-colour labels accompanies overlapping leaf geometry.",
    "Pumpkin": "All five entries overlap in measured leaf dimensions. Pumpkin A spans 20.19 to 41.11 cm in bed-mean length and includes both the smallest and largest bed means in the crop. The consistent leaf-colour difference between Pumpkin B and Pumpkin C therefore supplies a different kind of description from these overlapping dimensions.",
    "Spider plant": "Tall broad leaves had the highest median bed-mean length (5.65 cm), compared with about 5.0 cm for each of the other entries. Its breadth overlaps both Spread entries. The Upright plant-type distinction remains clear across beds, while the leaflet measurements overlap.",
}


def index(rows, fields):
    return {tuple(r[k] for k in fields): r for r in rows}


def groups(rows, key):
    result = defaultdict(list)
    for r in rows:
        result[key(r)].append(r)
    return result


def near(actual, expected):
    assert math.isclose(actual, expected, abs_tol=1e-10, rel_tol=1e-10), (actual, expected)


def setting(r):
    return r["season"], r["location"]


def verify_forms(ev):
    manifest = json.loads(Path("metadata/provenance/tlv_release_manifest.json").read_text(encoding="utf-8"))
    availability = groups(ev["availability"], lambda r: (r["season"], r["species_group"], r["question"]))
    for season, source in enumerate(manifest["source_versions"], 1):
        book = load_workbook(source["form"], read_only=True, data_only=True)
        path, roles = [], {}
        for r in worksheet(book, "survey"):
            kind, name = r["type"] or "", r["name"]
            if kind.startswith("end "):
                path.pop()
            elif name:
                roles[name] = (tuple(path), r)
                if kind.startswith("begin "):
                    path.append(name)
        choices = groups(worksheet(book, "choices"), lambda r: r["list_name"])
        crop_gate = lambda r: set(re.findall(r"crop_species\}\s*=\s*'([^']+)'", r["relevant"] or ""))
        assert crop_gate(roles["vegetative"][1]) == set(ev["organs"])
        assert roles["leaf_details"][1]["repeat_count"] == "$" + "{no_leaf_sample}"
        for n in ("leaf_sample_length", "leaf_sample_width"):
            parent, r = roles[n]
            assert parent == ("vegetative", "leaf_details") and r["constraint"] == ". > 0"
            assert "(cm)" in r["label"] and "50% of flowering" in r["hint"] and "6th or 8th" in r["hint"]
        assert all(roles[n][0][0] == "seed" and "50% of flowering" in roles[n][1]["hint"]
                   for n in ("plant_sample_height", "plant_sample_width"))
        assert any(p[:1] == ("fruit",) and ("vine" in n or "lateral" in n)
                   for n, (p, r) in roles.items())
        direct = {n for n, (p, r) in roles.items()
                  if p == ("vegetative",) and r["type"].startswith(("select_one ", "select_multiple "))}
        assert direct == set(ev["labels"])
        for n in sorted(direct):
            _, r = roles[n]
            assert r["label"] and r["required"] == "true"
            assert r["type"].startswith("select_multiple ") == (n in ev["multiselect"])
            menu = choices[r["type"].split()[1]]
            assert menu
            columns = re.findall(r"([a-z_]+_filter)\s*=", r["choice_filter"] or "")
            for crop in ev["organs"]:
                eligible = crop in crop_gate(r)
                expected = {c["label"] for c in menu if eligible and (not columns or crop in [c[k] for k in columns])}
                actual = availability[season, crop, n]
                assert actual and all(x["question_applicable"] == eligible for x in actual)
                assert {x["option"] for x in actual if x["offered"]} == expected, (season, crop, n)
        assert all(roles[n][0] == ("vegetative",) and "Other" in roles[n][1]["relevant"]
                   for n in ("os_growth_habit", "os_leaf_shape"))
        book.close()


def verify_values(ev):
    book = load_workbook("data/processed/tlv_analysis_ready.xlsx", read_only=True, data_only=True)
    samples = index(worksheet(book, "leaf_details"), ["sample_id"])
    fields = index(worksheet(book, "field_units"), ["bed_id"])
    multi = index(worksheet(book, "categorical_answers"), ["bed_id", "question"])
    status = index(worksheet(book, "field_question_status"), ["bed_id", "question"])
    offered = groups([r for r in ev["availability"] if r["offered"]],
                     lambda r: (r["season"], r["species_group"], r["question"]))
    assert len(fields) == len(ev["beds"]) == 702
    keys = ("season", "location", "species_group", "entry_id", "entry_name", "environment_id", "block")
    assert len(samples) == len(ev["samples"]) == 7020
    assert {r["sample_id"] for r in ev["samples"]} == {k[0] for k in samples}
    for r in ev["samples"]:
        x = samples[r["sample_id"],]
        assert tuple(r[k] for k in (*keys, "bed_id", "sample_position")) == tuple(x[k] for k in (*keys, "bed_id", "sample_position"))
        for name in ev["measures"].values():
            near(r[name], x[name])
        near(r["leaf_length_width_ratio"], x["leaf_length_cm"] / x["leaf_width_cm"])
    records = index(ev["answers"], ["bed_id", "question"])
    assert len(records) == len(ev["answers"]) == 2214
    for (bid,), row in fields.items():
        for question in ev["labels"]:
            actual = status[bid, question]["status"]
            lookup = offered[row["season"], row["species_group"], question]
            if not lookup:
                assert actual == "structural_not_applicable" and (bid, question) not in records
                continue
            assert actual == "observed_valid"
            selected = json.loads(multi[bid, question]["selection_set"]) if question in ev["multiselect"] else [row[question]]
            v = records[bid, question]
            assert v["state"] == " + ".join(sorted(selected))
            assert set(selected) <= {r["option"] for r in lookup}
            assert all(v[k] == row[k] for k in ("season", "location", "species_group", "entry_name", "block"))
    assert all(status[bid, q]["status"] == "structural_not_applicable" and (bid, q) not in multi
               for (bid,) in fields for q in ("os_growth_habit", "os_leaf_shape"))
    book.close()
    sb = groups(samples.values(), lambda r: r["bed_id"])
    for b in ev["beds"]:
        leaves = sb[b["bed_id"]]
        assert all(b[k] == fields[b["bed_id"],][k] for k in keys)
        assert len(leaves) == 10
        for n in ev["measures"].values():
            v = [r[n] for r in leaves]
            q1, _, q3 = quantiles(v, n=4, method="inclusive")
            check = {"n_valid": len(v), "mean": mean(v), "median": median(v), "sd": stdev(v),
                     "min": min(v), "q1": q1, "q3": q3, "max": max(v), "iqr": q3 - q1}
            for stat, value in check.items():
                near(b[n + "_" + stat], value)
    settings = groups(ev["beds"], lambda b: (b["entry_id"], *setting(b)))
    assert len(settings) == len(ev["settings"]) == 234
    for r in ev["settings"]:
        beds = settings[r["entry_id"], *setting(r)]
        assert r["bed_n"] == len(beds) == 3
        for n in ev["measures"].values():
            for stat, fn in (("median", median), ("min", min), ("max", max)):
                near(r[n + "_" + stat], fn(b[n + "_mean"] for b in beds))
            near(r[n + "_median_within_iqr"], median(b[n + "_iqr"] for b in beds))
    descriptors = groups(ev["answers"], lambda r: (r["species_group"], r["entry_name"], r["question"]))
    for r in ev["patterns"]:
        responses = descriptors[r["crop"], r["entry"], r["question"]]
        sets = groups(responses, setting)
        assert set(sets) == set(SETTINGS) and all(len(v) == 3 for v in sets.values())
        splits = sum(len({a["state"] for a in v}) > 1 for v in sets.values())
        assert r["split_groups"] == splits
        assert r["pattern"] == (3 if splits else 2 if len({a["state"] for a in responses}) > 1 else 1)
    check_partition(ev["samples"], ev["partition"], ev["measures"])
    check_partition([r for r in ev["samples"] if r["species_group"] == "Ethiopian kales"
                     and setting(r) != (2, "Emmaloba")], ev["kale_sensitivity"], ev["measures"])


def check_partition(samples, shares, measures):
    by_crop = groups(samples, lambda r: r["species_group"])
    for r in shares:
        v = by_crop[r["crop"]]
        n = measures[r["trait"]]
        summarize = lambda f: {k: mean(x[n] for x in g) for k, g in groups(v, f).items()}
        bed = summarize(lambda x: x["bed_id"])
        site = summarize(lambda x: (x["entry_id"], *setting(x)))
        entry = summarize(lambda x: x["entry_id"])
        sums = [0.0, 0.0, 0.0]
        for x in v:
            a, b, c, d = x[n], bed[x["bed_id"]], site[x["entry_id"], *setting(x)], entry[x["entry_id"]]
            for i, diff in enumerate((a - b, b - c, c - d)):
                sums[i] += diff * diff
        for k, num in zip(LEVELS, sums, strict=True):
            near(r[k], num / sum(sums))


def font(size, bold=False):
    path = Path("C:/Windows/Fonts") / ("calibrib.ttf" if bold else "calibri.ttf")
    return ImageFont.truetype(str(path), size) if path.exists() else ImageFont.load_default(size=size)


def dispersion_plot(path, parts, crops, measures):
    w, h, x0, step, panel = 1500, 610, 250, 57, 408
    bar_width = 350
    img = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(img)
    a, b = font(28), font(30, True)
    for i, crop in enumerate(crops):
        y = 93 + i * step
        if i % 2 == 0:
            draw.rectangle((0, y - 20, w, y + 20), fill="#F2F7F4")
        draw.text((3, y), public(crop), font=a, fill=INK, anchor="lm")
    data = index(parts, ["crop", "trait"])
    for j, m in enumerate(measures):
        x = x0 + j * panel
        draw.text((x + bar_width // 2, 32), "Paired ratio" if m.endswith("ratio") else m, font=b, fill=INK, anchor="mm")
        for i, crop in enumerate(crops):
            y = 93 + i * step
            row = data[crop, m]
            end = 0
            for level, color in zip(LEVELS, LEVEL_COLOURS, strict=True):
                prev = end
                end += row[level]
                draw.rectangle((x + round(prev * bar_width), y - 15, x + round(end * bar_width), y + 15), fill=color)
        for v in (0, 50, 100):
            draw.text((x + round(v * bar_width / 100), 552), str(v), font=a, fill=MUTED, anchor="mt")
    draw.text((x0 + 590, 600), "Share of within-entry sum of squares (%)", font=a, fill=INK, anchor="ms")
    img.save(path)


def scatter_plot(path, crop_beds, entries):
    width, rowheight, panel = 1500, 345, 708
    nrows = math.ceil(len(entries) / 2)
    img = Image.new("RGB", (width, 48 + rowheight * nrows + 48), "white")
    draw = ImageDraw.Draw(img)
    f, small, heavy = font(29), font(26), font(28, True)
    def ticks(values):
        top = max(values) * 1.025
        step = next(s for s in (0.5, 1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20) if top / s <= 5)
        return [step * j for j in range(math.ceil(top / step) + 1)]
    bx = ticks([r["leaf_width_cm_mean"] for r in crop_beds])
    ly = ticks([r["leaf_length_cm_mean"] for r in crop_beds])
    by_entry = groups(crop_beds, lambda b: b["entry_name"])
    for i, entry in enumerate(entries):
        cx, cy = 45 + i % 2 * (panel + 12), 24 + i // 2 * rowheight
        draw.rectangle((cx + 8, cy, cx + panel, cy + 320), outline="#CEDDD4", width=2, fill="#FAFCFA")
        draw.text((cx + 28, cy + 28), public(entry), font=heavy, fill=INK, anchor="lm")
        l, t, right, bottom = cx + 81, cy + 59, cx + panel - 33, cy + 266
        x = lambda v: l + v / bx[-1] * (right - l)
        y = lambda v: bottom - v / ly[-1] * (bottom - t)
        for v in bx:
            draw.line((x(v), t, x(v), bottom), fill="#D8E6DD", width=2)
            draw.text((x(v), bottom + 13), f"{v:g}", font=small, fill=MUTED, anchor="mt")
        for v in ly:
            draw.line((l, y(v), right, y(v)), fill="#D8E6DD", width=2)
            draw.text((l - 10, y(v)), f"{v:g}", font=small, fill=MUTED, anchor="rm")
        for b in by_entry[entry]:
            cxp, cyp = x(b["leaf_width_cm_mean"]), y(b["leaf_length_cm_mean"])
            col = SITE_COLOURS[SITES.index(b["location"])]
            # Rings at Essunza let nearby observations remain distinguishable.
            fill = col if b["location"] == SITES[0] else "white"
            if b["season"] == 1:
                draw.ellipse((cxp-8, cyp-8, cxp+8, cyp+8), fill=fill, outline=col, width=3)
            elif b["season"] == 2:
                draw.rectangle((cxp-8, cyp-8, cxp+8, cyp+8), fill=fill, outline=col, width=3)
            else:
                draw.polygon([(cxp, cyp-10), (cxp+10, cyp+8), (cxp-10, cyp+8)], fill=fill, outline=col, width=3)
    axis = Image.new("RGB", (210, 37), "white")
    ImageDraw.Draw(axis).text((105, 18), "Length (cm)", font=f, fill=INK, anchor="mm")
    img.paste(axis.rotate(90, expand=True), (0, (img.height - 210)//2))
    draw.text((width//2, img.height-26), "Breadth (cm)", font=f, fill=INK, anchor="mm")
    img.save(path)


def cell_geometry(r):
    vals = (("L", "leaf_length_cm", 1), ("B", "leaf_width_cm", 1), ("R", "leaf_length_width_ratio", 2))
    return "\n".join(f"{symbol} {r[key + '_median']:.{p}f}/{r[key + '_median_within_iqr']:.{p}f}"
                     for symbol, key, p in vals)


def geometry_summary(beds, entries, measures):
    by_entry = groups(beds, lambda b: b["entry_name"])
    rows = []
    for e in entries:
        z = by_entry[e]
        cells = []
        for m in measures:
            obs = [b[m + "_mean"] for b in z]
            cells.append(f"{median(obs):.2f} [{min(obs):.2f}, {max(obs):.2f}]")
        rows.append([public(e), *cells])
    return rows


def chapter_intro(p, ev, crops, answers, beds):
    p.para("VIHIGA TLV CATALOGUE  /  RESULTS SECTION PROOF", "Caption")
    p.para("Vegetative characteristics", "Title")
    p.para("The vegetative evidence describes the recorded plant and leaf states and the measured size and proportions of the sampled leaves. Some recorded categories distinguished entries consistently in this collection. Others were shared even when the measurements differed, or changed across the six site-season settings.")
    p.heading("Sampling and coverage", 2)
    p.para("Each setting contained three field beds per entry. Each eligible descriptor was scored once per bed. Ten valid length and breadth pairs from the same sampled organs per bed supplied the quantitative evidence. The 7,020 pairs characterize variation within 702 beds, which are the field units. Repeated organs are subsamples.")
    p.ref("Table", " identifies the sampled organ, the field support and the number of applicable descriptor responses by crop. All 702 expected Vegetative assessments are represented. All 2,214 applicable descriptor responses were valid. Questions outside a crop's eligibility and conditional Other descriptions that were not triggered are structural omissions.")
    roster = groups(ev["entries"], lambda b: b["species_group"])
    p.table("Vegetative sampling and eligible responses by crop",
            ["Crop", "Organ", "Entries", "Beds", "Organ pairs", "Descriptors per bed", "Valid answers"],
            [[public(c), ev["organs"][c], len(roster[c]), len(beds[c]), len(beds[c])*10,
              len({a["question"] for a in answers[c]}), len(answers[c])] for c in crops],
            [39, 33, 16, 15, 19, 26, 26],
            "One setting is one site in one season. Each entry contributed 18 beds across the six settings.")
    p.para("The forms specify the sixth or eighth leaf for amaranth and 50% flowering for jute mallow leaf dimensions. The kale hints name a leaf for length and a blade for breadth, within the same paired repeat. The Seed section holds jute plant height and breadth, also timed at 50% flowering. Pumpkin vine and lateral measures belong with Fruit. Both architecture measures are addressed in their own sections.", "Caption")

    p.heading("How recorded states and measurements are compared", new=True)
    counts = Counter(r["pattern"] for r in ev["patterns"])
    assert counts == {1: 107, 2: 12, 3: 4}
    p.para("Across 123 entry–descriptor combinations, the three beds agreed in all six settings for 119 combinations. Of these, 107 had a single state across all 18 beds and 12 changed between settings. Four combinations included a within-setting disagreement. This distinguishes a change between settings from different observations on beds in the same setting.")
    p.para("The crop matrices show complete response counts within each setting. A single response with 3/3 is unanimous. A split cell lists every state and its count against the three assessed beds, including ties where applicable. A plus sign inside a colour label joins options recorded together on one bed. Invariant states are listed once with their full bed denominators.")
    p.para("The three numeric measures are length, breadth and the ratio of length to breadth on the same organ. Each bed mean averages ten organ values of the same measure. In the six-setting matrices, the central value is the median of three bed means. The value after the slash is the median of the three within-bed interquartile ranges. The interquartile range is the difference between the upper and lower quartiles and describes the middle 50% of an individual bed's organ values.")
    p.para("Each entry's pooled summary gives the median and observed range of its 18 bed means. This gives one contribution to each bed. It is a different summary from a median of six setting medians. The plots show paired length and breadth means from the same bed, on common axes within each crop. A mean of ten paired ratios is a separate quantity from dividing the bed's mean length by its mean breadth.")
    p.heading("Where variation occurs", 2)
    p.ref("Figure", " separates within-entry variation into differences among organs within beds, among beds within settings and among settings. Ratios showed a larger within-bed share than length or breadth in seven crops. The measured Ethiopian kales ratio is the exception because of the three unusually narrow beds at Emmaloba in Season 2.")
    with TemporaryDirectory(dir=OUT) as tmp:
        path = Path(tmp) / "dispersion.png"
        dispersion_plot(path, ev["partition"], crops, ev["measures"])
        p.figure(path, "Sources of observed variation within entries.",
                 "Green = organs within beds. Ochre = beds within settings. Purple = settings within entries. Shares partition squared deviations from entry means. These describe the observed variation.")
    sensitivity = next(r["settings"] for r in ev["kale_sensitivity"] if r["trait"].endswith("ratio"))
    all_kale = next(r["settings"] for r in ev["partition"] if r["crop"] == "Ethiopian kales" and r["trait"].endswith("ratio"))
    p.para(f"For Ethiopian kales, the between-setting share of ratio variation falls from {all_kale:.1%} to {sensitivity:.1%} in a sensitivity calculation excluding those three beds. All 18 beds remain in the main results. This diagnostic shows how strongly the distribution depends on that setting.", "Caption")


def descriptor_page(p, ev, crop, entries, crop_answers, first):
    p.heading(public(crop) + (" recorded traits" if first else " recorded traits continued"), new=True)
    if first:
        p.para(CATEGORICAL[crop])
    by_q = groups(crop_answers, lambda a: a["question"])
    states = {q: sorted({a["state"] for a in v}) for q, v in by_q.items()}
    invariant = [q for q in ev["labels"] if q in states and len(states[q]) == 1]
    if first and invariant:
        p.ref("Table", " lists states shared by every assessed bed of this crop.")
        p.table(f"Shared recorded states for {public(crop)}",
                ["Descriptor", "Recorded state", "Beds with state"],
                [[ev["labels"][q], states[q][0], f"{len(by_q[q])}/{len(by_q[q])}"] for q in invariant],
                [51, 88, 35], "The same state was recorded in every setting for every entry in the crop.")
    varying = [q for q in ev["labels"] if q in states and q not in invariant]
    if not varying:
        return
    short = ["H", "C", "S", "B", "T", "L"]
    codes = {q: {s: f"{prefix}{i}" for i, s in enumerate(states[q], 1)}
             for q, prefix in zip(varying, short)}
    by_setting = groups(crop_answers, lambda a: (a["entry_name"], a["question"], *setting(a)))
    legend = []
    for q, codeset in codes.items():
        legend.append(ev["labels"][q] + " (" + ", ".join(f"{code} {state}" for state, code in codeset.items()) + ")")
    rows = []
    for e in entries:
        for i, q in enumerate(varying):
            cells = []
            for key in SETTINGS:
                observations = by_setting[e, q, *key]
                counts = Counter(a["state"] for a in observations)
                cells.append("\n".join(f"{codes[q][state]} {n}/{len(observations)}"
                                       for state, n in sorted(counts.items(), key=lambda v: (-v[1], v[0]))))
            rows.append([public(e) if i == 0 else "", ev["labels"][q], *cells])
    p.ref("Table", " shows the three-bed counts for the varying descriptors at each site and season.")
    p.table(f"Recorded descriptor states for {public(crop)}" + ("" if first else " continued"),
            ["Entry", "Descriptor", *HEAD], rows, [48, 30, 16, 16, 16, 16, 16, 16],
            "EM = Emmaloba. ES = Essunza. S = season. " + ". ".join(legend) + ".")


def geometry_pages(p, crop, entries, beds, settings, measures, path, first):
    name = public(crop) + ("" if first else " continued")
    follows_shared_states = crop in {"African Nightshade", "Ethiopian kales"}
    p.heading(name + " leaf geometry", new=not follows_shared_states)
    if first:
        p.para(QUANTITATIVE[crop])
    p.ref("Figure", " shows paired length and breadth across the three beds in each setting. Overlapping points have similar bed means.")
    scatter_plot(path, beds, entries)
    p.figure(path, f"Paired bed mean length and breadth for {name}.",
             "Each symbol is one bed mean from ten paired organs. Solid green = Emmaloba. Open brown = Essunza. Circles, squares and triangles mark Seasons 1, 2 and 3. Axes are shared within the crop.")
    if len(entries) > 2 or follows_shared_states:
        p.heading(name + " measurement summaries", new=True)
    else:
        p.heading("Measurement summaries", 2)
    p.ref("Table", " compares entry medians and observed bed ranges. ")
    p.table(f"Pooled bed summaries for {name}",
            ["Entry", "Length (cm)", "Breadth (cm)", "Paired ratio"],
            geometry_summary(beds, entries, measures), [60, 38, 38, 38],
            "Median [minimum, maximum] of 18 bed means per entry. The ratio has no units.")
    if first:
        by_entry = {e: settings[e] for e in settings}
        text = []
        for m, label in (("leaf_length_cm", "length"), ("leaf_width_cm", "breadth")):
            values = [median(v[s, SITES[0]][m + "_median"] - v[s, SITES[1]][m + "_median"]
                             for v in by_entry.values()) for s in (1, 2, 3)]
            text.append(label + " (" + ", ".join(f"{z:+.1f}" if round(z, 1) else "0.0" for z in values) + " cm)")
        p.para("Across entries in this crop, the median paired differences (Emmaloba minus Essunza) in Seasons 1, 2 and 3 were "
               + " and ".join(text) + ". Each difference compares the same entry's setting medians within a season.")
    p.ref("Table", " shows the setting medians and within-bed spread for each entry.")
    p.table(f"Setting medians and within-bed spread for {name}",
            ["Entry", *HEAD],
            [[public(e), *[cell_geometry(settings[e][k]) for k in SETTINGS]] for e in entries],
            [42, 22, 22, 22, 22, 22, 22],
            "Each line shows median bed mean / median within-bed IQR across three beds. L = length (cm). B = breadth (cm). R = paired ratio. EM = Emmaloba. ES = Essunza.")


def main():
    ev = json.loads((OUT / "vegetative-evidence.json").read_text(encoding="utf-8"))
    assert ev["freeze"] == "1.0.0"
    verify_forms(ev)
    verify_values(ev)
    crops = list(ev["organs"])
    entries = groups(ev["entries"], lambda r: r["species_group"])
    beds = groups(ev["beds"], lambda r: r["species_group"])
    answers = groups(ev["answers"], lambda r: r["species_group"])
    settings = groups(ev["settings"], lambda r: r["species_group"])
    assert set(crops) == set(CATEGORICAL) == set(QUANTITATIVE)
    assert sum(map(len, entries.values())) == 39
    p = VegetativeProof()
    chapter_intro(p, ev, crops, answers, beds)
    with TemporaryDirectory(dir=OUT) as tmp:
        path = Path(tmp) / "leaf.png"
        for crop in crops:
            names = sorted(e["entry_name"] for e in entries[crop])
            by_name = {e: {setting(r): r for r in settings[crop] if r["entry_name"] == e} for e in names}
            chunks = [names[:6], names[6:]] if len(names) > 7 else [names]
            for j, chunk in enumerate(chunks):
                descriptor_page(p, ev, crop, chunk, answers[crop], not j)
            for j, chunk in enumerate(chunks):
                geometry_pages(p, crop, chunk, beds[crop], by_name, list(ev["measures"].values()), path, not j)
    p.heading("What these traits establish", 2)
    p.para("Distinct recorded states and measured geometry answer related questions. The Lineate Sword-like leaves cowpea also had consistently narrow measured leaflets. All Crotalaria were Lineate, although the measured ratios varied. Other traits, including stem colour in jute mallow and plant type in spider plant, offered clearer distinctions than leaf size. This evidence supports recognition within the observed collection. The six settings describe the variation observed across the two sites and three seasons.")
    base = ORIGINAL_REPORT
    identities = {(c.author, c.initials) for c in Document(base).comments}
    assert len(identities) == 1
    author, initials = identities.pop()
    p.doc.add_comment(p.doc.paragraphs[1].runs,
                      text="Section proof for review. Update exhibit numbering when integrated into the catalogue.",
                      author=author, initials=initials)
    p.doc.core_properties.title = "Vegetative characteristics"
    p.doc.core_properties.subject = "Vihiga TLV catalogue Results section proof"
    with TemporaryDirectory(dir=OUT) as tmp:
        candidate = Path(tmp) / PROOF.name
        p.doc.save(candidate)
        tables, refs = p.verify_saved(candidate)
        candidate.replace(PROOF)
    print("Verified 13 seasonal descriptor roles, 2,214 responses, 7,020 organ pairs, 702 bed summaries, 234 setting summaries and 24 dispersion partitions.")
    print(f"Reopened the saved proof and verified all cells in {tables} tables and {refs} native caption references.")


if __name__ == "__main__":
    main()
