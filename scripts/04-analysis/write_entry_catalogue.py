"""Build the full crop catalogue from the governed setting and stage evidence."""

from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from docx import Document
from docx.oxml.ns import qn

from write_fruit_proof import FruitProof
from write_germination_proof import OUT, chart, public, worksheet
from write_inflorescence_proof import load_book
from write_synthesis_proofs import (
    CROP_READ, GERM, LEAF, MASS, SETTINGS, SETTING_NOTE, STAGES,
    clean_trait, compact_estimate, evidence, first_flower, median_range, number,
    select, setting, validate,
)
from write_vegetative_proof import groups


WORD = OUT / "crop-entry-catalogue.docx"
MANIFEST = OUT / "crop-entry-catalogue-manifest.json"
EXPORT = OUT / "crop-entry-catalogue-evidence.json"
WIDTH = "Sampled leaf or leaflet breadth (cm)"
PEER_TRAIT = {
    "African Nightshade": "Fruits per plant", "Amaranth": MASS,
    "Cowpea": "Pod length (cm)", "Crotalaria": "Pod breadth (cm)",
    "Ethiopian kales": "Seeds counted per silique", "Jute mallow": "Canopy breadth (cm)",
    "Pumpkin": "Seeds counted per fruit", "Spider plant": "Pod breadth (cm)",
}
RECOGNITION = {
    "African Nightshade": ("fruit_shape", "fruit_color_phy_ripe", "seed_size"),
    "Amaranth": ("seed_shattering", "leaf_shape", "seed_color"),
    "Cowpea": ("growth_habit", "leaf_shape", "eye_color"),
    "Crotalaria": ("stem_color", "flower_color", "pod_shattering"),
    "Ethiopian kales": ("lodging", "flower_branching_habit", "silique_shattering"),
    "Jute mallow": ("stem_color", "fruit_shape", "seed_color"),
    "Pumpkin": ("fruit_set", "leaf_color", "fruit_shape"),
    "Spider plant": ("plant_type", "flower_color", "pod_shattering"),
}
NOTES = {
    "Livokoi": "At Essunza in Season 1, the separately entered onset was Day 2. Daily counts first increased on Day 3. The nursery table uses Day 3 for the count-based onset.",
    "Wakamba": "The Essunza Season 3 Block 3 bed records maturity on 17 December 2026, Day 455. The other 71 cowpea beds matured on Days 71 to 113. Wakamba’s setting median was Day 90 using all three beds and Day 89 using the other two. The recorded date and paired intervals remain visible.",
    "Elanda": "Ovate leaflet shape was recorded on all three Essunza beds in Seasons 1 and 3. The other four settings recorded Ovate lanceolate on all three beds. The median of the six setting medians was 12.55 pods per plant and 13.48 cm for pod length. The medians of the 18 bed means were 13.10 and 13.245 cm, respectively.",
    "Brassica carinata GBK 054178M1": "The 30 leaf breadth readings at Emmaloba in Season 2 were 0.20 to 0.60 cm, versus 5.10 to 10.00 cm at Essunza. The narrow values remain unresolved and drive that setting’s large ratios. The sensitivity comparison in Results 3.3 keeps this setting visible separately.",
    "Red stem JM": "At Essunza in Season 2, Block 1, one plant was 70.10 cm tall and 6.50 cm broad. The canopy measurement remains unresolved. See Results 3.6 for the height-to-breadth sensitivity calculation.",
    "Red stem SP": "The dedicated Pod block contains a 1.00 cm length at Essunza in Season 2, Block 3. It is retained separately from the cluster of 1.00 cm readings in the general Fruit/Silique block.",
    "Cucurbita pepo GBK 054190M1": "A 1.95 kg fruit at Essunza in Season 3, Block 3, had 10 seeds recorded. The other two fruits had 387 and 413. The bed mean was 270 seeds per fruit with all three fruits and 400 with the other two. The ten individual seed dimensions came from a separate repeat. The low recorded total seed count remains unresolved.",
    "Crotalaria lanceolata GBK 054123M1": "One bed at Essunza in Season 3 averaged 140.50 seeds across ten sampled pods. Its seed count uses a separate pod sample from the one measured for pod dimensions.",
}
IDENTITY = {
    "Broad leaves": "Both African nightshade entries shared their recorded vegetative states. Broad leaves had a higher equal-setting fruit count per plant than the Solanum scabrum accession, while both were scored Small for seed size.",
    "Solanum scabrum GBK 054177M1": "The vegetative scores matched Broad leaves. At physiological ripeness the later Purple-Green observations add a reproductive descriptor, and the first-season Mixture scores belong to an earlier choice list.",
    "Amaranthus albus GBK 054134M1": "Obovate leaves and No shattering were shared with Livokoi. One Black + Cream seed response distinguishes this profile from Livokoi’s consistently Black seed records.",
    "Amaranthus caudatas GBK 034644M1": "Low shattering characterized 17 beds, with No shattering on one. That variation is useful beside the same Elliptical leaf and Black seed states on all beds.",
    "Amaranthus cruentus GBK 043257M1": "Bed-mean leaf lengths were higher than Livokoi’s across all observed beds. Low shattering predominated, with three Intermediate scores.",
    "Amaranthus dubius GBK 032298M1": "Intermediate shattering and Elliptical leaves occurred on all 18 beds. The crop’s only departure from the Erect habit was one bed of this entry at Emmaloba in Season 3.",
    "Amaranthus hypochodriacus GBK 021157M1": "Pale yellow seed and High shattering distinguish this accession from the other recorded A. hypochodriacus accession, which had Golden seed and Intermediate shattering.",
    "Amaranthus hypochodriacus GBK 054193M1": "Golden seed and Intermediate shattering were shared with Essunza 1 Golden. The nursery and flowering patterns supply additional comparisons between those entries.",
    "Amaranthus spinosus GBK 054186M1": "Leaf lengths overlap Livokoi, but 1,000-seed mass spans 0.32 to 0.42 g compared with 1.00 to 1.94 g for Livokoi. Low shattering also contrasts with Livokoi’s No shattering.",
    "Amaranthus viridis GBK 054144M1": "Oval leaves predominated, with one Elliptical record. High shattering and Black seed supplement the leaf form as recognition cues.",
    "Essunza 1 Golden": "Golden seed and Intermediate shattering were shared with Amaranthus hypochodriacus GBK 054193M1. The two Season 1 nursery batches stayed below half of seeds sown, while the accession exceeded that threshold at both sites.",
    "Essunza 3 (shinny black)": "The name corresponds to a Shiny black seed response in every bed. Its six first-flowering medians span ten days, providing a separate description from seed colour and shattering.",
    "Essunza White": "The recorded seed colour was Pale yellow on all beds. Pale yellow and High shattering were also recorded for Amaranthus hypochodriacus GBK 021157M1, so the two traits together do not distinguish those entries.",
    "Livokoi": "Erect habit, Many branches, Obovate leaves, No shattering and Black seed agreed on all 18 beds. No shattering also characterized Amaranthus albus GBK 054134M1. Leaf length overlaps Amaranthus spinosus GBK 054186M1, while the measured 1,000-seed mass ranges are separate.",
    "Reddish black": "The recorded seed state was Black. Intermediate shattering and Elliptical leaves were also consistent, and the nursery endpoint varied much more between some site pairs than others.",
    "Elanda": "Twining identifies Elanda among the observed cowpea entries. The other three entries were Erect on all 54 beds. Its leaflet-shape scores also show why a second recorded cue can vary between settings.",
    "Injofu": "The Erect habit was shared with Wakamba and Sword-like leaves. Seed mass was higher at Emmaloba in all three seasons, while each of the other cowpea entries showed the reverse ordering.",
    "Sword-like leaves": "The Lineate leaflet state corresponds to a measured distinction. Its 1.41 to 2.18 cm bed-mean breadths were below the 2.68 to 8.01 cm span of the other cowpea entries.",
    "Wakamba": "Erect habit and Ovate leaflets were recorded on every bed. Its pod-length setting summary exceeded Elanda’s, alongside the unresolved maturity date retained in the calendar.",
    "Crotalaria lanceolata GBK 054123M1": "The first-season Greenish-purple stem scores match Milulu, whereas later Green scores match Crotalaria ochroleuca. Pod breadth places this accession with Milulu in the narrower group.",
    "Crotalaria ochroleuca GBK 054083M1": "Green stems on all beds distinguish it from Milulu’s Greenish-purple stems. The pod breadth values lie in the broader group with Mioma, despite shared Yellow flowers and absence of pod shattering.",
    "Milulu": "Greenish-purple stems on all beds distinguish Milulu from consistently Green Crotalaria ochroleuca. Its narrow pods resemble Crotalaria lanceolata more closely by breadth.",
    "Mioma": "Broader pods align Mioma with Crotalaria ochroleuca. Its stem colour was Greenish-purple in five settings and Green at Essunza in Season 3.",
    "Brassica carinata GBK 054178M1": "The only Ethiopian kales entry was consistently scored as having no lodging and Intermediate flowering stalk branching. Silique shattering varied, and the six settings provide a within-entry comparison.",
    "Corchorus olitorius GBK 054103M1": "Green stems, Long pod and Brown seed are shared with several jute mallow entries. Its lowest nursery endpoint was lower than that of Corchorus trilocularis, even though their higher endpoints overlap.",
    "Corchorus tridens GBK 010918M1": "Green stems and Brown seed were consistent. Its first-flowering medians reached Day 84 at Essunza in Season 2, while Corchorus olitorius reached Day 66 there.",
    "Corchorus trilocularis GBK 010984M1": "Every nursery batch reached at least 86.4% within its recorded window. Stem records include Red purple, Green and one combined response, while all beds shared Long pod and Brown seed.",
    "Green stem": "Green stem colour was shared with several entries, while Red stem had Red purple in every bed. Green stem’s nursery endpoint was lower at Essunza in Season 3 despite earlier onset there.",
    "Mtere 010983": "The two Mtere entries differ in recorded stem colour. This entry was Green in every bed. Its leaf-length distribution overlaps Mtere 011002 despite the larger typical bed mean.",
    "Mtere 011002": "Fifteen beds recorded Red purple stems and three recorded Green. That shift distinguishes its descriptor pattern from Mtere 010983, whose beds all recorded Green.",
    "Red stem JM": "Red purple stem colour was consistent, whereas the Green stem entry was consistently Green. Their leaf geometry overlaps. The narrow canopy value should be read alongside the architecture sensitivity check.",
    "Cucurbita moschota GBK 054172M1": "Globule fruit shape predominated, with Pyriform on three beds. Pumpkin A also recorded Globule, but on all 18 beds, and reached half of seeds sown in every nursery batch.",
    "Cucurbita pepo GBK 054190M1": "Leaf length overlaps Pumpkin A. Fruit set was Poor on 12 of 18 beds, compared with four of 18 for Pumpkin C. The accession’s 109.60 to 173.50 g seed-mass range overlaps Pumpkin A’s 96.50 to 121.69 g and lies above Pumpkin C’s 82.32 to 102.60 g.",
    "Pumpkin A": "All six batches exceeded half of seeds sown. The Cucurbita pepo accession exceeded Pumpkin A only at Essunza in Season 2. Globule fruit shape was consistent, and Light green leaf colour predominated.",
    "Pumpkin B": "All beds recorded Oblong blocky fruit shape and Green leaves. Fifteen beds were scored Poor for fruit set. That response was less frequent for Pumpkin C.",
    "Pumpkin C": "Dark green leaves and Pyriform fruit shape were consistent. The entry had the lowest 1,000-seed mass median in each setting, alongside four Good and four Poor fruit-set scores.",
    "Cleome gynandra GBK 028542M1": "Spread plant type was shared with Red stem, while the flower sets differ. Pink + White was recorded on all 18 beds of this accession and Purple + White on all 18 Red stem beds.",
    "Red stem SP": "Spread plant type was shared with the Cleome accession, but the Purple + White flower set distinguished Red stem across the observed beds. The two pod-length blocks require separate reading.",
    "Tall broad leaves": "This was the only Upright spider plant. Its leaflet breadth overlapped both Spread entries, so measured breadth and plant type offer different recognition information.",
}
CROP_NOTES = {
    "African Nightshade": "The blade, plant, fruit and scored seed-size comparisons are separate measures. The physiological ripe-fruit colour menu gained Purple and Purple-Green in Season 2.",
    "Amaranth": "The Fruit assessment was inapplicable. All 84 Season 1 direct stalk lengths across amaranth and Ethiopian kales were recorded as 1 cm. Their uniformity remains unresolved. Later stalk lengths use ten sampled stalks per bed.",
    "Cowpea": "Four Season 1 nursery submissions have an older form identifier. The exact deployed definition for those submissions remains unverified. Pods per plant and pods per peduncle use separate samples.",
    "Crotalaria": "Pod size and seeds per pod are based on separate samples. Pod breadth uses centimetres. The recorded absence of shattering describes the sampled beds.",
    "Ethiopian kales": "The collection has one Ethiopian kales entry. Its six settings describe within-entry variation. The maturity date follows the deployed colour-change question.",
    "Jute mallow": "Leaf geometry, height and canopy breadth refer to 50% flowering. The Seed form stores height and canopy breadth. Fruit length and fruit mass describe sampled organs.",
    "Pumpkin": "First flowering means first female flower. The 50% flowering date was requested in Seasons 2 and 3. The recorded sex category Dioecious has an unresolved biological interpretation. Vine and seed dimensions changed from direct measurements to repeat-based measurements after Season 1.",
    "Spider plant": "The general Fruit/Silique block and the dedicated Pod block sample separately. The latter began in Season 2. The repeated 1 cm general-block lengths remain unresolved.",
}
MEASURES = {
    5: "Leaf and leaflet geometry", 6: "Flowering and inflorescence",
    7: "Fruit and reproductive development", 8: "Seed and seed-bearing organs",
    9: "Post-harvest seed measurements",
}
EVENTS = {
    "First flower emergence": "First flower",
    "First female flower emergence": "First female flower",
    "50% of plants with pods, siliques or fruits": "50% fruiting",
}
EVENT_ORDER = ("First flower","First female flower","50% flowering","50% fruiting",
               "Colour-change maturity","First harvest","First commercial-stage harvest","Last harvest")


