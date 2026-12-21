"""Verify and build the Fruit and reproductive development Results proof."""

import json
import re
from collections import Counter
from pathlib import Path
from statistics import mean, median, quantiles
from tempfile import TemporaryDirectory
from warnings import filterwarnings

from docx import Document
from docx.oxml.ns import qn
from docx.shared import RGBColor
from PIL import Image, ImageDraw

from write_germination_proof import ORIGINAL_REPORT, OUT, public, worksheet, xml
from write_inflorescence_proof import COLOURS, calendar, load_book, survey_key
from write_vegetative_proof import HEAD, INK, MUTED, SETTINGS, SITES, VegetativeProof, font, groups, index, near, setting

PROOF = OUT / "fruit-section.docx"
DATES = ("fruiting_date", "maturity_date", "first_harvest_date", "last_harvest_date")
EVENTS = dict(zip((d + "_das" for d in DATES), ("50% fruiting", "Colour maturity", "First harvest", "Last harvest"), strict=True))
PAIRS = {
    "flowering50_to_fruiting50_days": ("date_50_flowering", "fruiting_date", "50% flower to fruit"),
    "fruiting50_to_maturity_days": ("fruiting_date", "maturity_date", "Fruit to maturity"),
    "first_flower_to_maturity_days": ("date_first_flower", "maturity_date", "First flower to maturity"),
    "first_flower_to_first_harvest_days": ("date_first_flower", "first_harvest_date", "First flower to harvest"),
    "maturity_to_first_harvest_days": ("maturity_date", "first_harvest_date", "Maturity to harvest"),
    "recorded_harvest_span_days": ("first_harvest_date", "last_harvest_date", "First to last harvest"),
}
TABLES = {
    "fruit_slq_details": ("fruit_slq_position", "no_fruit_slq_sample", {
        "fruit_slq_length_cm": ("fruit_slq_sample_length", 1), "fruit_slq_width_cm": ("fruit_slq_sample_width", 1),
        "fruit_slq_mass_g": ("fruit_sample_weight", 1)}),
    "pod_details": ("pod_position", "no_pod_sample", {
        "pod_length_cm": ("pod_sample_length", 1), "pod_width_cm": ("pod_sample_width", 1)}),
    "plant_pod_frt_details": ("plant_pod_frt_position", "no_plant_pod_frt_sample", {
        "reproductive_units_per_plant": ("plant_sample_pod_frts", 1),
        "laterals_per_plant": ("plant_sample_no_of_laterals", 1),
        "main_vine_length_cm": ("plant_sample_main_vine_length", 1)}),
    "peduncle_details": ("peduncle_position", "no_peduncle_sample", {"pods_per_peduncle": ("peduncle_sample_pods", 1)}),
}
FIELD = {
    ("fruit_slq", "Length"): ("fruit_slq_details", "fruit_slq_length_cm"),
    ("fruit_slq", "Breadth"): ("fruit_slq_details", "fruit_slq_width_cm"),
    ("fruit_slq", "Mass"): ("fruit_slq_details", "fruit_slq_mass_g"),
    ("fruit_slq", "Ratio"): ("fruit_slq_details", "fruit_slq_length_width_ratio"),
    ("pod", "Length"): ("pod_details", "pod_length_cm"),
    ("pod", "Breadth"): ("pod_details", "pod_width_cm"),
    ("pod", "Ratio"): ("pod_details", "pod_length_width_ratio"),
    ("plant_reproductive", "Count"): ("plant_pod_frt_details", "reproductive_units_per_plant"),
    ("peduncle", "Count"): ("peduncle_details", "pods_per_peduncle"),
    ("vine", "main_vine_length_cm"): ("plant_pod_frt_details", "main_vine_length_cm"),
    ("vine", "laterals_per_plant"): ("plant_pod_frt_details", "laterals_per_plant"),
}
DIRECT = {"main_vine_length_cm": "main_vine_length", "laterals_per_plant": "no_of_laterals"}
IDS = ("species_group", "entry_name", "entry_id", "season", "location", "block")


class FruitProof(VegetativeProof):
    def ref(self, kind, end):
        paragraph = super().ref(kind, end)
        paragraph.paragraph_format.keep_with_next = True
        return paragraph

    def table(self, title, headers, rows, widths, note=""):
        super().table(title, headers, rows, widths, note)
        for cell in self.doc.tables[-1].rows[0].cells:
            cell.paragraphs[0].paragraph_format.keep_with_next = True


def roles_for(rows, section):
    start = next(i for i, r in enumerate(rows) if r["name"] == section)
    end = next(i for i, r in enumerate(rows[start+1:], start+1) if r["name"] == section)
    roles, stack = {}, []
    for r in rows[start:end]:
        kind = r["type"] or ""
        if kind.startswith("end "):
            stack.pop()
        elif r["name"]:
            roles[r["name"]] = (tuple(stack), r)
            if kind.startswith("begin "):
                stack.append(r["name"])
    return roles


