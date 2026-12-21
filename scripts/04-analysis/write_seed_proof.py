"""Verify and write the catalogue section on Seed records and their sampling levels."""

import json
import re
from collections import Counter
from pathlib import Path
from statistics import mean, median, quantiles
from tempfile import TemporaryDirectory
from warnings import filterwarnings

from docx import Document
from docx.shared import RGBColor
from PIL import Image, ImageDraw

from write_fruit_proof import FruitProof, bed_matrix, roles_for
from write_germination_proof import ORIGINAL_REPORT, OUT, public, worksheet
from write_inflorescence_proof import load_book, survey_key
from write_vegetative_proof import HEAD, INK, MUTED, SETTINGS, SITES, font, groups, index, near, setting

PROOF = OUT / "seed-section.docx"
IDS = ("species_group", "entry_name", "entry_id", "season", "location", "block", "bed_id")
ARCH = {
    "plant_height_cm": ("Height (cm)", "plant_sample_height"),
    "plant_breadth_cm": ("Canopy breadth (cm)", "plant_sample_width"),
    "primary_branches_per_plant": ("Primary branches", "plant_sample_branching"),
    "plant_height_breadth_ratio": ("Height/breadth", None),
}
FRUIT = {
    "fruit_length_cm": ("Fruit length (cm)", "fruit_sample_length"),
    "fruit_width_cm": ("Fruit breadth (cm)", "fruit_sample_width"),
    "fruit_mass_g": ("Maturity mass (g)", "frt_sample_weight_g"),
    "fruit_length_width_ratio": ("Length/breadth", None),
}
SEED = {
    "seed_length_cm": ("Seed length (cm)", "length"),
    "seed_width_cm": ("Seed breadth (cm)", "width"),
    "seed_length_width_ratio": ("Length/breadth", None),
}
COUNT = "seeds_per_reproductive_unit"
ORGANS = {"Crotalaria": "pod", "Ethiopian kales": "silique", "Pumpkin": "fruit"}
CANOPY = {"African Nightshade", "Ethiopian kales", "Jute mallow"}
HEIGHT = CANOPY | {"Amaranth", "Spider plant"}


def spread(x):
    if len(x) < 2:
        return None
    q1, _, q3 = quantiles(x, n=4, method="inclusive")
    return q3-q1


def check_number(actual, expected):
    if expected is None:
        assert actual is None
    else:
        near(actual, expected)


def verify_forms(form, season, ev):
    survey = worksheet(form, "survey")
    roles = roles_for(survey, "seed")
    fruit = roles_for(survey, "fruit")
    post = roles_for(survey, "post_harvest")
    menus = groups(worksheet(form, "choices"), lambda r: r["list_name"])
    crops = {r["species_group"] for r in ev["entries"]}
    def gate(name):
        rel = roles[name][1]["relevant"] or ""
        return set(re.findall(r"crop_species\}\s*=\s*'([^']+)'", rel)) or crops
    assert gate("seed") == crops and str(roles["seed"][1]["repeat_count"]) == "1"
    assert gate("no_plant_sample") == HEIGHT and gate("plant_sample_width") == CANOPY
    assert gate("plant_sample_branching") == {"African Nightshade"}
    for name in ("no_plant_sample", "plant_sample_height", "plant_sample_width"):
        assert "50% of flowering" in roles[name][1]["hint"]
    assert roles["plant_sample_branching"][1]["type"] == "integer"
    assert "number of primary branches" in roles["plant_sample_branching"][1]["hint"]
    assert gate("no_pod_frt_slq_seed_sample") == set(ORGANS)
    assert "Pod seeds in Crotalaria" in roles["pod_frt_slq_sample_seeds"][1]["hint"]
    assert "maturity stage" in roles["frt_sample_weight_g"][1]["label"]
    assert all(gate(raw) == {"Pumpkin"} for _, raw in FRUIT.values() if raw)
    assert "cross-section" in roles["fruit_rib_shape"][1]["hint"]
    assert "flesh_texture" in fruit["os_flesh_texture"][1]["relevant"]
    assert all(n in post and n not in roles for n in ("seed_color", "seed_size", "seed_wt_1000"))
    for repeat, counter in (("plant_details", "no_plant_sample"), ("pod_frt_slq_seed_details", "no_pod_frt_slq_seed_sample")):
        assert roles[repeat][0] == ("seed",)
        assert roles[repeat][1]["repeat_count"] == "${" + counter + "}"
        assert roles[repeat][1]["relevant"] == "${" + counter + "} > 0"
    if season == 1:
        assert "seeds_details" not in roles
        for field in ("frt_sample_seed_length_mm","frt_sample_seed_width_mm"):
            assert gate(field) == {"Pumpkin"} and roles[field][0] == ("seed","pod_frt_slq_seed_details")
    else:
        assert gate("no_seeds_to_sample") == {"Pumpkin"}
        assert roles["seeds_details"][0] == ("seed","pod_frt_slq_seed_details")
        assert roles["seeds_details"][1]["repeat_count"] == "${no_seeds_to_sample}"
        assert roles["seeds_details"][1]["relevant"] == "${no_seeds_to_sample} > 0"
        for field in ("sample_seed_length_mm","sample_seed_width_mm"):
            assert roles[field][0] == ("seed","pod_frt_slq_seed_details","seeds_details")
    available = groups((r for r in ev["availability"] if r["season"] == season),
                       lambda r:(r["species_group"],r["question"]))
    assert set(ev["labels"]) == {n for n,(_,r) in roles.items() if r["type"].startswith("select_one ")}
    for q in ev["labels"]:
        r = roles[q][1]
        filters = re.findall(r"([a-z_]+_filter)\s*=",r["choice_filter"] or "")
        for crop in crops:
            eligible = crop in gate(q)
            offered = {a["label"] for a in menus[r["type"].split()[1]]
                       if eligible and (not filters or crop in [a[k] for k in filters])}
            actual = available[crop,q]
            assert actual and all(a["question_applicable"] == eligible for a in actual)
            assert offered == {a["option"] for a in actual if a["offered"]}


