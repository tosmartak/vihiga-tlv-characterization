"""Build the observed-settings synthesis and full entry-profile pilots."""

import json
import re
from collections import Counter
from datetime import date, timedelta
from itertools import combinations, product
from pathlib import Path
from statistics import mean, median
from tempfile import TemporaryDirectory

from docx import Document
from PIL import Image, ImageDraw

from write_fruit_proof import FruitProof
from write_germination_proof import OUT, chart, public, worksheet
from write_inflorescence_proof import load_book
from write_vegetative_proof import HEAD, INK, MUTED, SETTINGS, SITES, font, groups, index, near, setting

PILOTS = ("Livokoi", "Cucurbita pepo GBK 054190M1")
GERM = "Germination by last recorded count (%)"
LEAF = "Sampled leaf or leaflet length (cm)"
MASS = "Mass of 1,000 seeds (g)"
METRICS = ("Nursery endpoint (pp)", "First flowering (days)", "Leaf length (cm)", "1,000-seed mass (g)")
KEY = ("species_group","entry_name","trait","basis")
STAGES = ("vegetative", "inflorescence", "fruit", "seed", "post-harvest")
SYNTHESIS = OUT / "synthesis-section.docx"
PROFILES = OUT / "entry-profile-pilots.docx"


def evidence(name):
    return json.loads((OUT/f"{name}-evidence.json").read_text(encoding="utf-8"))


def first_flower(label):
    return bool(re.match(r"First (female )?flower emergence",label))


def contrast_metric(label):
    return METRICS[1] if first_flower(label) else dict(zip((GERM,LEAF,MASS),(METRICS[0],METRICS[2],METRICS[3])))[label]


def tuple_key(r):
    return tuple(r[k] for k in KEY)


def number(x, places=2, signed=False):
    value=f"{x:+.{places}f}" if signed else f"{x:.{places}f}"
    if not float(value):
        if abs(x)>1e-10 and places:
            step=f"{10**-places:.{places}f}"
            return f"<{step}" if x>0 else f">-{step}"
        return "0"
    return value.rstrip("0").rstrip(".") if places else value