class Chapter(FruitProof):
    def __init__(self):
        super().__init__("Crop and entry catalogue", "entryCatalogue")
        self.manifest = []
        self.crop = self.entry = None

    def caption(self, kind, title, note=""):
        p = super().caption(kind, title, note)
        if kind == "Figure":
            for tag in ("bookmarkStart", "bookmarkEnd"):
                p._p.xpath(f"./w:{tag}")[0].set(qn("w:id"), str(10000 + self.n[kind]))
        return p

    def matrix(self, title, headers, rows, widths, note, basis):
        assert len(rows) == len(basis)
        title=f"{title} for {public(self.entry or self.crop)}"
        self.ref("Table", " presents "+title[0].lower()+title[1:]+".")
        self.table(title, headers, rows, widths, note)
        for r in self.doc.tables[-1].rows[:-1]:
            for c in r.cells:
                for p in c.paragraphs:
                    p.paragraph_format.keep_with_next = True
        self.manifest.append({"crop": self.crop, "entry": self.entry, "stage":getattr(self,"stage",None),"table": self.n["Table"],
                              "title": title, "columns": headers,
                              "rows": [{"basis": b, "display": [str(c) for c in r]}
                                       for r,b in zip(rows,basis,strict=True)]})


def span(a):
    return min(v for v in a["lows"] if v is not None), max(v for v in a["highs"] if v is not None)