def verify_forms(form, season, ev):
    rows = worksheet(form, "survey")
    roles = roles_for(rows, "fruit")
    seed = roles_for(rows, "seed")
    menus = groups(worksheet(form, "choices"), lambda r: r["list_name"])
    crops = {r["species_group"] for r in ev["entries"]}
    fruit_crops = crops - {"Amaranth"}
    def gate(role):
        return set(re.findall(r"crop_species\}\s*=\s*'([^']+)'", role["relevant"] or "")) or fruit_crops
    assert gate(roles["fruit"][1]) == fruit_crops
    for n, expected in zip(DATES, (fruit_crops, fruit_crops, {"African Nightshade", "Pumpkin"}, {"African Nightshade"}), strict=True):
        parent, role = roles[n]
        assert parent == ("fruit",) and role["type"] == "date" and gate(role) == expected
    assert "50% of the plants" in roles[DATES[0]][1]["hint"]
    assert "over 50% of all the plants" in roles[DATES[1]][1]["hint"]
    assert "commercial stage" in roles[DATES[2]][1]["hint"]
    assert "Other" in roles["os_fruit_shape"][1]["relevant"]
    for t, (position, counter, fields) in TABLES.items():
        assert roles[t][1]["repeat_count"] == "${" + counter + "}"
        assert roles[t][1]["relevant"] == "${" + counter + "} > 0"
        assert roles[position][1]["calculation"] == "position(..)"
        for n, _ in fields.values():
            if season == 1 and n in {"plant_sample_no_of_laterals", "plant_sample_main_vine_length"}:
                assert n not in roles
            else:
                assert roles[n][0] == ("fruit", t)
    assert gate(roles["no_pod_sample"][1]) == ({"Cowpea", "Crotalaria"} | ({"Spider plant"} if season > 1 else set()))
    assert gate(roles["no_fruit_slq_sample"][1]) == {"African Nightshade", "Ethiopian kales", "Jute mallow", "Spider plant"}
    assert gate(roles["fruit_slq_sample_width"][1]) == {"African Nightshade", "Ethiopian kales"}
    assert gate(roles["fruit_sample_weight"][1]) == {"African Nightshade", "Jute mallow"}
    assert gate(roles["no_peduncle_sample"][1]) == {"Cowpea"}
    assert gate(roles["no_plant_pod_frt_sample"][1]) == (
        {"African Nightshade", "Cowpea", "Crotalaria"} | ({"Pumpkin"} if season > 1 else set()))
    assert "(mm)" in roles["pod_sample_width"][1]["label"]
    assert "maturity stage" in roles["fruit_sample_weight"][1]["label"]
    for n, src in DIRECT.items():
        assert roles[src][0] == ("fruit",)
        assert (roles[src][1]["type"] == "calculate") == (season > 1)
    assert all(n in seed and n not in roles and gate(seed[n][1]) == {"Pumpkin"}
               for n in ("fruit_sample_length", "fruit_sample_width", "frt_sample_weight_g"))
    availability = groups((r for r in ev["availability"] if r["season"] == season),
                          lambda r: (r["species_group"], r["question"]))
    assert set(ev["labels"]) == {n for n, (_, r) in roles.items() if r["type"].startswith("select_")}
    for q in ev["labels"]:
        _, role = roles[q]
        assert role["type"].startswith("select_multiple ") == (q in ev["multiselect"])
        filters = re.findall(r"([a-z_]+_filter)\s*=", role["choice_filter"] or "")
        for crop in crops:
            eligible = crop in gate(role)
            offered = {r["label"] for r in menus[role["type"].split()[1]]
                       if eligible and (not filters or crop in [r[f] for f in filters])}
            actual = availability[crop, q]
            assert actual and all(r["question_applicable"] == eligible for r in actual)
            assert offered == {r["option"] for r in actual if r["offered"]}


def verify(ev):
    manifest = json.loads(Path("metadata/provenance/tlv_release_manifest.json").read_text(encoding="utf-8"))
    answers = index(ev["answers"], ["bed_id", "question"])
    offered = groups([r for r in ev["availability"] if r["offered"]],
                     lambda r: (r["season"], r["species_group"], r["question"]))
    measured = index(ev["measured"], ["bed_id", "group", "metric"])
    with load_book("data/processed/tlv_analysis_ready.xlsx") as book:
        fields = index(worksheet(book, "field_units"), ["bed_id"])
        batches = index(worksheet(book, "germination"), ["batch_id"])
        status = index(worksheet(book, "field_question_status"), ["bed_id", "question"])
        selections = index(worksheet(book, "categorical_answers"), ["bed_id", "question"])
        samples = {t: groups(worksheet(book, t), lambda r: r["bed_id"]) for t in TABLES}
        direct = index(worksheet(book, "plant_reproductive_summary"), ["bed_id"])
        coverage = {r["bed_id"]: (r["expected"], r["present"]) for r in worksheet(book, "assessment_coverage") if r["stage"].lower() == "fruit"}
    assert len(answers) == 1044 and len(measured) == 1476 and len(ev["beds"]) == 468
    assert len(coverage) == 702
    assert set(coverage) == {k[0] for k in fields}
    assert {r["bed_id"] for r in ev["beds"]} == {k for k, v in coverage.items() if v == (True, True)}
    assert all(coverage[r["bed_id"]] == (False, False) for r in fields.values() if r["species_group"] == "Amaranth")
    values = {}
    for season, src in enumerate(manifest["source_versions"], 1):
        with load_book(src["form"]) as form:
            verify_forms(form, season, ev)
        with load_book(src["raw"]) as raw:
            raw_fruit = groups(worksheet(raw, "fruit"), lambda r: r["survey_id"])
            raw_samples = {t: groups(worksheet(raw, t), lambda r: r["survey_id"]) for t in TABLES}
        assert len(raw_fruit) == 156
        for b in (r for r in ev["beds"] if r["season"] == season):
            bid, crop = b["bed_id"], b["species_group"]
            sid = survey_key(b).removesuffix("_Inflorescence") + "_Fruit"
            assert len(raw_fruit[sid]) == 1, sid
            source, f = raw_fruit[sid][0], fields[bid,]
            assert all(b[k] == f[k] for k in (*IDS, "batch_id"))
            assert all(source[k] in (None, "") for k in ("os_fruit_shape", "os_flesh_texture"))
            origin = batches[b["batch_id"],]
            assert all(b[k] == origin[k] for k in IDS[:-1])
            sowing = calendar(origin["sowing_date"])
            assert calendar(b["sowing_date"]) == sowing
            d = {k: calendar(f[k]) for k in (*DATES, "date_first_flower", "date_50_flowering")}
            assert all(d[k] == calendar(b[k]) for k in d)
            expected = {k: (d[k.removesuffix("_das")] - sowing).days if d[k.removesuffix("_das")] else None for k in EVENTS}
            expected.update({k: (d[right] - d[left]).days if d[left] and d[right] else None
                             for k, (left, right, _) in PAIRS.items()})
            assert all(b[k] == f[k] == v for k, v in expected.items())
            for k in DATES:
                assert d[k] == calendar(source[k]), (season, sid, k, d[k], source[k])
                assert status[bid, k]["status"] == ("observed_valid" if d[k] else "structural_not_applicable")
            for q in ev["labels"]:
                options = {r["option"] for r in offered[season, crop, q]}
                if options:
                    a = answers[bid, q]
                    clean = json.loads(selections[bid, q]["selection_set"]) if q in ev["multiselect"] else [f[q]]
                    raw = source[q].split(",") if q in ev["multiselect"] else [source[q]]
                    assert set(clean) == set(raw) == set(a["selected"]) <= options
                    assert a["state"] == " + ".join(sorted(clean))
                    assert status[bid, q]["status"] == "observed_valid"
                else:
                    assert (bid, q) not in answers and source[q] in (None, "")
                    assert status[bid, q]["status"] == "structural_not_applicable"
            for t, (position, counter, mapped) in TABLES.items():
                z = index(raw_samples[t][sid], [position])
                clean = samples[t][bid]
                assert len(z) == len(clean) == int(source[counter] or 0), (season, sid, t)
                for x in clean:
                    assert all(x[k] == b[k] for k in IDS)
                    raw = z[str(x["sample_position"]),]
                    for n, (column, divisor) in mapped.items():
                        if raw.get(column) in (None, ""):
                            assert x[n] is None
                        else:
                            near(x[n], float(raw[column])/divisor)
                    if t in {"fruit_slq_details", "pod_details"}:
                        prefix = "fruit_slq" if t == "fruit_slq_details" else "pod"
                        if x[prefix + "_width_cm"] is not None:
                            near(x[prefix + "_length_width_ratio"], x[prefix + "_length_cm"]/x[prefix + "_width_cm"])
            for (group, metric), (table, name) in FIELD.items():
                a = measured.get((bid, group, metric))
                if group == "vine" and crop == "Pumpkin" and season == 1:
                    expected_direct = float(source[DIRECT[name]])
                    assert a["n"] is None and a["iqr"] is None
                    near(a["value"], expected_direct)
                    near(direct[bid,][name+"_mean"], expected_direct)
                    values[bid, group, metric] = a
                    continue
                x = [r[name] for r in samples[table][bid] if r[name] is not None]
                if not x:
                    assert a is None
                    continue
                assert a["n"] == len(x)
                near(a["value"], mean(x))
                near(a["median"], median(x))
                near(a["low"], min(x))
                near(a["high"], max(x))
                if len(x) > 1:
                    lo, _, hi = quantiles(x, n=4, method="inclusive")
                    near(a["iqr"], hi - lo)
                else:
                    assert a["iqr"] is None
                values[bid, group, metric] = a
    assert set(values) == set(measured)
    event_rows = [{**b, "metric": k, "value": b[k]} for b in ev["beds"] for k in (*EVENTS, *PAIRS) if b[k] is not None]
    for name, rows, keys in (("event_settings", event_rows, ("metric",)),
                             ("measure_settings", list(values.values()), ("group", "metric"))):
        key = ("entry_id", "season", "location", *keys)
        by_key = groups(rows, lambda r: tuple(r[k] for k in key))
        saved = index(ev[name], key)
        assert set(by_key) == set(saved) and len(saved) == len(ev[name])
        for k, z in by_key.items():
            r = saved[k]
            x = [v["value"] for v in z]
            assert len(z) == r["n_beds"] == 3 and {v["block"] for v in z} == {1, 2, 3}
            for label, fn in (("centre", median), ("low", min), ("high", max)):
                near(r[label], fn(x))
            if name == "measure_settings":
                assert r["n_samples"] == (sum(v["n"] for v in z) if z[0]["n"] is not None else None)
                spreads = [v["iqr"] for v in z if v["iqr"] is not None]
                assert r["n_with_spread"] == len(spreads)
                if spreads:
                    near(r["within"], median(spreads))
                else:
                    assert r["within"] is None


