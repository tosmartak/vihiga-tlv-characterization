"""Build the editable nursery Results section from the frozen catalogue evidence."""

import json
from collections import Counter, defaultdict
from fractions import Fraction
from os import environ
from pathlib import Path
from statistics import median, quantiles
from tempfile import TemporaryDirectory

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor
from lxml import html
from openpyxl import load_workbook
from PIL import Image, ImageDraw, ImageFont

BUILD_PATH = Path(environ.get("TLV_CATALOGUE_BUILD", ""))
OUT = BUILD_PATH.resolve()
DELIVERY_ROOT = Path("outputs").resolve()
if not BUILD_PATH.is_absolute() or OUT.is_relative_to(DELIVERY_ROOT) or DELIVERY_ROOT.is_relative_to(OUT):
    raise SystemExit("Set TLV_CATALOGUE_BUILD to a separate absolute working directory outside outputs.")
OUT.mkdir(parents=True, exist_ok=True)
COMPANION = Path("outputs/catalogue/tlv_catalogue.html")
ORIGINAL_REPORT = Path("data/external/catalogue/catalogue-original-commented.docx")
SITES = ("Emmaloba", "Essunza")
SEASONS = (1, 2, 3)
GREEN, OCHRE, INK, MUTED = "#176453", "#9B501D", "#18352E", "#47655C"
CROPS = {
    "African Nightshade": (2, "Both entries recorded higher endpoints at Essunza in Seasons 1 and 2. The Season 1 differences were much larger than those in Season 2. In Season 3, Broad leaves favoured Emmaloba by 12.3 percentage points, while Solanum scabrum GBK 054177M1 remained 2.5 points higher at Essunza."),
    "Amaranth": (13, "The median matched difference favoured Essunza in the first two seasons and Emmaloba in the third. Livokoi moved from 47.0 percentage points higher at Essunza in Season 1 to 55.6 points higher at Emmaloba in Season 3. Amaranthus dubius GBK 032298M1 still favoured Essunza in Season 3, when most entries favoured Emmaloba."),
    "Cowpea": (4, "Three of four entries recorded higher percentages at Emmaloba in Season 1. All four favoured Essunza in Season 3, with differences of 8.0 to 44.0 percentage points. In Season 2, Elanda favoured Emmaloba by 40.0 points, while the other three entries favoured Essunza."),
    "Crotalaria": (4, "The small Season 1 median difference combines opposite entry responses. Milulu favoured Emmaloba by 35.9 percentage points, while Mioma favoured Essunza by 10.3. In Season 3 all four entries favoured Emmaloba, with differences from 17.3 to 42.0 points."),
    "Ethiopian kales": (1, "The same entry supplies all six observations. The two site percentages were within 1.6 percentage points in Seasons 1 and 3. In Season 2, Essunza was higher by 19.8 points. These comparisons describe the recorded batches for this entry."),
    "Jute mallow": (7, "The median matched difference was small in Seasons 1 and 2, when the direction varied by entry. All seven entries favoured Emmaloba in Season 3. That season's differences ranged from 4.9 points for Corchorus trilocularis GBK 010984M1 to 38.3 points for Mtere 011002."),
    "Pumpkin": (5, "Site differences varied in direction in each season. In Season 3, Pumpkin B favoured Emmaloba by 13.3 percentage points while Pumpkin C favoured Essunza by 46.7 points. The crop's recorded endpoints ranged from 10.0% to 86.7%."),
    "Spider plant": (3, "All three entries recorded higher percentages at Essunza in Season 2 and at Emmaloba in Season 3. The median signed difference moved from 32.1 points in favour of Essunza to 34.6 in favour of Emmaloba. Season 1 was mixed, with Red stem favouring Emmaloba and the other two favouring Essunza."),
}
DISPLAY = {"African Nightshade": "African nightshade", "Red stem JM": "Red stem", "Red stem SP": "Red stem"}
PACE = {
    "African Nightshade": (
        "The entries' endpoint ranges overlap. Broad leaves spans 51.6% to 100.0%, compared with 81.2% to 98.8% for Solanum scabrum GBK 054177M1. Both extremes for Broad leaves began on Day 6. Its 100% batch had a later mean germination day than its 51.6% batch (8.0 versus 6.8), so later accumulation among germinants did not imply a lower endpoint.",
    ),
    "Amaranth": (
        "Amaranthus albus GBK 054134M1 and Amaranthus cruentus GBK 043257M1 stayed above 80% in all six batches. Their endpoint ranges overlap. Amaranthus dubius GBK 032298M1 reached 100% in some settings but recorded 50.6% at Emmaloba in Season 2. That batch started on Day 3 and reached half of its recorded germinants by Day 9, later than the other five batches of the entry.",
        "Essunza 1 Golden and Livokoi each had two batches that ended below 50% of seeds sown, although those batches reached half of their recorded germinants by Days 3 to 5. Essunza White reached half of its recorded germinants by Day 5 in every setting. Its recorded endpoint nevertheless varied from 75.3% to 100.0%.",
    ),
    "Cowpea": (
        "All entries began on Day 2 or 3. The lowest recorded endpoint, 44.0% for Wakamba at Essunza in Season 1, began on Day 2 and reached half of its recorded germinants by Day 3. Sword-like leaves had the highest lower endpoint across the six settings (81.2%), with overlap at the higher endpoints of the other entries.",
    ),
    "Crotalaria": (
        "Crotalaria ochroleuca GBK 054083M1 stayed at or above 79.0%, while Milulu and Mioma each had a batch below 50%. The ranges overlap at higher endpoints. Milulu's 46.9% batch at Essunza in Season 1 began on Day 2 and reached half of its recorded germinants by Day 3. A fast start could still leave more than half of the sown seeds without recorded germination.",
    ),
    "Ethiopian kales": (
        "Onset varied by just one day (Day 3 or 4), while final percentages ranged from 46.9% to 97.5%. At both sites in Season 1, half of the recorded germinants appeared by Day 4, but neither batch reached 50% of seeds sown.",
    ),
    "Jute mallow": (
        "Corchorus trilocularis GBK 010984M1 recorded at least 86.4% in every batch. Corchorus olitorius GBK 054103M1 overlapped that range but fell to 75.3% at its lowest. At Essunza in Season 3, Green stem had the lowest crop endpoint (46.9%) and began on Day 2. At Emmaloba, it began on Day 4 and reached 84.0%. The Essunza batch reached half of its recorded germinants one count day earlier (Day 4 versus Day 5).",
    ),
    "Pumpkin": (
        "Pumpkin A exceeded 50% in all six batches. Each of the two accession-coded entries reached 50% in one of six. Cucurbita pepo GBK 054190M1 started later and had a lower endpoint than Pumpkin A in five settings. The exception for extent was Essunza in Season 2, where it reached 60.0% and Pumpkin A reached 56.7%. Pumpkin C reached 86.7% at Emmaloba in Season 1 and ended below 50% in three settings.",
    ),
    "Spider plant": (
        "All three entries reached at least 92.6% in one or more settings and their endpoint ranges overlap. At Essunza in Season 3, Cleome gynandra GBK 028542M1 reached only 37.0%. Red stem reached 95.1% at Emmaloba in the same season. Both batches began on Day 4 and reached half of their recorded germinants that day.",
    ),
}