def describe(a):
    return number(a[0])+" to "+number(a[1])


def short(a):
    t=clean_trait(a).removesuffix(" · Seed section")
    t=t.replace("Sampled leaf or leaflet", "Leaf or leaflet").replace("Within-bed IQR · ", "Within-bed spread · ")
    t=t.replace("IQR", "spread").replace("Paired leaf or leaflet", "Paired leaf")
    if a["basis"].startswith(("Season 1", "Mean of three direct")):
        t+=" · S1 direct"
    elif "in Seasons 2 and 3" in a["basis"]:
        t+=" · S2–S3"
    return t


def key_flower(a):
    return next(r for r in a if first_flower(r["trait"]))


def basis(a):
    return {k:a[k] for k in ("trait","basis","support","medians","lows","highs")}


def reading_note(crop):
    return " ".join((
        "S1 to S3 identify seasons. EM is Emmaloba and ES is Essunza.",
        "Each field cell gives the median and observed minimum to maximum of three bed summaries. A smaller bed count is marked in the cell.",
        "n/a means the question or measurement protocol did not apply. Spread is the middle-50% width at the stated sampling level.",
    ))


HEAD = [f"S{s}\n{'EM' if site=='Emmaloba' else 'ES'}" for s,site in SETTINGS]


def opening(p,crop,names,est,tmp):
    p.crop,p.entry=crop,None
    p.stage=None
    p.heading(f"4.{list(PEER_TRAIT).index(crop)+1} {public(crop)}",2,new=crop!="African Nightshade")
    p.para(CROP_READ[crop])
    p.para(CROP_NOTES[crop])
    plotted=[]
    rows=[]
    info=[]
    extra=PEER_TRAIT[crop]
    for name in names:
        a=est[crop,name]
        v=select(a,GERM)["medians"]
        plotted.append((public(name),{s:[(x/100,)*3 for x in v[2*s-2:2*s]] for s in (1,2,3)}))
        metrics=[key_flower(a),select(a,LEAF),select(a,WIDTH),select(a,MASS)]
        if extra!=MASS:
            metrics.append(select(a,extra))
        values=[compact_estimate(x) for x in metrics]
        rows.append([public(name),*[f"{centre} ({n})" if n!=6 else centre for centre,_,n in values]])
        info.append([basis(x) for x in metrics])
    image=tmp/f"nursery-{len(p.manifest)}.png"
    chart(image,plotted)
    p.ref("Figure"," pairs the two nursery batches within each entry and season.")
    p.figure(image,f"Recorded germination by site and season for {public(crop).lower()}.",
             "Filled circle = Emmaloba. Open square = Essunza. Each line joins the two batches for the same entry and season. Each point divides the last recorded count by seeds sown.")
    hs=["Entry","First flower (days after sowing)","Leaf length (cm)","Leaf breadth (cm)","1,000-seed mass (g)"]
    if extra!=MASS:
        hs.append(extra)
    p.matrix("Equal-setting field comparisons",
             hs,rows,[58,*([116/(len(hs)-1)]*(len(hs)-1))],
             "Each value is the median of setting medians. Six settings contribute unless a count appears in parentheses. Each setting median uses three beds. Pumpkin uses first female flowering. Entry profiles give setting values and observed bed ranges.",info)


