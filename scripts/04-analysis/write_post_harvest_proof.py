"""Verify and write the catalogue Post-harvest Results proof."""

import json
import math
import re
from collections import Counter
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from warnings import filterwarnings

from docx import Document
from docx.oxml.ns import qn
from docx.shared import RGBColor
from PIL import Image, ImageDraw

from write_fruit_proof import FruitProof, roles_for
from write_germination_proof import ORIGINAL_REPORT, OUT, public, worksheet, xml
from write_inflorescence_proof import load_book, survey_key
from write_vegetative_proof import HEAD, INK, MUTED, SETTINGS, SITES, font, groups, index, near, setting

PROOF = OUT / "post-harvest-section.docx"
MASS, RECIPROCAL = "seed_wt_1000", "seeds_per_g"
KEYS = ("species_group", "entry_name", "entry_id", "season", "location", "block")
HUES = {
    "Black":"#293037", "Brown":"#855333", "Brown and tan":"#a77952",
    "Cream":"#eee0b8", "Grey":"#858b8d", "Grey black":"#4c5156",
    "Golden":"#bf8a29", "Pale yellow":"#f1db82", "Red brown":"#8a483d",
    "Shiny black":"#20242b", "White":"#f8f8ed",
}


def check_form(wb, season, ev):
    roles = roles_for(worksheet(wb, "survey"), "post_harvest")
    crop_names = {r["species_group"] for r in ev["entries"]}
    stage = roles["post_harvest"][1]
    gate = lambda r: set(re.findall(r"crop_species\}\s*=\s*'([^']+)'", r["relevant"] or "")) or crop_names
    assert gate(stage) == crop_names and str(stage["repeat_count"]) == "1"
    assert set(roles) == {"post_harvest", "seed_color", "seed_size", MASS}
    parent, mass = roles[MASS]
    assert parent == ("post_harvest",) and mass["type"] == "decimal"
    assert mass["label"] == "1000 seeds weight (g)" and mass["constraint"] == ". > 0"
    assert mass["required"] == "true" and gate(mass) == crop_names
    assert "Primary seed coat color" in roles["seed_color"][1]["hint"]
    assert gate(roles["seed_size"][1]) == {"African Nightshade"}
    assert roles["seed_size"][1]["label"] == "Seed size (mm)"
    menus = groups(worksheet(wb, "choices"), lambda r: r["list_name"])
    available = groups((r for r in ev["availability"] if r["season"] == season),
                       lambda r: (r["species_group"], r["question"]))
    for question in ev["labels"]:
        parent, role = roles[question]
        assert parent == ("post_harvest",) and role["required"] == "true"
        assert role["type"].startswith("select_multiple ") == (question in ev["multiselect"])
        columns = re.findall(r"([a-z_]+_filter)\s*=", role["choice_filter"] or "")
        for crop in crop_names:
            applies = crop in gate(role)
            menu = {r["label"] for r in menus[role["type"].split()[1]]
                    if applies and (not columns or crop in [r[k] for k in columns])}
            assert all("," not in v for v in menu)
            actual = available[crop, question]
            assert actual and all(r["question_applicable"] == applies for r in actual)
            assert menu == {r["option"] for r in actual if r["offered"]}