def verify(ev):
    manifest = json.loads(Path("metadata/provenance/tlv_release_manifest.json").read_text(encoding="utf-8"))
    sheets = {"plants":"plant_details","organs":"pod_frt_slq_seed_details","seeds":"seeds_details","fruit_seed":"seed_fruit_summary"}
    with load_book("data/processed/tlv_analysis_ready.xlsx") as wb:
        beds = worksheet(wb,"field_units")
        covered = [r for r in worksheet(wb,"assessment_coverage") if r["stage"].lower()=="seed"]
        status = index(worksheet(wb,"field_question_status"),["bed_id","question"])
        for key,sheet in sheets.items():
            loc = "parent_fruit_id" if key=="fruit_seed" else "sample_id"
            clean = index(worksheet(wb,sheet),[loc])
            assert len(clean)==len(ev[key])
            assert set(clean)=={(r[loc],) for r in ev[key]}
            for r in ev[key]:
                x = clean[r[loc],]
                for k,v in r.items():
                    if isinstance(v,(float,int)):
                        near(v,x[k])
                    else:
                        assert v==x[k]
    assert len(covered)==len(beds)==702 and all(r["present"] and r["expected"] for r in covered)
    assert [len(ev[k]) for k in ("plants","organs","seeds","fruit_seed","answers","measured","settings")]==[4592,1170,1800,270,828,1674,558]
    answers=index(ev["answers"],["bed_id","question"])
    avail=groups((r for r in ev["availability"] if r["offered"]),lambda r:(r["season"],r["species_group"],r["question"]))
    plant=groups(ev["plants"],lambda r:r["bed_id"])
    organ=groups(ev["organs"],lambda r:r["bed_id"])
    seed=groups(ev["seeds"],lambda r:r["parent_fruit_id"])
    fruit=index(ev["fruit_seed"],["parent_fruit_id"])
    fruit_beds=groups(ev["fruit_seed"],lambda r:r["bed_id"])
    for season,src in enumerate(manifest["source_versions"],1):
        with load_book(src["form"]) as wb:
            verify_forms(wb,season,ev)
        with load_book(src["raw"]) as wb:
            src_beds=index(worksheet(wb,"seed"),["survey_id"])
            src_plants=groups(worksheet(wb,"plant_details"),lambda r:r["survey_id"])
            src_organs=groups(worksheet(wb,"pod_frt_slq_seed_details"),lambda r:r["survey_id"])
            src_seeds=groups(worksheet(wb,"seeds_details"),
                             lambda r:(r["survey_id"],r["pod_frt_slq_seed_details_rowid"])) if season>1 else {}
        assert len(src_beds)==234
        for b in (r for r in beds if r["season"]==season):
            bid,crop=b["bed_id"],b["species_group"]
            sid=survey_key(b).removesuffix("_Inflorescence")+"_Seed"
            raw=src_beds[sid,]
            for q in ev["labels"]:
                options={r["option"] for r in avail[season,crop,q]}
                if options:
                    a=answers[bid,q]
                    assert b[q]==raw[q]==a["state"] and a["selected"]==[b[q]] and b[q] in options
                    assert status[bid,q]["status"]=="observed_valid"
                else:
                    assert status[bid,q]["status"]=="structural_not_applicable"
                    assert (bid,q) not in answers and raw[q] in (None,"")
            p=index(src_plants[sid],["plant_position"])
            assert len(p)==len(plant[bid])==int(raw["no_plant_sample"] or 0)
            for x in plant[bid]:
                r=p[str(x["sample_position"]),]
                assert all(x[k]==b[k] for k in IDS)
                for key,(_,field) in ARCH.items():
                    if field:
                        check_number(x[key],float(r[field]) if r[field] not in (None,"") else None)
                if x["plant_breadth_cm"]:
                    near(x["plant_height_breadth_ratio"],x["plant_height_cm"]/x["plant_breadth_cm"])
            o=index(src_organs[sid],["pod_frt_slq_seed_position"])
            assert len(o)==len(organ[bid])==int(raw["no_pod_frt_slq_seed_sample"] or 0)
            for x in organ[bid]:
                r=o[str(x["sample_position"]),]
                assert all(x[k]==b[k] for k in IDS)
                near(x[COUNT],int(r["pod_frt_slq_sample_seeds"]))
                for key,(_,field) in FRUIT.items():
                    if field:
                        check_number(x[key],float(r[field]) if r[field] not in (None,"") else None)
                if crop!="Pumpkin":
                    continue
                near(x["fruit_length_width_ratio"],x["fruit_length_cm"]/x["fruit_width_cm"])
                f=fruit[x["sample_id"],]
                assert all(f[k]==b[k] for k in IDS)
                if season==1:
                    assert x["sample_id"] not in seed
                    assert f["measurement_basis"]=="direct_value_per_sampled_fruit"
                    for key,(_,dimension) in SEED.items():
                        assert f[key+"_n_valid"] is None and f[key+"_iqr"] is None
                        if dimension:
                            near(f[key+"_mean"],float(r[f"frt_sample_seed_{dimension}_mm"]))
                    near(f["seed_length_width_ratio_mean"],f["seed_length_cm_mean"]/f["seed_width_cm_mean"])
                else:
                    ss=index(src_seeds[sid,r["pod_frt_slq_seed_details_rowid"]],["seed_position"])
                    zz=seed[x["sample_id"]]
                    assert len(zz)==len(ss)==int(r["no_seeds_to_sample"])==10
                    assert f["measurement_basis"]=="individual_seeds_within_sampled_fruit"
                    for q in zz:
                        u=ss[str(q["sample_position"]),]
                        assert all(q[k]==b[k] for k in IDS)
                        for key,(_,dimension) in SEED.items():
                            if dimension:
                                near(q[key],float(u[f"sample_seed_{dimension}_mm"]))
                        near(q["seed_length_width_ratio"],q["seed_length_cm"]/q["seed_width_cm"])
                    for key in SEED:
                        vals=[q[key] for q in zz]
                        assert f[key+"_n_valid"]==len(vals)
                        near(f[key+"_mean"],mean(vals))
                        near(f[key+"_iqr"],spread(vals))
    series = {"architecture":(plant,ARCH),"seed_count":(organ,(COUNT,)),
              "pumpkin_fruit":(organ,FRUIT),"pumpkin_seed":(fruit_beds,SEED)}
    expected = {}
    for group,(source,keys) in series.items():
        for bid,z in source.items():
            for key in keys:
                field=key+"_mean" if group=="pumpkin_seed" else key
                vals=[r[field] for r in z if r[field] is not None]
                if vals:
                    expected[bid,group,key]=len(vals),mean(vals),spread(vals)
    bmap=index(ev["measured"],["bed_id","group","metric"])
    assert set(expected)==set(bmap)
    for k,(n,value,iqr) in expected.items():
        b=bmap[k]
        assert n==b["n"]
        near(b["value"],value)
        check_number(b["iqr"],iqr)
    skeys=("entry_id","season","location","group","metric")
    setting_rows=groups(ev["measured"],lambda r:tuple(r[k] for k in skeys))
    saved=index(ev["settings"],skeys)
    assert set(setting_rows)==set(saved)
    for k,z in setting_rows.items():
        r=saved[k]
        v=[a["value"] for a in z]
        spreads=[a["iqr"] for a in z if a["iqr"] is not None]
        assert len(z)==r["n_beds"]==3 and {a["block"] for a in z}=={1,2,3}
        assert r["n_samples"]==sum(a["n"] for a in z) and r["n_with_spread"]==len(spreads)
        for name,fn in (("centre",median),("low",min),("high",max)):
            near(r[name],fn(v))
        check_number(r["within"],median(spreads) if spreads else None)
        if r["group"]=="pumpkin_seed" and r["season"]>1:
            f=[q for a in z for q in fruit_beds[a["bed_id"]]]
            assert r["n_samples"]==len(f)==9
            assert r["n_seeds"]==sum(q[r["metric"]+"_n_valid"] for q in f)==90
            near(r["within_fruit"],median(q[r["metric"]+"_iqr"] for q in f))
        else:
            assert r["n_seeds"] is None and r["within_fruit"] is None