def public(name):
    return DISPLAY.get(name, name)


def fraction(batch):
    return Fraction(batch["final_recorded_germinated"], batch["seeds_sown"])


def pct(f, sign=False):
    value = round(float(f) * 100, 1)
    return f"{value:+.1f}" if sign and value else f"{value:.1f}"


def worksheet(book, name):
    rows = iter(book[name].values)
    names = next(rows)
    return [dict(zip(names, row)) for row in rows]


def verify_instruments():
    manifest = json.loads(Path("metadata/provenance/tlv_release_manifest.json").read_text(encoding="utf-8"))
    inventory = []
    for source in manifest["source_versions"]:
        book = load_workbook(source["form"], read_only=True, data_only=True)
        roles, containers, stack = {}, {}, []
        for r in worksheet(book, "survey"):
            kind, name = r["type"] or "", r["name"]
            if kind.startswith("begin "):
                containers[name] = r
                stack.append(name)
            elif kind.startswith("end "):
                stack.pop()
            elif name:
                assert name not in roles
                roles[name] = (tuple(stack), r)
        assert not stack
        var = lambda n: "$" + "{" + n + "}"
        assert containers["germination_details"]["repeat_count"] == var("days_sow_last_gen")
        assert roles["no_germinated"][0] == ("germination", "germination_details")
        assert roles["no_germinated"][1]["constraint"] == ". >= 0 and . <= " + var("no_seeds_planted")
        assert roles["day_position"][1]["calculation"] == "position(..)"
        assert any("max(" + var("no_germinated") + ")" in (r["calculation"] or "") for _, r in roles.values())
        assert all(roles[n][0][0] == "seed" and "50%" in roles[n][1]["hint"]
                   for n in ("plant_sample_height", "plant_sample_width"))
        assert any(path and path[0] == "fruit" and ("vine" in n or "lateral" in n)
                   for n, (path, r) in roles.items())
        inventory.append((roles, worksheet(book, "choices")))
        book.close()
    assert sum(len(r) for r, _ in inventory) == 380
    assert len(set.union(*(set(r) for r, _ in inventory))) == 131
    assert inventory[1] == inventory[2]