def verify(ev):
    release = json.loads(Path("metadata/provenance/tlv_release_manifest.json").read_text(encoding="utf-8"))
    with load_book("data/processed/tlv_analysis_ready.xlsx") as wb:
        fields = index(worksheet(wb, "field_units"), ["bed_id"])
        status = index(worksheet(wb, "field_question_status"), ["bed_id", "question"])
        clean_sets = index(worksheet(wb, "categorical_answers"), ["bed_id", "question"])
        coverage = [r for r in worksheet(wb, "assessment_coverage") if r["stage"].lower().replace("_", " ") == "post harvest"]
    assert len(coverage) == len(fields) == len(ev["beds"]) == 702
    assert {r["bed_id"] for r in coverage if r["expected"] and r["present"]} == {k[0] for k in fields}
    assert {r["bed_id"] for r in ev["beds"]} == {k[0] for k in fields}
    answers = index(ev["answers"], ["bed_id","question"])
    assert len(answers) == len(ev["answers"]) == 738
    offered = groups((r for r in ev["availability"] if r["offered"]),
                     lambda r:(r["season"],r["species_group"],r["question"]))
    for season, source in enumerate(release["source_versions"], 1):
        with load_book(source["form"]) as wb:
            check_form(wb, season, ev)
        with load_book(source["raw"]) as wb:
            rows = worksheet(wb,"post_harvest")
        raw = index(rows, ["survey_id"])
        assert len(raw) == len(rows) == 234
        for r in (r for r in ev["beds"] if r["season"] == season):
            sid = survey_key(r).removesuffix("_Inflorescence") + "_Post Harvest"
            bid = r["bed_id"]
            x, y = raw[sid,], fields[bid,]
            assert all(r[k] == y[k] for k in KEYS)
            assert r[MASS] == y[MASS] == float(x[MASS]) > 0
            assert status[bid,MASS]["status"] == "observed_valid"
            near(r[RECIPROCAL],1000 / float(x[MASS]))
            near(y[RECIPROCAL],r[RECIPROCAL])
            for q in ev["labels"]:
                menu = {a["option"] for a in offered[season,r["species_group"],q]}
                if not menu:
                    assert status[bid,q]["status"] == "structural_not_applicable"
                    assert (bid,q) not in answers and x[q] in (None,"")
                    continue
                assert status[bid,q]["status"] == "observed_valid"
                selected = x[q].split(",") if q in ev["multiselect"] else [x[q]]
                frozen = json.loads(clean_sets[bid,q]["selection_set"]) if q in ev["multiselect"] else [y[q]]
                a = answers[bid,q]
                assert len(selected) == len(set(selected))
                assert set(selected) == set(frozen) == set(a["selected"]) <= menu
                assert " + ".join(sorted(selected)) == a["state"]
                assert all(r[k] == a[k] for k in KEYS if k != "entry_id")
    by_setting = groups(ev["beds"], lambda r:(r["entry_id"],*setting(r)))
    settings = index(ev["settings"],["entry_id","season","location"])
    assert set(by_setting) == set(settings) and len(settings) == len(ev["settings"]) == 234
    for k,z in by_setting.items():
        r = settings[k]
        assert r["n_beds"] == len(z) == 3 and {x["block"] for x in z} == {1,2,3}
        for metric, values in ((MASS,[x[MASS] for x in z]), (RECIPROCAL,[1000 / x[MASS] for x in z])):
            for label, fn in (("median",median),("min",min),("max",max)):
                near(r[f"{metric}_{label}"], fn(values))
    ckeys = ("species_group","entry_name","season","location","question","state")
    expected = Counter(tuple(r[k] for k in ckeys) for r in ev["answers"])
    actual = {tuple(r[k] for k in ckeys):r["n_beds"] for r in ev["response_counts"]}
    assert actual == expected and len(actual) == len(ev["response_counts"])