TIMING = {
    "African Nightshade": "Both entries reached 50% fruiting earlier at Emmaloba in Seasons 1 and 3 and at Essunza in Season 2. In Season 1 at Emmaloba, Solanum scabrum GBK 054177M1 reached 50% fruiting on Day 85 by the bed median, 13 days before Broad leaves. At Essunza the medians were Day 100 and Day 99, respectively. For Broad leaves in Season 3, the median recorded harvest span was eight days at Emmaloba and 23 at Essunza.",
    "Cowpea": "All four entries reached 50% fruiting earlier at Emmaloba in Season 1 and earlier at Essunza in Seasons 2 and 3. At Essunza in Season 2, Sword-like leaves reached 50% fruiting earliest (Day 54), but its 37-day median paired fruiting-to-maturity interval was the longest among the four entries at that setting. An early podding date can be followed by a longer interval to colour-change maturity.",
    "Crotalaria": "Fruiting was earlier at Emmaloba in 11 of 12 entry and season comparisons, with a tie for Mioma in Season 2. In Season 3, the Emmaloba lead ranged from three days for Crotalaria ochroleuca GBK 054083M1 to 34 days for Milulu. In Season 1 at Emmaloba, Mioma’s median same-bed 50% flowering-to-fruiting interval was 24 days. Its separate event medians were Day 82 and Day 99, a difference of 17 days.",
    "Ethiopian kales": "At 50% fruiting, the sole kale entry was 31 days earlier at Emmaloba in Season 1 and three days earlier at Essunza in both later seasons. The Season 2 bed medians differed by only three days for fruiting, yet the median fruiting-to-maturity interval was 34 days at Emmaloba and six at Essunza. The two settings diverged after the recorded fruiting threshold.",
    "Jute mallow": "Fruiting medians fell from Season 1 to Season 3 at both sites for all seven entries. The paired intervals show a different pattern. Mtere 011002 reached 50% fruiting on median Day 71 at Emmaloba in Season 3, with a two-day median interval from 50% flowering. Its maturity median was Day 119. The same setting therefore combined rapid progression to fruiting with a longer period to colour change.",
    "Pumpkin": "Cucurbita pepo GBK 054190M1 reached 50% fruiting 25 days earlier at Emmaloba in Season 1 and 65 days earlier at Essunza in Season 2. At Emmaloba in Season 2, Pumpkin C reached 50% fruiting on median Day 113, before all entries except Pumpkin B. Its median interval from colour-change maturity to the first commercial harvest was 71 days. These events describe different endpoints.",
    "Spider plant": "All three entries reached 50% fruiting earlier at Emmaloba in Season 1 and earlier at Essunza in Season 2. Season 3 split the entries. In Season 2 at Emmaloba, Red stem reached 50% fruiting on median Day 81, with a 29-day median from 50% flowering and a 23-day median to maturity. The latter two values are summaries of paired bed intervals.",
}
MEASURE_READ = {
    "African Nightshade": "Fruit lengths and breadths overlap between the two entries, and each had a pooled median bed mean of about 1.09 g for maturity mass. Broad leaves had the higher median number of fruits per sampled plant, about 477 compared with 395 for Solanum scabrum GBK 054177M1. Their ranges overlap. The fruit dimension and mass sample used ten fruits per bed, and the count used three plants per bed.",
    "Cowpea": "Wakamba had the longest and broadest pooled median pod dimensions, about 15.78 cm by 1.06 cm. Elanda had shorter pods (13.24 cm median) and the highest median count per sampled plant (13.10 compared with 9.30 for Wakamba). Pod dimensions, counts per plant and counts per peduncle describe separate samples. Their values cannot be converted into a bed yield.",
    "Crotalaria": "Pod breadth separated the four entries into two groups across the observed beds. Milulu and Crotalaria lanceolata GBK 054123M1 had bed means from 0.48 to 0.91 cm in breadth, compared with 1.28 to 1.93 cm for Mioma and C. ochroleuca GBK 054083M1. The two groups overlap in length. Counts per plant overlap across all four entries. The confirmed 481-pod observation refers to one sampled plant.",
    "Ethiopian kales": "The single entry had median bed means of 5.09 cm for silique length and 0.46 cm for breadth, pooling the 18 beds. The breadth bed means ranged from 0.34 to 0.54 cm. The six settings describe variation within this entry. The Seed section separately reports seed counts from sampled siliques.",
    "Jute mallow": "All seven entries were recorded as Long pod. Green stem and Red stem had the longest and shortest pooled median bed lengths, 6.61 cm and 5.88 cm. Their observed length ranges overlap, as do their maturity mass ranges. Each bed supplied ten fruit observations. This block recorded length and maturity mass for jute mallow.",
    "Pumpkin": "The first season recorded one direct value per bed for main vine length and laterals. In Seasons 2 and 3, three sampled plants supplied each bed mean. Among those later records, Pumpkin C had a higher pooled median vine length than Cucurbita moschota GBK 054172M1 (612.30 versus 443.23 cm), but the latter had a higher observed maximum. The forms recorded both vine traits under Fruit without specifying a separate measurement date. The dimensions and maturity mass of the pumpkin fruits are reported in Seed, where those fruits were sampled.",
    "Spider plant": "The questionnaire’s general Fruit/Silique block does not identify the organ sampled for spider plant. In Season 2, 16 of 18 beds had a single reading there, always 1.00 cm. The other two beds supplied ten readings each. In Season 3, eight of 30 readings in that block were 1.00 cm. The dedicated Pod block began in Season 2 and contains one 1.00 cm length among 351 records, for Red stem at Essunza in Season 2, Block 3. The reason for the repeated readings remains unresolved. The two blocks retain separate summaries.",
}
DESCRIPTOR_READ = {
    "African Nightshade": "All 12 Season 1 beds recorded Mixture at physiological ripeness. Purple and Purple-Green became available in Season 2 and account for all 24 later responses. Mixture is retained as the recorded category. A separate fruit colour question recorded Black or Purple black, and the bed score of Broader than long was shared by all beds.",
    "Cowpea": "Green alone was the most frequent fresh pod colour response (37 of 72 beds). Light green alone was recorded on 19 beds. Brown was selected with Light green on 15 beds and with Green on one bed. Joint selections describe colours recorded together on the same bed.",
    "Crotalaria": "No shattering was recorded on all 72 beds. The fresh pod colour response was Light green alone on 31 beds and Brown with Light green on 41. The counts preserve both recorded colours in the joint response.",
    "Ethiopian kales": "All 18 beds recorded Green silique colour before drying. Shattering differed among beds. No was recorded on 13 beds, Low on two and High on three.",
    "Jute mallow": "Long pod was recorded on all 126 beds. Dark brown fruit colour was recorded on 123 beds and Pale brown on three. The setting counts locate the three Pale brown records.",
    "Pumpkin": "All 90 beds recorded Ridged fruit surfaces. Fruit set distinguished entries more clearly. Pumpkin C was scored Poor on four of 18 beds and Pumpkin B on 15 of 18. Good was recorded on four Pumpkin C beds and one Pumpkin B bed. These are questionnaire scores, distinct from the later measured fruit dimensions and seed counts.",
    "Spider plant": "The pod shattering score was No on 45 beds and Low on nine. This descriptor was recorded in all three seasons, including Season 1, before the dedicated Pod measurement repeat was introduced.",
}
HUES = {**COLOURS, "Dark brown": "61412e", "Pale brown": "bf925f", "Brown": "855333",
        "Light green": "92ba6f", "Purple black": "392a44", "Black": "293037", "Purple-Green": "73617c",
        "Mixture": "6a7370"}