def nursery(p,name,z):
    rows=[]
    def crossed(r,k):
        left,right=(r[k+suffix] for suffix in ("_left_day","_right_day"))
        return f"After {left} to {right}" if right is not None else "Not reached"
    for r in z:
        s,site=setting(r)
        rows.append([f"S{s} {site}",r["sowing_date"],f"{r['final_recorded_germinated']} of {r['seeds_sown']}\n{100*r['final_recorded_fraction']:.1f}%",
                     f"{r['first_positive_curve_day']} to {r['last_positive_curve_day']}",
                     crossed(r,"t50_sown"),crossed(r,"t50_recorded"),number(r["mean_recorded_germination_day"])])
    p.matrix("Six nursery batches",
             ["Setting","Sowing date","Germinated","First to last positive day","Half of seeds sown","Half of recorded germinants","Mean day"],rows,[29,24,23,26,24,28,20],
             "All timing is in days after sowing. Counts run from sowing through the last positive increment. Crossings occur after the earlier day through the later day. Mean day weights each day by its new germinants.",z)


def peer_paragraph(p,crop,name,a,est,names):
    v=select(a,GERM)["medians"]
    lo,hi=min(range(6),key=v.__getitem__),max(range(6),key=v.__getitem__)
    def location(i):
        s,site=SETTINGS[i]
        return f"{site} in Season {s}"
    p.para(f"The recorded nursery percentage ran from {v[lo]:.1f}% at {location(lo)} to {v[hi]:.1f}% at {location(hi)}.")
    x=select(a,WIDTH)
    if len(names)==1:
        y=key_flower(a)
        p.para(f"The six first-flowering medians spanned Day {min(y['medians'])} to Day {max(y['medians'])}. "
               f"Bed mean leaf breadths ranged from {describe(span(x))} cm, including the narrow Emmaloba readings in Season 2.")
        return
    peers=[n for n in names if n!=name]
    mid=lambda a:median(v for v in a["medians"] if v is not None)
    peer=min(peers,key=lambda n:(abs(mid(select(est[crop,n],LEAF))-mid(select(a,LEAF))),n))
    other=est[crop,peer]
    l1,l2=span(select(a,LEAF)),span(select(other,LEAF))
    b1,b2=span(x),span(select(other,WIDTH))
    k=PEER_TRAIT[crop]
    m1,m2=span(select(a,k)),span(select(other,k))
    def join(r,s):
        return "overlap" if max(r[0],s[0])<=min(r[1],s[1]) else "are separate"
    p.para(f"{public(peer)} had the closest equal-setting leaf length median in this crop. "
           f"Their observed bed-mean lengths {join(l1,l2)} ({describe(l1)} and {describe(l2)} cm, respectively), "
           f"and their breadth ranges {join(b1,b2)} ({describe(b1)} and {describe(b2)} cm). "
           f"The observed {k.lower()} ranges {join(m1,m2)} ({describe(m1)} and {describe(m2)}).")