MASS_READ = {
    "African Nightshade": "The two entries had similar pooled medians, 1.21 g for Broad leaves and 1.24 g for Solanum scabrum GBK 054177M1, with overlapping bed ranges. The accession had lower setting medians than Broad leaves at Emmaloba in all three seasons and higher medians at Essunza in all three. At Essunza the accession’s medians rose from 1.39 to 1.48 g across the three seasons.",
    "Amaranth": "Amaranthus spinosus GBK 054186M1 had a narrow range across its 18 beds (0.32 to 0.42 g), while Livokoi’s range was 1.00 to 1.94 g. Their ranges were distinct in this collection. Amaranthus caudatas GBK 034644M1 showed a larger setting shift, from a median of 0.39 g at Emmaloba in Season 1 to 1.41 g there in Season 3. Its Emmaloba median was lower than Essunza’s in Seasons 1 and 2, then higher in Season 3.",
    "Cowpea": "Injofu was heavier at Emmaloba in all three seasons, with site medians of 191.18 to 201.60 g there and 128.10 to 129.39 g at Essunza. All three other entries showed the opposite site ordering in all three seasons. Elanda’s observed bed range (89.30 to 112.72 g) was below that of every other cowpea entry, while Injofu and Wakamba overlapped.",
    "Crotalaria": "Milulu and Crotalaria lanceolata GBK 054123M1 had higher median masses at Essunza in every season, while Mioma and C. ochroleuca GBK 054083M1 had higher medians at Emmaloba in all three. Milulu’s pooled median was 7.73 g, compared with 6.99 g for C. lanceolata. Their bed ranges overlap. At Emmaloba, all three C. lanceolata setting medians were below 6.00 g.",
    "Ethiopian kales": "For the sole entry, the Emmaloba median exceeded the Essunza median in all three seasons. The difference narrowed from 0.88 g in Season 1 to 0.30 g in Season 3. Essunza setting medians were close, from 2.00 to 2.01 g. These comparisons describe the same entry across the observed sites and seasons.",
    "Jute mallow": "Mtere 010983 had higher median masses at Emmaloba in each season, with gaps of 0.19 g in Season 1 and 0.83 and 0.87 g in Seasons 2 and 3. Corchorus trilocularis GBK 010984M1 switched from higher at Emmaloba in Season 1 to higher at Essunza in Seasons 2 and 3. Across beds, the seven entries have overlapping ranges despite these site differences.",
    "Pumpkin": "Pumpkin C had the lowest median mass in every setting. Its pooled bed range (82.32 to 102.60 g) overlapped Pumpkin A and Pumpkin B, while the two accession ranges began above 109 g. Pumpkin C’s medians were higher at Emmaloba in Seasons 1 and 2 and higher at Essunza in Season 3. These masses describe 1,000 seeds from each bed’s sample.",
    "Spider plant": "Cleome gynandra GBK 028542M1 had higher median mass at Essunza in every season. Red stem and Tall broad leaves had higher medians at Emmaloba in all three. Their pooled bed ranges overlapped. The largest of the three pooled medians, 1.64 g for the accession, was 0.21 g above that of Red stem.",
}
COLOUR_READ = {
    "African Nightshade": "Both entries were recorded as White and Small (~2) on all 36 beds. The shared size class accompanies the measured mass variation shown above. The size class is a questionnaire score with an approximate millimetre label. Pumpkin seed length and breadth are separate measured traits reported under Seed.",
    "Amaranth": "Black alone accounted for 143 of 234 beds. Pale yellow and Golden each occurred on 36 beds, and Shiny black on 18. One bed of Amaranthus albus GBK 054134M1 at Essunza in Season 2 had Black with Cream. Its other 17 beds were Black alone. The table preserves Black and Shiny black as separate options.",
    "Cowpea": "Elanda recorded Black on all 18 beds. Injofu and Sword-like leaves each recorded Brown and tan on all 18. Wakamba recorded Brown and tan on three beds, Cream with Grey black on seven and Black with Cream and Grey on eight. Its three Emmaloba beds in Season 2 had two different combinations. Brown and tan is a single response choice. Grey black is also a single choice.",
    "Crotalaria": "Brown occurred alone on 71 of 72 beds. The remaining bed was Crotalaria lanceolata GBK 054123M1 at Essunza in Season 3 and recorded Brown and tan. Cream was added to the choices in Season 2 and was unselected in both later seasons.",
    "Ethiopian kales": "All six Season 1 beds recorded Brown. In Seasons 2 and 3, all six Emmaloba beds recorded Red brown and all six Essunza beds recorded Brown. The two options were available in all three seasons. These are primary seed-coat colour responses for the sole entry.",
    "Jute mallow": "Brown was recorded on all 126 beds, across all seven entries and all six settings. Black and Dark brown were added to the questionnaire choices in Season 2. Neither was selected in the two seasons where it was offered.",
    "Pumpkin": "White was recorded as the primary seed-coat colour on all 90 beds. Brown and Yellowish white were also available throughout. The five entries therefore share the recorded coat colour even though their 1,000-seed masses vary.",
    "Spider plant": "The accession and Tall broad leaves recorded Black throughout. Red stem recorded Black on six Season 1 beds and Black with Brown on all 12 beds in Seasons 2 and 3. Both colours were available in all three seasons. The joint response indicates two choices recorded together on one bed.",
}


def value(v, places=3):
    label=f"{v:.{places}f}"
    return label.rstrip("0").rstrip(".") if places else label