def verify_records(evidence):
    book = load_workbook("data/processed/tlv_analysis_ready.xlsx", read_only=True, data_only=True)
    batches = {r["batch_id"]: r for r in worksheet(book, "germination")}
    daily = defaultdict(list)
    for row in worksheet(book, "germination_details"):
        daily[row["batch_id"]].append(row)
    book.close()
    assert len(batches) == len(daily) == len(evidence["batches"]) == 234
    assert sum(map(len, daily.values())) == len(evidence["days"]) == 1706
    exported = {(r["batch_id"], r["day"]): r for r in evidence["days"]}
    for b in evidence["batches"]:
        bid = b["batch_id"]
        for k in ("entry_name", "entry_id", "location", "season", "species_group", "seeds_sown",
                  "first_day_declared", "last_day_declared", "final_recorded_germinated"):
            assert b[k] == batches[bid][k], (bid, k)
        rows = sorted(daily[bid], key=lambda r: r["day"])
        totals = [r["cumulative_germinated"] for r in rows]
        changes = [v - p for v, p in zip(totals, [0] + totals)]
        events = [i for i, z in enumerate(changes, 1) if z]
        assert [r["day"] for r in rows] == list(range(1, len(rows) + 1))
        assert all(x >= 0 for x in changes) and totals[-1] <= b["seeds_sown"]
        assert b["final_recorded_germinated"] == totals[-1]
        assert abs(float(fraction(b)) - b["final_recorded_fraction"]) < 1e-12
        assert b["first_positive_curve_day"] == events[0]
        assert b["last_positive_curve_day"] == b["last_recorded_day"] == events[-1] == len(rows)
        assert abs(sum(i * n for i, n in enumerate(changes, 1)) / totals[-1]
                   - b["mean_recorded_germination_day"]) < 1e-12
        for target in (10, 50, 90):
            for kind, denominator in (("sown", b["seeds_sown"]), ("recorded", totals[-1])):
                cross = next((i for i, n in enumerate(totals, 1) if n * 100 >= target * denominator), None)
                stem = f"t{target}_{kind}"
                assert b[stem + "_right_day"] == cross
                assert b[stem + "_left_day"] == (cross - 1 if cross else None)
                assert b[stem + "_status"] == ("reached" if cross else "unreached")
        for row, change in zip(rows, changes):
            e = exported[(bid, row["day"])]
            assert e["cumulative_germinated"] == row["cumulative_germinated"]
            assert e["new_germinated"] == change
            assert e["at_risk_at_interval_start"] == b["seeds_sown"] - row["cumulative_germinated"] + change


def site_pairs(g, season):
    return [fraction(e["Emmaloba", season]) - fraction(e["Essunza", season]) for e in g.values()]


def verify_companion(model, groups):
    tree = html.parse(str(COMPANION), parser=html.HTMLParser(encoding="utf-8"))
    def rows(table):
        return [[c.text_content().strip() for c in r] for r in table.xpath("./tbody/tr")]
    assert rows(tree.xpath('//table[@id="nursery-test-results"]')[0]) == [
        [str(v) for v in x.values()] for x in model["results"]]
    for t, (crop, contrasts) in zip(tree.xpath('//table[starts-with(@id,"nursery-entry-contrasts-")]'),
                                   model["contrasts"].items(), strict=True):
        assert t.xpath("./caption")[0].text_content().startswith(crop)
        assert rows(t) == [list(x.values()) for x in contrasts]
    assert sum(map(len, model["contrasts"].values())) == 124
    for row, (crop, g) in zip(rows(tree.xpath('//table[@id="nursery-sites"]')[0]), groups.items(), strict=True):
        assert row[0] == public(crop)
        assert row[2:5] == [pct(median(site_pairs(g, s)), True) for s in SEASONS]