ARCH_READ = {
    "African Nightshade": "Solanum scabrum GBK 054177M1 had a higher pooled median height than Broad leaves (98.52 versus 87.35 cm), with substantial overlap among bed means. Broad leaves had the higher median primary-branch count (9.80 versus 9.25 per sampled plant). The measurements describe stature, lateral spread and branching separately.",
    "Amaranth": "The crop’s median bed height fell from Season 2 to Season 3 at both sites, from 97.94 to 92.53 cm at Emmaloba and from 99.87 to 79.33 cm at Essunza. Season 1 support differed. Sixteen of 39 Emmaloba beds contributed fewer than ten plants, including two beds with one. The site medians were 107.44 cm at Emmaloba and 107.19 cm at Essunza across all beds. Restricting the comparison to ten-plant beds changes the medians to 101.60 and 107.19 cm and also changes which entries and beds contribute.",
    "Ethiopian kales": "The single entry was taller at Emmaloba in Season 1 (93.55 versus 74.55 cm) and at Essunza in the two later seasons. The median across its 18 beds was 80.69 cm for height and 61.27 cm for breadth. These six settings show variation within one entry.",
    "Jute mallow": "The forms requested height and breadth at 50% flowering. Six of seven entries were shorter and narrower at Emmaloba in Season 2. Green stem was the exception. In Season 3 all seven were taller and broader there. Mtere 010983 had the largest pooled height median, 103.63 cm, and Red stem the smallest, 81.57 cm. Their observed bed ranges overlap.",
    "Spider plant": "The pooled median bed heights were 99.41 cm for Cleome gynandra GBK 028542M1, 96.40 cm for Red stem and 92.05 cm for Tall broad leaves. The three ranges overlap. In Season 3, the site medians across the three entries were 80.35 cm at Emmaloba and 81.01 cm at Essunza, compared with 102.06 and 98.19 cm in Season 2.",
}


def val(v, precision=2):
    return f"{v:.{precision}f}".rstrip("0").rstrip(".") if precision else f"{v:.0f}"


def section_matrices(p, title, rows, labels, entries, page_size, *, measure_unit, note="", start_page=True):
    data=index(rows,["entry_name","metric","season","location"])
    metrics=[(m,desc) for m,(desc,_) in labels.items() if any(r["metric"]==m for r in rows)]
    sizes={r["n_samples"] for r in rows}
    typical=max(sizes)
    def cell(entry,metric,st):
        r=data[entry,metric,*st]
        centre,lo,hi=[val(r[k]) for k in ("centre","low","high")]
        value=f"{centre}\n{lo}–{hi}"
        if r["within"] is not None:
            count=f' ({r["n_with_spread"]})' if r["n_with_spread"]<3 else ""
            value+=f'\nIQR {val(r["within"])}{count}'
        if r["n_samples"] != typical:
            value+=f'\n{r["n_samples"]} sampled'
        return value
    caption=(f"Each cell gives the median and observed range of three bed means. "
             f"Each setting contributes {typical} {measure_unit} across the three beds unless a smaller total is shown. "
             "IQR gives the median within-bed interquartile range. Parentheses give the number of beds with spread when fewer than three contributed. "
             "EM = Emmaloba. ES = Essunza." + note)
    for i in range(0,len(entries),page_size):
        heading=title+(" continued" if i else "")
        p.heading(heading,2,new=bool(i) or start_page)
        p.ref("Table"," gives the setting medians, bed ranges and available within-bed spread.")
        bed_matrix(p,heading,entries[i:i+page_size],metrics,cell,caption)