def validate(ev, stage, germ):
    assert ev["freeze"]=="1.0.0" and [setting(r) for r in ev["environments"]]==SETTINGS
    assert ev["nursery"]==germ["batches"]
    stage_answers={(r["bed_id"],r["question"]):r for v in stage.values() for r in v["answers"]}
    assert len(stage_answers)==len(ev["responses"])==5562
    for r in ev["responses"]:
        x=stage_answers[r["bed_id"],r["question"]]
        assert all(r[k]==x[k] for k in ("state","species_group","entry_name","season","location","block"))
        selected=x["selected"] if isinstance(x["selected"],list) else [x["selected"]]
        assert set(r["selected"])==set(selected)
    offered=lambda rows:{(r["season"],r["species_group"],r["question"],r["option"]) for r in rows if r["offered"]}
    assert offered(ev["availability"])==set.union(*(offered(v["availability"]) for v in stage.values()))
    menu=groups(ev["availability"],lambda r:(r["species_group"],r["question"],r["season"]))
    by_period=groups(ev["responses"],lambda r:(r["species_group"],r["question"],r["choice_period"]))
    assert len(by_period)==len(ev["descriptor_periods"])==77
    for p in ev["descriptor_periods"]:
        c,q=p["crop"],p["question"]
        seasons=p["seasons"] if isinstance(p["seasons"],list) else [p["seasons"]]
        signatures={frozenset(r["option"] for r in menu[c,q,s]) for s in seasons}
        assert len(signatures)==1
        assert all(frozenset(r["option"] for r in menu[c,q,s]) not in signatures
                   for s in (1,2,3) if s not in seasons)
        responses=by_period[c,q,", ".join(map(str,seasons))]
        assert p["beds"]==len(responses)
        entry_setting=groups(responses,lambda r:(r["entry_name"],setting(r)))
        names=sorted({r["entry_name"] for r in responses})
        settings=sorted({setting(r) for r in responses})
        states=lambda name,env:[r["state"] for r in entry_setting[name,env]]
        within=[a==b for n,e in product(names,settings) for a,b in combinations(states(n,e),2)]
        same=[a==b for n in names for x,y in combinations(settings,2)
              for a,b in product(states(n,x),states(n,y))]
        between=[a==b for n,m in product(names,repeat=2) if n!=m
                 for x,y in combinations(settings,2) for a,b in product(states(n,x),states(m,y))]
        near(p["within_setting"],mean(within))
        near(p["same_entry"],mean(same))
        if between:
            near(p["between_entries"],mean(between))
        else:
            assert p["between_entries"] is None
    units=groups(ev["records"],tuple_key)
    assert len(units)==len(ev["estimates"])==1207
    est=index(ev["estimates"],KEY)
    assert set(units)==set(est)
    for k,z in units.items():
        a=est[k]
        assert len({r["unit"] for r in z})==len(z)
        s=groups(z,setting)
        for i,env in enumerate(SETTINGS):
            x=[r["value"] for r in s[env]]
            assert a["support"][i]==len(x)
            if x:
                for n,fn in (("medians",median),("lows",min),("highs",max)):
                    near(a[n][i],fn(x))
            else:
                assert all(a[n][i] is None for n in ("medians","lows","highs"))
    e=groups(ev["estimates"],lambda r:(r["species_group"],r["entry_name"]))
    for r in ev["site_contrasts"]:
        a=next(a for a in e[r["species_group"],r["entry_name"]] if a["trait"]==r["trait"])
        i=(r["season"]-1)*2
        near(r["difference"],a["medians"][i]-a["medians"][i+1])
    assert len(ev["site_contrasts"])==468
    for r in ev["ranges"]:
        a=next(a for a in e[r["Crop"],r["Entry"]] if first_flower(a["trait"]))
        v=a["medians"]
        reduced=[max(v[:i]+v[i+1:])-min(v[:i]+v[i+1:]) for i in range(6)]
        dropped=r["Omitted"] if isinstance(r["Omitted"],list) else [r["Omitted"]]
        assert r["Range"]==max(v)-min(v) and r["Reduced"]==min(reduced)
        assert dropped==[i+1 for i,x in enumerate(reduced) if x==min(reduced)]
    with load_book("data/processed/tlv_analysis_ready.xlsx") as book:
        frozen_beds=index(worksheet(book,"field_units"),["bed_id"])
        frozen_stage=index(worksheet(book,"assessment_coverage"),["bed_id","stage"])
    for b in ev["pilot_beds"]:
        source=frozen_beds[b["bed_id"],]
        assert all(b[k]==source[k] for k in ("entry_name","season","location","block"))
    for r in ev["pilot_assessments"]:
        assert r==frozen_stage[r["bed_id"],r["stage"]]
    assert len(ev["pilot_beds"])==36 and len(ev["pilot_assessments"])==180
    leaf=index(stage["vegetative"]["beds"],["bed_id"])
    flowering=index(stage["inflorescence"]["beds"],["bed_id"])
    stalks=index(stage["inflorescence"]["stalk_beds"],["bed_id"])
    fruit_dates=index(stage["fruit"]["beds"],["bed_id"])
    post=index(stage["post-harvest"]["beds"],["bed_id"])
    measured={
        "seed":index(stage["seed"]["measured"],["bed_id","group","metric"]),
        "fruit":index(stage["fruit"]["measured"],["bed_id","group","metric"]),
    }
    timing_labels = {
        "First female flower emergence (days after sowing)":"date_first_flower_das",
        "First flower emergence (days after sowing)":"date_first_flower_das",
        "50% flowering (days after sowing)":"date_50_flowering_das",
        "First flower to 50% flowering (days)":"first_to_50_flowering_days",
        "First female flower to 50% flowering (days)":"first_to_50_flowering_days",
        "50% of plants with pods, siliques or fruits (days after sowing)":"fruiting_date_das",
        "Colour-change maturity (days after sowing)":"maturity_date_das",
        "First commercial-stage harvest (days after sowing)":"first_harvest_date_das",
        "50% flowering to 50% fruiting (days)":"flowering50_to_fruiting50_days",
        "50% fruiting to colour-change maturity (days)":"fruiting50_to_maturity_days",
        "First female flower to colour-change maturity (days)":"first_flower_to_maturity_days",
        "First female flower to first commercial-stage harvest (days)":"first_flower_to_first_harvest_days",
        "Colour-change maturity to first commercial-stage harvest (days)":"maturity_to_first_harvest_days",
    }
    leaf_keys={
        LEAF:"leaf_length_cm_mean","Sampled leaf or leaflet breadth (cm)":"leaf_width_cm_mean",
        "Paired leaf or leaflet length-to-breadth ratio":"leaf_length_width_ratio_mean",
        "Within-bed leaf or leaflet length IQR (cm)":"leaf_length_cm_iqr",
        "Within-bed leaf or leaflet breadth IQR (cm)":"leaf_width_cm_iqr",
        "Within-bed leaf or leaflet length-to-breadth ratio IQR":"leaf_length_width_ratio_iqr",
    }
    detail = {
        "Plant height (cm)":("seed","architecture","plant_height_cm"),
        "Main vine length (cm)":("fruit","vine","main_vine_length_cm"),
        "Laterals per plant":("fruit","vine","laterals_per_plant"),
        "Fruit length (cm) · Seed section":("seed","pumpkin_fruit","fruit_length_cm"),
        "Fruit breadth (cm) · Seed section":("seed","pumpkin_fruit","fruit_width_cm"),
        "Fruit mass at maturity (g) · Seed section":("seed","pumpkin_fruit","fruit_mass_g"),
        "Fruit length-to-breadth ratio · Seed section":("seed","pumpkin_fruit","fruit_length_width_ratio"),
        "Seeds counted per fruit":("seed","seed_count","seeds_per_reproductive_unit"),
        "Pumpkin seed length (cm)":("seed","pumpkin_seed","seed_length_cm"),
        "Pumpkin seed breadth (cm)":("seed","pumpkin_seed","seed_width_cm"),
        "Pumpkin seed length-to-breadth ratio":("seed","pumpkin_seed","seed_length_width_ratio"),
    }
    seed_fruits=groups(stage["seed"]["fruit_seed"],lambda r:r["bed_id"])
    for r in ev["records"]:
        if r["mode"]=="batch":
            continue
        bid=(r["unit"],)
        t=r["trait"].replace("Â·","·")
        if t in leaf_keys:
            near(r["value"],leaf[bid][leaf_keys[t]])
        elif t in {MASS,"Estimated seeds per gram"}:
            near(r["value"],post[bid]["seed_wt_1000" if t==MASS else "seeds_per_g"])
        elif first_flower(t):
            near(r["value"],flowering[bid]["date_first_flower_das"])
        elif r["entry_name"] in PILOTS:
            if t in timing_labels:
                k=timing_labels[t]
                x=flowering[bid] if k in flowering[bid] else fruit_dates[bid]
                near(r["value"],x[k])
            elif t in ("Inflorescence stalk length (cm)","Within-bed inflorescence stalk length IQR (cm)"):
                near(r["value"],stalks[bid]["stalk_length_cm_mean" if t.startswith("Inflorescence") else "stalk_length_cm_iqr"])
            elif t.removeprefix("Within-bed IQR · ") in detail:
                source,group,field=detail[t.removeprefix("Within-bed IQR · ")]
                near(r["value"],measured[source][bid[0],group,field]["iqr" if t.startswith("Within-bed") else "value"])
            elif t.startswith("Within-fruit pumpkin seed"):
                field="seed_width_cm" if "breadth IQR" in t and "ratio" not in t else (
                    "seed_length_width_ratio" if "ratio" in t else "seed_length_cm")
                near(r["value"],mean(x[field+"_iqr"] for x in seed_fruits[bid[0]]))
            elif t=="Seeds counted per kilogram of sampled fruit":
                organ=[x for x in stage["seed"]["organs"] if x["bed_id"]==bid[0]]
                near(r["value"],mean(x["seeds_per_reproductive_unit"]*1000/x["fruit_mass_g"] for x in organ))
            else:
                raise ValueError(t)
    # These unequal statistics prevent a pooled bed median from entering a compact profile.
    for t, pooled, equal in (("Pods per plant",13.1,12.55),("Pod length (cm)",13.245,13.48)):
        a=next(r for r in e["Cowpea","Elanda"] if r["trait"]==t)
        raw=[r["value"] for r in units[tuple_key(a)]]
        check=[r["value"] for r in stage["fruit"]["measured"] if r["entry_name"]=="Elanda" and r["label"]==t]
        assert len(raw)==len(check)==18 and a["support"]==[3]*6
        for x,y in zip(sorted(raw),sorted(check),strict=True):
            near(x,y)
        near(median(raw),pooled)
        near(median(a["medians"]),equal)