def location(i):
    s,site=SETTINGS[i]
    return f"{site} in Season {s}"


def nursery_read(p,name,crop,a,model):
    v=select(a,GERM)["medians"]
    diffs=[v[i]-v[i+1] for i in (0,2,4)]
    if min(diffs)<0<max(diffs):
        i,j=min(range(3),key=diffs.__getitem__),max(range(3),key=diffs.__getitem__)
        p.para(f"The site ordering reversed. Essunza led by {-diffs[i]:.1f} percentage points in Season {i+1}, while Emmaloba led by {diffs[j]:.1f} in Season {j+1}.")
    contrasts=[]
    for r in model["contrasts"].get(crop,[]):
        a,b=r["First entry"],r["Second entry"]
        if name not in (a,b):
            continue
        v,lo,hi=(float(r[k]) for k in ("Estimated difference (percentage points)","Lower 95% confidence limit","Upper 95% confidence limit"))
        contrasts.append((a if name==b else b,-v if name==b else v,-hi if name==b else lo,-lo if name==b else hi))
    if contrasts:
        peer,v,lo,hi=max(contrasts,key=lambda r:(r[2]>0 or r[3]<0,abs(r[1])))
        if lo>0 or hi<0 or name=="Livokoi":
            p.para(f"The fitted comparison with {public(peer)} was {number(v,1,True)} percentage points for {public(name)} minus its peer (within-crop simultaneous 95% limits {number(lo,1,True)} to {number(hi,1,True)}). The estimate averages the six observed settings. Results 3.2 gives the separately adjusted overall tests.")
    if name=="Livokoi":
        assert all(lo<=0<=hi for _,_,lo,hi in contrasts)
        p.para("Every simultaneous interval for Livokoi versus another amaranth entry includes zero. The exact batch results still show how strongly its recorded endpoint varied between settings.")
    if name=="Cucurbita pepo GBK 054190M1":
        p.para("Only the Essunza Season 2 batch crossed half of seeds sown, after Day 10 through Day 11. Its 60.0% endpoint exceeded Pumpkin A’s 56.7% there. The accession’s endpoint was lower than Pumpkin A’s in the other five settings.")


def report_stage(r):
    """Translate the analysis grouping to the deployed form section."""
    n=r["chapter"]
    t=clean_trait(r)
    if n==6 and r["basis"] in ("Recorded bed date relative to sowing","Paired dates from the same bed"):
        return 6 if (first_flower(t) or t.startswith("50% flowering (") or
                     "to 50% flowering" in t) else 7
    if n==7:
        return 7 if r["species_group"]=="Pumpkin" else 8
    if n==8:
        return 8 if t.endswith(" · Seed section") else 7
    if n==9:
        return 9 if t in (MASS,"Estimated seeds per gram") else 8
    return n