def strip_overview(path, panels, scale_max, step, axis):
    """Show all bed means by site and season on explicitly scaled crop panels."""
    w, panel_w, panel_h = 1660, 820, 336
    h = 40 + panel_h * ((len(panels)+1)//2)
    img=Image.new("RGB",(w,h),"white")
    d=ImageDraw.Draw(img)
    bold,body,small=font(31,True),font(26),font(23)
    for i,(label,rows) in enumerate(panels):
        x0=(i%2)*panel_w
        top=(i//2)*panel_h
        left,right=x0+183,x0+775
        d.text((x0+9,top+10),label,font=bold,fill=INK,anchor="lt")
        px=lambda v: left+(right-left)*v/scale_max
        for tick in range(0,scale_max+1,step):
            x=px(tick)
            d.line((x,top+58,x,top+273),fill="#d5e1d8",width=2)
            d.text((x,top+280),str(tick),font=small,fill=MUTED,anchor="mt")
        for j,(season,site) in enumerate(SETTINGS):
            y=top+74+j*34
            d.text((x0+10,y),f"S{season} {site}",font=small,fill=INK,anchor="lm")
            z=sorted((r for r in rows if setting(r)==(season,site)),key=lambda r:r["value"])
            for k,r in enumerate(z):
                x,dy=px(r["value"]),(k%5-2)*4
                col="#176453" if site==SITES[0] else "#a15123"
                fill=col if r["n"]>=10 else "white"
                d.ellipse((x-5,y+dy-5,x+5,y+dy+5),outline=col,fill=fill,width=2)
            x=px(median(r["value"] for r in z))
            d.line((x,y+12,x,y+19),fill=INK,width=3)
    d.text((w//2,h-12),axis,font=body,fill=INK,anchor="ms")
    img.save(path)


def paired_chart(path, panels, axes, scales, *, equal=False, signed=False, entries=()):
    """Draw source-paired observations with shared scales and visible site or season keys."""
    w, h=1660,680 if len(entries)>6 else 640
    img=Image.new("RGB",(w,h),"white")
    d=ImageDraw.Draw(img)
    small,body,bold=font(25),font(30),font(32,True)
    xt,yt=scales
    colours=("#176453","#5a457a","#b36521","#376ca3","#a53955","#5b7134","#684539")
    panel_width=1490//len(panels)
    for i,(title,rows) in enumerate(panels):
        left=114+i*panel_width
        right=left+panel_width-49
        top,bottom=72,470
        px=lambda v: left+(v-xt[0])*(right-left)/(xt[-1]-xt[0])
        py=lambda v: bottom-(v-yt[0])*(bottom-top)/(yt[-1]-yt[0])
        d.text(((left+right)//2,32),title,font=bold,fill=INK,anchor="mm")
        for v in xt:
            x=px(v)
            d.line((x,top,x,bottom),fill="#8ba197" if signed and not v else "#d5e1d8",width=3 if signed and not v else 2)
            d.text((x,bottom+11),f"{v:g}",font=small,fill=MUTED,anchor="mt")
        for v in yt:
            y=py(v)
            d.line((left,y,right,y),fill="#8ba197" if signed and not v else "#d5e1d8",width=3 if signed and not v else 2)
            d.text((left-9,y),f"{v:g}",font=small,fill=MUTED,anchor="rm")
        if equal:
            low,high=max(xt[0],yt[0]),min(xt[-1],yt[-1])
            for j in range(0,30,2):
                a,b=low+(high-low)*j/30,low+(high-low)*(j+1)/30
                d.line((px(a),py(a),px(b),py(b)),fill="#667a70",width=3)
        for r in rows:
            assert xt[0]<=r["x"]<=xt[-1] and yt[0]<=r["y"]<=yt[-1]
            x,y=px(r["x"]),py(r["y"])
            site=r["location"]
            c=colours[entries.index(r["entry_name"])] if entries else ("#176453" if site==SITES[0] else "#a15123")
            if site==SITES[0]:
                d.ellipse((x-6,y-6,x+6,y+6),fill=c)
            else:
                d.rectangle((x-6,y-6,x+6,y+6),outline=c,width=2)
    label=Image.new("RGB",(465,42),"white")
    ImageDraw.Draw(label).text((232,21),axes[1],font=body,fill=INK,anchor="mm")
    img.paste(label.rotate(90,expand=True),(0,40))
    d.text((840,532),axes[0],font=body,fill=INK,anchor="mm")
    for i,e in enumerate(entries):
        x,y=95+(i%3)*510,568+(i//3)*37
        d.ellipse((x,y-6,x+12,y+6),fill=colours[i])
        d.text((x+18,y),public(e),font=small,fill=INK,anchor="lm")
    if not entries:
        img=img.crop((0,0,w,568))
    img.save(path)


def intro(p,ev):
    p.para("VIHIGA TLV CATALOGUE  /  RESULTS","Caption")
    p.para("Seed and seed-bearing organs","Title")
    p.para("The Seed questionnaire brings together three kinds of observations. Plant height, canopy breadth and primary branching describe plant architecture. Counts describe seeds in sampled pods, siliques or fruits. Pumpkin fruit and seed measurements describe different levels of the same sample. The section retains the crop, measurement timing and sampling level for each comparison.")
    p.ref("Table"," identifies the scope of the measurements and scored descriptors.")
    height=[r for r in ev["measured"] if r["metric"]=="plant_height_cm"]
    rows=[
        ["Plant architecture","African nightshade, amaranth, Ethiopian kales, jute mallow, spider plant",len(height),"4,592 plants"],
        ["Seed counts","Crotalaria, Ethiopian kales, pumpkin",180,"1,170 pods, siliques or fruits"],
        ["Fruit dimensions and maturity mass","Pumpkin",90,"270 fruits"],
        ["Seed length and breadth","Pumpkin",90,"90 direct fruit-level pairs and 1,800 seeds in 180 later-season fruits"],
        ["Bed-level descriptors","Amaranth, cowpea, pumpkin",396,"828 recorded responses"],
    ]
    p.table("Seed section coverage and sampling units",["Measure","Crop","Beds","Source observations"],rows,[41,62,15,56],
            "All measures cover both sites and all three seasons. Some beds contribute to more than one row.")
    p.para("The field bed is the experimental unit. A setting median summarizes the three bed values for one entry, site and season. Pooled entry medians use the individual bed values across the stated period. Ranges describe the observed beds. The interquartile range is the distance between the 25th and 75th percentiles and describes spread at the stated sampling level.")
    p.para("Seed coat colour, scored nightshade seed size and 1,000-seed mass are reported under Post-harvest. Pumpkin main vine length and laterals appear in Fruit.")


def architecture(p,ev,crops):
    p.heading("Plant stature canopy and branching",new=True)
    p.para("The three forms stored plant architecture under Seed. Jute mallow height and breadth were requested at 50% flowering. Crop descriptors specify maturity for amaranth height and for nightshade height and breadth. The deployed forms give no separate timing instruction for the other height, canopy or primary branch measurements. The nightshade primary-branch measure is a count per plant.")
    p.ref("Figure"," compares the observed height distributions across the six settings.")
    z=[r for r in ev["measured"] if r["group"]=="architecture"]
    with TemporaryDirectory(dir=OUT) as tmp:
        path=Path(tmp)/"height.png"
        strip_overview(path,[(public(c),[r for r in z if r["species_group"]==c and r["metric"]=="plant_height_cm"])
                             for c in crops if c in HEIGHT],200,50,"Bed mean height (cm)")
        p.figure(path,"Plant height by crop site and season.",
                 "Each point is one bed mean. Filled marks use ten plants, and open marks use one to nine. Short ticks are medians of the observed bed means in each row. Vertical offsets separate overlapping values. S1 to S3 identify seasons.")
    for crop in crops:
        if crop not in HEIGHT:
            continue
        p.heading(public(crop)+(" stature" if crop=="Spider plant" else " plant architecture"),new=True)
        p.para(ARCH_READ[crop])
        names=sorted(r["entry_name"] for r in ev["entries"] if r["species_group"]==crop)
        if crop=="Amaranth":
            x=min(ev["plants"],key=lambda r:r["plant_height_cm"])
            others=[r["plant_height_cm"] for r in ev["plants"] if r["bed_id"]==x["bed_id"] and r["sample_id"]!=x["sample_id"]]
            assert len(others)==9 and x["plant_height_cm"]==4.3
            p.para(f'One plant of {x["entry_name"]} at Essunza in Season 1, Block 3, was recorded at 4.30 cm. The other nine plants on that bed ranged from {min(others):.1f} to {max(others):.1f} cm. The bed mean is {mean([4.3,*others]):.2f} cm with all ten records and {mean(others):.2f} cm with the other nine. The short reading remains in the results.')
        if crop=="Jute mallow":
            r=min((r for r in ev["plants"] if r["plant_breadth_cm"] is not None),key=lambda r:r["plant_breadth_cm"])
            others=[x["plant_height_breadth_ratio"] for x in ev["plants"] if x["bed_id"]==r["bed_id"] and x["sample_id"]!=r["sample_id"]]
            assert r["plant_breadth_cm"]==6.5 and len(others)==9
            p.para(f'Red stem at Essunza in Season 2, Block 1, includes one plant recorded as 70.10 cm tall and 6.50 cm broad. The bed mean of the individual height-to-breadth ratios is {mean([*others,r["plant_height_breadth_ratio"]]):.2f} using all ten plants and {mean(others):.2f} using the other nine. The source reading is retained. The cause of the unusually narrow canopy remains unresolved.')
            settings=index((a for a in ev["settings"] if a["species_group"]==crop and a["group"]=="architecture"),
                           ["entry_name","metric","season","location"])
            panels=[]
            for season in (1,2,3):
                values=[]
                for name in names:
                    def delta(metric):
                        return settings[name,metric,season,SITES[0]]["centre"]-settings[name,metric,season,SITES[1]]["centre"]
                    values.append({"entry_name":name,"location":SITES[0],"x":delta("plant_breadth_cm"),"y":delta("plant_height_cm")})
                panels.append((f"Season {season}",values))
            p.ref("Figure"," shows whether height and breadth changed in the same direction between sites.")
            with TemporaryDirectory(dir=OUT) as tmp:
                path=Path(tmp)/"contrast.png"
                paired_chart(path,panels,("Canopy breadth difference (cm)","Height difference (cm)"),
                             ([-60,-30,0,30,60],[-60,-30,0,30,60]),signed=True,entries=names)
                p.figure(path,"Jute mallow height and canopy breadth differences between sites at 50% flowering.",
                         "Each point is the Emmaloba median minus the Essunza median for one entry and season. Each site median uses three bed means. Positive values indicate larger measurements at Emmaloba. The darker horizontal and vertical lines mark zero difference. Colours identify entries.")
        rows=[r for r in ev["settings"] if r["species_group"]==crop and r["group"]=="architecture"]
        section_matrices(p,public(crop)+" plant measurements by setting",rows,ARCH,names,
                         4 if crop=="Jute mallow" else (7 if crop=="Amaranth" else len(names)),
                         measure_unit="plants",note=" Height/breadth averages ratios calculated for individual plants." if crop in CANOPY else "",
                         start_page=crop=="Jute mallow")


def count_section(p,ev):
    p.heading("Seeds per sampled pod silique or fruit",new=True)
    p.para("Each bed contributed ten Crotalaria pods, ten Ethiopian kales siliques or three pumpkin fruits. The three organ types represent different sampling units. Organ counts are averaged within each bed before summarizing across beds.")
    p.ref("Table"," shows the count support and the observed variation for each sampled organ.")
    rows=[]
    for crop,organ in ORGANS.items():
        b=[r["value"] for r in ev["measured"] if r["group"]=="seed_count" and r["species_group"]==crop]
        n=sum(r["species_group"]==crop for r in ev["organs"])
        rows.append([public(crop),organ,len(b),n,val(median(b)),f"{val(min(b))}–{val(max(b))}"])
    p.table("Seeds per sampled organ by crop",["Crop","Organ","Beds","Sampled organs","Median bed mean","Observed bed range"],rows,
            [35,20,15,29,35,40],"Medians and ranges use equally weighted bed means across the three seasons and two sites.")
    p.para("The four Crotalaria entry medians spanned 72.20 to 75.35 seeds per pod. Their bed means overlapped, even though pod breadth separated these entries into two groups in the separate Fruit sample. The upper tail includes a Crotalaria lanceolata GBK 054123M1 bed at Essunza in Season 3 with an average of 140.50 seeds across its ten sampled pods.")
    p.para("The single Ethiopian kales entry had a median of 14.65 seeds per silique across its 18 bed means, which ranged from 13.00 to 18.10. Pumpkin B had the highest pooled pumpkin median at 530.50 seeds per fruit, compared with 434.83 for Pumpkin C. Their bed ranges overlap.")
    for crop,organ in ORGANS.items():
        rows=[r for r in ev["settings"] if r["group"]=="seed_count" and r["species_group"]==crop]
        entries=sorted({r["entry_name"] for r in rows})
        section_matrices(p,public(crop)+" seeds per sampled "+organ,rows,{COUNT:("Seeds per "+organ,None)},
                         entries,len(entries),measure_unit=organ+"s",start_page=crop!="Ethiopian kales")


def pumpkin_fruit(p,ev,entries):
    p.heading("Pumpkin fruit dimensions maturity mass and seed counts",new=True)
    p.para("Fruit length, breadth, maturity mass and total seed count were recorded for the same three sampled fruits per bed. Pumpkin B had the largest pooled medians for length (26.25 cm), mass (3,061.67 g) and seed count (530.50). Its shortest bed mean fruit length, 22.23 cm, exceeded Pumpkin A’s longest, 20.50 cm. The Cucurbita moschota accession had the broadest median (18.15 cm versus 17.73 cm for Pumpkin B), with overlapping breadth ranges.")
    p.ref("Figure"," pairs maturity mass with the count from the same individual fruit.")
    fruits=[r for r in ev["organs"] if r["species_group"]=="Pumpkin"]
    low=min(fruits,key=lambda r:r[COUNT])
    others=[r[COUNT] for r in fruits if r["bed_id"]==low["bed_id"] and r["sample_id"]!=low["sample_id"]]
    assert low[COUNT]==10 and low["fruit_mass_g"]==1950 and len(others)==2
    with TemporaryDirectory(dir=OUT) as tmp:
        path=Path(tmp)/"mass.png"
        panels=[(f"Season {s}",[{**r,"x":r["fruit_mass_g"]/1000,"y":r[COUNT]} for r in fruits if r["season"]==s]) for s in (1,2,3)]
        paired_chart(path,panels,("Whole fruit mass at maturity (kg)","Counted seeds per fruit"),
                     ([0,2,4,6],[0,200,400,600,800]),entries=entries)
        p.figure(path,"Whole-fruit maturity mass and seed counts for five pumpkin entries.",
                 "Each point pairs mass and seed count for one fruit. Each season contributes 90 fruits, three per bed. Filled circles = Emmaloba. Open squares = Essunza. Colours identify entries.")
    p.para(f'Cucurbita pepo GBK 054190M1 at Essunza in Season 3, Block 3, includes a 1.95 kg fruit with 10 seeds recorded in the fruit count. The other 269 sampled fruits had at least {min(r[COUNT] for r in fruits if r["sample_id"]!=low["sample_id"])} seeds recorded. The bed mean is {mean([10,*others]):.2f} seeds per fruit with all three fruits and {mean(others):.2f} with the other two. The same fruit separately has ten seeds in the dimension repeat. The count remains in the results and its field explanation remains unresolved.')
    section_matrices(p,"Pumpkin fruit measurements by setting",[r for r in ev["settings"] if r["group"]=="pumpkin_fruit"],
                     FRUIT,entries,3,measure_unit="fruits",
                     note=" Length/breadth averages ratios calculated on the same individual fruits.")


def seed_dimensions(p,ev,entries):
    p.heading("Pumpkin seed length breadth and shape",new=True)
    p.para("The confirmed field unit for both dimensions is centimetres. Season 1 supplied one reported pair of dimensions per fruit, with 90 fruits across 30 beds. Seasons 2 and 3 each measured ten individual seeds in each of 90 fruits. In the later seasons, the ten seeds are averaged within each fruit. In every season, each of the three fruits receives equal weight in its bed summary.")
    p.para("Under the shared later protocol, the median bed mean length was 1.54 cm in Season 2 and 1.56 cm in Season 3. Breadth declined from 0.77 to 0.64 cm, and the median bed mean of paired ratios rose from 2.03 to 2.58. Each median uses 30 beds. The change was more pronounced in breadth than in length.")
    p.para("Across Seasons 2 and 3, Pumpkin B had the largest pooled medians for length and breadth (1.59 and 0.75 cm). The Cucurbita moschota accession was narrower at the median (0.64 cm), with substantial overlap in both dimensions. Its mean paired ratio had a higher pooled median, 2.55 versus 2.17 for Pumpkin B.")
    p.ref("Figure"," shows the joint dimensions of each sampled fruit’s seeds on the corresponding measurement basis.")
    fruits=ev["fruit_seed"]
    with TemporaryDirectory(dir=OUT) as tmp:
        path=Path(tmp)/"geometry.png"
        titles=["Season 1 reported pair","Season 2 mean of ten seeds","Season 3 mean of ten seeds"]
        panels=[(t,[{**r,"x":r["seed_width_cm_mean"],"y":r["seed_length_cm_mean"]} for r in fruits if r["season"]==s])
                for s,t in enumerate(titles,1)]
        paired_chart(path,panels,("Seed breadth (cm)","Seed length (cm)"),
                     ([0.4,0.6,0.8,1.0,1.2],[0.4,0.8,1.2,1.6,2.0]),equal=True,entries=entries)
        p.figure(path,"Paired seed dimensions per sampled pumpkin fruit.",
                 "Each point represents one of 90 sampled fruits in its season. Filled circles = Emmaloba. Open squares = Essunza. Colours identify entries. The dashed line marks equal length and breadth. Points above it have greater length.")
    p.heading("Spread of seed dimensions within pumpkin fruits",new=True)
    p.para("The within-fruit interquartile range was calculated from the ten seeds in each fruit. In Season 2 the median within-fruit interquartile range was 0.10 cm for both length and breadth. In Season 3 it was 0.15 cm for both. Season 1 supplied one dimension pair per fruit and supports spread among fruits within a bed. Within-fruit spread is available in Seasons 2 and 3.")
    p.ref("Figure"," shows the middle-half spread of length and breadth across the 180 fruits with ten measured seeds each.")
    with TemporaryDirectory(dir=OUT) as tmp:
        path=Path(tmp)/"spread.png"
        panels=[(f"Season {s}   90 fruits",[{**r,"x":r["seed_width_cm_iqr"],"y":r["seed_length_cm_iqr"]}
                                          for r in fruits if r["season"]==s]) for s in (2,3)]
        scale=[0,0.1,0.2,0.3,0.4,0.5]
        paired_chart(path,panels,("Within-fruit breadth IQR (cm)","Within-fruit length IQR (cm)"),(scale,scale),equal=True)
        p.figure(path,"Within-fruit spread of pumpkin seed length and breadth.",
                 "Each point uses ten seeds measured in one fruit. Green filled circles = Emmaloba. Ochre open squares = Essunza. The dashed line marks equal spread in both dimensions. Points above it have greater length spread.")
    data=index((r for r in ev["settings"] if r["group"]=="pumpkin_seed"),["entry_name","metric","season","location"])
    for first in (True,False):
        sets=SETTINGS[:2] if first else SETTINGS[2:]
        chunks=[entries] if first else [entries[:3],entries[3:]]
        for i,names in enumerate(chunks):
            title=("Season 1 pumpkin seed dimensions from reported fruit pairs" if first else
                   "Seasons 2 and 3 pumpkin seed dimensions from nested samples"+(" continued" if i else ""))
            p.heading(title,2,new=True)
            p.ref("Table"," gives the dimension and ratio summaries for each entry and setting.")
            rows=[]
            for en in names:
                for j,(metric,(label,_)) in enumerate(SEED.items()):
                    cells=[]
                    for s,site in sets:
                        r=data[en,metric,s,site]
                        centre,lo,hi=(val(r[k],3) for k in ("centre","low","high"))
                        among=val(r["within"],3)
                        v=f"{centre} [{lo}–{hi}]\nIQR {among}" if first else (
                            f"{centre}\n{lo}–{hi}\nIQR {among}/{val(r['within_fruit'],3)}")
                        cells.append(v)
                    rows.append([public(en) if j==0 else "",label,*cells])
            p.table(title,["Entry","Measure",*(HEAD[:2] if first else HEAD[2:])],rows,
                    [56,34,42,42] if first else [40,26,27,27,27,27],
                    "Each cell gives the median and observed range of three bed means. The first IQR is the median of the three bed interquartile ranges across three fruit values per bed. "+
                    ("Each setting contributed nine direct pairs, one per fruit." if first else
                     "The second IQR is the median interquartile range within nine fruits, each with ten measured seeds. Each setting contributed 90 seeds in nine fruits.")+
                    " Length/breadth uses paired dimensions. EM = Emmaloba. ES = Essunza.")


DESCRIPTOR_READ = {
    "Amaranth": "Two entries, Amaranthus albus GBK 054134M1 and Livokoi, had No shattering in all 18 beds. Amaranthus hypochodriacus GBK 021157M1, A. viridis GBK 054144M1 and Essunza White recorded High on all 18 beds each. A. caudatas GBK 034644M1 varied among beds within one setting, and A. cruentus GBK 043257M1 changed category across settings. These are scores using the questionnaire’s shattering bands.",
    "Cowpea": "Elanda and Sword-like leaves were Ovoid in all 18 beds each. Injofu was Rhomboid on all 18, while Wakamba recorded nine of each. For eye colour, all 24 Season 1 beds were recorded as Eye absent. Cream-white became available in Season 2 and was recorded on all 48 later beds. The questionnaire change limits the comparison across the two choice periods.",
    "Pumpkin": "All 90 beds recorded Rounded ribs in cross-section and Smooth (firm) flesh texture. Flesh colour was Yellow on 89 beds and White on one Pumpkin A bed. Pumpkin A was scored Sweet on 15 of 18 beds and High for moisture on 16. Pumpkin B was Insipid on 15 of 18 beds. These moisture and flavour categories describe field scores.",
}


def descriptor_label(key,ev):
    return ev["labels"][key].replace("color","colour").replace("flavor","flavour")


def descriptors(p,ev):
    for crop,prose in DESCRIPTOR_READ.items():
        name=public(crop)
        p.heading(name+(" recorded fruit and flesh descriptors" if crop=="Pumpkin" else " recorded seed descriptors"),new=True)
        p.para(prose)
        g=groups((r for r in ev["answers"] if r["species_group"]==crop),lambda r:r["question"])
        shared=[[descriptor_label(q,ev),z[0]["state"],f"{len(z)}/{len(z)}"] for q,z in g.items() if len({r["state"] for r in z})==1]
        if shared:
            p.ref("Table"," lists the responses recorded on every bed for the shared descriptors.")
            p.table(f"Shared scored responses for {name}",["Descriptor","Recorded response","Beds with response"],shared,[77,58,39],
                    "Counts cover all three seasons and both sites.")
        for q,z in g.items():
            states=sorted({r["state"] for r in z})
            if len(states)==1:
                continue
            if crop=="Pumpkin" and q=="flesh_flavor":
                p.heading("Pumpkin recorded flesh flavour and moisture",2,new=True)
            code={s:f"C{i+1}" for i,s in enumerate(states)}
            if q=="flesh_color":
                key=p.para("","Caption")
                for s in states:
                    run=key.add_run("□" if s=="White" else "■")
                    run.font.color.rgb=RGBColor.from_string("657167" if s=="White" else "E0AE29")
                    key.add_run(f" {code[s]} {s}    ")
            p.ref("Table"," shows the recorded responses and counts for each entry and setting.")
            by_entry=groups(z,lambda r:(r["entry_name"],*setting(r)))
            rows=[]
            for en in sorted({r["entry_name"] for r in z}):
                cells=[]
                for st in SETTINGS:
                    ct=Counter(r["state"] for r in by_entry[en,*st])
                    assert sum(ct.values())==3
                    cells.append("\n".join(f"{code[s]} {n}/3" for s,n in sorted(ct.items())))
                rows.append([public(en),*cells])
            p.table(f"{descriptor_label(q,ev)} by setting for {name}",["Entry",*HEAD],rows,[57,19.5,19.5,19.5,19.5,19.5,19.5],
                    "Counts are out of three beds. EM = Emmaloba. ES = Essunza. "+
                    " · ".join(f"{code[s]} = {s}" for s in states)+".")
    p.heading("Seasonal descriptor choices",new=True)
    p.ref("Table"," lists the offered choices and shows where the questionnaire changed.")
    rows=[]
    offered=groups((r for r in ev["availability"] if r["offered"]),lambda r:(r["species_group"],r["question"],r["season"]))
    for c in DESCRIPTOR_READ:
        for q in ev["labels"]:
            menus=[sorted(r["option"] for r in offered[c,q,s]) for s in (1,2,3)]
            assert menus[1]==menus[2]
            if menus[0]:
                assert set(menus[0])<=set(menus[1])
                rows.append([public(c),descriptor_label(q,ev),", ".join(menus[0]),
                             "Same choices" if menus[0]==menus[1] else "Adds "+", ".join(sorted(set(menus[1])-set(menus[0])))])
    p.table("Choices for seed and pumpkin flesh descriptors",["Crop","Descriptor","Season 1 choices","Seasons 2 and 3"],
            rows,[27,38,75,34],"Choices are shown for the crops to which each question applies.")


def main():
    filterwarnings("ignore",message="Workbook contains no default style")
    ev=json.loads((OUT/"seed-evidence.json").read_text(encoding="utf-8"))
    assert ev["freeze"]=="1.0.0"
    verify(ev)
    crops=list(dict.fromkeys(r["species_group"] for r in ev["entries"]))
    pumpkin=sorted(r["entry_name"] for r in ev["entries"] if r["species_group"]=="Pumpkin")
    p=FruitProof("Seed and seed-bearing organs","seed")
    intro(p,ev)
    architecture(p,ev,crops)
    count_section(p,ev)
    pumpkin_fruit(p,ev,pumpkin)
    seed_dimensions(p,ev,pumpkin)
    descriptors(p,ev)
    baseline=ORIGINAL_REPORT
    identities={(c.author,c.initials) for c in Document(baseline).comments}
    assert len(identities)==1
    author,initials=identities.pop()
    p.doc.add_comment(p.doc.paragraphs[1].runs,text="Update exhibit numbering after catalogue integration.",author=author,initials=initials)
    p.doc.core_properties.title="Seed and seed-bearing organs"
    with TemporaryDirectory(dir=OUT) as tmp:
        candidate=Path(tmp)/PROOF.name
        p.doc.save(candidate)
        tables,refs=p.verify_saved(candidate)
        candidate.replace(PROOF)
    print(f"Verified 4,592 plant rows, 1,170 organ rows, 1,800 nested seeds, 828 responses, and 558 settings. Reopened {tables} tables and {refs} native references.")


if __name__=="__main__":
    main()