CROP_READ = {
    "African Nightshade": "The two entries shared the four vegetative responses and the White, Small seed records. Blade dimensions and post-harvest mass ranges overlapped. Site order still changed. Both entries reached first flowering earlier at Emmaloba in Seasons 1 and 3 and at Essunza in Season 2. Purple and Purple-Green first appeared among the offered ripe-fruit colour choices in Season 2, so the Season 1 Mixture records belong to a different choice period.",
    "Amaranth": "All 13 entries first flowered earlier at Emmaloba in Season 1 and at Essunza in Season 2. Livokoi’s nursery site contrast also changed direction, from 47.0 points higher at Essunza in Season 1 to 55.6 points higher at Emmaloba in Season 3. Amaranthus spinosus and Livokoi overlap in measured leaf length, yet their observed 1,000-seed mass ranges are distinct. Seed shattering separates some entries that share foliage states. The direct Season 1 stalk values remain on their own basis.",
    "Cowpea": "The Twining habit distinguishes Elanda across all 18 beds, while its leaflet-shape response changed by setting. Sword-like leaves had narrower measured leaflets than all other entries in the observed beds. Injofu’s seed mass was higher at Emmaloba in every season, and each of the other three entries showed the reverse pattern. Later Cream-white eye colour came from a choice list that differed from Season 1.",
    "Crotalaria": "All beds recorded Yellow flowers and No pod shattering. Pod breadth separated two groups whose lengths overlapped. Seeds counted in separate sampled pods had closely spaced entry medians and overlapping bed ranges. The seed-mass site contrast was consistently positive for Mioma and Crotalaria ochroleuca and negative for Milulu and C. lanceolata, with Emmaloba minus Essunza as the contrast.",
    "Ethiopian kales": "One entry represents this crop. First flowering at Essunza in Season 1 drives much of its observed range, while the narrow Season 2 Emmaloba leaf breadths drive a different measure, the paired leaf ratio. All five eligible vegetative scores were shared across its 18 beds. The post-harvest mass medians remained higher at Emmaloba in all three seasons. These are within-entry comparisons.",
    "Jute mallow": "The seven entries shared Brown seed colour and Long pod fruit shape, and their fruit length and mass ranges overlapped. Height and breadth were measured at 50% flowering. Six entries were shorter and narrower at Emmaloba in Season 2, while all seven were taller and broader there in Season 3. The narrow Red stem canopy reading materially changes one bed’s mean ratio and remains visible with its sensitivity comparison.",
    "Pumpkin": "All 90 beds recorded ridged fruit surfaces and White seed-coat colour. Fruit-set scores and measured dimensions distinguish some entries. Pumpkin C had the lowest setting median 1,000-seed mass in all six settings, with some overlap in the bed ranges. The Cucurbita pepo accession spans both the earliest and latest first female flowering medians. Direct Season 1 seed and vine values are shown separately from the later repeat-based measurements.",
    "Spider plant": "All three entries first flowered earlier at Emmaloba in all three seasons. Their recorded germination endpoints instead favoured Essunza in Season 2 and Emmaloba in Season 3. Tall broad leaves alone was recorded as Upright, although leaflet breadths overlapped. The Fruit/Silique length records and the later dedicated Pod measurements describe separate samples.",
}


def range_figure(path, rows):
    w, step, x0, right, y0=1560,70,604,1500,45
    bottom=y0+len(rows)*step
    img=Image.new("RGB",(w,bottom+87),"white")
    d=ImageDraw.Draw(img)
    normal,small=font(27),font(25)
    px=lambda x:x0+x*(right-x0)/90
    for tick in range(0,91,15):
        d.line((px(tick),y0,px(tick),bottom),fill="#d5e1d8",width=2)
        d.text((px(tick),bottom+12),str(tick),font=small,fill=MUTED,anchor="mt")
    for i,r in enumerate(rows):
        y=y0+step*i+step//2
        d.text((5,y-14),public(r["Entry"]),font=normal,fill=INK,anchor="lm")
        d.text((5,y+15),public(r["Crop"]),font=small,fill=MUTED,anchor="lm")
        a,b=px(r["Reduced"]),px(r["Range"])
        d.line((a,y,b,y),fill="#176453",width=4)
        d.ellipse((b-8,y-8,b+8,y+8),fill="#176453")
        d.ellipse((a-7,y-7,a+7,y+7),fill="white",outline="#176453",width=3)
    d.text((1040,bottom+68),"Range of setting medians (days)",font=normal,fill=INK,anchor="ms")
    img.save(path)