def setting_read(p,a,chapter,crop,name):
    use={
        5: {c:WIDTH for c in PEER_TRAIT},
        7: {**PEER_TRAIT,"Pumpkin":"Main vine length (cm)","Jute mallow":"Fruit length (cm)",
            "Spider plant":"Fruit/Silique block length (cm)","Ethiopian kales":"Silique length (cm)"},
        8: {"African Nightshade":"Primary branches per plant","Amaranth":"Plant height (cm)",
            "Crotalaria":"Seeds counted per pod","Ethiopian kales":"Seeds counted per silique",
            "Jute mallow":"Canopy breadth (cm)","Pumpkin":"Seeds counted per fruit","Spider plant":"Plant height (cm)",
            "Cowpea":"Seed shape"},
        9: {c:MASS for c in PEER_TRAIT},
    }
    if chapter==6:
        x=key_flower(a)
        v=x["medians"]
        i,j=min(range(6),key=v.__getitem__),max(range(6),key=v.__getitem__)
        phrase="First female flowering" if crop=="Pumpkin" else "First flowering"
        p.para(f"{phrase} had setting medians from Day {v[i]} at {location(i)} to Day {v[j]} at {location(j)}.")
    elif chapter in use and crop in use[chapter]:
        selected=[x for x in a if report_stage(x)==chapter and clean_trait(x).removesuffix(" · Seed section")==use[chapter][crop]]
        if selected:
            x=max(selected,key=lambda t:sum(bool(n) for n in t["support"]))
            v=x["medians"]
            support=[i for i,d in enumerate(v) if d is not None]
            i,j=min(support,key=v.__getitem__),max(support,key=v.__getitem__)
            if i!=j and v[i]!=v[j]:
                t=short(x)
                p.para(f"{t} had setting medians from {number(v[i])} at {location(i)} to {number(v[j])} at {location(j)}.")
    intervals=[x for x in a if report_stage(x)==chapter and x["basis"]=="Paired dates from the same bed"]
    if intervals:
        r=max(intervals,key=lambda x:(sum(bool(n) for n in x["support"]),
                                      max(v for v in x["medians"] if v is not None)-min(v for v in x["medians"] if v is not None)))
        v=[x for x in r["medians"] if x is not None]
        if len(v)>1:
            p.para(f"For {clean_trait(r).removesuffix(' (days)').lower()}, the median of the same-bed intervals ranged from {number(min(v))} to {number(max(v))} days across {len(v)} settings.")
    if name=="Livokoi" and chapter==6:
        p.para("Later stalk medians were 65.48 cm at Emmaloba and 75.14 cm at Essunza in Season 2, then 44.32 and 37.79 cm in Season 3. All six direct Season 1 stalk records were 1 cm and are listed separately.")
        p.para("Green + Red was recorded together on 14 beds. The other four recorded Green alone.")
    if name=="Livokoi" and chapter==5:
        p.para("Livokoi’s longest leaf median was 7.54 cm at Essunza in Season 2, and its shortest was 4.45 cm at Emmaloba in Season 3. Across beds, the 4.15 to 8.43 cm range overlaps Amaranthus spinosus GBK 054186M1’s 4.70 to 9.47 cm.")
    if name=="Cucurbita pepo GBK 054190M1" and chapter==7:
        p.para("The setting with the latest first female flowering, Emmaloba in Season 2, also had the latest medians for 50% fruiting, colour-change maturity and first commercial-stage harvest. Later vine-length medians were higher at Essunza by about 110 cm in Season 2 and 46 cm in Season 3.")
    if name=="Cucurbita pepo GBK 054190M1" and chapter==8:
        p.para("In both later seasons, bed-mean seed breadth had a higher setting median at Emmaloba, and seed length had a higher setting median at Essunza. Each bed mean weights its three sampled fruits equally. The within-fruit spread uses ten individual seeds per fruit.")


def descriptors(p,records,periods,crop,stage):
    rows=[]
    infos=[]
    selected=groups([r for r in records if r["section"]==stage],lambda r:r["question"])
    for q,z in selected.items():
        choices=[r for r in periods if r["crop"]==crop and r["question"]==q]
        assert choices
        label=choices[0]["label"]
        cells=[]
        for s,site in SETTINGS:
            r=[r for r in z if setting(r)==(s,site)]
            count=Counter(x["state"] for x in r)
            cells.append("\n".join(f"{state} ({n})" for state,n in sorted(count.items())) if r else "Not asked")
        rows.append([label,*cells])
        infos.append({"question":q,"choice_periods":choices,"responses":z})
    if rows:
        p.matrix("Recorded "+stage.replace("_"," ")+" descriptor states",["Descriptor",*HEAD],rows,[42,*([22]*6)],
                 f"Counts in parentheses are beds out of three. A plus sign joins selections on one bed. {SETTING_NOTE}",infos)
    return selected


def measure_tables(p,a,z,stage):
    candidates=[r for r in a if report_stage(r)==stage and r["mode"]=="field"]
    dates=[r for r in candidates if r["basis"]=="Recorded bed date relative to sowing"]
    rest=[r for r in candidates if r not in dates]
    if dates:
        rows=[]
        for r in dates:
            label=r["trait"].split(" (")[0]
            cells=[]
            for i,day in enumerate(r["medians"]):
                if day is None:
                    cells.append("Not asked")
                else:
                    dt=date.fromisoformat(z[i]["sowing_date"])+timedelta(days=day)
                    cells.append(dt.strftime("%d %b %y")+"\n"+median_range(r,i))
            rows.append([EVENTS.get(label,label),*cells])
        ordered=sorted(zip(rows,dates,strict=True),key=lambda x:EVENT_ORDER.index(x[0][0]))
        p.matrix(("Flowering calendar" if stage==6 else "Reproductive calendar"),["Event",*HEAD],
                 [row for row,_ in ordered],[48,*([21]*6)],
                 "The first line is the median calendar date. The other lines give days after sowing. "+reading_note(p.crop),
                 [basis(r) for _,r in ordered])
    paired=[r for r in rest if r["basis"]=="Paired dates from the same bed"]
    meas=[r for r in rest if r not in paired]
    for kind,records,note in (
        (("Paired flowering intervals" if stage==6 else "Paired reproductive intervals"),paired,"Intervals are calculated within each bed before taking a setting median."),
        (MEASURES[stage]+" and observed spread",meas,""),
    ):
        for start in range(0,len(records),6):
            zz=records[start:start+6]
            def display(r,i):
                if not r["support"][i] and "Within-bed" in r["trait"] and "Fruit/Silique block" in r["trait"]:
                    return "Insufficient repeats"
                return median_range(r,i).replace("\n1 beds","\n1 bed")
            rows=[[short(r),*[display(r,i) for i in range(6)]] for r in zz]
            title=kind+(f" ({start//6+1} of {(len(records)+5)//6})" if len(records)>6 else "")
            qualifier=note
            if any("direct" in r["basis"] for r in zz):
                qualifier+=" Season 1 direct measurements and later repeated samples use separate rows."
            if any("Insufficient repeats" in row for row in rows):
                qualifier+=" Within-bed spread requires at least two measured organs per bed."
            p.matrix(title,["Measure",*HEAD],rows,[48,*([21]*6)],(qualifier+" "+reading_note(p.crop)).strip(),[basis(r) for r in zz])