def mass_chart(path, names, data):
    x0, panel, w = 449, 389, 1640
    row_height, top = 84, 66
    bottom = top + len(names)*row_height
    img = Image.new("RGB",(w,bottom+92),"white")
    d = ImageDraw.Draw(img)
    base, small, bold = font(27), font(24), font(30,True)
    limits = [r[f"{MASS}_{k}"] for r in data.values() for k in ("min","max")]
    step = next(t for t in (0.025,0.05,0.1,0.2,0.25,0.5,1,2,2.5,5,10,20,25,50)
                if (max(limits)-min(limits))/t <= 5)
    lo,hi = math.floor(min(limits)/step),math.ceil(max(limits)/step)
    for i,name in enumerate(names):
        y=top+i*row_height
        if not i%2:
            d.rectangle((0,y,w,y+row_height-1),fill="#eef4ef")
        label=public(name)
        if d.textlength(label,font=base)>405:
            a,b=label.rsplit(" GBK ",1)
            label=a+"\nGBK "+b
        d.multiline_text((7,y+row_height//2),label,font=base,fill=INK,anchor="lm",spacing=2)
    for s in (1,2,3):
        left=x0+(s-1)*panel
        def px(v):
            return left + (v/step-lo)*(panel-62)/(hi-lo)
        d.text((left+(panel-62)//2,25),f"Season {s}",font=bold,fill=INK,anchor="mm")
        for tick in range(lo,hi+1):
            x=px(tick*step)
            d.line((x,top,x,bottom),fill="#d5e1d8",width=2)
            d.text((x,bottom+11),value(tick*step),font=small,fill=MUTED,anchor="mt")
        for i,name in enumerate(names):
            for j,site in enumerate(SITES):
                r=data[name,s,site]
                a,x,b=(px(r[f"{MASS}_{k}"]) for k in ("min","median","max"))
                y=top+i*row_height+25+33*j
                colour=("#176453","#9a5426")[j]
                d.line((a,y,b,y),fill=colour,width=3)
                for edge in (a,b):
                    d.line((edge,y-5,edge,y+5),fill=colour,width=2)
                if j:
                    d.rectangle((x-6,y-6,x+6,y+6),outline=colour,fill="white",width=3)
                else:
                    d.ellipse((x-6,y-6,x+6,y+6),fill=colour)
    d.text((1010,bottom+77),"Mass of 1,000 seeds (g)",font=base,fill=INK,anchor="ms")
    img.save(path)


def mass_table(p, crop, names, data, continued, new_page):
    name=public(crop)
    suffix=" continued" if continued else ""
    p.heading(name+" seed mass and estimated seeds per gram"+suffix,2,new=new_page)
    p.ref("Table"," gives the setting medians and observed bed ranges.")
    estimate_places=2 if crop in {"Cowpea","Pumpkin"} else 0
    rows=[]
    for en in names:
        for j,(metric,label) in enumerate(((MASS,"Mass (g)"),(RECIPROCAL,"Seeds per g"))):
            cells=[]
            for s,site in SETTINGS:
                r=data[en,s,site]
                places=3 if not j else estimate_places
                m,a,b=[value(r[f"{metric}_{stat}"],places) for stat in ("median","min","max")]
                cells.append(f"{m}\n{a}–{b}")
            rows.append([public(en) if not j else "",label,*cells])
    p.table(f"Mass of 1,000 seeds and estimated seeds per gram by setting for {name}"+suffix,
            ["Entry","Measure",*HEAD],rows,[32,19,20.5,20.5,20.5,20.5,20.5,20.5],
            "Each cell shows the median, then the observed minimum–maximum of three beds. Seeds per gram uses 1,000 divided by each bed’s 1,000-seed mass in grams before summarizing. "+
            ("Estimates are rounded to two decimal places. " if estimate_places else "Estimates are rounded to whole seeds. ")+
            "EM = Emmaloba. ES = Essunza.")
    table=p.doc.tables[-1]
    margins=xml("tblCellMar")
    for side in ("left","right"):
        margins.append(xml(side,w=40,type="dxa"))
    table._tbl.tblPr.append(margins)
    for i,row in enumerate(table.rows[1:]):
        for cell in row.cells:
            cell._tc.tcPr.find(qn("w:shd")).set(qn("w:fill"),"F3F7F4" if (i//2)%2==0 else "FFFFFF")
            cell.paragraphs[0].paragraph_format.keep_with_next=i<len(rows)-1


def option_codes(p, codes):
    key=p.para("","Caption")
    for i,(state,code) in enumerate(codes.items()):
        if i:
            key.add_run("   |   ")
        for atom in state.split(" + "):
            colour=key.add_run("□" if atom=="White" else "■")
            colour.font.color.rgb=RGBColor.from_string("657167" if atom=="White" else HUES[atom][1:])
        key.add_run(f" {code} {state}")


def cowpea_colour_chart(path, names, grouped, codes):
    w,h,x0,step=1570,420,332,200
    img=Image.new("RGB",(w,h),"white")
    d=ImageDraw.Draw(img)
    normal,bold,small=font(29),font(30,True),font(23)
    for i,(s,site) in enumerate(SETTINGS):
        x=x0+i*step
        d.text((x+82,30),f"Season {s}",font=bold,fill=INK,anchor="mt")
        d.text((x+82,65),site,font=small,fill=MUTED,anchor="mt")
    for i,name in enumerate(names):
        y=96+i*63
        if not i%2:
            d.rectangle((0,y,w,y+62),fill="#eef4ef")
        d.text((6,y+31),public(name),font=normal,fill=INK,anchor="lm")
        for j,st in enumerate(SETTINGS):
            x=x0+j*step+7
            states=[r["state"] for r in sorted(grouped[name,*st],key=lambda r:r["block"])]
            for k,state in enumerate(states):
                parts=state.split(" + ")
                u=x+k*52
                for a,atom in enumerate(parts):
                    d.rectangle((u+round(a*40/len(parts)),y+9,u+round((a+1)*40/len(parts)),y+37),fill=HUES[atom])
                d.rectangle((u,y+9,u+40,y+37),outline="#50645c",width=2)
                d.text((u+20,y+39),codes[state],font=small,fill=INK,anchor="mt")
    d.text((x0+595,h-18),"Three beds in block order within each setting",font=small,fill=MUTED,anchor="ms")
    img.save(path)


def descriptor_table(p, crop, names, responses, question):
    z=[r for r in responses if r["question"]==question]
    name=public(crop)
    colour=question=="seed_color"
    states=sorted({r["state"] for r in z})
    codes={v:f"C{i+1}" for i,v in enumerate(states)} if colour and len(states)>1 else {}
    g=groups(z,lambda r:(r["entry_name"],*setting(r)))
    if crop=="Cowpea":
        p.ref("Figure"," shows the exact cowpea colour combinations on each bed.")
        with TemporaryDirectory(dir=OUT) as tmp:
            path=Path(tmp)/"colours.png"
            cowpea_colour_chart(path,names,g,codes)
            p.figure(path,"Seed colour responses on all 72 cowpea beds.",
                     "Each rectangle represents one bed. Split rectangles show options selected together. A single rectangle for Brown and tan represents one questionnaire choice. The codes identify full responses.")
    if codes:
        option_codes(p,codes)
    rows=[]
    for en in names:
        cells=[]
        for st in SETTINGS:
            count=Counter(r["state"] for r in g[en,*st])
            assert sum(count.values())==3
            if codes:
                cells.append("\n".join(f"{codes[v]} {n}/3" for v,n in sorted(count.items())))
            else:
                cells.append("\n".join(f"{v}\n{n}/3" for v,n in sorted(count.items())))
        rows.append([public(en),*cells])
    if colour:
        title=f"Seed colour by entry and setting for {name}"
    else:
        title="Scored seed size by entry and setting for African nightshade"
    p.ref("Table"," gives the full setting counts for the recorded responses.")
    caption="Counts are out of three beds. EM = Emmaloba. ES = Essunza."
    if codes:
        caption+=" "+" · ".join(f"{code} = {state}" for state,code in codes.items())+"."
    p.table(title,["Entry",*HEAD],rows,[57,19.5,19.5,19.5,19.5,19.5,19.5],caption)
    for row in p.doc.tables[-1].rows[1:-1]:
        for cell in row.cells:
            cell.paragraphs[0].paragraph_format.keep_with_next=True


def overview(p,ev,crops):
    p.para("VIHIGA TLV CATALOGUE  /  RESULTS","Caption")
    p.para("Post-harvest seed characteristics","Title")
    p.para("Post-harvest records describe seed colour and the mass of 1,000 seeds for all eight crops, plus a scored seed-size class for African nightshade. Each of the 702 field beds contributed one mass and one colour response. The setting summaries show how these observations varied across the two sites and three seasons for all 39 entries.")
    p.para("Estimated seeds per gram is calculated for each bed by dividing 1,000 by its recorded mass in grams. A setting median uses the three bed values, and a pooled median uses all the individual bed values in the stated group. The reported ranges describe observed spread among beds. Seed moisture at weighing and storage conditions are unrecorded, which limits attribution of mass differences to entry or setting.")
    p.ref("Table"," shows the crop-level measurement support and observed mass ranges.")
    rows=[]
    for crop in crops:
        b=[r for r in ev["beds"] if r["species_group"]==crop]
        m=[r[MASS] for r in b]
        d=[r[RECIPROCAL] for r in b]
        rows.append([public(crop),len(b)//18,len(b),value(median(m)),f"{value(min(m))}–{value(max(m))}",value(median(d),2)])
    p.table("Recorded 1,000-seed mass and estimated seeds per gram by crop",
            ["Crop","Entries","Beds","Median mass (g)","Observed mass range (g)","Median seeds per gram"],
            rows,[38,17,15,33,35,36],"Each bed contributes equally to its crop summary. Estimates of seeds per gram use the bed-level reciprocals.")
    p.para("A colour response may contain one or several choices. A plus sign joins options recorded on the same bed. For Ethiopian kales and pumpkin the form specifies primary seed-coat colour. The choice table identifies which labels were available in each season.")


def options(p,ev,crops):
    g=groups((r for r in ev["availability"] if r["offered"]),lambda r:(r["species_group"],r["question"],r["season"]))
    p.heading("Seasonal choices for colour and scored size",new=True)
    p.ref("Table"," lists the available options for each crop and identifies the additions after Season 1.")
    rows=[]
    for crop in crops:
        for q in ev["labels"]:
            menus=[sorted(r["option"] for r in g[crop,q,s]) for s in (1,2,3)]
            if not menus[0]:
                assert not menus[1] and not menus[2]
                continue
            assert menus[1]==menus[2] and set(menus[0]) <= set(menus[1])
            rows.append([public(crop),"Seed colour" if q=="seed_color" else "Scored size",
                         ", ".join(menus[0]),"Same choices" if menus[0]==menus[1] else
                         "Adds "+", ".join(sorted(set(menus[1])-set(menus[0])))])
    p.table("Offered Post-harvest descriptor options by crop and season",
            ["Crop","Descriptor","Season 1 choices","Seasons 2 and 3"],rows,[29,28,85,32],
            "These are questionnaire choices. The preceding crop tables show the recorded responses.")


def main():
    filterwarnings("ignore",message="Workbook contains no default style")
    ev=json.loads((OUT/"post-harvest-evidence.json").read_text(encoding="utf-8"))
    assert ev["freeze"]=="1.0.0"
    verify(ev)
    crops=list(dict.fromkeys(r["species_group"] for r in ev["entries"]))
    p=FruitProof("Post-harvest seed characteristics","post")
    overview(p,ev,crops)
    for crop in crops:
        settings=index((r for r in ev["settings"] if r["species_group"]==crop),["entry_name","season","location"])
        names=sorted({k[0] for k in settings})
        answers=[r for r in ev["answers"] if r["species_group"]==crop]
        chunks=[names[:7],names[7:]] if len(names)>7 else [names]
        for i,subset in enumerate(chunks):
            name=public(crop)
            suffix=" continued" if i else ""
            p.heading(name+" mass of 1,000 seeds"+suffix,new=True)
            if not i:
                p.para(MASS_READ[crop])
            p.ref("Figure"," compares the entry medians and observed ranges across the six settings.")
            with TemporaryDirectory(dir=OUT) as tmp:
                path=Path(tmp)/"mass.png"
                mass_chart(path,subset,settings)
                p.figure(path,f"Mass of 1,000 seeds by entry and setting for {name}{suffix}.",
                         "Each point is the median of three beds, with a capped line from the observed minimum to maximum. Green circles = Emmaloba. Ochre open squares = Essunza. The season panels use the same scale within the crop.")
            mass_table(p,crop,subset,settings,bool(i),len(subset)>4)
        p.heading(public(crop)+" recorded seed characteristics",new=crop!="Ethiopian kales")
        p.para(COLOUR_READ[crop])
        descriptor_table(p,crop,names,answers,"seed_color")
        if crop=="African Nightshade":
            descriptor_table(p,crop,names,answers,"seed_size")
    options(p,ev,crops)
    baseline=ORIGINAL_REPORT
    identities={(c.author,c.initials) for c in Document(baseline).comments}
    assert len(identities)==1
    author,initials=identities.pop()
    p.doc.add_comment(p.doc.paragraphs[1].runs,text="Update exhibit numbering after catalogue integration.",author=author,initials=initials)
    p.doc.core_properties.title="Post-harvest seed characteristics"
    with TemporaryDirectory(dir=OUT) as tmp:
        candidate=Path(tmp)/PROOF.name
        p.doc.save(candidate)
        tables,refs=p.verify_saved(candidate)
        candidate.replace(PROOF)
    print(f"Verified 702 masses and reciprocals, 738 responses, 234 setting summaries and 249 response counts. Reopened {tables} tables and {refs} native references.")


if __name__=="__main__":
    main()