def contrast_figure(path, by_crop, crops):
    w,step,x0,panel,y0=1635,65,340,425,66
    bottom=y0+len(crops)*step
    img=Image.new("RGB",(w,bottom+85),"white")
    d=ImageDraw.Draw(img)
    body,small,bold=font(28),font(25),font(31,True)
    for i,crop in enumerate(crops):
        y=y0+i*step
        if not i%2:
            d.rectangle((0,y,w,y+step-1),fill="#eef4ef")
        d.text((7,y+step//2),public(crop),font=body,fill=INK,anchor="lm")
    bound=25*max(2, int(max(abs(r["difference"]) for z in by_crop.values()
                            for r in z if first_flower(r["trait"]))//25)+1)
    for s in (1,2,3):
        left=x0+(s-1)*panel
        px=lambda x:left+(x+bound)*(panel-58)/(2*bound)
        d.text((px(0),24),f"Season {s}",font=bold,fill=INK,anchor="mm")
        for tick in (-bound,-bound/2,0,bound/2,bound):
            x=px(tick)
            d.line((x,y0,x,bottom),fill="#647e70" if not tick else "#d5e1d8",width=3 if not tick else 2)
            d.text((x,bottom+11),number(tick,1),font=small,fill=MUTED,anchor="mt")
        for i,crop in enumerate(crops):
            y=y0+i*step+step//2
            z=sorted(r["difference"] for r in by_crop[crop] if r["season"]==s and first_flower(r["trait"]))
            for k,v in enumerate(z):
                h=y+((k%5)-2)*6
                x=px(v)
                d.ellipse((x-5,h-5,x+5,h+5),fill="#176453" if v<0 else "#a15123" if v>0 else "#697872")
    d.text((970,bottom+66),"First-flowering difference in days (Emmaloba minus Essunza)",font=body,fill=INK,anchor="ms")
    img.save(path)


def synthesis(p,ev,crops):
    p.para("VIHIGA TLV CATALOGUE  /  RESULTS","Caption")
    p.para("Synthesis across observed settings","Title")
    p.para("An entry can retain a recognisable descriptor across all six settings while showing a different site contrast for timing, size or seed mass. The comparisons below separate recorded states, the direction of site differences and the sensitivity of observed ranges to individual settings.")
    p.para("A site contrast subtracts Essunza from Emmaloba for the same entry and season. Nursery contrasts use one batch per site and compare the percentage germinated by the final recorded count. Field contrasts compare medians of three beds per site. A reversal requires at least one positive and one negative contrast. A tie alone cannot produce a reversal.")
    signed=groups(ev["site_contrasts"],lambda r:r["species_group"])
    p.ref("Table"," counts entries whose site ordering reversed for each outcome.")
    rows=[]
    for crop in crops:
        z=groups(signed[crop],lambda r:(r["entry_name"],contrast_metric(r["trait"])))
        n=sum(r["species_group"]==crop for r in ev["entries"])
        counts=[]
        for metric in METRICS:
            hits=sum(any(r["difference"]>0 for r in v) and any(r["difference"]<0 for r in v)
                     for (_,m),v in z.items() if m==metric)
            counts.append(f"{hits} of {n}")
        rows.append([public(crop),*counts])
    p.table("Entries with a reversal in site order across the three seasons",
            ["Crop",*METRICS],rows,[44,32,32,32,34],
            "Counts give entries with both signs out of all entries in that crop. First flowering refers to the first female flower in pumpkin.")
    p.para("Beds were re-randomized each season, and seed was regenerated between seasons. These are descriptive comparisons across the observed settings and planting material.")
    p.para("The crop catalogue gives equal weight to setting medians in its compact profiles. For Elanda cowpea, the median of six setting medians was 12.55 pods per plant and 13.48 cm for pod length. The corresponding medians of the 18 bed means were 13.10 pods per plant and 13.245 cm. The summaries answer different questions about the centre of the observations.")
    p.heading("Direction and size of site contrasts",new=True)
    p.para("All amaranth entries changed the direction of their first-flowering contrast from Season 1 to Season 2. Spider plant had consistently earlier first flowering at Emmaloba, even though its nursery endpoints favoured different sites in Seasons 2 and 3.")
    p.ref("Figure"," shows the sign and size of the first-flowering contrast for each entry and season.")
    with TemporaryDirectory(dir=OUT) as tmp:
        path=Path(tmp)/"sites.png"
        contrast_figure(path,signed,crops)
        p.figure(path,"Signed first-flowering contrasts for all 39 entries.",
                 "Each point is one entry. Negative values indicate earlier first flowering at Emmaloba. Positive values indicate earlier first flowering at Essunza. The dark vertical line marks zero. Small vertical offsets separate overlapping points. Pumpkin uses first female flowering.")
    for subset in (crops[:1],crops[1:2],crops[2:5],crops[5:7],crops[7:]):
        p.heading("Site contrasts for "+", ".join(map(public,subset)),2,new=subset!=crops[:1])
        p.ref("Table"," gives the signed differences for each outcome in all three seasons.")
        rows=[]
        for crop in subset:
            z=index(signed[crop],["entry_name","trait","season"])
            names=sorted({r["entry_name"] for r in signed[crop]})
            labels={contrast_metric(r["trait"]):r["trait"] for r in signed[crop]}
            for j,name in enumerate(names):
                rows.append([public(crop) if not j else "",public(name),*[
                    "\n".join(number(z[name,labels[k],s]["difference"],0 if k==METRICS[1] else 2,True)
                              for s in (1,2,3)) for k in METRICS]])
        p.table("Emmaloba minus Essunza for "+", ".join(map(public,subset)),
                ["Crop","Entry",*METRICS],rows,[23,47,26,26,26,26],
            "Values correspond to Seasons 1, 2 and 3 from top to bottom. A positive value means a higher measurement or later date at Emmaloba. pp = percentage points. Leaf length uses the medians of bed means. Pumpkin uses first female flowering.")
    rr=groups(ev["ranges"],lambda r:r["Crop"])
    chosen=[max(rr[c],key=lambda r:(r["Range"]-r["Reduced"],r["Range"],r["Entry"])) for c in crops]
    p.heading("Dependence of flowering ranges on one setting")
    p.para("The range is the latest minus the earliest of the six setting medians. To check how much one setting contributes, the calculation omits each setting in turn and reports the smallest range among the six five-setting results. This diagnoses sensitivity to a single observed setting. All settings remain in the principal results.")
    p.para("The Ethiopian kales range shrinks from 48 to eight days when Essunza in Season 1 is omitted. The Cucurbita pepo accession’s first-female-flowering range shrinks from 81 to 48 days without Emmaloba in Season 2. The remaining range therefore still covers a substantial spread for that accession.")
    p.ref("Figure"," compares the full and reduced ranges for the entry most affected by one omission in each crop.")
    with TemporaryDirectory(dir=OUT) as tmp:
        path=Path(tmp)/"ranges.png"
        range_figure(path,chosen)
        p.figure(path,"Largest reduction in observed flowering range within each crop.",
                 "Filled point = range across six settings. Open point = smallest range after omitting one setting. The connecting line shows the reduction. The tables identify the omitted settings, including ties. Pumpkin uses first female flowering.")
    for i,subset in enumerate((crops[:2],crops[2:5],crops[5:])):
        p.heading("Flowering ranges and omitted settings"+(" continued" if i else ""),2,new=True)
        p.ref("Table"," gives the range and the setting or settings whose removal produces the smallest five-setting range.")
        rows=[]
        for crop in subset:
            for r in sorted(rr[crop],key=lambda x:x["Entry"]):
                om=r["Omitted"] if isinstance(r["Omitted"],list) else [r["Omitted"]]
                label=[]
                for k in om:
                    s,site=SETTINGS[k-1]
                    label.append(f"{site} S{s}")
                rows.append([public(crop),public(r["Entry"]),r["Range"],r["Reduced"]," / ".join(label) if r["Range"]!=r["Reduced"] else "No reduction"])
        p.table("Six-setting and smallest five-setting first-flowering ranges for "+", ".join(map(public,subset)),
                ["Crop","Entry","Six settings (days)","Five settings (days)","Omitted setting"],rows,[29,54,24,24,43],
                "S1 to S3 identify seasons. Multiple labels indicate tied omissions, evaluated one setting at a time. No reduction means every omission gives the full range.")
    p.heading("Descriptor agreement across settings",new=True)
    p.para("A descriptor can be recorded consistently for the same entry and still be common to its peers. Growth habit in African nightshade is an example. In spider plant, plant type agreed in every comparison within an entry, and in one third of comparisons between different entries. Crotalaria stem colour agreed across all bed pairs within a setting, while agreement declined when the same entry was compared across settings.")
    selected={
        "African Nightshade":["growth_habit"],"Amaranth":["seed_shattering","stalk_color"],
        "Cowpea":["growth_habit"],"Crotalaria":["stem_color"],"Ethiopian kales":["stalk_color"],
        "Jute mallow":["stem_color"],"Pumpkin":["fruit_set"],"Spider plant":["plant_type"],
    }
    rows=[]
    for crop in crops:
        for q in selected[crop]:
            for r in ev["descriptor_periods"]:
                if (r["crop"],r["question"])!=(crop,q):
                    continue
                seasons=r["seasons"] if isinstance(r["seasons"],list) else [r["seasons"]]
                values=[f"{r[k]*100:.1f}%" if r[k] is not None else "One entry"
                        for k in ("within_setting","same_entry","between_entries")]
                rows.append([public(crop),r["label"],", ".join(map(str,seasons)),r["beds"],*values])
    p.ref("Table"," contrasts agreement within one setting and agreement across settings for selected descriptors.")
    p.table("Agreement in recorded descriptor responses for selected traits",
            ["Crop","Descriptor","Seasons","Beds","Same entry and setting","Same entry across settings","Different entries across settings"],
            rows,[26,35,18,13,26,27,29],
            "Percentages give bed pairs with an identical full response. The two across-setting columns compare beds from different settings. Settings and eligible entry pairs receive equal weight within each comparison. Rows separate seasons when offered choices changed.")
    for i,subset in enumerate((crops[:4],crops[4:])):
        p.heading("How descriptors and measurements complement one another"+(" continued" if i else ""),new=True)
        for crop in subset:
            p.heading(public(crop),2)
            p.para(CROP_READ[crop])


SETTING_NOTE = "EM = Emmaloba. ES = Essunza. S1 to S3 identify seasons."
FIELD_NOTE = "Cells give the median and observed minimum to maximum of the contributing bed summaries. All numeric cells use three beds unless the cell gives a different count. n/a indicates that the specified protocol did not apply."
LEAF_SPECS = [(LEAF, "Leaf length (cm)"),
              ("Sampled leaf or leaflet breadth (cm)", "Leaf breadth (cm)"),
              ("Paired leaf or leaflet length-to-breadth ratio", "Leaf length ÷ breadth"),
              ("Within-bed leaf or leaflet length IQR (cm)", "Leaf length spread (cm)"),
              ("Within-bed leaf or leaflet breadth IQR (cm)", "Leaf breadth spread (cm)"),
              ("Within-bed leaf or leaflet length-to-breadth ratio IQR", "Leaf ratio spread")]


def median_range(a,i):
    if not a["support"][i]:
        return "n/a"
    centre,lo,hi=(number(a[k][i]) for k in ("medians","lows","highs"))
    text=f"{centre}\n{lo} to {hi}"
    return text+f"\n{a['support'][i]} beds" if a["support"][i]!=3 else text


def clean_trait(a):
    return a["trait"].replace("Â·","·")


def select(a,trait,basis=""):
    return next(x for x in a if clean_trait(x)==trait and x["basis"].startswith(basis))


def compact_estimate(a):
    values=[v for v in a["medians"] if v is not None]
    return number(median(values)), f"{number(min(values))} to {number(max(values))}",len(values)


def field_table(p,title,rows,note):
    p.ref("Table"," gives the setting medians and observed bed ranges.")
    p.table(title,["Measure",*HEAD],rows,[48,*([21]*6)],f"{note} {SETTING_NOTE} {FIELD_NOTE}")


def field_rows(a,specs):
    rows=[]
    for trait,label,*basis in specs:
        x=select(a,trait,*basis)
        rows.append([label,*[median_range(x,i) for i in range(6)]])
    return rows


def crop_opening(p,crop,entries,est,tmp):
    am=crop=="Amaranth"
    p.heading("Amaranth" if am else "Pumpkin",new=not am)
    p.para(
        "Thirteen entries represented amaranth. Leaf geometry, branching, inflorescence stalks, shattering and post-harvest seed mass describe different parts of each entry’s phenotype. The seasonal forms did not include a Fruit assessment for amaranth."
        if am else
        "Five entries represented pumpkin. The field forms recorded leaf and vine structure, first female flowering, fruiting, colour-change maturity, first commercial-stage harvest and seed traits. Vine and seed-dimension sampling changed after Season 1."
    )
    p.para(
        "Livokoi and Essunza 1 Golden both varied strongly by setting. The site pairings show which entries had similar recorded percentages within a season and which had widely separated values. Equal endpoints can also arise from different numbers of seeds sown or different recording windows."
        if am else
        "Pumpkin A exceeded 50% of seeds sown in every setting. Cucurbita pepo GBK 054190M1 reached that threshold only at Essunza in Season 2. The same pair switched order in that setting, with 60.0% for the accession and 56.7% for Pumpkin A."
    )
    fig=[]
    rows=[]
    for name in entries:
        a=est[crop,name]
        v=select(a,GERM)["medians"]
        fig.append((public(name),{s:[(x/100,)*3 for x in v[2*s-2:2*s]] for s in (1,2,3)}))
        metrics=[next(x for x in a if first_flower(x["trait"])),select(a,LEAF),select(a,MASS)]
        values=[compact_estimate(m) for m in metrics]
        assert all(n==6 for _,_,n in values)
        rows.append([public(name),*[f"{centre}\n{span}" for centre,span,_ in values]])
    image=tmp/("amaranth-sites.png" if am else "pumpkin-sites.png")
    chart(image,fig)
    p.ref("Figure"," pairs the two nursery batches for each entry within each season.")
    p.figure(image,f"Recorded nursery germination by entry, site and season for {public(crop).lower()}.",
             "Filled circle = Emmaloba. Open square = Essunza. A line joins the two batches for the same entry and season. Each point divides the last recorded cumulative count by the number sown.")
    p.heading("Field comparisons among entries",new=am)
    p.para(
        "Livokoi and Amaranthus spinosus GBK 054186M1 had similarly short leaves in the observed beds, while their 1,000-seed masses occupied different ranges. A short leaf alone therefore offers limited discrimination between these entries."
        if am else
        "Cucurbita pepo GBK 054190M1 and Pumpkin A overlap in leaf length, while the accession reached a later first-female-flowering median in the equal-setting summary. Pumpkin C had the lowest 1,000-seed mass median in each setting."
    )
    p.ref("Table"," compares every entry on three measures with a common basis across seasons.")
    p.table(f"Equal-setting summaries for all {public(crop).lower()} entries",
            ["Entry","First flowering\n(days after sowing)","Leaf length\n(cm)","1,000-seed mass\n(g)"],rows,[66,36,36,36],
            "Each cell gives the median of six setting medians, followed by the minimum to maximum of those six medians. Each setting median uses three beds. Pumpkin dates refer to first female flowering.")


def nursery_profile(p,name,crop,batches,germ):
    p.heading("Nursery germination",2,new=True)
    am=crop=="Amaranth"
    p.para(
        "Livokoi’s recorded endpoint varied from 44.4% to 100.0%. At Essunza in Season 1, the first positive count increment occurred on Day 3. The separate first-germination entry gives Day 2, and the daily series contains no increase on Day 2. Timing summaries use Day 3 for that batch."
        if am else
        "Recorded endpoints ranged from 10.0% at Emmaloba in Season 1 to 60.0% at Essunza in Season 2. In the latter batch, the cumulative count crossed half of the 30 sown seeds after Day 10 through Day 11. The other five batches stayed below that threshold during their recorded windows."
    )
    rows=[]
    def crossing(b,prefix):
        hi=b[prefix+"_right_day"]
        return f"After {b[prefix+'_left_day']} to {hi}" if hi is not None else "Not reached"
    for s,site in SETTINGS:
        b=batches[s,site]
        count=f"{b['final_recorded_germinated']} of {b['seeds_sown']}\n{100*b['final_recorded_fraction']:.1f}%"
        window=f"{b['first_positive_curve_day']} to {b['last_positive_curve_day']}"
        sow=date.fromisoformat(b["sowing_date"]).strftime("%d %b %Y").lstrip("0")
        rows.append([f"S{s} {site}",sow,count,window,crossing(b,"t50_sown"),crossing(b,"t50_recorded")])
    p.ref("Table"," gives each batch’s sowing date, cumulative endpoint and observed timing.")
    p.table(f"Six nursery batches of {name}",
            ["Setting","Sowing date","Germinated\n(of seeds sown)","First to last\npositive day","Half of\nseeds sown","Half of recorded germinants"],
            rows,[30,25,28,28,31,32],
            "Timing is in days after sowing. A crossing lies after the first day listed through the second. A recorded window runs from sowing through the last positive count. Half of recorded germinants uses each batch’s final recorded count as its denominator.")
    targets={"Amaranthus albus GBK 054134M1","Amaranthus spinosus GBK 054186M1","Essunza 1 Golden"} if am else None
    result=[]
    for r in germ["model"]["contrasts"][crop]:
        left,right=r["First entry"],r["Second entry"]
        if name not in (left,right):
            continue
        peer=right if left==name else left
        if targets is not None and peer not in targets:
            continue
        delta,lo,hi=(float(r[k]) for k in ("Estimated difference (percentage points)","Lower 95% confidence limit","Upper 95% confidence limit"))
        if name==right:
            delta,lo,hi=-delta,-hi,-lo
        result.append([public(peer),number(delta,1,True),f"{number(lo,1,True)} to {number(hi,1,True)}"])
    p.ref("Table"," places the observed batch patterns alongside setting-adjusted entry contrasts.")
    p.table(f"Setting-adjusted nursery germination for {name} versus "+("selected amaranth peers" if am else "all four pumpkin peers"),
            ["Peer entry","Difference (percentage points)","Simultaneous 95% confidence limits"],result,[71,49,54],
            "The difference subtracts the peer’s fitted percentage from the focal entry’s, with equal weight for the six settings. Limits account for within-crop comparisons. The model uses one batch per entry and setting.")
    p.para(
        "All of these intervals include zero. The batches supply the exact site-specific observations, while the fitted comparison summarizes differences across settings."
        if am else
        "The fitted contrast with Pumpkin A is −42.2 percentage points, with limits of −74.1 to −10.4. The other three intervals include zero. The fitted contrast summarizes the six settings, including the Essunza Season 2 reversal."
    )


def descriptor_profile(p,name,ev):
    p.heading("Recognition traits by setting",2,new=True)
    p.para(
        "Livokoi was consistently Erect, with Many branches, Obovate leaves, No shattering and Black seed. No shattering was also recorded for all 18 beds of Amaranthus albus GBK 054134M1. Stalk colour adds information about the setting because its recorded response varied."
        if name==PILOTS[0] else
        "Green leaves, Angular stems, tendrils, Rounded ribs, Ridged fruit surfaces and White seed provide the most repeatable observations in the profile. Fruit set was rated Poor on 12 of 18 beds, compared with four of 18 for Pumpkin C. Dioecious is the recorded response to the sex-type question."
    )
    labels={r["question"]:r["label"] for r in ev["descriptor_periods"]}
    data=groups([r for r in ev["responses"] if r["entry_name"]==name],lambda r:r["question"])
    fixed,variable=[],[]
    for q,z in data.items():
        states=lambda records:Counter(" + ".join(r["selected"]) or "No answer" for r in records)
        total=states(z)
        assert len(z)==18
        if len(total)==1:
            fixed.append([labels[q],next(iter(total)),"18 of 18"])
        else:
            by=groups(z,setting)
            variable.append([labels[q],*["\n".join(f"{k} ({n})" for k,n in sorted(states(by[e]).items())) for e in SETTINGS]])
    p.ref("Table"," lists responses that agreed across all beds.")
    p.table(f"Responses shared by all 18 beds of {name}",["Descriptor","Recorded response","Beds"],fixed,[69,72,33])
    p.ref("Table"," shows where responses varied among beds or settings.")
    p.table(f"Variable responses by setting for {name}",["Descriptor",*HEAD],variable,[42,*([22]*6)],
            f"Parentheses give beds with that full response out of three. A plus sign indicates two colours selected together for one bed. {SETTING_NOTE}")
    if name==PILOTS[0]:
        p.para("Green + Red was recorded on 14 beds and Green alone on four. Purple entered the offered stalk-colour list in Season 2 and was never selected for Livokoi.")


def calendar_profile(p,name,a,batches):
    p.heading("Flowering and developmental calendar",2,new=True)
    am=name==PILOTS[0]
    p.para(
        "Livokoi first flowered on the median Day 39 at Emmaloba in Season 1 and Day 62 at the same site in Season 2. The median interval between first and 50% flowering was 5 to 11 days across the six settings. Stalk measurements follow below."
        if am else
        "First female flowering varied from the median Day 48 to Day 129, both at Emmaloba. The latest setting for first female flowering, Emmaloba in Season 2, also had the latest 50% fruiting, colour-change maturity and first commercial-stage harvest. The first-harvest event refers to commercial stage. Colour change marks a distinct maturity event."
    )
    calendars=[r for r in a if r["basis"]=="Recorded bed date relative to sowing"]
    dates=[]
    aliases={"50% of plants with pods, siliques or fruits":"50% fruiting",
             "First female flower emergence":"First female flower","First flower emergence":"First flower"}
    event_order=("First flower","First female flower","50% flowering","50% fruiting","Colour-change maturity","First commercial-stage harvest")
    for r in calendars:
        t=r["trait"].split(" (")[0]
        label=aliases.get(t,t)
        cells=[]
        for i,e in enumerate(SETTINGS):
            day=r["medians"][i]
            if day is None:
                cells.append("Not asked")
                continue
            dt=date.fromisoformat(batches[e]["sowing_date"])+timedelta(days=day)
            cells.append(dt.strftime("%d %b %y").lstrip("0")+"\n"+median_range(r,i))
        dates.append([label,*cells])
    p.ref("Table"," gives the calendar and timing spread for each recorded event.")
    p.table(f"Developmental dates for {name}",["Field event",*HEAD],sorted(dates,key=lambda r:event_order.index(r[0])),[42,*([22]*6)],
            f"Cells give the calendar date of the median, then the median and minimum to maximum in days after sowing. Each numeric cell uses three beds. {SETTING_NOTE}")
    intervals=[]
    for r in a:
        if r["basis"]=="Paired dates from the same bed":
            intervals.append([r["trait"].removesuffix(" (days)").replace("50% flowering to 50% fruiting","50% flowering to fruiting"),*[
                median_range(r,i) if r["support"][i] else "Not asked" for i in range(6)]])
    p.ref("Table"," gives elapsed days for dates paired on the same bed.")
    p.table(f"Paired developmental intervals for {name}",["Interval",*HEAD],intervals,[48,*([21]*6)],
            f"Cells give the median and minimum to maximum of three same-bed intervals in days. Interval medians can differ from a subtraction of event-date medians. {SETTING_NOTE}")


def leaf_profile(p,name,a):
    am=name==PILOTS[0]
    p.heading("Leaf geometry and within-bed spread",2,new=True)
    p.para(
        "Livokoi and Amaranthus spinosus GBK 054186M1 overlapped in bed-mean leaf length. Their observed ranges were 4.15 to 8.43 cm and 4.70 to 9.47 cm, respectively. Livokoi’s longest setting median was at Essunza in Season 2, and its shortest was at Emmaloba in Season 3."
        if am else
        "The accession’s bed-mean leaf lengths ranged from 22.35 to 37.10 cm, within Pumpkin A’s 20.19 to 41.11 cm range. Both entries’ longest setting median occurred at Emmaloba in Season 1 and their shortest at Emmaloba in Season 3."
    )
    field_table(p,f"Leaf geometry for {name}",field_rows(a,LEAF_SPECS),
                "Bed means use ten paired leaves. Ratios are calculated within each leaf. Spread is the middle-50% width among the ten measurements in a bed.")


def profile_measurements(p,name,a,stage):
    am=name==PILOTS[0]
    p.heading("Plant height and inflorescence stalks" if am else "Vine structure",2,new=True)
    if am:
        p.para("The later stalk measurements give opposite site orderings in the two seasons. The setting medians were 65.48 cm at Emmaloba and 75.14 cm at Essunza in Season 2, then 44.32 and 37.79 cm in Season 3. All six Season 1 direct records for Livokoi were 1 cm, part of the unresolved group of 84 identical direct values. The direct measurements are retained on their own basis.")
        specs=[
            ("Plant height (cm)","Plant height (cm)"),
            ("Within-bed IQR · Plant height (cm)","Plant height spread (cm)"),
            ("Inflorescence stalk length (cm)","Stalk length (cm), S1 direct","Season 1"),
            ("Inflorescence stalk length (cm)","Stalk length (cm), S2–S3 repeats","Mean of ten"),
            ("Within-bed inflorescence stalk length IQR (cm)","Stalk length spread (cm), S2–S3"),
        ]
        heights=groups([r for r in stage["seed"]["measured"] if r["entry_name"]==name and r["metric"]=="plant_height_cm"],setting)
        depth="The six settings contributed "+", ".join(str(sum(r["n"] for r in heights[e])) for e in SETTINGS)+" height measurements, respectively."
        field_table(p,f"Height and stalk lengths for {name}",field_rows(a,specs),
                    "Height means use the valid sampled plants in a bed. Later stalk means use ten stalks per bed. Spread is the middle-50% width within each bed. "+depth)
    else:
        p.para("Vine length and lateral counts were recorded directly at bed level in Season 1. Later summaries use three sampled plants per bed. The later main-vine medians were higher at Essunza in both seasons. The gap was about 110 cm in Season 2 and 46 cm in Season 3.")
        specs=[]
        for t in ("Main vine length (cm)","Laterals per plant"):
            specs.extend([(t,t+", S1 direct","Season 1"),(t,t+", S2–S3 repeats","Mean of three"),
                          ("Within-bed IQR · "+t,t+", S2–S3 spread")])
        field_table(p,f"Vine length and laterals for {name}",field_rows(a,specs),
                    "For repeat measurements, spread is the middle-50% width among the three sampled plants in each bed.")
        p.heading("Fruit dimensions and seeds counted per fruit",2,new=True)
        p.para("At Essunza in Season 3, one fruit in Block 3 weighed 1.95 kg and had 10 recorded seeds. The other fruits in that bed had 387 and 413. The retained count gives a bed mean of 270 seeds per fruit. The ten individual seeds measured for dimensions are a separate repeat from the recorded total seed count. The source of the low count remains unresolved.")
        specs=[
            ("Fruit length (cm) · Seed section","Fruit length (cm)"),
            ("Fruit breadth (cm) · Seed section","Fruit breadth (cm)"),
            ("Fruit length-to-breadth ratio · Seed section","Fruit length ÷ breadth"),
            ("Fruit mass at maturity (g) · Seed section","Mature fruit mass (g)"),
            ("Seeds counted per fruit","Seeds per fruit"),
            ("Seeds counted per kilogram of sampled fruit","Seeds per kg of fruit"),
        ]
        field_table(p,f"Fruit size, mass and seed count for {name}",field_rows(a,specs),
                    "Each bed mean uses three sampled fruits. The ratio and seeds per kilogram are calculated separately for each fruit before averaging within the bed.")
        p.heading("Variation among the three sampled fruits",2,new=True)
        spread=[("Within-bed IQR · "+t,label) for t,label in specs[:-1]]
        field_table(p,f"Spread among fruits within beds for {name}",field_rows(a,spread),
                    "Each value summarizes the middle-50% width among the three fruits sampled from the same bed, distinct from spread among beds.")
        p.heading("Seed dimensions by sampling protocol",2,new=True)
        p.para("Season 1 records one direct dimension pair per fruit. Seasons 2 and 3 record ten seeds within each fruit. The bed means weight the three fruits equally. In the later seasons, the setting median of bed-mean seed breadth was higher at Emmaloba both times, while the median of bed-mean seed length was higher at Essunza.")
        dims=[("Pumpkin seed length (cm)","Seed length (cm)"),
              ("Pumpkin seed breadth (cm)","Seed breadth (cm)"),
              ("Pumpkin seed length-to-breadth ratio","Seed length ÷ breadth")]
        specs=[(t,label+", "+suffix,basis) for suffix,basis in
               (("S1 direct","Mean of three direct"),("S2–S3 repeats","Mean of three fruit means")) for t,label in dims]
        field_table(p,f"Seed dimensions by sampling protocol for {name}",field_rows(a,specs),
                    "Direct fruit-level measurements and means of seed repeats use separate rows. The dimension ratio uses paired observations at the corresponding sampling level.")
        measured=groups([r for r in stage["seed"]["measured"] if r["entry_name"]==name and r["group"]=="pumpkin_seed"],
                        lambda r:(r["metric"],setting(r)))
        spread=[]
        for metric,label in (("seed_length_cm","Seed length spread (cm)"),
                             ("seed_width_cm","Seed breadth spread (cm)"),
                             ("seed_length_width_ratio","Seed ratio spread")):
            values=[[r["iqr"] for r in measured[metric,e] if r["n"]==3] for e in SETTINGS]
            assert all(len(z)==3 for z in values)
            x={"medians":[median(z) for z in values],"lows":[min(z) for z in values],
               "highs":[max(z) for z in values],"support":[3]*6}
            spread.append([label,*[median_range(x,i) for i in range(6)]])
        field_table(p,f"Spread in seed dimensions among fruits for {name}",spread,
                    "Each bed value is the middle-50% width among its three fruit-level values. The basis is one direct value per fruit in Season 1 and the mean of ten seeds per fruit in Seasons 2 and 3.")
        p.heading("Seed variation within fruit",2,new=True)
        specs=[("Within-fruit pumpkin seed length IQR (cm)","Seed length spread (cm)"),
               ("Within-fruit pumpkin seed breadth IQR (cm)","Seed breadth spread (cm)"),
               ("Within-fruit pumpkin seed length-to-breadth ratio IQR","Seed ratio spread")]
        field_table(p,f"Within-fruit seed spread for {name}",field_rows(a,specs),
                    "For each fruit in Seasons 2 and 3, spread is the middle-50% width among its ten seeds. Each bed summary is the mean of its three fruit spreads. Season 1 has no seed repeats.")


def finish_profile(p,name,a):
    am=name==PILOTS[0]
    p.heading("Post-harvest seed mass",2,new=am)
    p.para(
        "Livokoi’s 1,000-seed masses ranged from 1.00 to 1.94 g across the 18 bed records. Amaranthus spinosus GBK 054186M1 ranged from 0.32 to 0.42 g. The recorded mass separated these entries in all sampled beds, despite their overlapping leaf lengths."
        if am else
        "The accession’s 1,000-seed masses ranged from 109.60 to 173.50 g across the 18 bed records. The range overlaps Pumpkin A’s 96.50 to 121.69 g and lies above Pumpkin C’s 82.32 to 102.60 g."
    )
    field_table(p,f"Post-harvest seed mass and estimated seeds per gram for {name}",
                field_rows(a,[(MASS,"Mass of 1,000 seeds (g)"),("Estimated seeds per gram","Estimated seeds per gram")]),
                "Seeds per gram divides 1,000 by each bed’s recorded mass in grams. Moisture at weighing and storage conditions were unrecorded.")
    p.heading("Related evidence",2)
    p.para("See Results 3.2 for the crop-level nursery comparison and full model contrasts, 3.3 for the measured leaf and vegetation tables, 3.4 for flowering dates and stalk protocols, and 3.7 for seed colour and mass.")
    if not am:
        p.para("See Results 3.5 for vine structure and fruiting-to-harvest intervals, and 3.6 for the matched fruit mass and seed count records, both seed dimension protocols and within-fruit comparisons.")
    p.para("The companion entry directory indexes the six-setting trait records by crop and entry name.")


def profile(p,crop,name,a,ev,stage,germ):
    batches={setting(r):r for r in ev["nursery"] if r["entry_name"]==name}
    beds=[r for r in ev["pilot_beds"] if r["entry_name"]==name]
    assessment=[r for r in ev["pilot_assessments"] if r["bed_id"] in {b["bed_id"] for b in beds}]
    assert len(batches)==6 and Counter(setting(b) for b in beds)==dict.fromkeys(SETTINGS,3)
    assert len(assessment)==90
    fruit=[r for r in assessment if r["stage"]=="fruit"]
    am=crop=="Amaranth"
    assert all(r["expected"]==r["present"]==(not am) for r in fruit)
    assert all(r["expected"] and r["present"] for r in assessment if r["stage"]!="fruit")
    p.heading(name,2,new=True)
    p.para(
        "Livokoi is the recorded name of an amaranth entry. The profile covers six nursery batches and 18 field beds across Emmaloba and Essunza in three seasons, with three beds per setting. Vegetative, inflorescence, seed and post-harvest assessments were present for all 18 beds. The Fruit assessment did not apply to amaranth."
        if am else
        "Cucurbita pepo GBK 054190M1 is the recorded pumpkin accession. The profile covers six nursery batches and 18 field beds across Emmaloba and Essunza in three seasons, with three beds per setting. Vegetative, inflorescence, fruit, seed and post-harvest assessments were present for all 18 beds."
    )
    p.para(
        "Recognise Livokoi by the combination of Erect habit, Many branches, Obovate leaves, No shattering and Black seed across the observed beds. Nursery performance depended on the setting, and its leaf lengths overlapped those of another amaranth entry."
        if am else
        "Leaf length overlapped the other pumpkin entries. Fruit-set scores and 1,000-seed mass provided separate distinctions. The first female flower appeared as early as Day 48 and as late as Day 129 by setting median, a wider span than for the other pumpkin entries."
    )
    core=[(GERM,"Recorded nursery germination (%)"),LEAF_SPECS[0],LEAF_SPECS[1]]
    if am:
        core.extend([("First flower emergence (days after sowing)","First flower (days after sowing)"),
                     ("First flower to 50% flowering (days)","First to 50% flowering (days)"),
                     ("Plant height (cm)","Plant height (cm)")])
    else:
        core.extend([("First female flower emergence (days after sowing)","First female flower (days after sowing)"),
                     ("First commercial-stage harvest (days after sowing)","First commercial harvest (days after sowing)"),
                     ("Fruit mass at maturity (g) · Seed section","Mature fruit mass (g)"),
                     ("Seeds counted per fruit","Seeds counted per fruit")])
    core.append((MASS,"Mass of 1,000 seeds (g)"))
    rows=[[label,*compact_estimate(select(a,t))] for t,label in core]
    p.ref("Table"," summarizes the setting values before the detailed stage records.")
    p.table(f"Profile overview for {name}",["Measure","Equal-setting median","Observed setting range","Settings"],rows,[72,33,45,24],
            "Each setting contributes equally. Nursery gives one batch percentage per setting. Field measures give one median of three bed summaries per setting. The displayed range runs from the lowest to the highest setting value.")
    nursery_profile(p,name,crop,batches,germ)
    descriptor_profile(p,name,ev)
    leaf_profile(p,name,a)
    calendar_profile(p,name,a,batches)
    profile_measurements(p,name,a,stage)
    finish_profile(p,name,a)


def main():
    ev=evidence("synthesis")
    stage={s:evidence(s) for s in STAGES}
    germ=evidence("germination")
    validate(ev,stage,germ)
    entries=groups(ev["entries"],lambda r:r["species_group"])
    est=groups(ev["estimates"],lambda r:(r["species_group"],r["entry_name"]))
    syn=FruitProof("Synthesis across observed settings","syn")
    synthesis(syn,ev,list(entries))
    pro=FruitProof("Crop and entry catalogue","pilot")
    pro.para("VIHIGA TLV CATALOGUE  /  ENTRY PROFILES","Caption")
    pro.para("Crop and entry catalogue","Title")
    with TemporaryDirectory(dir=OUT) as directory:
        tmp=Path(directory)
        for crop,name in zip(("Amaranth","Pumpkin"),PILOTS,strict=True):
            crop_opening(pro,crop,[r["entry_name"] for r in entries[crop]],est,tmp)
            profile(pro,crop,name,est[crop,name],ev,stage,germ)
        for p,final in ((syn,SYNTHESIS),(pro,PROFILES)):
            candidate=tmp/final.name
            p.doc.save(candidate)
            counts=p.verify_saved(candidate)
            assert not re.search(r"Â·|\ufffd",p.doc.element.xml)
            print(final,counts,dict(p.n))
        for final in (SYNTHESIS,PROFILES):
            (tmp/final.name).replace(final)


if __name__=="__main__":
    main()