def pumpkin_spread(p,name,seed):
    data=groups([r for r in seed["measured"] if r["entry_name"]==name and r["group"]=="pumpkin_seed"],
                lambda r:(r["metric"],setting(r)))
    rows,info=[],[]
    for metric,label in (("seed_length_cm","Seed length spread (cm)"),
                         ("seed_width_cm","Seed breadth spread (cm)"),
                         ("seed_length_width_ratio","Seed ratio spread")):
        values=[[r["iqr"] for r in data[metric,e] if r["n"]==3] for e in SETTINGS]
        assert all(len(z)==3 for z in values)
        x={"medians":[median(z) for z in values],"lows":[min(z) for z in values],
           "highs":[max(z) for z in values],"support":[3]*6}
        rows.append([label,*[median_range(x,i) for i in range(6)]])
        info.append({"metric":metric,"basis":"IQR of three fruit summaries within each bed",**x})
    p.matrix("Spread in seed dimensions among fruits",["Measure",*HEAD],rows,[48,*([21]*6)],
             "Each bed value is the middle-50% width among its three fruit summaries. Season 1 uses one direct value per fruit. Seasons 2 and 3 use fruit means of ten seeds. "+reading_note(p.crop),info)


def profile(p,crop,name,j,est,names,ev,germ,coverage,stage):
    p.entry=name
    a=est[crop,name]
    z=sorted([r for r in ev["nursery"] if r["entry_name"]==name],key=setting)
    assert [setting(r) for r in z]==SETTINGS
    support=coverage[name]
    assert support["beds"]==18 and len(support["stages"])==5
    p.heading(f"4.{list(PEER_TRAIT).index(crop)+1}.{j} {public(name)}",3,new=True)
    p.para(f"{public(name)} is a recorded {public(crop).lower()} entry. The profile covers six nursery batches and 18 field beds, three beds per setting.")
    if name!=public(name):
        p.para(f"The seasonal forms identify this entry as {name}.")
    full=[s.capitalize().replace("_"," ") for s,v in support["stages"].items() if v==[18,18]]
    assert len(full)==(4 if crop=="Amaranth" else 5)
    p.para(f"Assessments on all 18 beds included {', '.join(full[:-1]).lower()} and {full[-1].lower()}."+
           (" The Fruit assessment did not apply." if crop=="Amaranth" else ""))
    p.para(IDENTITY[name])
    peer_paragraph(p,crop,name,a,est,names)
    if name in NOTES:
        p.para(NOTES[name])
    if crop=="Pumpkin":
        p.para("The recorded sex category was Dioecious. Its biological interpretation remains unresolved.")
    if name=="Cucurbita pepo GBK 054190M1":
        p.para("All 18 beds recorded Green leaves, Angular stems, Present tendrils, Rounded ribs, Ridged fruit surfaces and White seed.")
    if crop=="Cowpea":
        p.para("The Emmaloba Season 1 nursery batch used the older form identifier. Its exact deployed definition remains unverified.")
    nursery_read(p,name,crop,a,germ["model"])
    p.stage="nursery"
    nursery(p,name,z)
    responses=[r for r in ev["responses"] if r["entry_name"]==name]
    labels={r["question"]:r["label"] for r in ev["descriptor_periods"]}
    qs=groups(responses,lambda r:r["question"])
    clues=[]
    for q in RECOGNITION[crop]:
        if q in qs:
            count=Counter(r["state"] for r in qs[q])
            state,n=count.most_common(1)[0]
            clues.append(f"{labels[q].lower()} was recorded as {state} on {n} of {len(qs[q])} beds")
    if clues:
        p.para(". ".join(s[0].upper()+s[1:] for s in clues)+".")
    for i,s in zip(MEASURES,("vegetative","inflorescence","fruit","seed","post_harvest"),strict=True):
        if s=="fruit" and crop=="Amaranth":
            continue
        p.stage=s
        p.para(MEASURES[i],"Heading 4")
        setting_read(p,a,i,crop,name)
        if i==5:
            p.para("Each bed contributed ten paired dimensions. The spread rows describe variation among the measured leaves or leaflets within one bed.")
        elif i==8:
            depth={"Crotalaria":10,"Ethiopian kales":10,"Pumpkin":3}
            if crop in depth:
                unit={"Crotalaria":"pods","Ethiopian kales":"siliques","Pumpkin":"fruits"}[crop]
                p.para(f"Seed counts use {depth[crop]} sampled {unit} per bed.")
            if crop in ("African Nightshade","Amaranth","Ethiopian kales","Jute mallow","Spider plant"):
                zheight=groups([r for r in stage["seed"]["measured"] if r["entry_name"]==name and r["metric"]=="plant_height_cm"],setting)
                depth_values=[sum(r["n"] for r in zheight[e]) for e in SETTINGS]
                p.para(f"The six settings contributed {', '.join(map(str,depth_values))} plant-height measurements in table order.")
        ds=descriptors(p,responses,ev["descriptor_periods"],crop,s)
        for q in ds:
            periods=[r for r in ev["descriptor_periods"] if (r["crop"],r["question"])==(crop,q)]
            if len(periods)>1:
                options=[{r["option"] for r in ev["availability"] if r["species_group"]==crop and r["question"]==q and r["season"]==i} for i in (1,2,3)]
                assert options[1]==options[2] and options[0]<options[1]
                added=", ".join(sorted(options[1]-options[0]))
                p.para(f"The offered choices for {labels[q].lower()} expanded in Seasons 2 and 3 to include {added}.")
        if i==9:
            best=next((q for q in RECOGNITION[crop] if q in qs and len({r["state"] for r in qs[q]})==1),None)
            centre,span,n=compact_estimate(select(a,PEER_TRAIT[crop]))
            if best:
                r=qs[best][0]
                p.para(f"For repeat characterization, the observed {r['state']} response for {labels[best].lower()} provides a reference state. "
                       f"The equal-setting median for {PEER_TRAIT[crop].lower()} was {centre}, with setting medians from {span} across {n} settings.")
            else:
                p.para(f"For repeat characterization, retain the setting-specific recognition responses alongside the {PEER_TRAIT[crop].lower()} profile, which had setting medians from {span}.")
        measure_tables(p,a,z,i)
        if i==8 and crop=="Pumpkin":
            pumpkin_spread(p,name,stage["seed"])
    printed=Counter((r["basis"]["trait"],r["basis"]["basis"])
                    for t in p.manifest if t["entry"]==name
                    for r in t["rows"] if isinstance(r["basis"],dict) and "trait" in r["basis"])
    assert printed==Counter((r["trait"],r["basis"]) for r in a if r["mode"]=="field"),name