def xml(tag, **attrs):
    node = OxmlElement("w:" + tag)
    for k, v in attrs.items():
        node.set(qn("w:" + k), str(v))
    return node


def field(p, instruction, cache):
    node = xml("fldSimple", instr=instruction)
    run, text = xml("r"), xml("t")
    text.text = str(cache)
    run.append(text)
    node.append(run)
    p._p.append(node)


class Proof:
    def __init__(self, footer_title="Nursery germination", bookmark_prefix="germ"):
        self.doc = Document()
        self.n = Counter()
        self.bookmark_prefix = bookmark_prefix
        sec = self.doc.sections[0]
        sec.page_width, sec.page_height = Mm(210), Mm(297)
        sec.top_margin, sec.bottom_margin = Mm(18), Mm(17)
        sec.left_margin = sec.right_margin = Mm(18)
        sec.header_distance, sec.footer_distance = Mm(8), Mm(8)
        header = sec.header.paragraphs[0]
        header.text = "VIHIGA COUNTY  /  TRADITIONAL LEAFY VEGETABLES"
        footer = sec.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        footer.add_run(footer_title + "   ·   ")
        field(footer, "PAGE", "1")
        for p in (header, footer):
            p.runs[0].font.size = Pt(8)
        styles = (("Normal", 11, "Calibri", INK), ("Title", 33, "Georgia", "#000000"),
                  ("Heading 1", 21, "Georgia", INK), ("Heading 2", 14, "Calibri", GREEN),
                  ("Caption", 10, "Calibri", MUTED))
        for name, size, font, colour in styles:
            st = self.doc.styles[name]
            st.font.name, st.font.size = font, Pt(size)
            fonts = st._element.get_or_add_rPr().rFonts
            for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
                fonts.attrib.pop(qn("w:" + attr), None)
            for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
                fonts.set(qn("w:" + attr), font)
            st.font.color.rgb = RGBColor.from_string(colour[1:])
            st.font.italic = False
            st.paragraph_format.space_before = Pt(6 if name != "Normal" else 0)
            st.paragraph_format.space_after = Pt(7)
            st.paragraph_format.line_spacing = 1.09
        title_props = self.doc.styles["Title"]._element.get_or_add_pPr()
        for border in title_props.findall(qn("w:pBdr")):
            title_props.remove(border)
        self.doc.styles["Caption"].font.bold = False
        self.doc.styles["Caption"].paragraph_format.keep_together = True
        self.para = self.doc.add_paragraph

    def heading(self, text, level=1, new=False):
        p = self.doc.add_heading(text, level)
        p.paragraph_format.page_break_before = new

    def ref(self, kind, end):
        p = self.para()
        self.reference(p, kind)
        p.add_run(end)
        return p

    def reference(self, p, kind):
        num = self.n[kind] + 1
        field(p, f"REF {self.bookmark_prefix}{kind}{num} \\h", f"{kind} {num}")

    def caption(self, kind, title, note=""):
        self.n[kind] += 1
        n = self.n[kind]
        ident = n + (100 if kind == "Figure" else 0)
        p = self.para("", "Caption")
        p._p.append(xml("bookmarkStart", id=ident, name=f"{self.bookmark_prefix}{kind}{n}"))
        p.add_run(kind + " ").bold = True
        field(p, f"SEQ {kind} \\* ARABIC", n)
        p._p.append(xml("bookmarkEnd", id=ident))
        p.add_run("  " + title).bold = True
        if note:
            p.add_run("  " + note)
        return p

    def table(self, title, headers, rows, widths, note=""):
        self.caption("Table", title, note).paragraph_format.keep_with_next = True
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.autofit = False
        for c, width in zip(t.columns, widths, strict=True):
            c.width = Mm(width)
        for i, row in enumerate([headers, *rows]):
            r = t.rows[0] if i == 0 else t.add_row()
            pr = r._tr.get_or_add_trPr()
            pr.append(xml("cantSplit"))
            if not i:
                pr.append(xml("tblHeader"))
            for c, value, width in zip(r.cells, row, widths, strict=True):
                c.width = Mm(width)
                c._tc.get_or_add_tcPr().append(xml("shd", fill="E3EEE7" if not i else ("F3F7F4" if i % 2 else "FFFFFF")))
                p = c.paragraphs[0]
                p.paragraph_format.space_before = Pt(3)
                p.paragraph_format.space_after = Pt(3)
                p.paragraph_format.line_spacing = 1.02
                run = p.add_run(str(value))
                run.font.size, run.bold = Pt(9.5), not i

    def figure(self, path, title, note):
        p = self.para()
        p.paragraph_format.keep_with_next = True
        p.paragraph_format.space_after = Pt(2)
        p.add_run().add_picture(str(path), width=Mm(174))._inline.docPr.set("descr", title)
        self.caption("Figure", title, note)