COLOUR_FIELDS = {"fruit_color", "fruit_color_phy_ripe", "silique_color", "pod_color"}


def descriptor_label(q, ev):
    if q == "fruit_lb_ratio":
        return "Scored fruit proportion"
    return ev["labels"][q].replace("color", "colour").replace("flavor", "flavour")


def day_chart(path, entries, data):
    metrics = [k for k in EVENTS if any(r["metric"] == k for r in data)]
    z = index(data, ["entry_name", "season", "location", "metric"])
    extent = [r[a] for r in data if r["metric"] in metrics for a in ("low", "high") if r[a] < 455]
    tick = 10 if max(extent) - min(extent) < 55 else 20
    low, high = min(extent)//tick*tick, (max(extent)+tick-1)//tick*tick
    w, step, y0, x0, panel = 1640, 108, 65, 440, 387
    y1 = y0+len(entries)*step
    img = Image.new("RGB", (w, y1+83), "white")
    d = ImageDraw.Draw(img)
    normal, small, bold = font(27), font(24), font(30, True)
    for i, entry in enumerate(entries):
        y = y0+i*step
        if not i%2:
            d.rectangle((0,y,w,y+step-1), fill="#eef4ef")
        label = public(entry)
        if d.textlength(label, font=normal) > 340:
            a,b = label.rsplit(" GBK ",1)
            label = a + "\nGBK " + b
        d.multiline_text((3,y+step//2),label,font=normal,fill=INK,anchor="lm",spacing=2)
        for j, site in enumerate(("EM", "ES")):
            d.text((411,y+26+j*54),site,font=small,fill=MUTED,anchor="rm")
    hues = ("#176453", "#675388", "#9d541f", "#344c78")
    for s in (1,2,3):
        left = x0+(s-1)*panel
        def px(v):
            return left+(v-low)*(panel-65)/(high-low)
        d.text((px((low+high)/2),24),f"Season {s}",font=bold,fill=INK,anchor="mt")
        for t in range(low,high+1,tick):
            x = px(t)
            d.line((x,y0,x,y1),fill="#d4e1d7",width=2)
            d.text((x,y1+11),str(t),font=small,fill=MUTED,anchor="mt")
        for i,entry in enumerate(entries):
            for j,site in enumerate(SITES):
                yc = y0+i*step+26+j*54
                for k,m in enumerate(metrics):
                    r = z[entry,s,site,m]
                    y = yc+(k-(len(metrics)-1)/2)*11
                    a,x,b = (px(min(r[v],high)) for v in ("low","centre","high"))
                    c = hues[k]
                    d.line((a,y,b,y),fill=c,width=3)
                    d.line((a,y-3,a,y+3),fill=c,width=2)
                    if r["high"] > high:
                        d.polygon([(b-2,y-5),(b+7,y),(b-2,y+5)],fill=c)
                        d.text((b+10,y),str(r["high"]),font=small,fill=c,anchor="lm")
                    else:
                        d.line((b,y-3,b,y+3),fill=c,width=2)
                    if k == 0:
                        d.ellipse((x-5,y-5,x+5,y+5),fill=c)
                    elif k == 1:
                        d.polygon([(x,y-6),(x+6,y),(x,y+6),(x-6,y)],fill=c)
                    elif k == 2:
                        d.rectangle((x-5,y-5,x+5,y+5),fill=c)
                    else:
                        d.polygon([(x,y-6),(x+6,y+5),(x-6,y+5)],fill=c)
    d.text((1030,y1+70),"Days after sowing",font=normal,fill=INK,anchor="ms")
    img.save(path)


def bed_matrix(p, title, entries, metrics, lookup, caption):
    rows = [[public(entry) if i == 0 else "", label, *[lookup(entry, key, st) for st in SETTINGS]]
            for entry in entries for i, (key, label) in enumerate(metrics)]
    p.table(title, ["Entry", "Measure", *HEAD], rows, [28, 23, 20.5, 20.5, 20.5, 20.5, 20.5, 20.5], caption)
    table = p.doc.tables[-1]
    margins = xml("tblCellMar")
    for side in ("left", "right"):
        margins.append(xml(side, w=42, type="dxa"))
    table._tbl.tblPr.append(margins)
    for i, row in enumerate(table.rows[1:]):
        for c in row.cells:
            c._tc.tcPr.find(qn("w:shd")).set(qn("w:fill"), "F3F7F4" if (i//len(metrics))%2 == 0 else "FFFFFF")
            c.paragraphs[0].paragraph_format.keep_with_next = i < len(rows)-1


def timing_section(p, crop, names, data, beds):
    name = public(crop)
    p.heading(name + " reproductive timing", new=True)
    p.para(TIMING[crop])
    p.ref("Figure", " shows all entry medians and observed bed ranges for the events recorded in Fruit.")
    with TemporaryDirectory(dir=OUT) as tmp:
        path = Path(tmp)/"calendar.png"
        day_chart(path, names, data)
        title = ("Fruiting, colour-change maturity and first and last harvest dates" if crop == "African Nightshade" else
                 "Fruiting, colour-change maturity and first commercial harvest dates" if crop == "Pumpkin" else
                 "Fruiting and colour-change maturity dates")
        p.figure(path, f"{title} for {name}.",
                 "Green circle = 50% fruiting. Purple diamond = colour-change maturity. Each symbol is a three-bed median, with a line from the observed minimum to maximum. EM = Emmaloba. ES = Essunza." +
                 (" Ochre square = first harvest. Blue triangle = last harvest." if crop == "African Nightshade" else "") +
                 (" Ochre square = first commercial harvest." if crop == "Pumpkin" else "") +
                 (" The arrow labels Wakamba’s Day 455 value beyond the display scale." if crop == "Cowpea" else ""))
    if crop == "Cowpea":
        z = [r for r in beds if r["entry_name"] == "Wakamba" and setting(r) == (3,"Essunza")]
        late = next(r for r in z if r["maturity_date_das"] == 455)
        assert late["block"] == 3 and late["maturity_date"] == "2026-12-17" and late["sowing_date"] == "2025-09-18"
        full = [r["maturity_date_das"] for r in beds]
        reduced = [x for x in full if x != 455]
        assert len(full) == 72 and len(reduced) == 71 and median(full) == median(reduced) == 90
        p.para("Wakamba’s Essunza Season 3 Block 3 bed records maturity on 17 December 2026, Day 455 after sowing on 18 September 2025. The source date remains unresolved. The other 71 cowpea beds record maturity from Day 71 to Day 113, and the crop median is Day 90 with or without the record. At that setting, Wakamba’s median is Day 90 across three beds and Day 89 across the other two. The full tables retain all three beds and the paired intervals derived from their dates.")
    if crop in {"African Nightshade","Pumpkin"}:
        early = [r for r in beds if r["maturity_to_first_harvest_days"] < 0]
        assert len(early) == 1
        r = early[0]
        days = -r["maturity_to_first_harvest_days"]
        p.para(f'The first {"commercial " if crop == "Pumpkin" else ""}harvest preceded colour-change maturity by {days} '
               f'{"day" if days == 1 else "days"} on one bed, {public(r["entry_name"])} at {r["location"]} '
               f'in Season {r["season"]}, Block {r["block"]}. The paired interval retains its negative sign.',"Caption")
    lookup = index(data, ["entry_name","metric","season","location"])
    def cell(entry, metric, st):
        r = lookup.get((entry,metric,*st))
        return f'{r["centre"]}[{r["low"]}–{r["high"]}]' if r else "Not asked"
    events = [(k,v) for k,v in EVENTS.items() if any(r["metric"] == k for r in data)]
    pairs = [(k,v[2]) for k,v in PAIRS.items() if any(r["metric"] == k for r in data)]
    if crop == "Pumpkin":
        events = [(k,"Commercial harvest" if k=="first_harvest_date_das" else v) for k,v in events]
        pairs = [(k,v.replace("First flower","First female flower")) for k,v in pairs]
    p.heading(name + " dates by setting", 2, new=len(names)>=5 or crop=="Cowpea")
    p.ref("Table", " gives the exact setting medians and observed ranges for the recorded events.")
    bed_matrix(p, f"Days after sowing for reproductive events in {name}", names, events, cell,
               "Each cell shows the median and observed minimum–maximum in brackets for three beds. EM = Emmaloba. ES = Essunza.")
    # Wide coverage and long metric labels benefit from stable entry-sized page groups.
    chunk = 3 if len(pairs) > 4 else 4
    for i in range(0,len(names),chunk):
        subtitle = name + (" continued" if i else "")
        p.heading(subtitle + " paired development intervals", 2, new=len(names)>1)
        p.ref("Table", " gives the paired intervals and their observed bed ranges.")
        bed_matrix(p,f"Days between reproductive events on the same bed in {subtitle}",names[i:i+chunk],pairs,cell,
                   "Each cell shows the median and observed minimum–maximum in brackets of three bed pairs. The interval subtracts the first named event from the second. Fruit = 50% fruiting. Maturity = colour-change maturity. EM = Emmaloba. ES = Essunza." +
                   (" Not asked marks the Season 1 pumpkin interval that requires the 50% flowering question." if crop == "Pumpkin" else "") +
                   (" Negative maturity-to-harvest values indicate harvest before colour-change maturity." if crop in {"African Nightshade","Pumpkin"} else ""))


MEASURES = {
    "fruit_slq": (("Length","Length (cm)"), ("Breadth","Breadth (cm)"), ("Mass","Maturity mass (g)"), ("Ratio","Length/breadth")),
    "pod": (("Length","Length (cm)"), ("Breadth","Breadth (cm)"), ("Ratio","Length/breadth")),
    "plant_reproductive": (("Count","Count per plant"),),
    "peduncle": (("Count","Pods per peduncle"),),
    "vine": (("main_vine_length_cm","Main vine (cm)"), ("laterals_per_plant","Laterals")),
}


def geometry_chart(path, crop, beds):
    """Plot paired bed means with separate axes panels for measurement protocols."""
    if crop == "Crotalaria":
        spec = (("pod","Breadth"), ("pod","Length"))
        panels = [("Pod length and breadth", lambda r: True)]
        axes = ("Bed mean pod breadth (cm)","Bed mean pod length (cm)")
    else:
        spec = (("vine","main_vine_length_cm"), ("vine","laterals_per_plant"))
        panels = [("Season 1 direct values", lambda r: r["season"]==1),
                  ("Season 2 means of three plants", lambda r: r["season"]==2),
                  ("Season 3 means of three plants", lambda r: r["season"]==3)]
        axes = ("Main vine length (cm)","Number of laterals")
    xy = [index((r for r in beds if (r["group"],r["metric"])==key), ["bed_id"]) for key in spec]
    assert set(xy[0])==set(xy[1])
    entries = sorted({r["entry_name"] for r in xy[0].values()})
    w,h = 1650,640
    img = Image.new("RGB",(w,h),"white")
    d = ImageDraw.Draw(img)
    palette = ("#176453","#5a457a","#b36521","#376ca3","#a53955")
    normal,small,bold = font(28),font(24),font(32,True)
    def ticks(rows):
        top = max(r["value"] for r in rows.values())
        step = next(s for s in (0.5,1,2,3,5,10,20,30,50,100,200,300,500) if top/s <= 5)
        return [i*step for i in range(int(top/step)+2)]
    tx,ty = (ticks(rows) for rows in xy)
    for i,(label,accepts) in enumerate(panels):
        left = 105+i*515
        width = 980 if len(panels)==1 else 450
        top,bottom = 70,440
        px = lambda x: left + x*width/tx[-1]
        py = lambda y: bottom - y*(bottom-top)/ty[-1]
        d.text((left+width//2,29),label,font=bold,fill=INK,anchor="mm")
        for x in tx:
            d.line((px(x),top,px(x),bottom),fill="#d3dfd6",width=2)
            d.text((px(x),bottom+11),f"{x:g}",font=small,fill=MUTED,anchor="mt")
        for y in ty:
            d.line((left,py(y),left+width,py(y)),fill="#d3dfd6",width=2)
            d.text((left-8,py(y)),f"{y:g}",font=small,fill=MUTED,anchor="rm")
        for bid,r in xy[0].items():
            if not accepts(r):
                continue
            x,y = px(r["value"]),py(xy[1][bid]["value"])
            c=palette[entries.index(r["entry_name"])]
            if r["location"]==SITES[0]:
                d.ellipse((x-7,y-7,x+7,y+7),fill=c)
            else:
                d.rectangle((x-7,y-7,x+7,y+7),outline=c,width=3)
    vertical = Image.new("RGB",(400,35),"white")
    ImageDraw.Draw(vertical).text((200,17),axes[1],font=normal,fill=INK,anchor="mm")
    img.paste(vertical.rotate(90,expand=True),(0,60))
    d.text((600 if len(panels)==1 else 850,486),axes[0],font=normal,fill=INK,anchor="mm")
    for i,entry in enumerate(entries):
        x,y = (1125,110+i*76) if len(panels)==1 else (90+(i%3)*530,535+(i//3)*48)
        d.ellipse((x,y-7,x+14,y+7),fill=palette[i])
        d.text((x+22,y),public(entry),font=small,fill=INK,anchor="lm")
    img.save(path)


def spider_plot(path, beds):
    w,h = 1560,545
    img = Image.new("RGB",(w,h),"white")
    d = ImageDraw.Draw(img)
    strong,small = font(32,True),font(25)
    for i,(group,title) in enumerate((("fruit_slq","Fruit/Silique block"),("pod","Dedicated Pod block"))):
        x0=240+i*660
        d.text((x0+270,27),title,font=strong,fill=INK,anchor="mm")
        for x in (0,5,10,15,20):
            x=x0+x*26
            d.line((x,58,x,453),fill="#d5e1d8",width=2)
            d.text((x,469),str(int((x-x0)/26)),font=small,fill=MUTED,anchor="mt")
        for j,(s,site) in enumerate(SETTINGS):
            y=91+j*65
            if i==0:
                d.text((5,y),f"S{s}  {site}",font=small,fill=INK,anchor="lm")
            rows=[r for r in beds if r["group"]==group and r["metric"]=="Length" and setting(r)==(s,site)]
            if not rows:
                d.text((x0+12,y),"Not asked",font=small,fill=MUTED,anchor="lm")
                continue
            for k,r in enumerate(sorted(rows,key=lambda r:(r["value"],r["entry_name"],r["block"]))):
                x=x0+r["value"]*26
                dy=(k%5-2)*6
                d.ellipse((x-6,y+dy-6,x+6,y+dy+6), fill="#176453" if r["n"]==10 else "white",outline="#176453",width=2)
            x=x0+median(r["value"] for r in rows)*26
            d.line((x,y+21,x,y+31),fill=INK,width=4)
    d.text((750,529),"Bed mean length (cm)",font=strong,fill=INK,anchor="ms")
    img.save(path)


def measurements(p,crop,names,data,beds):
    name=public(crop)
    p.heading(name+" reproductive measurements",new=True)
    p.para(MEASURE_READ[crop])
    if crop in {"Cowpea","Crotalaria","Spider plant"}:
        p.para("Pod breadth is expressed in centimetres, the field measurement unit confirmed for the dedicated Pod series. The form displayed a millimetre label.")
    charted = crop in {"Crotalaria","Spider plant","Pumpkin"}
    if charted:
        p.ref("Figure"," shows the measured distributions on the stated sampling basis.")
        with TemporaryDirectory(dir=OUT) as tmp:
            chart=Path(tmp)/"organ.png"
            if crop=="Spider plant":
                spider_plot(chart,beds)
                title="Spider plant length by site, season and recording block."
                note="Each point is one bed mean. Open points have fewer than ten observations. Vertical offsets separate points visually. Each short tick marks the median of bed means in that row. S1 to S3 denote seasons."
            else:
                geometry_chart(chart,crop,beds)
                if crop=="Crotalaria":
                    title="Paired bed mean pod breadth and length for all four Crotalaria entries."
                    note="Each point pairs length and breadth means of the same ten pods per bed. Filled circles = Emmaloba. Open squares = Essunza. Colours identify entries. All three seasons are included."
                else:
                    title="Main vine length and lateral count in pumpkin by seasonal measurement basis."
                    note="Each point pairs both measurements for one bed. Season 1 shows direct values. The later panels use the means of three sampled plants per bed. Filled circles = Emmaloba. Open squares = Essunza. Colours identify entries. All panels share axes."
            p.figure(chart,title,note)
    lookup=index(data,["entry_name","group","metric","season","location"])
    first_table = True
    for group,labels in MEASURES.items():
        group_rows=[r for r in data if r["group"]==group]
        if not group_rows:
            continue
        metrics=[((group,k),v) for k,v in labels if any(r["metric"]==k for r in group_rows)]
        organ=next(r["organ"] for r in beds if r["group"]==group)
        heading={"vine":"vine architecture","plant_reproductive":organ.lower(),"peduncle":"pods per peduncle"}.get(group,organ.lower()+" measurements")
        depths = {r["n_samples"] for r in group_rows if r["n_samples"] is not None}
        fixed = next(iter(depths)) if len(depths)==1 else None
        def cell(e,key,st):
            r=lookup.get((e,*key,*st))
            if r is None:
                return "Not asked"
            f = lambda v: f"{v:.2f}".rstrip("0").rstrip(".")
            lines=[f'{r["centre"]:.2f}',f'{f(r["low"])}–{f(r["high"])}']
            if r["n_samples"] is None:
                lines.append("Direct")
            else:
                if fixed is None:
                    lines.append(f'{r["n_samples"]} sampled')
                if r["within"] is not None:
                    lines.append(f'IQR {r["within"]:.2f}' + (f' ({r["n_with_spread"]})' if r["n_with_spread"]<3 else ""))
            return "\n".join(lines)
        step=2 if (crop,group)==("Cowpea","pod") else max(1,12//len(metrics))
        separate = (crop,group) in {("Cowpea","plant_reproductive"),("Spider plant","pod")}
        for i in range(0,len(names),step):
            suffix=" continued" if i else ""
            p.heading(name+" "+heading+suffix,2,new=bool(i) or (first_table and charted) or separate)
            p.ref("Table"," gives the bed summaries for each entry and setting.")
            bed_matrix(p,f"{name} {heading} across the six settings{suffix}",names[i:i+step],metrics,cell,
                       "Each cell gives the median and range of three bed means. "+
                       (f"Each repeat-based setting contributes {fixed} samples across three beds. " if fixed else "Sample counts are totals across the three beds. ")+
                       "IQR is the median of available within-bed interquartile ranges, with the contributing bed count in parentheses when fewer than three. EM = Emmaloba. ES = Essunza."+
                       (" Length/breadth is the mean of ratios computed from paired measurements on individual organs." if any(k[1]=="Ratio" for k,_ in metrics) else "")+
                       (" Direct identifies the Season 1 bed values and their median and range. Later lateral counts are per sampled plant." if group=="vine" else "")+
                       (" Not asked identifies Season 1, when the dedicated Pod block was unavailable." if crop=="Spider plant" and group=="pod" else ""))
            first_table = False


def swatch_key(p, states, codes):
    paragraph = p.para("", "Caption")
    for i, state in enumerate(states):
        if i:
            paragraph.add_run("   |   ")
        for atom in state.split(" + "):
            run = paragraph.add_run("■")
            run.font.color.rgb = RGBColor.from_string(HUES[atom])
        paragraph.add_run(" "+codes[state]+" "+state)


def descriptors(p,crop,names,data,ev):
    name=public(crop)
    p.heading(name+" recorded reproductive descriptors",new=crop not in {"Ethiopian kales","Jute mallow"})
    p.para(DESCRIPTOR_READ[crop])
    by_q=groups(data,lambda r:r["question"])
    shared=[]
    varying=[]
    for q,z in by_q.items():
        states=sorted({r["state"] for r in z})
        if len(states)==1:
            shared.append([descriptor_label(q,ev),states[0],f"{len(z)}/{len(z)}"])
        else:
            varying.append((q,z,states))
    if shared:
        p.ref("Table"," lists the states recorded on every assessed bed for these descriptors.")
        p.table(f"Shared recorded responses for {name}",["Descriptor","Recorded response","Beds with response"],shared,[76,57,41],
                "Counts cover both sites and all three seasons.")
    for q,z,states in varying:
        g=groups(z,lambda r:(r["entry_name"],*setting(r)))
        codes={v:f"C{i+1}" for i,v in enumerate(states)}
        if q in COLOUR_FIELDS:
            swatch_key(p,states,codes)
        p.ref("Table"," shows the complete response sets and their counts in each setting.")
        rows=[]
        for e in names:
            cells=[]
            for st in SETTINGS:
                ct=Counter(r["state"] for r in g[e,*st])
                assert sum(ct.values())==3
                cells.append("\n".join(f"{codes[v]} {n}/3" for v,n in sorted(ct.items())))
            rows.append([public(e),*cells])
        p.table(f"{descriptor_label(q,ev)} by entry and setting for {name}",["Entry",*HEAD],rows,[57,19.5,19.5,19.5,19.5,19.5,19.5],
                "EM = Emmaloba. ES = Essunza. Counts are out of three beds. "+
                " · ".join(f"{codes[v]} = {v}" for v in states)+".")


def options(p,ev,crops):
    offered=groups([r for r in ev["availability"] if r["offered"]],lambda r:(r["species_group"],r["question"],r["season"]))
    for subset in (crops[:3],crops[3:]):
        rows=[]
        p.heading("Reproductive descriptor choices"+(" continued" if subset[0]!=crops[0] else ""),new=True)
        p.ref("Table"," lists the response choices available for the eligible crop and descriptor.")
        for crop in subset:
            for q in ev["labels"]:
                menus=[sorted(r["option"] for r in offered[crop,q,s]) for s in (1,2,3)]
                assert menus[1]==menus[2]
                if menus[0]:
                    assert set(menus[0]) <= set(menus[1])
                    rows.append([public(crop),descriptor_label(q,ev),", ".join(menus[0]),
                                 "Same choices" if menus[0]==menus[1] else "Adds "+", ".join(sorted(set(menus[1])-set(menus[0])))])
        p.table("Offered choices for "+", ".join(map(public,subset)),["Crop","Descriptor","Season 1 choices","Seasons 2 and 3"],
                rows,[28,39,70,37],"An offered choice may have no recorded responses. Colour sets can contain multiple choices where allowed.")


def overview(p,ev,crops):
    p.para("VIHIGA TLV CATALOGUE  /  RESULTS","Caption")
    p.para("Fruit and reproductive development","Title")
    p.para("Fruiting, colour-change maturity and harvest describe different stages of development. Their timing varied across entries and settings, while the measured organs, plant counts and descriptors reveal differences at different sampling levels. The Fruit section covered 26 entries from seven crops. Amaranth’s reproductive observations belong to Inflorescence and Seed.")
    p.para("Day 0 is the sowing date of the linked nursery batch. The 50% fruiting date marks when half the plants had fruits, pods or siliques. The maturity date uses colour change in more than half the plants. Pumpkin’s first harvest refers to the commercial stage. Intervals subtract the dates recorded on the same bed before taking the median. Each setting has three beds per entry.")
    p.ref("Table"," gives the number of beds contributing each event and the interval from 50% flowering to 50% fruiting.")
    rows=[]
    for crop in crops:
        b=[r for r in ev["beds"] if r["species_group"]==crop]
        rows.append([public(crop),len(b)//18,*[sum(r[k] is not None for r in b) or "Not asked" for k in (*EVENTS,"flowering50_to_fruiting50_days")]])
    p.table("Reproductive event and paired support by crop",["Crop","Entries","50% fruiting","Maturity","First harvest","Last harvest","50% flower to fruit"],
            rows,[40,16,22,22,22,22,30],
            "Counts are field beds. Season 1 pumpkin lacks the 50% flowering date, so the paired interval uses the 60 eligible beds from Seasons 2 and 3.")
    p.para("For measured traits, a setting median gives equal weight to its three beds. Pooled entry summaries give equal weight to all contributing beds within the specified protocol. A pooled median is calculated from bed values. Within-bed interquartile ranges describe the middle half of the sampled observations. The ranges in figures and tables show observed spread.")
    p.para("Descriptors are scored on beds. A plus sign in a response joins options selected together. Seed counts per sampled organ appear in the Seed section. The companion provides exact calendar dates and individual bed and sample records.", "Caption")


def main():
    filterwarnings("ignore",message="Workbook contains no default style")
    ev=json.loads((OUT/"fruit-evidence.json").read_text(encoding="utf-8"))
    assert ev["freeze"]=="1.0.0"
    verify(ev)
    crops=[c for c in dict.fromkeys(r["species_group"] for r in ev["entries"]) if c!="Amaranth"]
    p=FruitProof("Fruit and reproductive development","fruit")
    overview(p,ev,crops)
    for crop in crops:
        names=sorted(r["entry_name"] for r in ev["entries"] if r["species_group"]==crop)
        sub=lambda k:[r for r in ev[k] if r["species_group"]==crop]
        timing_section(p,crop,names,sub("event_settings"),sub("beds"))
        measurements(p,crop,names,sub("measure_settings"),sub("measured"))
        descriptors(p,crop,names,sub("answers"),ev)
    options(p,ev,crops)
    baseline=ORIGINAL_REPORT
    identities={(c.author,c.initials) for c in Document(baseline).comments}
    assert len(identities)==1
    author,initials=identities.pop()
    p.doc.add_comment(p.doc.paragraphs[1].runs,text="Update exhibit numbering after catalogue integration.",author=author,initials=initials)
    p.doc.core_properties.title="Fruit and reproductive development"
    with TemporaryDirectory(dir=OUT) as tmp:
        candidate=Path(tmp)/PROOF.name
        p.doc.save(candidate)
        tables,refs=p.verify_saved(candidate)
        candidate.replace(PROOF)
    print(f"Verified 468 Fruit beds, 1,044 descriptor responses, 920 event setting summaries, and 492 measurement setting summaries. Reopened {tables} tables and {refs} native references.")


if __name__=="__main__":
    main()