def coverage_read():
    with load_book("data/processed/tlv_analysis_ready.xlsx") as book:
        beds=worksheet(book,"field_units")
        assessments=worksheet(book,"assessment_coverage")
    assert len(beds)==702 and len(assessments)==3510
    by=groups(assessments,lambda r:r["bed_id"])
    assert len(by)==702
    result={}
    for n,z in groups(beds,lambda r:r["entry_name"]).items():
        assert Counter(setting(r) for r in z)==dict.fromkeys(SETTINGS,3)
        a=[q for b in z for q in by[b["bed_id"]]]
        result[n]={"beds":len(z),"stages":{s:[sum(r[k] for r in rr) for k in ("expected","present")]
                        for s,rr in groups(a,lambda r:r["stage"]).items()}}
    return result


def build():
    ev=evidence("synthesis")
    stage={n:evidence(n) for n in STAGES}
    germ=evidence("germination")
    validate(ev,stage,germ)
    cov=coverage_read()
    groups_by_crop=groups(ev["entries"],lambda r:r["species_group"])
    assert list(groups_by_crop)==list(PEER_TRAIT)
    est=groups(ev["estimates"],lambda r:(r["species_group"],r["entry_name"]))
    p=Chapter()
    p.para("4 Crop and entry catalogue","Title")
    p.para("The eight crop chapters begin with all-entry comparisons. The profiles follow each entry from its nursery batch to field assessments and post-harvest seed records. Setting summaries give equal weight to each eligible setting. Field records refer to the bed unless a smaller sampling unit is specified.")
    p.para("The corresponding crop exhibits in Results 3.2 to 3.7 give sampling depths and seasonal definitions. Results 3.8 gives signed site contrasts and flowering-range sensitivity by entry.")
    with TemporaryDirectory(dir=OUT) as d:
        tmp=Path(d)
        for crop,entries in groups_by_crop.items():
            names=[x["entry_name"] for x in entries]
            opening(p,crop,names,est,tmp)
            for j,name in enumerate(names,1):
                profile(p,crop,name,j,est,names,ev,germ,cov,stage)
        assert len(cov)==len({r["entry"] for r in p.manifest if r["entry"]})==39
        candidate=tmp/WORD.name
        p.doc.save(candidate)
        print(p.verify_saved(candidate))
        saved=Document(candidate)
        ids=[r.get(qn("w:id")) for r in saved.element.xpath(".//w:bookmarkStart")]
        assert len(ids)==len(set(ids))
        (tmp/MANIFEST.name).write_text(json.dumps(p.manifest,ensure_ascii=False,indent=1),encoding="utf-8")
        data={"freeze":ev["freeze"],"entries":ev["entries"],"settings":ev["environments"],"coverage":cov,
              "estimate_source":"synthesis-evidence.json","stage_sources":[n+"-evidence.json" for n in (*STAGES,"germination")]}
        (tmp/EXPORT.name).write_text(json.dumps(data,ensure_ascii=False,indent=1),encoding="utf-8")
        for f in (WORD,MANIFEST,EXPORT):
            (tmp/f.name).replace(f)


if __name__=="__main__":
    build()