def chart(path, rows, overview=False):
    """Draw three aligned seasons from exact batch or crop endpoint data."""
    width, panel, start, step = 1300, 290, 411, 42
    top, bottom = 60, 60 + step * len(rows)
    img = Image.new("RGB", (width, bottom + 68), "white")
    draw = ImageDraw.Draw(img)
    def font(size, bold=False):
        path = Path("C:/Windows/Fonts") / ("calibrib.ttf" if bold else "calibri.ttf")
        return ImageFont.truetype(str(path), size) if path.exists() else ImageFont.load_default(size=size)
    small, normal, strong = font(20), font(23), font(24, True)
    for i, (label, _) in enumerate(rows):
        y = top + step * i
        if i % 2 == 0:
            draw.rectangle((0, y, width, y + step), fill="#F3F7F4")
        draw.text((2, y + step // 2), label, font=normal, fill=INK, anchor="lm")
    for k, s in enumerate(SEASONS):
        x0 = start + panel * k
        def x(v):
            return x0 + round(256 * float(v))
        draw.text((x0 + 128, 23), f"Season {s}", font=strong, fill=INK, anchor="mm")
        for v in (0, .25, .5, .75, 1):
            draw.line((x(v), top, x(v), bottom), fill="#D5E3DB", width=2)
            draw.text((x(v), bottom + 12), str(int(v * 100)), fill=MUTED, font=small, anchor="mt")
        for i, (_, values) in enumerate(rows):
            y = top + step * i + step // 2
            a, b = values[s]
            if not overview:
                draw.line((x(a[0]), y - 6, x(b[0]), y + 6), fill="#A3B6AD", width=2)
            for j, (z, low, high) in enumerate((a, b)):
                cy, px = y + (-6 if j == 0 else 6), x(z)
                color = (GREEN, OCHRE)[j]
                if low != high:
                    draw.line((x(low), cy, x(high), cy), fill=color, width=3)
                box = (px - 6, cy - 6, px + 6, cy + 6)
                if j == 0:
                    draw.ellipse(box, fill=color)
                else:
                    draw.rectangle(box, fill="white", outline=color, width=3)
    draw.text((start + 418, bottom + 48), "Final recorded germination (% of seeds sown)",
              font=small, fill=INK, anchor="mm")
    img.save(path)


def site_summary(group, site, season):
    values = [fraction(e[site, season]) for e in group.values()]
    q = quantiles(values, n=4, method="inclusive") if len(values) > 1 else values * 3
    return median(values), q[0], q[2]


def batch_cell(b):
    return (f"{b['final_recorded_germinated']}/{b['seeds_sown']}\n{pct(fraction(b))}%\n"
            f"{b['first_positive_curve_day']}–{b['last_recorded_day']} d")


def timing_cell(b):
    def interval(prefix):
        end = b[prefix + "_right_day"]
        return "NR" if end is None else f"{b[prefix + '_left_day']}–{end}"
    return (f"Mean {b['mean_recorded_germination_day']:.1f}\n"
            f"R50 {interval('t50_recorded')}\n"
            f"S50 {interval('t50_sown')}\n"
            f"S90 {interval('t90_sown')}")


def main():
    data = json.loads((OUT / "germination-evidence.json").read_text(encoding="utf-8"))
    assert data["freeze"] == "1.0.0"
    verify_instruments()
    verify_records(data)
    batches, model = data["batches"], data["model"]
    grouped = defaultdict(lambda: defaultdict(dict))
    for b in batches:
        e = grouped[b["species_group"]][b["entry_name"]]
        setting = (b["location"], b["season"])
        assert setting not in e
        e[setting] = b
    groups = {c: dict(sorted(grouped[c].items())) for c in CROPS}
    assert all(len(g) == CROPS[c][0] for c, g in groups.items())
    assert all(set(e) == {(site, s) for site in SITES for s in SEASONS}
               for g in groups.values() for e in g.values())
    verify_companion(model, groups)
    different = [b for b in batches if b["first_day_disagrees"]]
    assert [(b["entry_name"], b["location"], b["season"], b["first_day_declared"],
             b["first_positive_curve_day"]) for b in different] == [("Livokoi", "Essunza", 1, 2, 3)]
    p = Proof()
    p.para("VIHIGA TLV CATALOGUE  /  RESULTS SECTION PROOF", "Caption")
    p.para("Nursery germination", "Title")
    p.para("The nursery batches used to establish the Vihiga field collection differed in how much germination was recorded and when it occurred. For all eight crop groups, the direction of the median matched site difference changed across the three seasons.")
    p.heading("Nursery observations and the recording window", 2)
    values = [fraction(b) for b in batches]
    p.para("All 39 entries contributed one nursery batch at each site in each season, giving 234 batches. "
           "Each batch supplied the three field beds for that entry and setting. The daily counts follow the same seeds. "
           f"The median recorded endpoint was {pct(median(values))}% of seeds sown "
           f"(range {pct(min(values))}% to {pct(max(values))}%). "
           f"All sown seeds germinated in {sum(x == 1 for x in values)} batches within their recorded windows.")
    support = Counter(d["day"] for d in data["days"])
    assert min(support) == 1 and max(support) == 13 and min(b["last_recorded_day"] for b in batches) == 3
    by_day = ", ".join(f"{support[i]} on Day {i}" for i in (3, 6, 9, 13))
    p.para("The seasonal forms repeat the cumulative count from Day 1 through the separately entered last germination day. "
           f"The series covered 3 to 13 days, and every final count included new germination. Batch support fell over time ({by_day}). "
           "Each endpoint uses the original number of seeds sown. Germination beyond the recorded window and seed viability were outside this measure.")
    p.heading("How timing and thresholds are read", 2)
    p.para("Day 0 is sowing. Onset is the first positive increment in the cumulative count. Mean recorded germination time weights count days by the number newly recorded on each day and divides by the final number germinated. It describes the germinants observed within the window.")
    p.para("A threshold based on seeds sown asks when a stated share of the starting seeds was counted. Half of recorded germinants asks when half of a batch's final count had appeared. A crossing falls between the previous count day and the first day that reached the threshold. A threshold that was never reached has no crossing time.")
    p.para("One Livokoi batch at Essunza in Season 1 recorded Day 2 in the separate onset field and Day 3 in the daily series. The onset shown here is Day 3, the first positive increment. The clean record preserves both values.")
    p.para("Vihiga TLV scientific freeze v1.0.0. Four Season 1 cowpea nursery submissions have an older form identifier. The exact originally deployed definition for those submissions remains unverified.", "Caption")

    p.heading("Extent and timing across crop groups", new=True)
    p.ref("Table", " summarizes batches with equal weight within each crop. Cowpea typically started on Day 2 and reached a median endpoint of 88.0%. African nightshade started later, on Day 5 at the median, yet had the highest crop median at 90.7%. Pumpkin had a later onset and the lowest median endpoint at 48.3%. The six Ethiopian kales batches represent one entry.")
    timing = []
    for crop, g in groups.items():
        bs = [b for e in g.values() for b in e.values()]
        n = len(bs)
        onset = median(b["first_positive_curve_day"] for b in bs)
        last = median(b["last_recorded_day"] for b in bs)
        mean_day = median(b["mean_recorded_germination_day"] for b in bs)
        reach = [sum(b[f"t{k}_sown_status"] == "reached" for b in bs) for k in (50, 90)]
        timing.append([public(crop), n, pct(median(map(fraction, bs))), f"{onset:g}",
                       f"{last:g}", f"{mean_day:.1f}", f"{reach[0]}/{n}", f"{reach[1]}/{n}"])
    p.table("Recorded extent and timing by crop",
            ["Crop", "Batches", "Final median (%)", "First day", "Last day", "Mean time*", "Reached 50%", "Reached 90%"],
            timing, [35, 16, 21, 17, 17, 20, 24, 24],
            "Timing columns are medians in days after sowing. Threshold columns count batches reaching the stated share of seeds sown.")
    p.para("*Median of the batch means among recorded germinants. The first and last days use positive increments in the daily series.", "Caption")
    assert all(b["t10_sown_status"] == "reached" for b in batches)
    assert [sum(b[f"t{k}_sown_status"] == "reached" for b in batches) for k in (50, 90)] == [207, 78]
    p.para("All batches reached 10% of seeds sown. Across the collection, 207 of 234 reached 50%, and 78 reached 90%. Fifteen of 30 pumpkin batches reached 50%, and none reached 90%. A timing summary restricted to batches that crossed a threshold represents a smaller, selected set.")
    pace = Counter()
    for g in groups.values():
        for e in g.values():
            for s in SEASONS:
                a, b = e["Emmaloba", s], e["Essunza", s]
                extent = fraction(a) - fraction(b)
                timed = a["t50_recorded_right_day"] - b["t50_recorded_right_day"]
                pace["equal" if extent == 0 else "earlier" if extent * timed < 0 else "later" if extent * timed > 0 else "same"] += 1
    assert dict(pace) == {"equal": 1, "earlier": 39, "later": 38, "same": 39}
    p.para("Among 116 site pairs with different final percentages, the higher-percentage batch reached half of its own recorded germinants earlier in 39 pairs, later in 38 and on the same count day in 39. The higher endpoint was about as likely to accumulate earlier as later by this measure.")
    half = []
    for crop, g in groups.items():
        bs = [b for e in g.values() for b in e.values()]
        reached = [b["t50_sown_right_day"] for b in bs if b["t50_sown_right_day"] is not None]
        half.append([public(crop), f"{median(b['t50_recorded_right_day'] for b in bs):g}",
                     f"{median(reached):g}", f"{len(reached)}/{len(bs)}"])
    p.table("Median count day for the two halfway thresholds",
            ["Crop", "Half of recorded germinants", "Half of seeds sown", "Batches reaching half of seeds sown"],
            half, [39, 44, 42, 49],
            "Days after sowing. Values summarize the upper day of each crossing interval. Every batch contributed to the first timing column.")

    with TemporaryDirectory(dir=OUT) as temp:
        figure = Path(temp) / "paired.png"
        p.heading("Site comparisons within season", new=True)
        lead = p.ref("Figure", " shows each site's across-entry median and middle 50% in each season. The spread describes observed batches, with one batch per entry at each site. ")
        p.reference(lead, "Table")
        lead.add_run(" reports median paired differences, which can differ from the difference between the site medians.")
        chart(figure, [(public(c), {s: tuple(site_summary(g, site, s) for site in SITES) for s in SEASONS})
                       for c, g in groups.items()], overview=True)
        p.figure(figure, "Final recorded germination by crop, site and season.",
                 "Green circle = Emmaloba. Open brown square = Essunza. Lines span the middle 50% of entry-batch percentages (type 7 quartiles). One-entry Ethiopian kales has points only.")
        paired = [[public(c), len(g), *[pct(median(site_pairs(g, s)), True) for s in SEASONS]]
                  for c, g in groups.items()]
        p.table("Median paired site difference within each season",
                ["Crop", "Pairs per season", "Season 1", "Season 2", "Season 3"],
                paired, [53, 31, 30, 30, 30],
                "Emmaloba minus Essunza, in percentage points. Each pair matches the same entry and season.")
        p.para("Cowpea's median difference moved from +20.2 points in Season 1 to −25.0 in Season 3. Spider plant moved from −32.1 in Season 2 to +34.6 in Season 3. The observed contrasts combine site, seasonal conditions, sowing dates and seed history.")

        for crop, g in groups.items():
            items = list(g.items())
            chunks = [items[:7], items[7:]] if len(items) > 7 else [items]
            for i, chunk in enumerate(chunks):
                name = public(crop) + (" continued" if i else "")
                p.heading(name, new=True)
                p.para(CROPS[crop][1] if not i else
                       "These six amaranth entries complete the within-crop comparison. The sites and seasons use the same scale as the preceding panel.")
                lead = p.ref("Figure", " pairs final percentages within each entry and season. ")
                p.reference(lead, "Table")
                lead.add_run(" gives the exact counts and event days.")
                rows = [(public(e), {s: tuple((fraction(b[site, s]),) * 3 for site in SITES) for s in SEASONS})
                        for e, b in chunk]
                chart(figure, rows)
                p.figure(figure, f"Matched nursery batches for {name}.",
                         "Green circle = Emmaloba. Open brown square = Essunza. The connector joins the two batches for the same entry and season.")
                p.table(f"Batch endpoints and event days for {name}",
                        ["Entry", *[f"S{s}\n{site}" for s in SEASONS for site in SITES]],
                        [[public(e), *[batch_cell(b[site, s]) for s in SEASONS for site in SITES]] for e, b in chunk],
                        [51, 20.5, 20.5, 20.5, 20.5, 20.5, 20.5],
                        "S = season. Cells give seeds germinated/sown, the final percentage and the first to last day with new germination.")
                if len(chunk) <= 2:
                    p.heading("Germination timing", level=2)
                else:
                    p.heading(f"{name} germination timing", new=True)
                p.ref("Table", f" shows the timing of the same batches. {PACE[crop][i]}")
                p.table(f"Mean germination day and threshold intervals for {name}",
                        ["Entry", *[f"S{s}\n{site}" for s in SEASONS for site in SITES]],
                        [[public(e), *[timing_cell(b[site, s]) for s in SEASONS for site in SITES]] for e, b in chunk],
                        [51, 20.5, 20.5, 20.5, 20.5, 20.5, 20.5],
                        "Days after sowing. Mean weights days by new germinants. R50 = half of recorded germinants. S50 and S90 = 50% and 90% of seeds sown. A range gives the count days bracketing the crossing. NR = threshold not reached.")

    p.heading("Estimated differences among entries", new=True)
    p.ref("Table", " gives overall tests and the largest absolute fitted contrast for each modelled crop. "
          "The quasi-binomial model compares germinated and remaining counts for one batch, with additive terms for entry and the six site-seasons. "
          "The reporting rule requires at least 10 residual batch degrees of freedom. With one batch per entry and setting, entry-by-setting interaction and batch variation cannot be separated.")
    results = []
    for row, df in zip(model["results"], model["residual_df"], strict=True):
        crop = row["Crop"]
        if crop not in model["contrasts"]:
            results.append([crop, "NA" if df is None else df, "NA", row["Interpretation"], "NA", "NA"])
            continue
        pair = max(model["contrasts"][crop], key=lambda r: abs(float(r["Estimated difference (percentage points)"])))
        results.append([crop, df, row["Adjusted p-value"],
                        public(pair["First entry"]) + "\nvs " + public(pair["Second entry"]),
                        pair["Estimated difference (percentage points)"],
                        f"{pair['Lower 95% confidence limit']} to {pair['Upper 95% confidence limit']}"])
    p.table("Overall tests and largest fitted entry contrasts within crops",
            ["Crop", "Residual df", "Holm p", "First entry vs second", "Difference (pp)", "95% limits (pp)"],
            results, [29, 17, 18, 65, 19, 26],
            "The estimate is first minus second, with equal weight across six settings. Limits are simultaneous within a crop using Bonferroni across its entry pairs. NA indicates an unavailable estimate. pp = percentage points.")
    assert all(x >= .05 for x in model["adjusted"].values())
    assert round(model["sensitivity"]["Pumpkin"]["Essunza 2"], 3) == .023
    p.para("None of the six overall tests crossed 0.05 after Holm adjustment across crops. Pumpkin had the smallest adjusted p-value (0.0684), which fell to 0.023 after omitting Essunza in Season 2. Its result was sensitive to the settings included.")
    p.para("The pairwise limits and overall Holm tests address different comparison families. Four intervals excluded zero within their crops, including the two in the table. Crotalaria ochroleuca GBK 054083M1 was also 16.4 points higher than Milulu (95% limits 0.1 to 32.7). Cucurbita moschota GBK 054172M1 was 31.8 points lower than Pumpkin A (95% limits −63.6 to −0.1). Both intervals reach close to zero. These comparisons apply to the observed settings. The companion supplies all 124 contrasts and the underlying daily records.")
    p.heading("What the nursery records tell us about the field collection", 2)
    p.para("The nursery records describe the batches that supplied the field collection. Lower recorded percentages, especially for some pumpkin batches, identify settings where fewer of the starting seeds were observed to germinate. The field beds share their entry and setting's nursery batch. The three blocks replicate field observations. Post-transplant establishment, survival and final seed viability require their own measurements.")
    baseline = ORIGINAL_REPORT
    identities = {(c.author, c.initials) for c in Document(baseline).comments}
    assert len(identities) == 1, "Expected the review author's identity from the preserved Word report."
    author, initials = identities.pop()
    p.doc.add_comment(p.doc.paragraphs[1].runs,
                      text="Section proof for review. Update exhibit numbering when this section is integrated.",
                      author=author, initials=initials)
    p.doc.core_properties.title = "Nursery germination"
    p.doc.core_properties.subject = "Vihiga TLV catalogue Results section proof"
    p.doc.save(OUT / "germination-section.docx")
    print("Verified 234 batches, 1,706 daily rows, 380 form roles, 117 site pairs and 124 companion contrasts.")


if __name__ == "__main__":
    main()
