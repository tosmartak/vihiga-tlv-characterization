"""Build the post-harvest refinement checkpoint without replacing accepted proofs."""

from collections import Counter
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from itertools import groupby
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
import argparse
import csv
import json
import math
import re
import subprocess

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.shared import Mm, Pt, RGBColor
from docx.table import Table
from lxml import etree, html
from PIL import Image, ImageDraw

from write_fruit_proof import EVENTS as FRUIT_EVENTS, PAIRS as FRUIT_PAIRS, FruitProof, day_chart, verify as verify_fruit
from write_germination_proof import COMPANION, OUT, chart as nursery_chart, field, fraction, public
from write_post_harvest_proof import (
    COLOUR_READ, MASS, MASS_READ, RECIPROCAL, mass_table, overview, verify,
)
from write_seed_proof import DESCRIPTOR_READ, verify as verify_seed
from write_inflorescence_proof import timing_plot, verify_frozen as verify_inflorescence_frozen, verify_sources as verify_inflorescence_sources
from write_vegetative_proof import INK, MUTED, SITES, dispersion_plot, font, groups, index, setting, verify_forms as verify_vegetative_forms, verify_values as verify_vegetative_values


HTML = COMPANION
WORD = Path("data/external/catalogue/catalogue-c49-editorial.docx")
POST = OUT / "post-harvest-refined.docx"
SUPPLEMENT = OUT / "post-harvest-supplement.docx"
FIGURES = OUT / "print-proof/post-harvest-refinement-qa/figures"
SEED_PROOF = OUT / "seed-descriptors-refined.docx"
PROFILE_PROOF = OUT / "crop-entry-catalogue-refined.docx"
INTEGRATED = OUT / "vihiga-tlv-catalogue-refinement.docx"
FULL_SUPPLEMENT = OUT / "vihiga-tlv-catalogue-supplement.docx"
LAYOUT_PROOF = OUT / "vihiga-tlv-catalogue-revised.docx"
LAYOUT_SUPPLEMENT = OUT / "vihiga-tlv-catalogue-supplement-revised.docx"
ORIGINAL_VIEWS = OUT / "catalogue-original-views-refined.docx"
FIELD_MATRICES = OUT / "field-descriptors-refined.docx"
COLS = ("#176453", "#9a5426")
SVG = "http://www.w3.org/2000/svg"
HTML_SHA = "87a7c69024e6dfb4c0573851492bdc1bd0eef60aba5d09ab2631d10765776f59"


def swatch(draw, xy, colours):
    x,y,w,h=xy
    for j,c in enumerate(colours):
        draw.rectangle((x+round(j*w/len(colours)),y,x+round((j+1)*w/len(colours)),y+h),fill=c)
    draw.rectangle((x,y,x+w,y+h),outline="#50645c",width=2)


def node_render(svg,out,node,sharp):
    # Arguments carry paths only. The renderer loads the existing bundled Sharp.
    cmd=("const sharp=require(process.argv[1]);"
         "sharp(process.argv[2],{density:210}).png().toFile(process.argv[3])"
         ".catch(e=>{console.error(e.message);process.exitCode=1;});")
    subprocess.run([node,"-e",cmd,sharp,str(svg.resolve()),str(out.resolve())],check=True)


def source_matrix(h,crop,label):
    matches=[f for f in h.xpath('//figure[@class="descriptor-figure"]')
             if f"{public(crop)} · {label} by entry" in f.xpath('./figcaption/b/text()')[0]]
    assert len(matches)==1,(crop,label)
    return matches[0]


def matrix_image(fig,records,path,node,sharp,colour,eye=False):
    source=fig.xpath('./div[@class="descriptor-plot"]/svg')[0]
    raw=[t.text.split(" · ",4) for t in source.xpath(".//g/title")]
    # The companion includes crop-qualified Red stem aliases in these two matrices.
    aliases={n:public(n) for n in {r["entry_name"] for r in records} if n!=public(n)}
    by={(public(r["entry_name"]),f"Season {r['season']}",r["location"],
         f"Bed {r['block']}"):r["state"] for r in records}
    assert len(raw)==len(by)==len(records)
    assert {(aliases.get(x[0],x[0]),*x[1:4]):x[4] for x in raw}==by
    # Reuse the exact original HTML matrix artwork and per-bed swatches.
    source=deepcopy(source)
    for x in source.iter():
        if not isinstance(x.tag,str):
            continue
        x.tag={"lineargradient":"linearGradient","clippath":"clipPath"}.get(x.tag,x.tag)
        if x.tag=="text" and x.text in aliases:
            x.text=aliases[x.text]
        for old,new in (("viewbox","viewBox"),("gradientunits","gradientUnits"),
                        ("gradienttransform","gradientTransform")):
            if old in x.attrib:
                x.set(new,x.attrib.pop(old))
    if colour:
        tokens='.//text[contains(@class,"token")]' if eye else './/text[contains(@class,"colour-token")]'
        for x in source.xpath(tokens):
            x.getparent().remove(x)
        for tile in source.xpath('.//g[title]'):
            state=tile.findtext("title").rsplit(" · ",1)[1]
            rect=tile.find("rect")
            if eye:
                rect.set("fill","#f5ebd2" if state=="Cream-white" else "#ffffff")
                rect.set("stroke","#63776f")
                if state=="Eye absent":
                    x,y=int(rect.get("x")),int(rect.get("y"))
                    etree.SubElement(tile,"path",d=f"M{x+8},{y+10} h10",stroke="#50645c",**{"stroke-width":"2"})
            if state=="Shiny black":
                x,y=int(rect.get("x")),int(rect.get("y"))
                etree.SubElement(tile,"path",d=f"M{x+6},{y+14} l9,-9 h4 l-9,9 Z",fill="#a3aeb4")
    # Keep long accession identifiers clear of the first bed tile.
    for label in source.xpath('.//text[@x="12" and not(@class)]'):
        label_width=font(19).getlength(label.text)
        if label_width>320:
            label.set("transform",f"translate(12 0) scale({320/label_width:.4f} 1) translate(-12 0)")
    _,_,width,height=map(int,source.get("viewBox").split())
    css=etree.Element("style")
    css.text=("text{font:19px Calibri,sans-serif;fill:#18352e}"
              ".axis{font-size:19px;fill:#47655c}.panel-label{font-weight:700}"
              ".token{font-size:18px;font-weight:700;fill:white}"
              ".gridline{stroke:#d3e2d9;stroke-width:1}")
    source.insert(0,css)
    source.set("xmlns",SVG)
    source.set("width",str(width))
    source.set("height",str(height))
    svg=path.with_suffix(".svg")
    svg.write_bytes(etree.tostring(source,encoding="utf-8",xml_declaration=True))
    node_render(svg,path,node,sharp)
    legend=fig.xpath('./div[contains(@class,"descriptor-legend")]//span[b]')
    with Image.open(path) as plotted:
        artwork=plotted.convert("RGBA")
        matrix=Image.new("RGB",artwork.size,"white")
        matrix.paste(artwork,mask=artwork.getchannel("A"))
    w=matrix.width
    assert len(legend)>0
    body=font(round(w/51))
    small=font(round(w/56),True)
    sw,sh=round(w/37),round(w/55)
    x,y=28,10
    illustrated=any(box.getparent().get("class")=="plant-type-class" for box in legend)
    icon_width=sh*2 if illustrated else 0
    line_h=(round(sh*1.5) if illustrated else sh)+18
    items=[]
    for box in legend:
        chip=box.xpath('./b')[0]
        code=chip.text or ""
        label=(chip.tail or "").strip()
        palette=[k for k,_ in groupby(re.findall(r'#[0-9a-fA-F]{6}',chip.get("style","")))]
        if eye:
            palette=["#f5ebd2" if label=="Cream-white" else "#ffffff"]
        assert palette and label
        length=round(body.getlength(label))+sw+44+icon_width
        if x+length>w-28:
            x,y=28,y+line_h
        items.append((x,y,code,label,palette,box.getparent().find("svg") if illustrated else None))
        x+=length
    offset=y+line_h+6
    out=Image.new("RGB",(w,matrix.height+offset),"white")
    d=ImageDraw.Draw(out)
    for x,y,code,label,palette,icon in items:
        if icon is not None:
            icon=deepcopy(icon)
            icon.set("xmlns",SVG)
            icon.set("viewBox",icon.attrib.pop("viewbox"))
            icon.set("width",str(icon_width))
            icon.set("height",str(round(icon_width*2/3)))
            icon.set("color",palette[0])
            ico=path.with_name(f"icon-{label}.svg")
            ico.write_bytes(etree.tostring(icon,encoding="utf-8"))
            node_render(ico,ico.with_suffix(".png"),node,sharp)
            with Image.open(ico.with_suffix(".png")) as raster:
                raster=raster.convert("RGBA").resize((icon_width,round(icon_width*2/3)),Image.Resampling.LANCZOS)
                out.paste(raster,(x,y),raster.getchannel("A"))
            x+=icon_width+4
        swatch(d,(x,y,sw,sh),palette)
        if label=="Shiny black":
            d.polygon([(x+sw*.23,y+sh*.75),(x+sw*.58,y+sh*.25),
                       (x+sw*.73,y+sh*.25),(x+sw*.38,y+sh*.75)],fill="#a3aeb4")
        if eye and label=="Eye absent":
            d.line((x+sw*.3,y+sh*.5,x+sw*.7,y+sh*.5),fill="#50645c",width=4)
        if not colour:
            d.text((x+sw//2,y+sh//2),code,font=small,anchor="mm",fill="white")
        d.text((x+sw+12,y+sh//2),label,font=body,anchor="lm",fill=INK)
    out.paste(matrix,(0,offset))
    out.save(path)
    return len(raw)


def dual_measure_chart(path,names,settings,crop):
    x0,panel,w=540,286,1410
    row_h,section_head,section_foot=38,76,47
    section_height=section_head+len(names)*row_h+section_foot
    im=Image.new("RGB",(w,45+2*section_height),"white")
    d=ImageDraw.Draw(im)
    body,small,bold=font(28),font(26),font(34,True)
    d.ellipse((x0,17,x0+14,31),fill=COLS[0])
    d.text((x0+26,24),"Emmaloba",font=body,fill=INK,anchor="lm")
    d.rectangle((x0+220,17,x0+234,31),outline=COLS[1],width=3)
    d.text((x0+247,24),"Essunza",font=body,fill=INK,anchor="lm")
    plotted=0
    for section,(metric,axis) in enumerate(((MASS,"Mass of 1,000 seeds (g)"),(RECIPROCAL,"Estimated seeds per gram"))):
        start=45+section*section_height
        top=start+section_head
        bottom=top+len(names)*row_h
        d.text((10,start+11),axis,font=bold,fill=INK)
        for i,name in enumerate(names):
            y=top+i*row_h
            if not i%2:
                d.rectangle((0,y,w,y+row_h-1),fill="#eef4ef")
            label=public(name)
            assert body.getlength(label)<x0-15,label
            d.text((10,y+row_h//2),label,font=body,fill=INK,anchor="lm")
        all_values=[r[f"{metric}_{k}"] for r in settings.values() for k in ("min","max")]
        lo,hi=min(all_values),max(all_values)
        # A shared scale across seasons, rounded to useful tick intervals.
        order=10**math.floor(math.log10((hi-lo)/3))
        tick=next(t*order for t in (1,2,2.5,5,10) if t*order>=(hi-lo)/3)
        low,high=math.floor(lo/tick)*tick,math.ceil(hi/tick)*tick
        ticks=[low+i*tick for i in range(round((high-low)/tick)+1)]
        labels=[f"{v:.3f}".rstrip("0").rstrip(".") for v in ticks]
        interval=(panel-65)/(len(ticks)-1)
        label_step=2 if max(map(small.getlength,labels))+10>interval else 1
        for s in (1,2,3):
            left=x0+(s-1)*panel+18
            px=lambda v:left+(v-low)*(panel-65)/(high-low)
            d.text((left+(panel-65)//2,top-22),f"Season {s}",font=body,fill=INK,anchor="mm")
            for i,(v,tick_label) in enumerate(zip(ticks,labels,strict=True)):
                x=px(v)
                d.line((x,top,x,bottom),fill="#cadbd0",width=2)
                if i%label_step==0:
                    d.text((x,bottom+14),tick_label,font=small,fill=MUTED,anchor="mt")
            for i,name in enumerate(names):
                for j,site in enumerate(SITES):
                    row=settings[name,s,site]
                    lo_,mid,hi_=[row[f"{metric}_{k}"] for k in ("min","median","max")]
                    assert low<=lo_<=mid<=hi_<=high,(crop,name,s,site,metric)
                    l,m,r=map(px,(lo_,mid,hi_))
                    y=top+i*row_h+11+18*j
                    d.line((l,y,r,y),fill=COLS[j],width=3)
                    for x in (l,r):
                        d.line((x,y-5,x,y+5),fill=COLS[j],width=2)
                    box=(m-6,y-6,m+6,y+6)
                    if j==0:
                        d.ellipse(box,fill=COLS[j])
                    else:
                        d.rectangle(box,fill="white",outline=COLS[j],width=3)
                    plotted+=1
    assert plotted==len(names)*6*2
    im.save(path)
    return plotted


class SupplementProof(FruitProof):
    def caption(self,kind,title,note=""):
        p=super().caption(kind,title,note)
        if kind=="Table":
            p.runs[0].text="Supplementary Table S"
        return p

    def ref(self,kind,end):
        p=super().ref(kind,end)
        if kind=="Table":
            p._p.xpath("./w:fldSimple/w:r/w:t")[0].text=f"Supplementary Table S{self.n[kind]+1}"
        return p


def build(node,sharp):
    assert sha256(HTML.read_bytes()).hexdigest()==HTML_SHA
    word_sha=sha256(WORD.read_bytes()).hexdigest()
    h=html.parse(str(HTML),parser=html.HTMLParser(encoding="utf-8"))
    ev=json.loads((OUT/"post-harvest-evidence.json").read_text(encoding="utf-8"))
    verify(ev)
    assert ev["freeze"]=="1.0.0"
    crops=list(dict.fromkeys(r["species_group"] for r in ev["entries"]))
    p=FruitProof("Post-harvest seed characteristics","postRefined")
    supplement=SupplementProof("Post-harvest supplementary tables","postSupp")
    overview(p,ev,crops)
    paragraph=p.doc.paragraphs[-1]
    assert paragraph.text.endswith("The choice table identifies which labels were available in each season.")
    paragraph.text=paragraph.text.removesuffix(" The choice table identifies which labels were available in each season.")
    supplement.para("Post-harvest seed measurements","Title")
    supplement.para("Setting estimates give the median and observed range of three beds. The estimated seeds per gram values are calculated at bed level before summarization.")
    counts=Counter()
    with TemporaryDirectory(dir=OUT) as scratch:
        tmp=Path(scratch)
        for i,crop in enumerate(crops,1):
            settings=index((r for r in ev["settings"] if r["species_group"]==crop),["entry_name","season","location"])
            names=sorted({k[0] for k in settings})
            records=[r for r in ev["answers"] if r["species_group"]==crop]
            name=public(crop)
            p.heading(f"{name} seed measurements",2,new=False)
            p.para(MASS_READ[crop])
            p.ref("Figure"," shows both setting estimates and their observed bed ranges.")
            picture=tmp/f"figure-{p.n['Figure']+1:02d}-{name.lower().replace(' ','-')}-mass.png"
            counts["numeric setting measures"]+=dual_measure_chart(picture,names,settings,crop)
            p.figure(picture,f"Mass of 1,000 seeds and estimated seeds per gram for {name}.",
                     f"Points give medians of three beds and capped lines give observed minimum and maximum. Each measure has one scale across seasons. See Supplementary Table S{i} for the exact values.")
            mass_table(supplement,crop,names,settings,False,False)
            for j,row in enumerate(supplement.doc.tables[-1].rows):
                for cell in row.cells:
                    cell.paragraphs[0].paragraph_format.keep_with_next=j%2==1 or j==0
            p.heading(f"{name} seed characteristics",2,new=False)
            p.para(post_colour_prose(crop))
            for q in ("seed_color","seed_size") if crop=="African Nightshade" else ("seed_color",):
                data=[r for r in records if r["question"]==q]
                label="Seed colour" if q=="seed_color" else "Scored seed size"
                fig=source_matrix(h,crop,label if q=="seed_color" else "Scored seed size (mm categories)")
                image=tmp/f"figure-{p.n['Figure']+1:02d}-{name.lower().replace(' ','-')}-{q.replace('_','-')}.png"
                counts["descriptor beds"]+=matrix_image(fig,data,image,node,sharp,q=="seed_color")
                changed=""
                if q=="seed_color" and crop in ("Crotalaria","Jute mallow"):
                    extra="Cream" if crop=="Crotalaria" else "Black and Dark brown"
                    changed=f" {extra} became available in Season 2 and remained unselected."
                p.ref("Figure"," shows the responses for every bed.")
                p.figure(image,f"{label} by entry, setting and bed for {name}.",
                         "The three tiles in each setting follow Block 1, Block 2 and Block 3, from left to right. A border marks a mix of responses among the three beds."
                         +(" Split swatches show choices selected together on one bed." if q=="seed_color" else "")
                         +(" A diagonal highlight identifies Shiny black." if crop=="Amaranth" else "")
                         +(" Brown and tan and Grey black are each single questionnaire choices." if crop=="Cowpea" else "")
                         +changed)
        assert counts=={"descriptor beds":738,"numeric setting measures":468},counts
        assert len(supplement.doc.tables)==8 and sum(len(t.rows)-1 for t in supplement.doc.tables)==78
        for proof,dest in ((p,POST),(supplement,SUPPLEMENT)):
            candidate=tmp/dest.name
            proof.doc.save(candidate)
            print(dest,proof.verify_saved(candidate))
        assert sha256(WORD.read_bytes()).hexdigest()==word_sha
        FIGURES.mkdir(parents=True,exist_ok=True)
        for figure in tmp.glob("figure-*.png"):
            copyfile(figure,FIGURES/figure.name)
        for dest in (POST,SUPPLEMENT):
            (tmp/dest.name).replace(dest)
    print(dict(counts))


def post_colour_prose(crop):
    prose=COLOUR_READ[crop].replace("The table preserves","The figure distinguishes")
    redundant={
        "Cowpea":" Brown and tan is a single response choice. Grey black is also a single choice.",
        "Crotalaria":" Cream was added to the choices in Season 2 and was unselected in both later seasons.",
        "Jute mallow":" Black and Dark brown were added to the questionnaire choices in Season 2. Neither was selected in the two seasons where it was offered.",
        "Pumpkin":" Brown and Yellowish white were also available throughout.",
        "Ethiopian kales":" The two options were available in all three seasons.",
        "Spider plant":" Both colours were available in all three seasons.",
    }
    return prose.replace(redundant[crop],"") if crop in redundant else prose


SEED_MATRICES = (
    (154,"Amaranth","seed_shattering","Seed shattering score",False,""),
    (155,"Cowpea","eye_color","Cowpea seed eye colour",True,
     "All 24 Season 1 beds recorded Eye absent. Cream-white first became available in Season 2 and was recorded on all 48 later beds. Compare responses within periods with the same choices."),
    (156,"Cowpea","seed_shape","Seed shape",False,
     "Wakamba recorded Rhomboid at Emmaloba and Ovoid at Essunza in all three seasons."),
    (158,"Pumpkin","flesh_color","Flesh colour",True,""),
    (159,"Pumpkin","flesh_flavor","Recorded flesh flavour",False,""),
    (160,"Pumpkin","flesh_moisture","Recorded flesh moisture",False,""),
)

VEGETATIVE_MATRICES = (
    ((30,31),"Amaranth","growth_habit","Growth habit",False,""),
    ((30,31),"Amaranth","branching_index","Branching pattern",False,""),
    ((30,31),"Amaranth","leaf_shape","Leaf or leaflet shape",False,""),
    ((37,),"Cowpea","growth_habit","Growth habit",False,""),
    ((37,),"Cowpea","leaf_shape","Leaf or leaflet shape",False,""),
    ((41,),"Crotalaria","stem_color","Stem colour",True,""),
    ((48,),"Jute mallow","stem_color","Stem colour",True,""),
    ((52,),"Pumpkin","growth_habit","Growth habit",False,""),
    ((52,),"Pumpkin","leaf_color","Leaf colour",True,""),
    ((56,),"Spider plant","stem_color","Stem colour",True,""),
    ((56,),"Spider plant","plant_type","Plant type",False,""),
)

INFLORESCENCE_MATRICES = (
    ((79,),"Amaranth","stalk_color","Inflorescence stalk colour",True,
     "Purple first appeared among the choices in Season 2."),
    ((80,),"Cowpea","flower_color","Flower colour",True,""),
    ((83,),"Ethiopian kales","stalk_color","Inflorescence stalk colour",True,
     "Light-green first appeared among the choices in Season 2."),
    ((85,),"Pumpkin","flower_color","Flower colour",True,""),
    ((86,),"Spider plant","flower_color","Flower colour",True,""),
)

FRUIT_MATRICES = (
    ((96,),"African Nightshade","fruit_color","Fruit colour",True,""),
    ((97,),"African Nightshade","fruit_color_phy_ripe","Fruit colour at physiological ripeness",True,
     "Purple and Purple-Green first appeared among the choices in Season 2. Mixture is the recorded Season 1 category."),
    ((104,),"Cowpea","pod_color","Fresh pod colour",True,""),
    ((110,),"Crotalaria","pod_color","Fresh pod colour",True,""),
    ((115,),"Ethiopian kales","silique_shattering","Silique shattering",False,""),
    ((122,),"Jute mallow","fruit_color","Fruit colour",True,""),
    ((128,),"Pumpkin","fruit_set","Fruit set score",False,""),
    ((129,),"Pumpkin","fruit_shape","Fruit shape",False,""),
    ((134,),"Spider plant","pod_shattering","Pod shattering",False,""),
)

FIELD_SECTIONS=(
    ("vegetative","Vegetative characteristics",VEGETATIVE_MATRICES,(verify_vegetative_forms,verify_vegetative_values)),
    ("inflorescence","Inflorescence and flowering",INFLORESCENCE_MATRICES,(verify_inflorescence_sources,verify_inflorescence_frozen)),
    ("fruit","Fruit and reproductive development",FRUIT_MATRICES,(verify_fruit,)),
)


def captioned_tables(doc):
    result={}
    for paragraph in doc.paragraphs:
        if paragraph.style.name!="Caption":
            continue
        caption="".join(paragraph._p.xpath(".//w:t/text()"))
        match=re.match(r"Table (\d+) ",caption)
        if match:
            result[int(match[1])]=(caption,Table(paragraph._p.getnext(),doc._body))
    return result


def verify_descriptor_table(caption,table,records):
    codes=dict(re.findall(r"(C\d+) = (.*?)(?= · C\d+ = |\.$)",caption))
    settings={}
    for r in records:
        key=(public(r["entry_name"]),r["season"],r["location"])
        settings.setdefault(key,Counter())[r["state"]]+=1
    matched=set()
    for row in table.rows[1:]:
        for i,cell in enumerate(row.cells[1:]):
            key=(row.cells[0].text,1+i//2,SITES[i%2])
            decoded={codes[k]:int(n) for k,n in re.findall(r"(C\d+) (\d)/3",cell.text)}
            assert sum(decoded.values())==3 and settings[key]==decoded,(caption,key)
            matched.add(key)
    assert matched==set(settings)
    return len(matched)


def verify_grouped_descriptor(tables,records,label):
    expected={}
    for r in records:
        key=(public(r["entry_name"]),r["season"],r["location"])
        expected.setdefault(key,Counter())[r["state"]]+=1
    matched=set()
    for caption,table in tables:
        encoded=re.search(re.escape(label)+r" \(([^)]*)\)",caption)[1]
        codes=dict(re.findall(r"([A-Z]\d+) (.*?)(?=, [A-Z]\d+ |$)",encoded))
        for row in table.rows[1:]:
            if row.cells[0].text:
                entry=row.cells[0].text
            if row.cells[1].text!=label:
                continue
            for i,cell in enumerate(row.cells[2:]):
                key=(entry,1+i//2,SITES[i%2])
                observed={codes[k]:int(n) for k,n in re.findall(r"([A-Z]\d+) (\d)/3",cell.text)}
                assert expected[key]==observed and sum(observed.values())==3,(label,key)
                matched.add(key)
    assert matched==set(expected)
    return len(matched)


def build_field_matrices(node,sharp):
    assert sha256(HTML.read_bytes()).hexdigest()==HTML_SHA
    h=html.parse(str(HTML),parser=html.HTMLParser(encoding="utf-8"))
    tables=captioned_tables(Document(WORD))
    proof=FruitProof("Field descriptor matrices","fieldRefined")
    proof.para("Field descriptor matrices","Title")
    figures=OUT/"print-proof/field-descriptors-refinement-qa/figures"
    with TemporaryDirectory(dir=OUT) as scratch:
        tmp=Path(scratch)
        for stage,section,specs,checks in FIELD_SECTIONS:
            ev=json.loads((OUT/f"{stage}-evidence.json").read_text(encoding="utf-8"))
            assert ev["freeze"]=="1.0.0"
            for check in checks:
                check(ev)
            counts=Counter()
            proof.heading(section,1,new=False)
            for ids,crop,question,label,colour,note in specs:
                recs=[r for r in ev["answers"] if r["species_group"]==crop and r["question"]==question]
                if stage=="vegetative":
                    counts["setting vectors"]+=verify_grouped_descriptor([tables[i] for i in ids],recs,label)
                else:
                    counts["setting vectors"]+=verify_descriptor_table(*tables[ids[0]],recs)
                path=tmp/f"table-{ids[0]}-{question.replace('_','-')}.png"
                original=source_matrix(h,crop,label)
                counts["bed responses"]+=matrix_image(original,recs,path,node,sharp,colour)
                proof.ref("Figure"," presents the recorded bed responses.")
                caption=("The three tiles in each setting follow Block 1, Block 2 and Block 3, from left to right. "
                         "A border marks a mix of responses among the three beds.")
                if colour and any(len(r["selected"])>1 and isinstance(r["selected"],list) for r in recs):
                    caption+=" Split swatches identify choices recorded together on one bed."
                proof.figure(path,f"{label} by entry, setting and bed for {public(crop)}.",caption+(" "+note if note else ""))
            assert counts["setting vectors"]*3==counts["bed responses"]
            print(stage,dict(counts))
        candidate=tmp/FIELD_MATRICES.name
        proof.doc.save(candidate)
        print(FIELD_MATRICES,proof.verify_saved(candidate))
        figures.mkdir(parents=True,exist_ok=True)
        for path in tmp.glob("table-*.png"):
            copyfile(path,figures/path.name)
        candidate.replace(FIELD_MATRICES)


def build_seed_descriptors(node,sharp):
    assert sha256(HTML.read_bytes()).hexdigest()==HTML_SHA
    word_sha=sha256(WORD.read_bytes()).hexdigest()
    h=html.parse(str(HTML),parser=html.HTMLParser(encoding="utf-8"))
    tables=captioned_tables(Document(WORD))
    ev=json.loads((OUT/"seed-evidence.json").read_text(encoding="utf-8"))
    verify_seed(ev)
    proof=FruitProof("Seed and flesh descriptors","seedRefined")
    proof.para("Seed and flesh descriptors","Title")
    counts=Counter()
    figs=OUT/"print-proof/seed-descriptors-refinement-qa/figures"
    with TemporaryDirectory(dir=OUT) as scratch:
        tmp=Path(scratch)
        for crop,rows in groupby(SEED_MATRICES,key=lambda r:r[1]):
            proof.heading(crop,2,new=False)
            prose=DESCRIPTOR_READ[crop]
            if crop=="Cowpea":
                prose=prose.split(" For eye colour,")[0]
            proof.para(prose)
            if crop=="Pumpkin":
                title,table=tables[157]
                proof.ref("Table"," gives the two responses shared by all pumpkin beds.")
                entries=[[c.text for c in r.cells] for r in table.rows]
                proof.table(title.split("  ")[1],entries[0],entries[1:],[77,58,39],title.split("  ")[2])
            for n,_,question,label,colour,note in rows:
                records=[r for r in ev["answers"] if r["species_group"]==crop and r["question"]==question]
                counts["settings"]+=verify_descriptor_table(*tables[n],records)
                figure=source_matrix(h,crop,label)
                image=tmp/f"table-{n}-replacement.png"
                counts["beds"]+=matrix_image(figure,records,image,node,sharp,colour,eye=question=="eye_color")
                display="Seed eye colour" if question=="eye_color" else label
                proof.ref("Figure",f" shows {display.lower()} for every bed.")
                proof.figure(image,f"{display} by entry, setting and bed for {crop}.",
                             "The three tiles in each setting follow Block 1, Block 2 and Block 3, from left to right. A border marks a mix of responses among the three beds."
                             +(" "+note if note else ""))
        assert counts=={"settings":216,"beds":648},counts
        candidate=tmp/SEED_PROOF.name
        proof.doc.save(candidate)
        print(SEED_PROOF,proof.verify_saved(candidate))
        assert sha256(WORD.read_bytes()).hexdigest()==word_sha
        figs.mkdir(parents=True,exist_ok=True)
        for figure in tmp.glob("table-*-replacement.png"):
            copyfile(figure,figs/figure.name)
        candidate.replace(SEED_PROOF)
    print(dict(counts))


def table_cells(table):
    return [[c.text for c in row.cells] for row in table.rows]


def profile_table_groups(doc):
    groups=[]
    current=[]
    for n,(caption,table) in captioned_tables(doc).items():
        if n<192:
            continue
        match=re.match(r"Table \d+  (.*?) \((\d+) of (\d+)\)( for .*?)  (.*)$",caption)
        if not match:
            assert not current,n
            continue
        stem,part,total,entry,note=match.groups()
        part,total=int(part),int(total)
        assert part==len(current)+1
        title=stem+entry
        if current:
            assert title==current[0][1] and n==current[-1][0]+1
        current.append((n,title,note,table))
        if part==total:
            groups.append(current)
            current=[]
    assert not current
    assert len(groups)==21 and sum(map(len,groups))==52
    return groups


def merge_profile_tables(doc):
    """Join compatible continuations while retaining field-level and bed-level rows."""
    remapped={}
    for group in profile_table_groups(doc):
        _,title,note,first=group[0]
        caption=Paragraph(first._tbl.getprevious(),doc._body)
        target=caption._p.xpath("./w:bookmarkStart/@w:name")[0]
        caption_title=next(r for r in caption.runs if r.bold and r.text.startswith("  "))
        caption_title.text="  "+title
        reference=Paragraph(caption._p.getprevious(),doc._body)
        for run in reference.runs:
            if re.search(r" \(1 of \d+\)",run.text):
                run.text=re.sub(r" \(1 of \d+\)","",run.text)
        original=table_cells(first)
        notes=list(dict.fromkeys(g[2] for g in group if g[2]!=note))
        for additional in notes:
            assert additional.endswith(note) or note.endswith(additional),(title,note,additional)
            if len(additional)>len(note):
                next(r for r in caption.runs if r.text=="  "+note).text="  "+additional
                note=additional
        previous=first._tbl
        for _,_,_,other in group[1:]:
            values=table_cells(other)
            assert values[0]==original[0],title
            assert not set(r[0] for r in original[1:]) & set(r[0] for r in values[1:]),title
            other_caption=other._tbl.getprevious()
            other_ref=other_caption.getprevious()
            bookmark=other_caption.xpath("./w:bookmarkStart/@w:name")[0]
            assert other_ref.xpath(".//w:instrText/text()")==[f"REF {bookmark} \\h"]
            remapped[bookmark]=target
            # Preserve any unique sampling prose between table parts.
            node=previous.getnext()
            while node is not other_ref:
                following=node.getnext()
                assert node.tag==qn("w:p") and not node.xpath(".//w:instrText|.//w:drawing|.//w:bookmarkStart")
                reference._p.addprevious(node)
                node=following
            original.extend(values[1:])
            for tr in other._tbl.tr_lst[1:]:
                first._tbl.append(deepcopy(tr))
            # The old table remains the traversal boundary until the next iteration.
            if previous is not first._tbl:
                previous.getparent().remove(previous)
            previous=other._tbl
            for redundant in (other_ref,other_caption):
                redundant.getparent().remove(redundant)
        previous.getparent().remove(previous)
        assert table_cells(first)==original
        assert first._tbl.tr_lst[0].xpath("./w:trPr/w:tblHeader")
        for row in first._tbl.tr_lst:
            for p in row.xpath("./w:tc/w:p"):
                Paragraph(p,doc._body).paragraph_format.keep_with_next=False
    assert len(remapped)==31
    return remapped


def release_profile_breaks(doc):
    profiles=[p for p in doc.paragraphs if p.style.name=="Heading 3" and re.match(r"4\.\d+\.\d+ ",p.text)]
    assert len(profiles)==39
    for profile in profiles:
        profile.paragraph_format.page_break_before=False
        profile.paragraph_format.keep_with_next=True


PROFILE_LABELS={
    "Seed shattering":"Seed shattering score",
    "Pods shattering":"Pod shattering",
    "Fruit set":"Fruit set score",
    "Flesh flavor":"Recorded flesh flavour",
    "Flesh moisture":"Recorded flesh moisture",
    "Flesh texture":"Recorded flesh texture",
    "Fruit rib shape":"Fruit rib shape in cross-section",
    "Fruit flavor":"Recorded fruit flavour",
    "Recorded fruit length-to-breadth ratio":"Scored fruit length relative to breadth",
}
PROFILE_CHOICE_CHANGES={
    ("Amaranth","Inflorescence stalk colour"):"Purple first became available for stalk colour in Season 2.",
    ("Ethiopian kales","Inflorescence stalk colour"):"Light-green first became available for stalk colour in Season 2.",
    ("African nightshade","Fruit colour at physiological ripeness"):"Purple and Purple-Green first became available for fruit colour at physiological ripeness in Season 2.",
    ("Cowpea","Cowpea seed eye colour"):"Cream-white first became available for seed eye colour in Season 2.",
    ("Crotalaria","Seed colour"):"Cream first became available for seed colour in Season 2 and remained unselected.",
    ("Jute mallow","Seed colour"):"Black and Dark brown first became available for seed colour in Season 2 and remained unselected.",
}


def original_matrices(h):
    result={}
    for figure in h.xpath('//figure[@class="descriptor-figure"]'):
        title=figure.xpath("./figcaption/b/text()")[0].split(" · ")
        if not figure.xpath(".//g/title"):
            continue
        crop,label=title[-2],title[-1].split(" by entry")[0]
        choices={}
        for span in figure.xpath('./div[contains(@class,"descriptor-legend")]//span[b]'):
            chip=span.find("b")
            state=chip.tail.strip()
            palette=[k for k,_ in groupby(re.findall(r"#[0-9a-fA-F]{6}",chip.get("style","")))]
            colour="colour-chip" in chip.get("class","")
            code="" if colour else chip.text
            if label=="Cowpea seed eye colour":
                palette=["#f5ebd2" if state=="Cream-white" else "#ffffff"]
                code="" if state=="Cream-white" else "−"
            assert state not in choices and palette
            choices[state]=(code,palette)
        by_entry={}
        for tile in figure.xpath(".//g/title"):
            entry,season,site,bed,state=tile.text.split(" · ",4)
            entry={"Red stem JM":"Red stem","Red stem SP":"Red stem"}.get(entry,entry)
            by_entry.setdefault(entry,{})[(int(season[-1]),site,int(bed[-1]))]=state
            assert state in choices
        assert (crop,label) not in result
        result[crop,label]=(choices,by_entry)
    return result


def profile_diagram(rows):
    width,start,setting_width=1500,12,246
    body,small,bold=font(29),font(28),font(30,True)
    rows_drawn=[]
    y=77
    for label,choices,states in rows:
        legend=[]
        xx,yy=28+round(bold.getlength(label)),y+8
        for state in choices:
            if state not in states:
                continue
            lines=[state]
            if small.getlength(state)>width-100:
                lines=[""]
                for word in state.split():
                    candidate=(lines[-1]+" "+word).strip()
                    if small.getlength(candidate)>width-100 and lines[-1]:
                        lines.append(word)
                    else:
                        lines[-1]=candidate
            item_width=42+round(max(map(small.getlength,lines)))+19
            if xx+item_width>width-15 and xx>10:
                xx,yy=10,yy+32
            assert xx+item_width<=width,(label,state)
            legend.append((xx,yy,state,lines))
            xx+=item_width
            if len(lines)>1:
                xx,yy=10,yy+29*len(lines)+4
        bottom=yy+72
        rows_drawn.append((label,choices,states,legend,y,bottom))
        y=bottom
    pic=Image.new("RGB",(width,y+8),"white")
    draw=ImageDraw.Draw(pic)
    for i in range(6):
        x=start+setting_width*i
        if not i%2:
            draw.text((x+setting_width,12),f"Season {i//2+1}",font=bold,fill=INK,anchor="mt")
        draw.text((x+setting_width//2,49),SITES[i%2],font=small,fill=INK,anchor="mt")
    alt=[]
    for k,(label,choices,states,legend,top,bottom) in enumerate(rows_drawn):
        if not k%2:
            draw.rectangle((0,top,width,bottom-1),fill="#eef4ef")
        assert bold.getlength(label)<width-20
        draw.text((10,top+3),label,font=bold,fill=INK)
        for x,y,state,lines in legend:
            profile_tile(draw,x,y,32,22,state,choices)
            for j,line in enumerate(lines):
                draw.text((x+40,y+11+29*j),line,font=small,fill=INK,anchor="lm")
        alt.append(label)
        for i in range(6):
            first=start+i*setting_width+55
            mid=bottom-25
            selected=states[i*3:i*3+3]
            if len(set(selected))>1:
                draw.rounded_rectangle((first-4,mid-18,first+127,mid+19),radius=6,
                                       outline="#aa6838",width=2)
            for j,state in enumerate(selected):
                profile_tile(draw,first+j*44,mid-14,37,28,state,choices)
            alt.append(f"Season {i//2+1}, {SITES[i%2]}: "+", ".join(selected))
    stream=BytesIO()
    pic.save(stream,format="PNG")
    stream.seek(0)
    return stream,". ".join(alt)+"."


def profile_tile(draw,x,y,w,h,state,choices):
    code,palette=choices[state]
    swatch(draw,(x,y,w,h),palette)
    if code:
        draw.text((x+w/2,y+h/2),code,font=font(20,True),anchor="mm",
                  fill="#50645c" if state=="Eye absent" else "white")
    if state=="Shiny black":
        draw.line((x+w*.25,y+h*.7,x+w*.7,y+h*.25),fill="#a3aeb4",width=4)


def replace_profile_descriptors(doc,h):
    original=original_matrices(h)
    crops={}
    crop=None
    for p in doc.paragraphs:
        if p.style.name=="Heading 2" and re.match(r"4\.\d+ ",p.text):
            crop=p.text.split(" ",1)[1]
        if p.style.name=="Caption":
            match=re.match(r"Table (\d+) +Recorded .*?descriptor states for (.+?)  ",p.text)
            if match and int(match[1])>=192:
                crops[int(match[1])]=(crop,match[2])
    tables=captioned_tables(doc)
    assert len(crops)==156 and len(set(crops.values()))==39
    count=0
    for n,(crop,entry) in crops.items():
        _,table=tables[n]
        plot_rows=[]
        for row in table.rows[1:]:
            trait=row.cells[0].text
            label=PROFILE_LABELS.get(trait,trait)
            choices,entries=original[crop,label]
            states=[]
            for i,cell in enumerate(row.cells[1:]):
                bed_states=[entries[entry][i//2+1,SITES[i%2],j] for j in (1,2,3)]
                stated={state.strip():int(k) for state,k in
                        re.findall(r"([^\n]+?)\s*\((\d+)\)(?=\s*(?:\n|$))",cell.text)}
                assert Counter(bed_states)==stated,(crop,entry,trait,i)
                states.extend(bed_states)
                count+=1
            plot_rows.append((label,choices,states))
        image,alt=profile_diagram(plot_rows)
        caption=Paragraph(table._tbl.getprevious(),doc._body)
        caption.runs[0].text="Figure "
        code=next(x for x in caption._p.xpath("./w:r/w:instrText") if x.text.strip().startswith("SEQ Table"))
        code.text=code.text.replace("SEQ Table","SEQ Figure",1)
        note=next(r for r in caption.runs if r.text.startswith("  Counts in parentheses"))
        changes=[PROFILE_CHOICE_CHANGES[crop,r[0]] for r in plot_rows if (crop,r[0]) in PROFILE_CHOICE_CHANGES]
        note.text=("  Tiles show Blocks 1, 2 and 3 from left to right. A border encloses mixed responses. "
                   "Split swatches identify choices recorded together on one bed."
                   +(" "+" ".join(changes) if changes else ""))
        figure=doc.add_paragraph()
        figure.paragraph_format.keep_with_next=True
        figure.paragraph_format.space_after=Pt(2)
        figure.add_run().add_picture(image,width=Mm(174))._inline.docPr.set("descr",f"{crop}, {entry}. {alt}")
        caption._p.addprevious(figure._p)
        caption.paragraph_format.keep_with_next=False
        table._tbl.getparent().remove(table._tbl)
    assert count==1854
    print("Replaced 156 profile descriptor tables with bed matrices covering all 39 entries and 1,854 settings.")


def polish_profile_flow(doc):
    start=next(p._p for p in doc.paragraphs if p.style.name=="Heading 1" and p.text.startswith("4 "))
    for node in list(start.itersiblings()):
        if node.tag==qn("w:p"):
            p=Paragraph(node,doc._body)
            if p.style.name=="Heading 1":
                break
            if re.fullmatch(r"The offered choices for .+ expanded in Seasons 2 and 3 to include .+\.",p.text):
                assert not node.xpath(".//w:commentRangeStart|.//w:commentRangeEnd|.//w:commentReference")
                node.getparent().remove(node)
                continue
            for r in p.runs:
                text=r.text.replace(" The physiological ripe-fruit colour menu gained Purple and Purple-Green in Season 2.","")
                text=text.replace("african nightshade","African nightshade").replace("ethiopian kales","Ethiopian kales")
                if text!=r.text:
                    r.text=text
        elif node.tag==qn("w:tbl"):
            assert node.tr_lst[0].xpath("./w:trPr/w:tblHeader")
            for i,row in enumerate(node.tr_lst):
                for p in row.xpath("./w:tc/w:p"):
                    Paragraph(p,doc._body).paragraph_format.keep_with_next=i==0


def build_profile_proof():
    word_sha=sha256(WORD.read_bytes()).hexdigest()
    doc=Document(WORD)
    # Use the report's current chapter, including any user formatting and wording edits.
    headings={p.text:p._p for p in doc.paragraphs if p.style.name=="Heading 1"}
    start=next(p for name,p in headings.items() if name.startswith("4 "))
    stop=next(p for name,p in headings.items() if name.startswith("5 "))
    nodes=list(doc.element.body)
    chapter=nodes[nodes.index(start):nodes.index(stop)]
    for node in nodes:
        if node not in chapter and node.tag!=qn("w:sectPr"):
            doc.element.body.remove(node)
    assert len(doc.tables)==522
    assert sum(len(t.rows)-1 for t in doc.tables)==1609
    remapped=merge_profile_tables(doc)
    release_profile_breaks(doc)
    h=html.parse(str(HTML),parser=html.HTMLParser(encoding="utf-8"))
    replace_profile_descriptors(doc,h)
    polish_profile_flow(doc)
    refresh_navigation(doc,remapped,include_lists=False)
    assert len(doc.tables)==335
    assert sum(len(t.rows)-1 for t in doc.tables)==1300
    with TemporaryDirectory(dir=OUT) as scratch:
        candidate=Path(scratch)/PROFILE_PROOF.name
        doc.save(candidate)
        saved=Document(candidate)
        assert len(saved.tables)==335 and sum(len(t.rows)-1 for t in saved.tables)==1300
        assert sha256(WORD.read_bytes()).hexdigest()==word_sha
        candidate.replace(PROFILE_PROOF)
    print("Joined 52 table parts into 21 naturally continuing tables and retained all 1,609 rows.")


RECOVERED = (
    ("design","Sites and field design","Study design and observation units.",
     "Each field block contains all 39 entries. Plants and organs are sampled within beds. In Seasons 2 and 3, individual pumpkin seeds were measured within sampled fruits."),
    ("kale-leaf-inset","Vegetative characteristics","Ethiopian kales leaf length and breadth in Season 2.",
     "The upper panels share the same axes and show ten paired measurements from each of three beds at each site. The inset enlarges the Emmaloba readings. On the shared axes the dashed line marks equal length and breadth. Each symbol marks one measured organ."),
    ("reproductive-geometry","Fruit and reproductive development","Paired reproductive dimensions across six crops.",
     "A point gives the mean length and breadth of the same sampled organs in one bed. The dashed line marks equal length and breadth in centimetres. Points above it are longer than broad. Axis ranges vary by crop. Spider plant uses the dedicated Pod block in Seasons 2 and 3. Pumpkin measurements are from the Seed section."),
    ("reproductive-mass","Fruit and reproductive development","Fruit length and maturity mass across beds.",
     "Each point pairs mean length and mean mass from the same sampled fruits in one bed. African nightshade and jute mallow measurements are from the Fruit section. Pumpkin measurements are from the Seed section. Axis ranges vary by crop."),
    ("reproductive-counts","Fruit and reproductive development","Reproductive organs counted per sampled plant or peduncle.",
     "Each dot is one bed mean and the dark tick is the median of the bed means. Nightshade contributed three plants per bed. Other series use ten plants or peduncles per bed. S1 to S3 identify seasons. The axes differ by crop and sampling unit."),
    ("architecture-pumpkin-changes","Fruit and reproductive development","Change in pumpkin vine architecture from Season 2 to Season 3.",
     "Each point represents one entry at one site. Changes use setting medians of the repeat-based bed values. Zero lines separate increases from decreases. The shaded quadrant marks shorter main vines with more laterals. Season 1 direct bed reports are shown with the three-season architecture display."),
    ("architecture-site-contrasts","Seed and seed-bearing organs","Site differences in plant height and canopy breadth.",
     "Each point represents one entry and season. The difference is the Emmaloba median of three bed means minus the Essunza median. Positive values indicate taller or broader plants at Emmaloba. The dashed lines mark zero differences and the axes are shared."),
    ("architecture-canopy","Seed and seed-bearing organs","Paired plant height and canopy breadth across beds.",
     "A point pairs the height and breadth means for one bed. The panels cover the crops with both measures. Site and season are identified in the legend."),
    ("architecture-branches","Seed and seed-bearing organs","Primary branches per plant in African nightshade.",
     "Each point is one bed mean. The dark ticks show the median of the bed means for each setting. S1 to S3 identify seasons."),
    ("seed-bearing-counts","Seed and seed-bearing organs","Seeds counted per sampled pod, silique or fruit.",
     "Each point is one bed mean. The dark tick is the median of the bed means for the row. S1 to S3 identify seasons. Each panel uses a scale appropriate to its organ."),
    ("livokoi-daily","Amaranth entry profile","Cumulative germination in the six Livokoi nursery batches.",
     "Each panel compares one batch per site in the named season. Percentages use the seeds sown in the respective batch. End markers show each batch's last recorded count. Lines stop at the end of the recorded series."),
)


def capture_original_views(h,tmp,node,sharp,device_scale=2):
    stylesheet="".join(h.xpath("//style/text()"))
    print_css=("""
html,body{margin:0;background:#fff;min-height:0}
main{width:780px;margin:0;padding:0;max-width:none}
figure{margin:0}
.arch-panels.arch-three{grid-template-columns:repeat(2,minmax(0,1fr))}
details summary{display:none}
.nursery-figure .nursery-plots{grid-template-columns:18px repeat(3,minmax(0,1fr));gap:7px}
.nursery-figure .nursery-panel{padding:8px 5px}
.nursery-figure .nursery-panel svg text{font-size:16px}
""")
    paths=[]
    for key,_,_,_ in RECOVERED:
        query='//*[@id="nursery-example"]/figure' if key=="livokoi-daily" else f'//figure[@id="{key}"]'
        figure=deepcopy(h.xpath(query)[0])
        for caption in figure.xpath("./figcaption"):
            figure.remove(caption)
        for detail in figure.xpath(".//details"):
            detail.set("open","")
        for note in figure.xpath("./p[@class='note']"):
            figure.remove(note)
        if key=="livokoi-daily":
            for svg in figure.xpath(".//svg"):
                assert svg.get("viewbox")=="0 0 250 133"
                svg.set("viewbox","-9 0 263 139")
        path=tmp/f"{key}.html"
        markup=etree.tostring(figure,encoding="unicode",method="html")
        path.write_text(f'<!doctype html><html lang="en"><meta charset="utf-8"><style>{stylesheet}{print_css}</style><main>{markup}</main></html>',
                        encoding="utf-8")
        paths.append(path)
    runner=r"""
const {chromium}=require(process.argv[1]);
const {pathToFileURL}=require('node:url');
(async () => {
 const browser=await chromium.launch({executablePath:process.argv[2],headless:true,
   args:['--disable-background-networking','--disable-component-update','--no-first-run']});
 try {
  const page=await browser.newPage({viewport:{width:800,height:1100},deviceScaleFactor:Number(process.argv[3]),offline:true});
  for(const file of process.argv.slice(4)){
   await page.goto(pathToFileURL(file).href);
   await page.evaluate(() => document.fonts.ready);
   await page.locator('main > figure').screenshot({path:file.replace(/\.html$/,'.png')});
  }
 } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
"""
    playwright=Path(sharp).parent/"playwright"
    chrome=Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
    assert playwright.is_dir() and chrome.is_file()
    subprocess.run([node,"-e",runner,str(playwright),str(chrome),str(device_scale),*map(str,paths)],check=True)


def build_original_views(node,sharp):
    assert sha256(HTML.read_bytes()).hexdigest()==HTML_SHA
    h=html.parse(str(HTML),parser=html.HTMLParser(encoding="utf-8"))
    p=FruitProof("Study design and crop comparisons","originalViews")
    p.para("Study design and crop comparisons","Title")
    with TemporaryDirectory(dir=OUT) as scratch:
        tmp=Path(scratch)
        capture_original_views(h,tmp,node,sharp)
        for section,views in groupby(RECOVERED,key=lambda v:v[1]):
            p.heading(section,2,new=False)
            for key,_,title,note in views:
                path=tmp/f"{key}.png"
                with Image.open(path) as pic:
                    assert 0.20<pic.height/pic.width<1.29,(key,pic.size)
                p.ref("Figure"," shows "+title[0].lower()+title[1:])
                p.figure(path,title,note)
        candidate=tmp/ORIGINAL_VIEWS.name
        p.doc.save(candidate)
        print(ORIGINAL_VIEWS,p.verify_saved(candidate))
        figures=OUT/"print-proof/original-views-refinement-qa/figures"
        figures.mkdir(parents=True,exist_ok=True)
        for key,_,_,_ in RECOVERED:
            copyfile(tmp/f"{key}.png",figures/f"{key}.png")
        candidate.replace(ORIGINAL_VIEWS)


def import_block(doc,source,nodes,destination):
    """Import reviewed body nodes with valid image relationships and unique IDs."""
    next_bookmark=1+max((int(x) for x in doc.element.xpath(".//w:bookmarkStart/@w:id")),default=0)
    next_drawing=1+max(map(int,doc.element.xpath(".//wp:docPr/@id")),default=0)
    bookmarks={}
    images={}
    imported=[]
    for old in nodes:
        node=deepcopy(old)
        assert not node.xpath(".//w:commentRangeStart|.//w:commentRangeEnd|.//w:commentReference")
        for item in node.xpath(".//w:bookmarkStart|.//w:bookmarkEnd"):
            key=item.get(qn("w:id"))
            if key not in bookmarks:
                bookmarks[key]=next_bookmark
                next_bookmark+=1
            item.set(qn("w:id"),str(bookmarks[key]))
        for blip in node.xpath(".//a:blip"):
            key=blip.get(qn("r:embed"))
            if key not in images:
                data=source.part.related_parts[key].blob
                images[key]=doc.part.get_or_add_image(BytesIO(data))[0]
            blip.set(qn("r:embed"),images[key])
        for item in node.xpath(".//wp:docPr"):
            item.set("id",str(next_drawing))
            next_drawing+=1
        destination.addprevious(node)
        imported.append(node)
    return imported


def replace_post_harvest(doc):
    source=Document(POST)
    begin=next(p for p in doc.paragraphs if p.style.name=="Heading 2" and p.text.startswith("3.7 "))
    end=next(p for p in doc.paragraphs if p.style.name=="Heading 2" and p.text.startswith("3.8 "))
    body=list(doc.element.body)
    for node in body[body.index(begin._p)+1:body.index(end._p)]:
        assert not node.xpath(".//w:commentRangeStart|.//w:commentRangeEnd|.//w:commentReference")
        doc.element.body.remove(node)
    elements=list(source.element.body)
    # Skip the stand-alone title and proof running label.
    nodes=elements[2:-1]
    assert nodes[0].xpath(".//w:t/text()")[0].startswith("Post-harvest records")
    imported=import_block(doc,source,nodes,end._p)
    numbered=0
    for node in imported:
        if node.tag!=qn("w:p"):
            continue
        p=Paragraph(node,doc._body)
        if p.style.name.startswith("Heading"):
            numbered+=1
            p.style=doc.styles["Heading 3"]
            p.runs[0].text=f"3.7.{numbered} {p.runs[0].text}"
        else:
            for crop,old in COLOUR_READ.items():
                if p.text==old.replace("The table preserves","The figure distinguishes"):
                    p.runs[0].text=post_colour_prose(crop)
                    break
        match=re.search(r"See Supplementary Table S(\d+) for the exact values\.$",p.text)
        if match:
            i=match[1]
            run=p.runs[-1]
            assert "See Supplementary Table" in run.text
            run.text=run.text[:run.text.index("See Supplementary Table")]+"See "
            field(p,f"REF postSuppTable{i} \\h",f"Supplementary Table S{i}")
            p.add_run(" for the exact values.")
    assert numbered==16
    supplement=Document(SUPPLEMENT)
    marker=next(p for p in doc.paragraphs if p.text=="List of figures" and p.style.name=="Front Matter")
    supplement_nodes=[n for n in supplement.element.body if n.tag!=qn("w:sectPr")]
    assert Paragraph(supplement_nodes[0],supplement._body).style.name=="Title"
    headings=import_block(doc,supplement,supplement_nodes,marker._p)
    title=Paragraph(headings[0],doc._body)
    title.style=doc.styles["Front Matter"]
    title.runs[0].text="Supplementary tables"
    title.paragraph_format.page_break_before=True
    for node in headings:
        for entry in node.xpath(".//w:fldSimple[starts-with(@w:instr,'SEQ Table ')]"):
            entry.set(qn("w:instr"),entry.get(qn("w:instr")).replace("SEQ Table ","SEQ Supplementary ",1))


def replace_seed_descriptors(doc):
    source=Document(SEED_PROOF)
    figures=[p for p in source.paragraphs if p._p.xpath("./w:fldSimple[starts-with(@w:instr,'SEQ Figure ')]")]
    assert len(figures)==len(SEED_MATRICES)
    tables=captioned_tables(doc)
    for (n,crop,question,_,_,_),fig in zip(SEED_MATRICES,figures,strict=True):
        table=tables[n][1]._tbl
        old_caption=table.getprevious()
        old_ref=old_caption.getprevious()
        assert old_ref.xpath(".//w:instrText[starts-with(text(),'REF ')]")
        if question=="flesh_color":
            legacy_key=Paragraph(old_ref.getprevious(),doc._body)
            assert legacy_key.style.name=="Caption" and "C1 White" in legacy_key.text
            legacy_key._p.getparent().remove(legacy_key._p)
        drawing=fig._p.getprevious()
        assert drawing.xpath(".//w:drawing")
        import_block(doc,source,[drawing.getprevious(),drawing,fig._p],old_ref)
        for node in (old_ref,old_caption,table):
            assert not node.xpath(".//w:commentRangeStart|.//w:commentRangeEnd|.//w:commentReference")
            node.getparent().remove(node)
    cow=next(p for p in doc.paragraphs if p.text==DESCRIPTOR_READ["Cowpea"])
    assert len(cow.runs)==1
    cow.runs[0].text=cow.text.split(" For eye colour,")[0]


def remove_exhibit(doc,table,drop_heading=False):
    caption=table._tbl.getprevious()
    reference=caption.getprevious()
    assert reference.xpath(".//w:instrText[starts-with(text(),'REF ')]")
    if drop_heading:
        prefix=Paragraph(reference.getprevious(),doc._body)
        assert prefix.style.name=="Heading 3"
        prefix._p.getparent().remove(prefix._p)
    for node in (reference,caption,table._tbl):
        assert not node.xpath(".//w:commentRangeStart|.//w:commentRangeEnd|.//w:commentReference")
        node.getparent().remove(node)


def replace_field_descriptors(doc):
    source=Document(FIELD_MATRICES)
    figures=[p for p in source.paragraphs if p._p.xpath("./w:fldSimple[starts-with(@w:instr,'SEQ Figure ')]")]
    specs=[spec for _,_,specs,_ in FIELD_SECTIONS for spec in specs]
    assert len(figures)==len(specs)
    tables=captioned_tables(doc)
    for ids,group in groupby(zip(specs,figures,strict=True),key=lambda pair:pair[0][0]):
        caption=tables[ids[0]][1]._tbl.getprevious()
        reference=caption.getprevious()
        previous=reference.getprevious()
        prefix=Paragraph(previous,doc._body) if previous.tag==qn("w:p") else None
        if prefix is not None and prefix.style.name=="Caption" and "C1 " in prefix.text:
            assert not prefix._p.xpath(".//w:instrText")
            prefix._p.getparent().remove(prefix._p)
        for _,fig in group:
            drawing=fig._p.getprevious()
            assert drawing.xpath(".//w:drawing")
            import_block(doc,source,[drawing.getprevious(),drawing,fig._p],reference)
        for i in ids:
            remove_exhibit(doc,tables[i][1],drop_heading=i==31)
    for n in (78,135,136,161):
        remove_exhibit(doc,tables[n][1],drop_heading=n!=78)


def remove_repeated_choice_sentences(doc):
    redundant=(
        " Purple was offered in Seasons 2 and 3, so the three-season counts describe the recorded responses under changing choice lists.",
        " Light-green was first offered in Season 2 and was recorded on all six beds that season.",
        " Other colours were offered in every season.",
        " The same choices were offered throughout, and the difference was concentrated in one site-season.",
        " Purple and Purple-Green became available in Season 2 and account for all 24 later responses.",
    )
    replacements={
        redundant[1]:" All six Season 2 beds recorded Light-green.",
        redundant[3]:" The difference was concentrated in one site-season.",
        redundant[4]:" Purple and Purple-Green account for all 24 later responses.",
    }
    for p in doc.paragraphs:
        if not any(x in p.text for x in redundant):
            continue
        for phrase in redundant:
            if phrase in p.text:
                run=next(r for r in p.runs if phrase in r.text)
                run.text=run.text.replace(phrase,replacements.get(phrase,""))


ORIGINAL_ANCHORS={
    "design":("table",1),
    "kale-leaf-inset":("figure",17),
    "reproductive-geometry":("heading","3.5.1 African nightshade reproductive timing"),
    "reproductive-mass":("heading","3.5.1 African nightshade reproductive timing"),
    "reproductive-counts":("heading","3.5.1 African nightshade reproductive timing"),
    "architecture-pumpkin-changes":("figure",38),
    "architecture-site-contrasts":("figure",41),
    "architecture-canopy":("figure",41),
    "architecture-branches":("heading","3.6.2.1 African nightshade plant measurements by setting"),
    "seed-bearing-counts":("table",145),
    "livokoi-daily":("table",343),
}


def import_original_views(doc):
    source=Document(ORIGINAL_VIEWS)
    figures=[p for p in source.paragraphs if p._p.xpath("./w:fldSimple[starts-with(@w:instr,'SEQ Figure ')]")]
    old_figures={int(m[1]):p._p for p in doc.paragraphs if p.style.name=="Caption"
                 and (m:=re.match(r"Figure (\d+) ",p.text))}
    tables=captioned_tables(doc)
    headings={p.text:p._p for p in doc.paragraphs if p.style.name.startswith("Heading")}
    points={}
    for key,(kind,anchor) in ORIGINAL_ANCHORS.items():
        if kind=="figure":
            points[key]=old_figures[anchor].getnext()
        elif kind=="table":
            points[key]=tables[anchor][1]._tbl.getnext()
        else:
            points[key]=headings[anchor]
    for (key,_,_,_),figure in zip(RECOVERED,figures,strict=True):
        drawing=figure._p.getprevious()
        nodes=import_block(doc,source,[drawing.getprevious(),drawing,figure._p],points[key])
        lead=Paragraph(nodes[0],doc._body)
        lead.runs[-1].text={
            "design":" shows how the nursery batches and field beds were organized.",
            "kale-leaf-inset":" compares the Season 2 leaf measurements at the two sites and enlarges the narrow readings.",
            "reproductive-geometry":" compares the paired organ dimensions across the six crops with these measurements.",
            "reproductive-mass":" relates fruit length to mass at maturity in the three crops with both measures.",
            "reproductive-counts":" distinguishes the four count series and their sampling units.",
            "architecture-pumpkin-changes":" isolates change between the two seasons that shared the repeat-based protocol.",
            "architecture-site-contrasts":" compares the site differences for crops with both height and canopy breadth.",
            "architecture-canopy":" shows the pairing of plant height and canopy breadth on individual beds.",
            "architecture-branches":" compares the two African nightshade entries across all six settings.",
            "seed-bearing-counts":" shows the spread of counts per organ across the six settings.",
            "livokoi-daily":" shows the cumulative counts for the six Livokoi batches on a common percentage scale.",
        }[key]
        if key=="architecture-pumpkin-changes":
            lead.add_run(" Eight of the ten entry and site comparisons combined shorter main vines with more laterals in Season 3. "
                         "At Emmaloba, the Cucurbita moschota accession had a 524.37 cm shorter main vine and 4.67 more laterals per plant. "
                         "The comparisons use separate seasonal beds.")


def update_descriptor_explanation(doc):
    old="The crop matrices show complete response counts within each setting."
    p=next(p for p in doc.paragraphs if p.text.startswith(old))
    assert len(p.runs)==1
    p.runs[0].text=("The matrices show the three bed responses in each setting, in block order. A border identifies settings with different responses among the three beds. "
                    "A split swatch shows options selected together on one bed. Descriptors recorded identically across a crop are summarized with their bed denominators.")


def polish_integrated_prose(doc):
    phrases={
        " The two options were available in all three seasons.":"",
        " Both colours were available in all three seasons.":"",
        " Purple and Purple-Green first appeared among the offered ripe-fruit colour choices in Season 2, so the Season 1 Mixture records belong to a different choice period.":"",
        " Later Cream-white eye colour came from a choice list that differed from Season 1.":"",
        "The tables count full response sets so the same bed contributes once to each descriptor.":
            "Each tile shows the complete response set for one bed.",
    }
    for p in doc.paragraphs:
        if p.style.name.startswith("Heading") and re.match(r"3\.[3-6]\.\d+",p.text):
            for r in p.runs:
                revised=r.text.replace(" recorded traits"," vegetative traits").replace(" recorded "," ")
                if revised!=r.text:
                    r.text=revised
        elif p.style.name=="Normal":
            for r in p.runs:
                revised=r.text
                for old,new in phrases.items():
                    revised=revised.replace(old,new)
                if revised!=r.text:
                    r.text=revised
    for p in doc.paragraphs:
        for r in p.runs:
            marker=" shows the timing of the same batches. "
            if not r.text.startswith(marker):
                continue
            following=p._p.getnext()
            if not following.xpath("./w:pPr/w:pStyle[@w:val='Caption']"):
                continue
            remainder=r.text.removeprefix(marker)
            if not remainder:
                continue
            interpretation=doc.add_paragraph(remainder,style=p.style)
            p._p.addprevious(interpretation._p)
            r.text=marker.rstrip()
            p.paragraph_format.keep_together=True
            p.paragraph_format.keep_with_next=True


def html_table(table):
    header=[n.text_content().strip() for n in table.xpath("./thead/tr/th")]
    rows=[[n.text_content().strip() for n in row] for row in table.xpath("./tbody/tr")]
    assert all(len(row)==len(header) for row in rows)
    return header,rows


def add_variance_supplement(doc,h,tmp):
    ev=json.loads((OUT/"vegetative-evidence.json").read_text(encoding="utf-8"))
    source=h.xpath('//table[@id="leaf-partition-table"]')[0]
    _,rows=html_table(source)
    values={(public(r["crop"]),r["trait"]):[f"{r[k]:.1%}" for k in ("organs","beds","settings")]
            for r in ev["partition"]}
    assert len(rows)==24
    assert {(r[0],r[1]):r[2:] for r in rows}==values
    caption=next(p for p in doc.paragraphs if p.style.name=="Caption" and p.text.startswith("Figure 11 "))
    drawing=caption._p.getprevious()
    embedding=drawing.xpath(".//a:blip/@r:embed")[0]
    plot=tmp/"dispersion-verified.png"
    dispersion_plot(plot,ev["partition"],list(ev["organs"]),list(ev["measures"]))
    with Image.open(plot) as expected, Image.open(BytesIO(doc.part.related_parts[embedding].blob)) as actual:
        assert expected.size==actual.size and expected.tobytes()==actual.tobytes()
    caption.add_run(" Exact percentages appear in ")
    field(caption,"REF varianceSuppTable1 \\h","Supplementary Table S9")
    caption.add_run(".")
    proof=SupplementProof("Leaf variation","varianceSupp")
    proof.heading("Sources of within-entry leaf variation",2,new=False)
    proof.ref("Table"," gives the exact percentages for the three parts shown in the main-text figure.")
    proof.table("Observed within-entry leaf variation by sampling level",
                ["Crop","Measure","Organs within beds","Beds within settings","Settings within entries"],
                rows,[35,36,32,34,37],
                "Percentages partition the sum of squared deviations from entry means. Shares for each crop and measure sum to 100% before rounding.")
    marker=next(p for p in doc.paragraphs if p.text=="List of figures" and p.style.name=="Front Matter")
    nodes=import_block(doc,proof.doc,list(proof.doc.element.body)[:-1],marker._p)
    for node in nodes:
        for entry in node.xpath(".//w:fldSimple[starts-with(@w:instr,'SEQ Table ')]"):
            entry.set(qn("w:instr"),entry.get(qn("w:instr")).replace("SEQ Table ","SEQ Supplementary ",1))


def all_entry_ranges(path,rows):
    w,row_h,col_w=1500,42,735
    left=rows[:19]
    right=rows[19:]
    image=Image.new("RGB",(w,156+row_h*25),"white")
    d=ImageDraw.Draw(image)
    body,small,bold=font(29),font(27),font(31,True)
    d.ellipse((12,12,31,31),fill="#237060")
    d.text((41,22),"Range across six settings",font=body,fill=INK,anchor="lm")
    d.ellipse((415,12,434,31),fill="white",outline="#237060",width=3)
    d.text((444,22),"Smallest range across five settings",font=body,fill=INK,anchor="lm")
    for side,grouped in enumerate((left,right)):
        x=side*(col_w+25)
        plot_x=x+448
        plot_w=268
        y=84
        for crop,items in groupby(grouped,key=lambda r:r[0]):
            d.text((x+6,y+20),crop,font=bold,fill=INK,anchor="lm")
            y+=row_h
            for _,entry,full,smaller,_ in items:
                if body.getlength(entry)>=432 and " GBK " in entry:
                    entry=entry[0]+". "+entry.split(" ",1)[1]
                assert body.getlength(entry)<432,entry
                d.rectangle((x,y,col_w+x,y+row_h-2),fill="#eef4ef")
                d.text((x+6,y+row_h/2),entry,font=body,fill=INK,anchor="lm")
                for tick in (0,25,50,75,100):
                    at=plot_x+tick*plot_w/100
                    d.line((at,y,at,y+row_h-2),fill="#cadbd0",width=2)
                a,b=plot_x+int(smaller)*plot_w/100,plot_x+int(full)*plot_w/100
                mid=y+row_h/2
                d.line((a,mid,b,mid),fill="#237060",width=3)
                d.ellipse((b-7,mid-7,b+7,mid+7),fill="#237060")
                r=4 if a==b else 6
                d.ellipse((a-r,mid-r,a+r,mid+r),fill="white",outline="#237060",width=2)
                y+=row_h
        for tick in (0,25,50,75,100):
            d.text((plot_x+tick*plot_w/100,y+8),str(tick),font=small,fill=MUTED,anchor="mt")
        d.text((plot_x+plot_w/2,y+41),"Range (days)",font=small,fill=INK,anchor="mm")
        assert y+60<image.height
    image.save(path)


def complete_consistency(doc,h,tmp):
    original=captioned_tables(doc)
    rows=[row for n in (188,189,190) for row in table_cells(original[n][1])[1:]]
    aliases={"Red stem JM":"Red stem","Red stem SP":"Red stem"}
    html_rows=h.xpath('//figure[@id="consistency-responsiveness"]//div[@class="flowering-range-row"]')
    by_html=Counter((aliases.get(name,name),*map(int,re.findall(r"\d+",r.xpath("./svg/@aria-label")[0])))
                    for r in html_rows for name in r.xpath("./span/text()"))
    assert by_html==Counter((r[1],int(r[2]),int(r[3])) for r in rows)
    assert len(rows)==39 and max(int(r[2]) for r in rows)<=100
    path=tmp/"flowering-ranges-all.png"
    all_entry_ranges(path,rows)
    old=next(p for p in doc.paragraphs if p.style.name=="Caption" and p.text.startswith("Figure 57 "))
    picture=old._p.getprevious()
    assert picture.xpath(".//w:drawing")
    added=doc.add_paragraph()
    added.paragraph_format.keep_with_next=True
    added.add_run().add_picture(str(path),width=Mm(174))._inline.docPr.set("descr","First-flowering ranges for all 39 entries.")
    picture.addprevious(added._p)
    picture.getparent().remove(picture)
    next(r for r in old.runs if r.bold and r.text.startswith("  ")).text="  Observed first-flowering ranges for all 39 entries."
    lead=Paragraph(added._p.getprevious(),doc._body)
    for r in lead.runs:
        if r.text.startswith(" shows"):
            r.text=" compares the six-setting range with the smallest five-setting range for every entry."
    _,summary=html_table(h.xpath('//*[@id="consistency-descriptors"]//table')[0])
    assert len(summary)==8
    assert sum(int(r[1]) for r in summary)==65 and sum(int(r[6]) for r in summary)==6
    assert all(sum(map(int,r[2:6]))==int(r[1]) for r in summary)
    proof=FruitProof("Descriptor response patterns","patternRefined")
    proof.para("Across the eight crops, 65 descriptor questions had the same available choices in every season. Their response patterns distinguish traits shared across a crop from those that varied among entries, settings or beds. Six questions with revised choice lists are counted separately.")
    proof.ref("Table"," summarizes those patterns by crop.")
    proof.table("Variation in comparable descriptor responses by crop",
                ["Crop","Comparable questions","One response throughout","Only entries differ","Settings differ","Beds differ within a setting","Choice list changed"],
                summary,[30,23,25,23,21,28,24],
                "Each comparable question contributes to one response pattern. The setting category requires agreement among the three beds of each entry within every setting.")
    existing=original[191][1]._tbl
    import_block(doc,proof.doc,list(proof.doc.element.body)[:-1],existing.getnext())


MAIN_TABLE_GROUPS=((100,101),(117,118),(119,120),(124,125),(139,140),
                   (142,143),(149,150),(152,153),(188,189,190))
EVENT_DATE_EXHIBITS=(
    ("African Nightshade",91,31),("Cowpea",98,32),("Crotalaria",105,33),
    ("Ethiopian kales",111,35),("Jute mallow",116,36),("Pumpkin",123,37),
    ("Spider plant",130,39),
)
FLOWERING_EXHIBITS=(
    ("African Nightshade",61,21),("Amaranth",63,22),("Cowpea",67,24),("Crotalaria",69,25),
    ("Ethiopian kales",71,26),("Jute mallow",73,27),("Pumpkin",75,28),("Spider plant",77,29),
)
REPRODUCTIVE_INTERVAL_EXHIBITS=tuple((crop,table+1,fig) for crop,table,fig in EVENT_DATE_EXHIBITS)


def figures_by_original_number(doc):
    return {int(m[1]):p for p in doc.paragraphs if p.style.name=="Caption"
            and (m:=re.match(r"Figure (\d+) ",p.text))}


def move_table_to_supplement(doc,table,marker,remove_heading=True):
    title=Paragraph(table.getprevious(),doc._body)
    ref=title._p.getprevious()
    heading=Paragraph(ref.getprevious(),doc._body)
    if remove_heading:
        assert heading.style.name in {"Heading 3","Heading 4"}
        heading._p.getparent().remove(heading._p)
    bookmark=title._p.xpath("./w:bookmarkStart/@w:name")[0]
    title.runs[0].text="Supplementary Table S"
    sequence=next(x for x in title._p.xpath("./w:r/w:instrText") if x.text.strip().startswith("SEQ Table"))
    sequence.text=sequence.text.replace("SEQ Table","SEQ Supplementary",1)
    for node in (ref,title._p,table):
        assert not node.xpath(".//w:commentRangeStart|.//w:commentRangeEnd|.//w:commentReference")
        marker.addprevious(node)
    for i,row in enumerate(table.tr_lst):
        for p in row.xpath("./w:tc/w:p"):
            Paragraph(p,doc._body).paragraph_format.keep_with_next=i==0
    return bookmark


def interval_panel(path,rows,extreme=False):
    """Draw same-bed interval medians and observed ranges on metric-specific scales."""
    w,step,left,panel=1700,38,485,395
    specs=list((k,list(v)) for k,v in groupby(rows,key=lambda r:r[0]))
    im=Image.new("RGB",(w,142+step*len(rows)+84*len(specs)),"white")
    draw=ImageDraw.Draw(im)
    label,small,bold=font(30),font(29),font(33,True)
    draw.text((10,10),"Same-bed intervals (days)",font=bold,fill=INK)
    draw.ellipse((10,54,27,71),fill=COLS[0])
    draw.text((36,62),"Emmaloba",font=label,fill=INK,anchor="lm")
    draw.rectangle((200,54,217,71),outline=COLS[1],width=3)
    draw.text((226,62),"Essunza",font=label,fill=INK,anchor="lm")
    for s in range(3):
        draw.text((left+s*panel+(panel-79)//2,95),f"Season {s+1}",font=bold,fill=INK,anchor="mm")
    offset=127
    for metric,series in specs:
        draw.text((10,offset),metric,font=bold,fill=INK)
        offset+=42
        edges=[v for _,_,points in series for p in points if p for v in p]
        low_val,high_val=min(edges),max(v for v in edges if not (extreme and v>=380))
        spread=high_val-low_val
        tick=next(x for x in (1,2,5,10,20,25,50,100) if x>=max(1,spread/3))
        low=math.floor(min(0,low_val)/tick)*tick
        high=max(low+tick,math.ceil(high_val/tick)*tick)
        ticks=list(range(low,high+1,tick))
        if len(ticks)>6:
            ticks=ticks[::2]
        for j,(_,entry,points) in enumerate(series):
            y=offset+j*step
            if not j%2:
                draw.rectangle((0,y,w,y+step-1),fill="#eef4ef")
            if label.getlength(entry)>left-23 and " GBK " in entry:
                entry=entry[0]+". "+entry.split(" ",1)[1]
            assert label.getlength(entry)<left-16,entry
            draw.text((10,y+step/2),entry,font=label,fill=INK,anchor="lm")
            for i,p in enumerate(points):
                x0=left+(i//2)*panel
                x=lambda value:x0+(value-low)*(panel-79)/(high-low)
                if not i%2:
                    for t in ticks:
                        draw.line((x(t),y,x(t),y+step),fill="#d4e1d7",width=2)
                if p is None:
                    if not i%2:
                        draw.text((x0+(panel-79)/2,y+step/2),"Not asked",font=small,fill=MUTED,anchor="mm")
                    continue
                centre,minimum,maximum=p
                assert low<=minimum<=centre<=maximum
                k=i%2
                mid=y+11+16*k
                a,b,c=[x(min(v,high)) for v in (minimum,centre,maximum)]
                color=COLS[k]
                draw.line((a,mid,c,mid),fill=color,width=3)
                draw.line((a,mid-4,a,mid+4),fill=color,width=2)
                if maximum>high:
                    draw.polygon([(c,mid-5),(c+7,mid),(c,mid+5)],fill=color)
                    draw.text((c+11,mid),str(maximum),font=small,fill=color,anchor="lm")
                else:
                    draw.line((c,mid-4,c,mid+4),fill=color,width=2)
                box=(b-5,mid-5,b+5,mid+5)
                if not k:
                    draw.ellipse(box,fill=color)
                else:
                    draw.rectangle(box,fill="white",outline=color,width=2)
            if j+1==len(series):
                for s in range(3):
                    x0=left+s*panel
                    for t in ticks:
                        x=x0+(t-low)*(panel-79)/(high-low)
                        draw.text((x,y+step+8),str(t),font=small,fill=MUTED,anchor="mt")
        offset+=len(series)*step+42
    im.save(path)


def add_interval_panel(doc,caption,panel_path,crop,number):
    picture=caption._p.getprevious()
    rid=picture.xpath(".//a:blip/@r:embed")[0]
    with Image.open(BytesIO(doc.part.related_parts[rid].blob)) as base,Image.open(panel_path) as panel:
        top=base.convert("RGB")
        if top.width!=panel.width:
            top=top.resize((panel.width,round(top.height*panel.width/top.width)),Image.Resampling.LANCZOS)
        canvas=Image.new("RGB",(panel.width,top.height+panel.height+14),"white")
        canvas.paste(top,(0,0))
        canvas.paste(panel,(0,top.height+14))
        if canvas.height/canvas.width>1.18:
            proof=FruitProof("Paired development intervals",f"paired{number}")
            proof.ref("Figure"," shows the elapsed days between developmental events on the same beds.")
            proof.figure(panel_path,f"Paired developmental intervals for {public(crop)}.",
                         "Points mark the three-bed medians and capped lines span the observed minimum and maximum for each site and season.")
            imported=import_block(doc,proof.doc,list(proof.doc.element.body)[:-1],caption._p.getnext())
            return Paragraph(imported[-1],doc._body),False
        stream=BytesIO()
        canvas.save(stream,format="PNG")
        stream.seek(0)
    new=doc.add_paragraph()
    new.paragraph_format.keep_with_next=True
    new.paragraph_format.space_after=Pt(2)
    new.add_run().add_picture(stream,width=Mm(174))._inline.docPr.set("descr",caption.text+" Same-bed intervals below.")
    picture.addprevious(new._p)
    picture.getparent().remove(picture)
    return caption,True


def move_interval_exhibits(doc,tmp):
    flower=json.loads((OUT/"inflorescence-evidence.json").read_text(encoding="utf-8"))
    fruit=json.loads((OUT/"fruit-evidence.json").read_text(encoding="utf-8"))
    tables=captioned_tables(doc)
    figures=figures_by_original_number(doc)
    marker=next(p._p for p in doc.paragraphs if p.text=="List of figures" and p.style.name=="Front Matter")
    totals=Counter()
    for kind,specs in (("flower",FLOWERING_EXHIBITS),("fruit",REPRODUCTIVE_INTERVAL_EXHIBITS)):
        for crop,n,number in specs:
            dataset=flower["settings"] if kind=="flower" else fruit["event_settings"]
            data=[r for r in dataset if r["species_group"]==crop and (kind=="flower" or r["metric"] in FRUIT_PAIRS)]
            names=sorted({r["entry_name"] for r in data})
            intervals=[]
            exact=[]
            if kind=="flower":
                key="first_to_50_flowering_days"
                metrics=[("date_first_flower_das","First"),("date_50_flowering_das","50%"),(key,"Gap")]
                lookup=index(data,["entry_name","season","location"])
            else:
                lookup=index(data,["entry_name","season","location","metric"])
                metrics=[(k,pair[2].replace("First flower","First female flower") if crop=="Pumpkin" else pair[2])
                         for k,pair in FRUIT_PAIRS.items() if any(r["metric"]==k for r in data)]
            for name in names:
                for i,(key,label) in enumerate(metrics):
                    cells=[]
                    for s in (1,2,3):
                        for site in SITES:
                            if kind=="flower":
                                r=lookup[name,s,site]
                                v=tuple(r[key+"_"+v] for v in ("median","min","max")) if r[key+"_n"] else None
                            else:
                                r=lookup.get((name,s,site,key))
                                v=(r["centre"],r["low"],r["high"]) if r else None
                            cells.append(v)
                    exact.append([public(name) if i==0 else "",label,*[
                        f"{a[0]}[{a[1]}–{a[2]}]" if a else "Not asked" for a in cells]])
                    if kind=="fruit" or label=="Gap":
                        intervals.append((label if kind=="fruit" else "First to 50% flowering",public(name),cells))
                        totals[kind]+=sum(x is not None for x in cells)
                        totals["not asked"]+=cells.count(None)
            assert exact==table_cells(tables[n][1])[1:],(kind,crop)
            # Figure families retain the accepted event-date image and add actual paired intervals below it.
            order={label:i for i,label in enumerate(dict.fromkeys(r[0] for r in intervals))}
            intervals.sort(key=lambda r:order[r[0]])
            path=tmp/f"paired-intervals-{n}.png"
            interval_panel(path,intervals,extreme=crop=="Cowpea" and kind=="fruit")
            fig,combined=add_interval_panel(doc,figures[number],path,crop,n)
            if combined:
                title=next(r for r in fig.runs if r.bold and r.text.startswith("  "))
                display=title.text.removesuffix(".")
                prefix,crop_name=display.rsplit(" for ",1)
                title.text=f"{prefix} and paired intervals for {crop_name}."
            note=fig.add_run(" The lower panels give the median and observed range of intervals calculated within the same beds. " if combined else " ")
            if crop=="Pumpkin":
                note.text+="Not asked marks the Season 1 interval that requires a 50% flowering date. "
            if crop=="Cowpea" and kind=="fruit":
                note.text+="Arrows label the 380- and 404-day endpoints beyond the plotted scale. "
            if kind=="fruit" and crop in {"African Nightshade","Pumpkin"}:
                note.text+="Negative maturity-to-harvest intervals mark harvest before colour-change maturity. "
            bookmark=move_table_to_supplement(doc,tables[n][1]._tbl,marker)
            note.text+="Exact values appear in "
            field(fig,f"REF {bookmark} \\h","Supplementary Table S")
            fig.add_run(".")
    assert totals["flower"]==224
    print("Verified paired intervals",dict(totals))


SITE_TRAITS=(
    ("Nursery germination","percentage points",("Germination by last recorded count (%)",)),
    ("First flowering","days",("First flower emergence (days after sowing)","First female flower emergence (days after sowing)")),
    ("Leaf or leaflet length","cm",("Sampled leaf or leaflet length (cm)",)),
    ("Mass of 1,000 seeds","g",("Mass of 1,000 seeds (g)",)),
)
FLOWER_SITE_EXHIBITS=(
    ("African nightshade",60,183),("Amaranth",62,184),("Cowpea",66,185),
    ("Crotalaria",68,185),("Ethiopian kales",70,185),("Jute mallow",72,186),
    ("Pumpkin",74,186),("Spider plant",76,187),
)


def named_site_panel(path,rows,index_,trait):
    w,h,row_h=1500,1225,42
    image=Image.new("RGB",(w,h),"white")
    draw=ImageDraw.Draw(image)
    body,small,bold=font(29),font(27),font(31,True)
    label,unit,keys=trait
    season_colors=("#237060","#9a5426","#675388")
    for i,color in enumerate(season_colors):
        x=12+207*i
        site_season_mark(draw,x+8,22,i,color,9)
        draw.text((x+29,22),f"Season {i+1}",font=body,fill=INK,anchor="lm")
    draw.text((1488,22),f"Emmaloba minus Essunza ({unit})",font=bold,fill=INK,anchor="rm")
    mx=max(abs(v) for key,v in index_.items() if key[2] in keys)
    step=next(t for t in (2,3,5,10,15,20,30,50) if 4*t>=mx)
    max_axis=math.ceil(mx/step)*step
    ticks=[-max_axis,-max_axis/2,0,max_axis/2,max_axis]
    for side,block in enumerate((rows[:19],rows[19:])):
        x=side*760
        centre=x+572
        scale=lambda v:centre+v*143/max_axis
        y=78
        for crop,entries in groupby(block,key=lambda r:r[0]):
            draw.text((x+6,y+20),crop,font=bold,fill=INK,anchor="lm")
            y+=row_h
            key=keys[-1] if crop=="Pumpkin" else keys[0]
            for _,entry,*_ in entries:
                name=entry
                if body.getlength(name)>411 and " GBK " in name:
                    name=name[0]+". "+name.split(" ",1)[1]
                assert body.getlength(name)<418,name
                draw.rectangle((x,y,x+735,y+row_h-2),fill="#eef4ef")
                draw.text((x+6,y+row_h/2),name,font=body,fill=INK,anchor="lm")
                for t in ticks:
                    at=scale(t)
                    draw.line((at,y,at,y+row_h),fill="#829b90" if t==0 else "#d0ddd4",width=3 if t==0 else 1)
                for i,colour in enumerate(season_colors):
                    v=index_[crop,entry,key,i+1]
                    site_season_mark(draw,scale(v),y+10+i*11,i,colour,6)
                y+=row_h
        for t in ticks:
            draw.text((scale(t),y+9),f"{t:g}",font=small,fill=MUTED,anchor="mt")
        assert y+50<h
    image.save(path)


def site_season_mark(draw,x,y,season,colour,r):
    if season==0:
        draw.ellipse((x-r,y-r,x+r,y+r),fill=colour)
    elif season==1:
        draw.rectangle((x-r,y-r,x+r,y+r),fill=colour)
    else:
        draw.polygon([(x,y-r-2),(x-r-1,y+r),(x+r+1,y+r)],fill=colour)


def complete_site_contrasts(doc,tmp):
    tables=captioned_tables(doc)
    nums=(183,184,185,186,187)
    rows=[]
    crop=""
    for n in nums:
        for row in table_cells(tables[n][1])[1:]:
            crop=row[0] or crop
            rows.append([crop,*row[1:]])
    assert len(rows)==39
    ev=json.loads((OUT/"synthesis-evidence.json").read_text(encoding="utf-8"))
    values={(public(r["species_group"]),public(r["entry_name"]),r["trait"],r["season"]):r["difference"] for r in ev["site_contrasts"]}
    assert len(values)==468
    for crop,entry,*cells in rows:
        for (_,_,keys),cell in zip(SITE_TRAITS,cells,strict=True):
            key=keys[-1] if crop=="Pumpkin" else keys[0]
            assert len(cell.splitlines())==3
            for s,shown in enumerate(cell.splitlines(),1):
                assert abs(values[crop,entry,key,s]-float(shown))<=0.0051,(crop,entry,key,s)
    marker=next(p._p for p in doc.paragraphs if p.text=="List of figures" and p.style.name=="Front Matter")
    bookmarks=[move_table_to_supplement(doc,tables[n][1]._tbl,marker) for n in nums]
    remapped={}
    checked=0
    for crop,n,full_table in FLOWER_SITE_EXHIBITS:
        key=SITE_TRAITS[1][2][-1 if crop=="Pumpkin" else 0]
        table=tables[n][1]
        for entry,*season_values in table_cells(table)[1:]:
            for s,observed in enumerate(season_values,1):
                assert values[crop,entry,key,s]==int(observed),(crop,entry,s)
                checked+=1
        old_caption=table._tbl.getprevious()
        old_ref=old_caption.getprevious()
        bookmark=old_caption.xpath("./w:bookmarkStart/@w:name")[0]
        target=bookmarks[nums.index(full_table)]
        remapped[bookmark]=target
        lead=doc.add_paragraph()
        lead.paragraph_format.keep_with_next=False
        field(lead,f"REF {target} \\h","Supplementary Table S")
        lead.add_run(" gives the exact signed first-flowering differences between the sites.")
        old_ref.addprevious(lead._p)
        remove_exhibit(doc,table)
    assert checked==117
    current=figures_by_original_number(doc)[56]
    old_image=current._p.getprevious()
    following=current._p.getnext()
    for i,trait in enumerate(SITE_TRAITS):
        path=tmp/f"named-site-{i}.png"
        named_site_panel(path,rows,values,trait)
        label,unit,_=trait
        caption=f"Emmaloba minus Essunza for {label.lower()} in all 39 entries."
        note=("Each symbol compares the two sites for one entry and season. The vertical zero line marks equal values. "
              f"Axis values are in {unit}. A negative value means a lower value at Emmaloba.")
        if i==1:
            note+=" For pumpkin the event is first female flowering. Negative values indicate earlier flowering at Emmaloba."
        proof=FruitProof(label,f"siteOutcome{i}")
        proof.ref("Figure",f" identifies the direction and size of the {label.lower()} contrast for each entry.")
        proof.figure(path,caption,note)
        p=proof.doc.paragraphs[-1]
        p.add_run(" Exact values by crop appear in ")
        field(p,f"REF {bookmarks[0]} \\h","Supplementary Table S32")
        p.add_run(" through ")
        field(p,f"REF {bookmarks[-1]} \\h","Supplementary Table S36")
        p.add_run(".")
        import_block(doc,proof.doc,list(proof.doc.element.body)[:-1],following)
    lead=old_image.getprevious()
    assert lead.xpath(".//w:instrText[starts-with(text(),'REF ')]")
    for node in (lead,old_image,current._p):
        assert not node.xpath(".//w:commentRangeStart|.//w:commentRangeEnd|.//w:commentReference")
        node.getparent().remove(node)
    print("Verified 468 named-entry site differences across four outcomes and three seasons.")
    remapped[current._p.xpath("./w:bookmarkStart/@w:name")[0]]="siteOutcome1Figure1"
    return remapped


def move_event_dates_to_supplement(doc,tmp):
    evidence=json.loads((OUT/"fruit-evidence.json").read_text(encoding="utf-8"))
    tables=captioned_tables(doc)
    figures={int(m[1]):p for p in doc.paragraphs if p.style.name=="Caption"
             and (m:=re.match(r"Figure (\d+) ",p.text))}
    marker=next(p._p for p in doc.paragraphs if p.text=="List of figures" and p.style.name=="Front Matter")
    total=0
    for position,(crop,n,fig) in enumerate(EVENT_DATE_EXHIBITS,10):
        dates=[r for r in evidence["event_settings"] if r["species_group"]==crop and r["metric"] in FRUIT_EVENTS]
        names=sorted({r["entry_name"] for r in dates})
        keys=[k for k in FRUIT_EVENTS if any(r["metric"]==k for r in dates)]
        lookup=index(dates,["entry_name","season","location","metric"])
        rows=table_cells(tables[n][1])[1:]
        expected=[]
        for entry in names:
            for i,k in enumerate(keys):
                label="Commercial harvest" if crop=="Pumpkin" and k=="first_harvest_date_das" else FRUIT_EVENTS[k]
                row=[public(entry) if i==0 else "",label]
                for season in (1,2,3):
                    for site in SITES:
                        r=lookup[entry,season,site,k]
                        row.append(f'{r["centre"]}[{r["low"]}–{r["high"]}]')
                expected.append(row)
        assert rows==expected
        total+=len(dates)
        caption=figures[fig]
        picture=caption._p.getprevious()
        rid=picture.xpath(".//a:blip/@r:embed")[0]
        path=tmp/f"verified-event-dates-{n}.png"
        day_chart(path,names,dates)
        with Image.open(path) as replay,Image.open(BytesIO(doc.part.related_parts[rid].blob)) as current:
            assert replay.size==current.size and replay.tobytes()==current.tobytes(),n
        names_for_legend=[
            ("50% fruiting","#176453","circle"),("Colour-change maturity","#675388","solid-diamond"),
            ("First commercial harvest" if crop=="Pumpkin" else "First harvest","#9d541f","solid-square"),
            ("Last harvest","#344c78","triangle"),
        ]
        prepend_legend(path,names_for_legend[:len(keys)])
        new=doc.add_paragraph()
        new.paragraph_format.keep_with_next=True
        new.paragraph_format.space_after=Pt(2)
        new.add_run().add_picture(str(path),width=Mm(174))._inline.docPr.set("descr",caption.text)
        picture.addprevious(new._p)
        picture.getparent().remove(picture)
        table=tables[n][1]._tbl
        title=Paragraph(table.getprevious(),doc._body)
        ref=title._p.getprevious()
        heading=Paragraph(ref.getprevious(),doc._body)
        assert heading.style.name=="Heading 4" and heading.text.endswith(" dates by setting")
        bookmark=title._p.xpath("./w:bookmarkStart/@w:name")[0]
        title.runs[0].text="Supplementary Table S"
        sequence=next(x for x in title._p.xpath("./w:r/w:instrText") if x.text.strip().startswith("SEQ Table"))
        sequence.text=sequence.text.replace("SEQ Table","SEQ Supplementary",1)
        for node in (ref,title._p,table):
            assert not node.xpath(".//w:commentRangeStart|.//w:commentRangeEnd|.//w:commentReference")
            marker.addprevious(node)
        heading._p.getparent().remove(heading._p)
        for i,row in enumerate(table.tr_lst):
            for p in row.xpath("./w:tc/w:p"):
                Paragraph(p,doc._body).paragraph_format.keep_with_next=i==0
        caption.add_run(" Exact setting values appear in ")
        field(caption,f"REF {bookmark} \\h",f"Supplementary Table S{position}")
        caption.add_run(".")
    assert total==366,total
    print("Reconciled and moved seven reproductive event-date tables with 366 exact event summaries.")


def merge_main_tables(doc):
    tables=captioned_tables(doc)
    remapped={}
    for group in MAIN_TABLE_GROUPS:
        first=tables[group[0]][1]
        caption=Paragraph(first._tbl.getprevious(),doc._body)
        target=caption._p.xpath("./w:bookmarkStart/@w:name")[0]
        values=table_cells(first)
        for n in group[1:]:
            other=tables[n][1]
            rows=table_cells(other)
            assert rows[0]==values[0] and rows[1][0],n
            note=tables[n][0].split("  ",2)[2]
            assert note==tables[group[0]][0].split("  ",2)[2],n
            preceding=other._tbl.getprevious()
            bookmark=preceding.xpath("./w:bookmarkStart/@w:name")[0]
            reference=preceding.getprevious()
            heading=Paragraph(reference.getprevious(),doc._body)
            assert heading.style.name in {"Heading 3","Heading 4"} and "continued" in heading.text.lower(),(n,heading.text)
            assert heading._p.getprevious() is first._tbl,n
            heading._p.getparent().remove(heading._p)
            for row in other._tbl.tr_lst[1:]:
                first._tbl.append(deepcopy(row))
            remapped[bookmark]=target
            values.extend(rows[1:])
            remove_exhibit(doc,other)
        if group[0]==188:
            title=next(r for r in caption.runs if r.bold and r.text.startswith("  "))
            title.text="  Six-setting and smallest five-setting first-flowering ranges for all 39 entries"
        assert table_cells(first)==values
        assert first._tbl.tr_lst[0].xpath("./w:trPr/w:tblHeader")
        for p in first._tbl.xpath("./w:tr/w:tc/w:p"):
            Paragraph(p,doc._body).paragraph_format.keep_with_next=False
    assert len(remapped)==10
    return remapped


def prepend_legend(path,items):
    with Image.open(path) as original:
        image=original.convert("RGB")
    band=58
    composed=Image.new("RGB",(image.width,image.height+band),"white")
    composed.paste(image,(0,band))
    d=ImageDraw.Draw(composed)
    x=12
    key_font=font(round(image.width/49))
    for label,color,kind in items:
        if kind=="circle":
            d.ellipse((x,15,x+19,34),fill=color)
        elif kind=="ring":
            d.ellipse((x,15,x+19,34),outline=color,width=3)
        elif kind=="square":
            d.rectangle((x,15,x+19,34),outline=color,width=3)
        elif kind=="solid-square":
            d.rectangle((x,15,x+19,34),fill=color)
        elif kind=="triangle":
            d.polygon([(x+9,15),(x+19,34),(x,34)],fill=color)
        elif kind=="solid-diamond":
            d.polygon([(x+9,15),(x+19,25),(x+9,35),(x,25)],fill=color)
        else:
            d.polygon([(x+9,15),(x+19,25),(x+9,35),(x,25)],outline=color,width=3)
        d.text((x+30,25),label,font=key_font,fill=INK,anchor="lm")
        x+=round(key_font.getlength(label))+57
    assert x<=image.width
    composed.save(path)


def all_amaranth_leaves(path,names,beds):
    w,h=1500,1190
    image=Image.new("RGB",(w,h),"white")
    d=ImageDraw.Draw(image)
    heavy,body=font(30,True),font(27)
    by=groups(beds,lambda r:r["entry_name"])
    x_max=math.ceil(max(r["leaf_width_cm_mean"] for r in beds)/2)*2
    y_max=math.ceil(max(r["leaf_length_cm_mean"] for r in beds)/4)*4
    assert len(beds)==234
    for j,name in enumerate(names):
        left,top=38+j%3*481,12+j//3*222
        label=public(name).replace("Amaranthus ","A. ",1)
        assert heavy.getlength(label)<457
        d.text((left+10,top+2),label,font=heavy,fill=INK)
        x0,y0=left+65,top+172
        sx=lambda v:x0+v*370/x_max
        sy=lambda v:y0-v*125/y_max
        for x in (0,x_max/2,x_max):
            d.line((sx(x),y0,sx(x),sy(y_max)),fill="#cadbd0",width=2)
            d.text((sx(x),y0+5),f"{x:g}",font=body,fill=MUTED,anchor="mt")
        for y in (0,y_max/2,y_max):
            d.line((x0,sy(y),sx(x_max),sy(y)),fill="#cadbd0",width=2)
            d.text((x0-12,sy(y)),f"{y:g}",font=body,fill=MUTED,anchor="rm")
        for r in by[name]:
            x=sx(r["leaf_width_cm_mean"])
            y=sy(r["leaf_length_cm_mean"])
            site=SITES.index(r["location"])
            color=COLS[site]
            fill=color if site==0 else "white"
            box=(x-6,y-6,x+6,y+6)
            if r["season"]==1:
                d.ellipse(box,fill=fill,outline=color,width=2)
            elif r["season"]==2:
                d.rectangle(box,fill=fill,outline=color,width=2)
            else:
                d.polygon([(x,y-8),(x-7,y+6),(x+7,y+6)],fill=fill,outline=color,width=2)
    label="Bed mean length (cm)"
    left,top,right,bottom=body.getbbox(label,anchor="mm")
    ylabel=Image.new("RGB",(right-left+16,35),"white")
    assert bottom-top<ylabel.height
    ImageDraw.Draw(ylabel).text((8-left,17),label,font=body,fill=INK,anchor="mm")
    image.paste(ylabel.rotate(90,expand=True),(0,558-ylabel.width//2))
    d.text((w/2,h-31),"Bed mean breadth (cm)",font=body,fill=INK,anchor="mm")
    image.save(path)


def combine_amaranth_panels(doc,tmp):
    nursery=json.loads((OUT/"germination-evidence.json").read_text(encoding="utf-8"))
    batches=groups((r for r in nursery["batches"] if r["species_group"]=="Amaranth"),lambda r:r["entry_name"])
    nursery_rows=[]
    for entry,b in sorted(batches.items()):
        lookup={(r["location"],r["season"]):r for r in b}
        assert len(lookup)==6
        nursery_rows.append((public(entry),{s:tuple((fraction(lookup[site,s]),)*3 for site in SITES) for s in (1,2,3)}))
    assert len(nursery_rows)==13
    nursery_path=tmp/"amaranth-nursery.png"
    nursery_chart(nursery_path,nursery_rows)
    prepend_legend(nursery_path,(("Emmaloba",COLS[0],"circle"),("Essunza",COLS[1],"square")))
    veg=json.loads((OUT/"vegetative-evidence.json").read_text(encoding="utf-8"))
    beds=[b for b in veg["beds"] if b["species_group"]=="Amaranth"]
    leaf_path=tmp/"amaranth-leaf.png"
    all_amaranth_leaves(leaf_path,sorted(batches),beds)
    prepend_legend(leaf_path,(("Solid: Emmaloba",COLS[0],"circle"),("Open: Essunza",COLS[1],"ring"),
                               ("Season 1",INK,"circle"),("Season 2",INK,"square"),("Season 3",INK,"triangle")))
    flower=json.loads((OUT/"inflorescence-evidence.json").read_text(encoding="utf-8"))
    settings=groups((r for r in flower["settings"] if r["species_group"]=="Amaranth"),lambda r:r["entry_name"])
    assert set(settings)==set(batches)
    flower_path=tmp/"amaranth-flowering.png"
    timing_plot(flower_path,sorted(settings),{e:{setting(r):r for r in g} for e,g in settings.items()},"Amaranth")
    prepend_legend(flower_path,(("First flowering",COLS[0],"circle"),("50% flowering","#685689","diamond")))
    captions={int(m[1]):p for p in doc.paragraphs if p.style.name=="Caption"
              and (m:=re.match(r"Figure (\d+) ",p.text))}
    for first,second,path in ((3,4,nursery_path),(13,14,leaf_path),(22,23,flower_path)):
        a,b=captions[first],captions[second]
        drawing=a._p.getprevious()
        target=doc.add_paragraph()
        target.paragraph_format.keep_with_next=True
        target.paragraph_format.space_after=Pt(2)
        target.add_run().add_picture(str(path),width=Mm(174))._inline.docPr.set("descr",a.text)
        drawing.addprevious(target._p)
        drawing.getparent().remove(drawing)
        title=next(r for r in a.runs if r.bold and r.text.startswith("  "))
        title.text=title.text.removesuffix(".").replace("for Amaranth","for all 13 amaranth entries")+"."
        later_image=b._p.getprevious()
        later_ref=later_image.getprevious()
        later_heading=later_ref.getprevious()
        if second==4:
            stage_note=later_heading
            assert Paragraph(stage_note,doc._body).text.startswith("These six amaranth entries")
            later_heading=stage_note.getprevious()
            stage_note.getparent().remove(stage_note)
        assert "continued" in Paragraph(later_heading,doc._body).text
        for node in (later_heading,later_ref,later_image,b._p):
            assert not node.xpath(".//w:commentRangeStart|.//w:commentRangeEnd|.//w:commentReference")
            node.getparent().remove(node)
    tables=captioned_tables(doc)
    remapped={}
    for first,second in ((9,11),(10,12),(32,34),(33,35),(62,64),(63,65)):
        a,b=tables[first][1],tables[second][1]
        rows_a,rows_b=table_cells(a),table_cells(b)
        assert rows_a[0]==rows_b[0]
        assert tables[first][0].split("  ",2)[2]==tables[second][0].split("  ",2)[2]
        target=a._tbl.getprevious().xpath("./w:bookmarkStart/@w:name")[0]
        caption=b._tbl.getprevious()
        bookmark=caption.xpath("./w:bookmarkStart/@w:name")[0]
        remapped[bookmark]=target
        previous=caption.getprevious()
        if previous.tag==qn("w:p") and previous.xpath(".//w:instrText/text()")==[f"REF {bookmark} \\h"]:
            heading=previous.getprevious()
            if heading.tag==qn("w:p") and "continued" in Paragraph(heading,doc._body).text.lower():
                heading.getparent().remove(heading)
            previous.getparent().remove(previous)
        caption.getparent().remove(caption)
        b._tbl.getparent().remove(b._tbl)
        for row in b._tbl.tr_lst[1:]:
            a._tbl.append(deepcopy(row))
        assert table_cells(a)==rows_a+rows_b[1:]
        for p in a._tbl.xpath("./w:tr/w:tc/w:p"):
            Paragraph(p,doc._body).paragraph_format.keep_with_next=False
    return remapped


def harmonize_nursery_mean_display(doc):
    data=json.loads((OUT/"germination-evidence.json").read_text(encoding="utf-8"))
    values={(public(r["species_group"]),public(r["entry_name"]),r["season"],r["location"]):
            r["mean_recorded_germination_day"] for r in data["batches"]}
    changed=0
    for n,(text,table) in captioned_tables(doc).items():
        if not 8<=n<=24 or "Mean germination day and threshold intervals" not in text:
            continue
        crop=text.split("  ")[1].rsplit(" for ",1)[1].removesuffix(" continued")
        for row in table.rows[1:]:
            entry=row.cells[0].text
            for i,cell in enumerate(row.cells[1:]):
                value=values[crop,entry,1+i//2,SITES[i%2]]
                old=cell.text.splitlines()[0]
                assert abs(float(old.removeprefix("Mean "))-value)<0.051,(crop,entry,value)
                run=next(r for p in cell.paragraphs for r in p.runs if r.text.startswith(old))
                run.text=run.text.replace(old,f"Mean {value:.2f}",1)
                changed+=1
    assert changed==234


def release_result_breaks(doc):
    for p in doc.paragraphs:
        if p.style.name in {"Heading 3","Heading 4"} and re.match(r"3\.\d+\.\d+(?:\.\d+)? ",p.text):
            p.paragraph_format.page_break_before=False
            p.paragraph_format.keep_with_next=True


def renumber_results_subsections(doc):
    major=Counter()
    minor=Counter()
    current={}
    for p in doc.paragraphs:
        match=re.match(r"(3\.\d+)\.(\d+)(?:\.(\d+))? ",p.text)
        if not match or p.style.name not in {"Heading 3","Heading 4"}:
            continue
        prefix,old,sub=match.groups()
        if sub is None:
            major[prefix]+=1
            current[prefix,old]=major[prefix]
        else:
            minor[prefix,old]+=1
        updated=f"{prefix}.{current[prefix,old]}"+(f".{minor[prefix,old]}" if sub else "")+" "
        run=next(r for r in p.runs if r.text.startswith(match[0]))
        run.text=run.text.replace(match[0],updated,1)


def active_fields(paragraph):
    """Yield native field codes from the accepted Word and appended proofs."""
    for node in paragraph._p.xpath("./w:fldSimple|./w:r/w:instrText"):
        if node.tag==qn("w:fldSimple"):
            yield node.get(qn("w:instr")),node
        else:
            yield node.text.strip(),node


def field_result(node,value):
    if node.tag==qn("w:fldSimple"):
        texts=list(node.iter(qn("w:t")))
    else:
        run=node.getparent().getnext()
        while not run.xpath("./w:fldChar[@w:fldCharType='separate']"):
            run=run.getnext()
        run=run.getnext()
        texts=[]
        while not run.xpath("./w:fldChar[@w:fldCharType='end']"):
            texts.extend(run.xpath("./w:t"))
            run=run.getnext()
    texts[0].text=str(value)
    for text in texts[1:]:
        text.text=""


def bind_exhibit_leads(doc):
    """Keep each exhibit and its nearest callout together during repagination."""
    for caption in doc.paragraphs:
        codes=list(active_fields(caption))
        sequence=next((code.split()[1] for code,_ in codes if code.startswith("SEQ ")),None)
        if sequence is None:
            continue
        bookmark=caption._p.xpath("./w:bookmarkStart/@w:name")[0]
        before=caption._p.getprevious()
        if sequence=="Figure":
            assert before.xpath(".//w:drawing"),caption.text
            Paragraph(before,doc._body).paragraph_format.keep_with_next=True
            before=before.getprevious()
        if before.tag!=qn("w:p"):
            continue
        lead=Paragraph(before,doc._body)
        refs=list(active_fields(lead))
        if any(code.startswith(f"REF {bookmark} ") for code,_ in refs):
            lead.paragraph_format.keep_with_next=True
            lead.paragraph_format.keep_together=True
        elif sequence=="Table" and lead.style.name=="Caption" and lead._p.getprevious().xpath(".//w:drawing"):
            # Some original nursery callouts address both the chart and the table.
            chart_lead=Paragraph(lead._p.getprevious().getprevious(),doc._body)
            linked=[n for code,n in active_fields(chart_lead) if code.startswith(f"REF {bookmark} ")]
            if len(linked)!=1:
                continue
            field_node=linked[0]
            if field_node.tag==qn("w:fldSimple"):
                start=field_node
            else:
                start=field_node.getparent().getprevious()
                assert start.xpath("./w:fldChar[@w:fldCharType='begin']")
            suffix="".join(t.text for r in list(chart_lead._p)[list(chart_lead._p).index(start):]
                           for t in r.iter(qn("w:t")) if t.text)
            wording=re.sub(r"^Table \d+","",suffix)
            assert wording.startswith(" "),suffix
            for element in list(chart_lead._p)[list(chart_lead._p).index(start):]:
                markers={qn(f"w:{key}") for key in ("commentRangeStart","commentRangeEnd","commentReference")}
                assert not any(child.tag in markers for child in element.iter())
                chart_lead._p.remove(element)
            table_lead=doc.add_paragraph()
            table_lead.paragraph_format.keep_with_next=True
            field(table_lead,f"REF {bookmark} \\h","Table")
            table_lead.add_run(wording)
            caption._p.addprevious(table_lead._p)


def refresh_navigation(doc,remapped,include_lists=True):
    """Rebuild the two exhibit lists and set field results before Word paginates."""
    for p in doc.paragraphs:
        if p.style.name=="Exhibit index":
            p._p.getparent().remove(p._p)
    numbers=Counter()
    anchors={}
    for p in doc.paragraphs:
        for code,node in active_fields(p):
            if not code.startswith("SEQ "):
                continue
            kind=code.split()[1]
            numbers[kind]+=1
            field_result(node,numbers[kind])
            bookmark=p._p.xpath("./w:bookmarkStart/@w:name")[0]
            # Botanical italics or owner formatting may split one bold title
            # into several runs. Stop at its first non-bold caption/legend run.
            chunks=[]
            started=False
            for run in p.runs:
                if not started:
                    started=bool(run.bold and run.text.startswith("  "))
                if started:
                    if not run.bold:
                        break
                    chunks.append(run.text)
            title="".join(chunks).strip().rstrip(".")
            assert title,(bookmark,p.text)
            label=f"Supplementary Table S{numbers[kind]}" if kind=="Supplementary" else f"{kind} {numbers[kind]}"
            anchors[bookmark]=(kind,label,title)
    for p in doc.paragraphs:
        for code,node in active_fields(p):
            if not code.startswith("REF "):
                continue
            name=code.split()[1]
            if name in remapped:
                target=remapped[name]
                while target in remapped:
                    target=remapped[target]
                adjusted=code.replace(name,target,1)
                if node.tag==qn("w:fldSimple"):
                    node.set(qn("w:instr"),adjusted)
                else:
                    node.text=" "+adjusted+" "
                name=target
            assert name in anchors,(name,p.text)
            field_result(node,anchors[name][1])
    markers=(("List of figures",{"Figure"}),("List of tables",{"Table","Supplementary"}))
    for marker,kinds in markers if include_lists else ():
        heading=next(p for p in doc.paragraphs if p.text==marker and p.style.name=="Front Matter")
        last=heading._p
        for bookmark,(kind,label,title) in anchors.items():
            if kind not in kinds:
                continue
            para=doc.add_paragraph(style="Exhibit index")
            link=OxmlElement("w:hyperlink")
            link.set(qn("w:anchor"),bookmark)
            run=para.add_run(f"{label}  {title}")
            link.append(run._r)
            para._p.append(link)
            para.add_run(" \t")
            field(para,f"PAGEREF {bookmark} \\h","")
            last.addnext(para._p)
            last=para._p
    print("Native exhibit counts",dict(numbers))


def build_integrated_checkpoint():
    word_sha=sha256(WORD.read_bytes()).hexdigest()
    doc=Document(WORD)
    comments=[(c.author,c.initials,c.text) for c in doc.comments]
    markers=Counter(doc.element.xpath(".//w:commentRangeStart/@w:id|.//w:commentRangeEnd/@w:id|.//w:commentReference/@w:id"))
    remapped=merge_profile_tables(doc)
    release_profile_breaks(doc)
    h=html.parse(str(HTML),parser=html.HTMLParser(encoding="utf-8"))
    replace_profile_descriptors(doc,h)
    polish_profile_flow(doc)
    import_original_views(doc)
    replace_field_descriptors(doc)
    replace_seed_descriptors(doc)
    replace_post_harvest(doc)
    remove_repeated_choice_sentences(doc)
    update_descriptor_explanation(doc)
    with TemporaryDirectory(dir=OUT) as extra:
        add_variance_supplement(doc,h,Path(extra))
        complete_consistency(doc,h,Path(extra))
        remapped.update(combine_amaranth_panels(doc,Path(extra)))
        move_event_dates_to_supplement(doc,Path(extra))
    harmonize_nursery_mean_display(doc)
    remapped.update(merge_main_tables(doc))
    with TemporaryDirectory(dir=OUT) as extra:
        move_interval_exhibits(doc,Path(extra))
        remapped.update(complete_site_contrasts(doc,Path(extra)))
    renumber_results_subsections(doc)
    release_result_breaks(doc)
    bind_exhibit_leads(doc)
    polish_integrated_prose(doc)
    refresh_navigation(doc,remapped)
    with TemporaryDirectory(dir=OUT) as scratch:
        candidate=Path(scratch)/INTEGRATED.name
        doc.save(candidate)
        saved=Document(candidate)
        assert [(c.author,c.initials,c.text) for c in saved.comments]==comments
        assert Counter(saved.element.xpath(".//w:commentRangeStart/@w:id|.//w:commentRangeEnd/@w:id|.//w:commentReference/@w:id"))==markers
        assert sha256(WORD.read_bytes()).hexdigest()==word_sha
        candidate.replace(INTEGRATED)
    print(INTEGRATED)


def caption_anchors(doc):
    result={}
    for p in doc.paragraphs:
        if p.style.name!="Caption":
            continue
        text="".join(p._p.xpath(".//w:t/text()"))
        match=re.match(r"(Table \d+|Figure \d+|Supplementary Table S\d+)",text)
        if match and any(code.startswith("SEQ ") for code,_ in active_fields(p)):
            bookmark=p._p.xpath("./w:bookmarkStart/@w:name")[0]
            assert bookmark not in result
            result[bookmark]=match[0]
    return result


def build_full_supplement(layout=False, source_path=None, output_path=None, table_count=36):
    source=Document(source_path or (LAYOUT_PROOF if layout else INTEGRATED))
    main=list(source.element.body)
    first=next(p._p for p in source.paragraphs if p.text=="Supplementary tables" and p.style.name in {"Front Matter","Heading 1"})
    last=next(p._p for p in source.paragraphs if p.text=="List of figures" and p.style.name=="Front Matter")
    supplement=main[main.index(first)+1:main.index(last)]
    proof=FruitProof("Supplementary tables","supplementDelivery")
    proof.para("Supplementary tables","Title")
    doc=proof.doc
    if layout:
        supplement_subheading_style(doc)
    import_block(doc,source,supplement,doc.element.body[-1])
    assert len(doc.tables)==len(caption_anchors(doc))==table_count
    assert len(doc.comments)==0 and not doc.element.xpath(".//w:commentRangeStart")
    doc.core_properties.title="Supplementary tables for the Vihiga traditional leafy vegetable catalogue"
    output=output_path or (LAYOUT_SUPPLEMENT if layout else FULL_SUPPLEMENT)
    with TemporaryDirectory(dir=output.parent) as scratch:
        candidate=Path(scratch)/output.name
        doc.save(candidate)
        assert len(Document(candidate).tables)==table_count
        candidate.replace(output)
    print(output)


def with_wrapped_legend(original,items):
    width=original.width
    key=font(round(width/51))
    positions=[]
    x,y=12,12
    row_h=max(35,round(width/40))
    for name,colour,kind in items:
        length=round(key.getlength(name))+53
        assert length<width-24,name
        if x+length>width-12:
            x,y=12,y+row_h
        positions.append((x,y,name,colour,kind))
        x+=length
    band=y+row_h
    image=Image.new("RGB",(width,original.height+band),"white")
    image.paste(original,(0,band))
    draw=ImageDraw.Draw(image)
    for x,y,name,colour,kind in positions:
        box=(x,y+3,x+18,y+21)
        if kind=="circle":
            draw.ellipse(box,fill=colour)
        elif kind=="ring":
            draw.ellipse(box,outline=colour,width=3)
        elif kind=="square":
            draw.rectangle(box,outline=colour,width=3)
        elif kind=="solid-square":
            draw.rectangle(box,fill=colour)
        elif kind=="diamond":
            draw.polygon([(x+9,y+2),(x+19,y+12),(x+9,y+22),(x-1,y+12)],outline=colour,width=2)
        elif kind=="triangle":
            draw.polygon([(x+9,y+2),(x+19,y+21),(x-1,y+21)],fill=colour)
        elif kind=="tick":
            draw.line((x+9,y+2,x+9,y+22),fill=colour,width=4)
        draw.text((x+28,y+12),name,font=key,fill=INK,anchor="lm")
    return image


def retained_chart_keys(doc):
    site_green="#176453"
    site_brown="#a15123"
    study_sites=(("Emmaloba",site_green,"circle"),("Essunza",site_brown,"square"))
    nursery_sites=(("Emmaloba","#176453","circle"),("Essunza","#9B501D","square"))
    shape_sites=(("Emmaloba",INK,"circle"),("Essunza",INK,"square"))
    leaf_seasons=(("Season 1",INK,"circle"),("Season 2",INK,"solid-square"),("Season 3",INK,"triangle"))
    events=(("First flowering",site_green,"circle"),("50% flowering","#685689","diamond"))
    palette=("#176453","#5a457a","#b36521","#376ca3","#a53955","#5b7134","#684539")
    crops=json.loads((OUT/"post-harvest-evidence.json").read_text(encoding="utf-8"))["entries"]
    entry_keys={crop:tuple((public(name),color,"circle") for name,color in
                           zip(sorted(r["entry_name"] for r in crops if r["species_group"]==crop),palette))
                for crop in ("Crotalaria","Jute mallow","Pumpkin")}
    changed=[]
    for caption in doc.paragraphs:
        text=caption.text
        if caption.style.name!="Caption" or not text.startswith("Figure "):
            continue
        keys=None
        crop_bottom=None
        wipe_right=None
        remove=()
        if ("Final recorded germination by crop" in text or "Matched nursery batches" in text
            or "Recorded germination by site and season" in text):
            if "all 13 amaranth entries" not in text:
                keys=nursery_sites
            remove=("Green circle = Emmaloba. Open brown square = Essunza. ",
                    "Filled circle = Emmaloba. Open square = Essunza. ")
        elif "Sources of observed variation within entries" in text:
            keys=(("Organs within beds","#176453","solid-square"),("Beds within settings","#BD8B40","solid-square"),
                  ("Settings within entries","#625588","solid-square"))
            remove=("Green = organs within beds. Ochre = beds within settings. Purple = settings within entries. ",)
        elif "Paired bed mean length and breadth" in text:
            if "all 13 amaranth entries" not in text:
                keys=(("Solid: Emmaloba",site_green,"circle"),("Open: Essunza",site_brown,"ring"),*leaf_seasons)
            remove=("Solid green = Emmaloba. Open brown = Essunza. Circles, squares and triangles mark Seasons 1, 2 and 3. ",)
        elif "Flowering dates by entry and setting" in text:
            if "all 13 amaranth entries" not in text:
                keys=events
            remove=("Green circle = first flower. Purple diamond = 50% flowering. ",)
        elif "Green circle = 50% fruiting" in text:
            remove=("Green circle = 50% fruiting. Purple diamond = colour-change maturity. ",
                    " Ochre square = first harvest. Blue triangle = last harvest.",
                    " Ochre square = first commercial harvest.")
        elif "Paired bed mean pod breadth and length for all four Crotalaria entries" in text:
            keys=(*shape_sites,*entry_keys["Crotalaria"])
            wipe_right=1110
            remove=("Filled circles = Emmaloba. Open squares = Essunza. Colours identify entries. ",)
        elif "Main vine length and lateral count in pumpkin" in text:
            keys=(*shape_sites,*entry_keys["Pumpkin"])
            crop_bottom=512
            remove=("Filled circles = Emmaloba. Open squares = Essunza. Colours identify entries. ",)
        elif "Spider plant length by site, season and recording block" in text:
            keys=(("Ten measurements",site_green,"circle"),("Fewer than ten measurements",site_green,"ring"),
                  ("Median of bed means",INK,"tick"))
            remove=("Open points have fewer than ten observations. ",)
        elif "Plant height by crop site and season" in text:
            keys=(("Emmaloba",site_green,"circle"),("Essunza",site_brown,"circle"),
                  ("Filled: ten plants",INK,"circle"),("Open: one to nine plants",INK,"ring"),
                  ("Median of bed means",INK,"tick"))
            remove=("Filled marks use ten plants, and open marks use one to nine. ",)
        elif "Jute mallow height and canopy breadth differences" in text:
            keys=entry_keys["Jute mallow"]
            crop_bottom=554
            remove=(" Colours identify entries.",)
        elif "Whole-fruit maturity mass and seed counts" in text or "Paired seed dimensions per sampled pumpkin fruit" in text:
            keys=(*shape_sites,*entry_keys["Pumpkin"])
            crop_bottom=554
            remove=("Filled circles = Emmaloba. Open squares = Essunza. Colours identify entries. ",)
        elif "Within-fruit spread of pumpkin seed length and breadth" in text:
            keys=study_sites
            remove=("Green filled circles = Emmaloba. Ochre open squares = Essunza. ",)
        if not remove:
            continue
        for run in caption.runs:
            revised=run.text
            for phrase in remove:
                revised=revised.replace(phrase,"")
                if phrase.endswith(" ") and revised.endswith(phrase.rstrip()):
                    revised=revised.removesuffix(phrase.rstrip()).rstrip()
            if revised!=run.text:
                run.text=revised
        if keys is None:
            continue
        old=caption._p.getprevious()
        embedded=old.xpath(".//a:blip/@r:embed")
        assert len(embedded)==1
        with Image.open(BytesIO(doc.part.related_parts[embedded[0]].blob)) as source:
            art=source.convert("RGB")
            if crop_bottom:
                art=art.crop((0,0,art.width,crop_bottom))
            if wipe_right:
                ImageDraw.Draw(art).rectangle((wipe_right,0,art.width,art.height),fill="white")
            result=with_wrapped_legend(art,keys)
        buf=BytesIO()
        result.save(buf,format="PNG")
        buf.seek(0)
        new=doc.add_paragraph()
        new.paragraph_format.keep_with_next=True
        new.paragraph_format.space_after=Pt(2)
        # Preserve the full graphic and the minimum space for its caption on one page.
        width=min(174,211*result.width/result.height)
        new.add_run().add_picture(buf,width=Mm(width))._inline.docPr.set("descr",text)
        old.addprevious(new._p)
        old.getparent().remove(old)
        changed.append(re.match(r"Figure \d+",text)[0])
    assert len(changed)>=30,changed
    print(f"Added above-plot keys to {len(changed)} retained figures.",", ".join(changed))


def release_table_chains(doc,nodes):
    released=0
    for node in nodes:
        if node.tag!=qn("w:tbl"):
            continue
        table=Table(node,doc._body)
        assert node.tr_lst[0].xpath("./w:trPr/w:tblHeader")
        entry_header=table.rows[0].cells[0].text=="Entry"
        rows=[r.cells[0].text for r in table.rows]
        for i,row in enumerate(node.tr_lst):
            trpr=row.get_or_add_trPr()
            if not trpr.xpath("./w:cantSplit"):
                trpr.append(OxmlElement("w:cantSplit"))
            keep=i==0 or (entry_header and i+1<len(rows) and not rows[i+1])
            for p in row.xpath("./w:tc/w:p"):
                para=Paragraph(p,doc._body)
                if para.paragraph_format.keep_with_next and not keep:
                    released+=1
                para.paragraph_format.keep_with_next=keep
    return released


def release_main_table_chains(doc):
    results=next(p for p in doc.paragraphs if p.style.name=="Heading 1" and p.text.startswith("3 "))
    entries=next(p for p in doc.paragraphs if p.style.name=="Heading 1" and p.text.startswith("4 "))
    body=list(doc.element.body)
    released=release_table_chains(doc,body[body.index(results._p)+1:body.index(entries._p)])
    print(f"Released {released} whole-table row chains within Results.")


def keep_supplement_entries(doc):
    start=next(p._p for p in doc.paragraphs if p.text=="Supplementary tables" and p.style.name=="Front Matter")
    stop=next(p._p for p in doc.paragraphs if p.text=="List of figures" and p.style.name=="Front Matter")
    body=list(doc.element.body)
    # Exact rows and cells are preserved. Multi-row entries move together.
    release_table_chains(doc,body[body.index(start)+1:body.index(stop)])


def supplement_subheading_style(doc):
    name="Supplement subheading"
    if name not in doc.styles:
        style=doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
        style.base_style=doc.styles["Normal"]
        style.font.name="Calibri"
        style.font.size=Pt(14)
        style.font.bold=True
        style.font.color.rgb=RGBColor.from_string("176453")
        style.paragraph_format.space_before=Pt(9)
        style.paragraph_format.space_after=Pt(4)
        style.paragraph_format.keep_with_next=True
    return doc.styles[name]


def clarify_supplement_navigation(doc):
    start=next(p for p in doc.paragraphs if p.text=="Supplementary tables" and p.style.name=="Front Matter")
    refs=next(p for p in doc.paragraphs if p.text=="References" and p.style.name=="Front Matter")
    for heading in (refs,start):
        heading.style=doc.styles["Heading 1"]
        heading.paragraph_format.keep_with_next=True
    style=supplement_subheading_style(doc)
    for node in start._p.itersiblings():
        if node.tag!=qn("w:p"):
            continue
        p=Paragraph(node,doc._body)
        if p.text=="List of figures":
            break
        if p.style.name in {"Heading 1","Heading 2","Heading 3"}:
            p.style=style


def build_layout_review():
    source_hash=sha256(INTEGRATED.read_bytes()).hexdigest()
    doc=Document(INTEGRATED)
    breaks=[]
    for p in doc.paragraphs:
        subsection=p.style.name=="Heading 2" and re.match(r"[34]\.\d+ ",p.text)
        use=p.style.name=="Front Matter" and p.text=="How to use the catalogue"
        if (subsection or use) and p.paragraph_format.page_break_before:
            p.paragraph_format.page_break_before=False
            p.paragraph_format.keep_with_next=True
            breaks.append(p.text)
    assert len(breaks)>=14,breaks
    retained_chart_keys(doc)
    release_main_table_chains(doc)
    keep_supplement_entries(doc)
    clarify_supplement_navigation(doc)
    bind_exhibit_leads(doc)
    with TemporaryDirectory(dir=OUT) as scratch:
        candidate=Path(scratch)/LAYOUT_PROOF.name
        doc.save(candidate)
        reopened=Document(candidate)
        assert len(reopened.comments)==17
        assert len(caption_anchors(reopened))==736
        assert sha256(INTEGRATED.read_bytes()).hexdigest()==source_hash
        candidate.replace(LAYOUT_PROOF)
    print("Released subsection breaks:",*breaks,sep="\n")


def reporting_paragraph(doc, prefix):
    matches=[p for p in doc.paragraphs if ''.join(p._p.xpath('.//w:t/text()')).startswith(prefix)
             and not p.style.name.startswith('toc ') and p.style.name!='Exhibit index']
    assert len(matches)==1, prefix
    return matches[0]


def replace_reporting_text(paragraph, text):
    assert not paragraph._p.xpath('.//w:commentRangeStart|.//w:commentRangeEnd|.//w:commentReference|.//w:fldSimple|.//w:instrText')
    paragraph.clear()
    paragraph.add_run(text)


def companion_link(paragraph):
    link=OxmlElement('w:hyperlink')
    link.set(qn('r:id'),paragraph.part.relate_to('../../tlv_catalogue.html',RELATIONSHIP_TYPE.HYPERLINK,is_external=True))
    run=paragraph.add_run('tlv_catalogue.html')
    run.font.color.rgb=RGBColor.from_string('176453')
    run.underline=True
    link.append(run._r)
    paragraph._p.append(link)


def add_nursery_reporting_tables(doc, evidence):
    model=evidence['model']
    crops=tuple(model['contrasts'])
    assert evidence['freeze']=='1.0.0' and len(evidence['batches'])==234
    assert tuple(len(model['contrasts'][crop]) for crop in crops)==(78,6,6,21,10,3)
    assert abs(model['sensitivity']['Pumpkin']['Equal weight per batch']-0.0571656164675478)<1e-14
    companion=html.parse(str(HTML))
    comparison=companion.xpath('//table[starts-with(@id,"nursery-entry-contrasts-")]')
    assert len(comparison)==len(crops)

    proof=FruitProof('Nursery germination','reportingNursery')
    proof.n['Table']=36
    proof.para('Nursery germination models and sensitivity',supplement_subheading_style(proof.doc))
    proof.ref('Table',' gives the overall entry tests and the seven sensitivity analyses for the six modelled crops.')
    settings=[f'{site} {season}' for site in SITES for season in (1,2,3)]
    sensitivity=[(crop,f'{model["adjusted"][crop]:.4f}',
                  *(f'{model["sensitivity"][crop][key]:.4f}' for key in ('Equal weight per batch',*settings)))
                 for crop in crops]
    proof.table('Adjusted overall p-values for nursery germination and sensitivity analyses',
                ('Crop','Full model','Equal batch\nweight','Omit\nEM S1','Omit\nEM S2','Omit\nEM S3','Omit\nES S1','Omit\nES S2','Omit\nES S3'),
                sensitivity,(28,18,22,17,17,17,17,17,17),
                'EM = Emmaloba. ES = Essunza. S1 to S3 identify seasons. Each column applies Holm adjustment across the same six eligible crops. Equal batch weight uses a linear model of the batch percentages. Each omission refits the count model without that site-season.')
    for crop, source in zip(crops,comparison,strict=True):
        rows=[tuple(row.values()) for row in model['contrasts'][crop]]
        first=''
        source_rows=[]
        for row in source.xpath('./tbody/tr'):
            label=row.find('th')
            if label is not None:
                first=label.text_content().strip()
            source_rows.append((first,*(cell.text_content().strip() for cell in row.xpath('./td'))))
        assert source_rows==rows,crop
        proof.ref('Table',f' gives all {len(rows)} within-crop pairs for {crop}.')
        proof.table(f'Adjusted pairwise differences in recorded nursery germination for {crop}',
                    (f'First entry\n{crop}','Second entry','Estimate\n(pp)','Lower\nlimit (pp)','Upper\nlimit (pp)'),
                    rows,(58,58,18,18,18),
                    'First entry minus second, averaging the fitted probabilities equally across six site-seasons. The 95% limits are simultaneous across all pairs within this crop. pp = percentage points.')

    body=list(proof.doc.element.body)[:-1]
    for node in body:
        if node.tag!=qn('w:p'):
            continue
        p=Paragraph(node,proof.doc._body)
        for code,field_node in active_fields(p):
            if code.startswith('SEQ Table '):
                field_node.set(qn('w:instr'),code.replace('SEQ Table ','SEQ Supplementary ',1))
                p.runs[0].text='Supplementary Table S'
    stop=reporting_paragraph(doc,'List of figures')._p
    added=import_block(doc,proof.doc,body,stop)
    release_table_chains(doc,added)
    for node in added:
        if node.tag==qn('w:tbl') and len(node.tr_lst)<=11:
            for row in node.tr_lst[:-1]:
                for paragraph in row.xpath('./w:tc/w:p'):
                    Paragraph(paragraph,doc._body).paragraph_format.keep_with_next=True
    return tuple(f'reportingNurseryTable{n}' for n in range(37,44))


def build_reporting_corrections(destination,source):
    approved_hash='c31f1f0e424b1cab2b60561f3d22d06a98e284f9294bd1015cd06c489a0046f8'
    assert sha256(source.read_bytes()).hexdigest()==approved_hash, 'Use the verified C54 reporting source under data/external/catalogue.'
    doc=Document(source)
    assert len(doc.comments)==17 and len(doc.tables)==463 and len(caption_anchors(doc))==736, 'Expected the C54 layout produced by layout-review.'
    p=reporting_paragraph(doc,'The searchable companion provides')
    replace_reporting_text(p,'Open ')
    companion_link(p)
    p.add_run(' for daily counts, exact descriptor combinations and individual bed and sample records. Keep the HTML file in the catalogue folder and the report in its revision/print-proof subfolder so the link resolves. The written report gives the principal comparisons and all 39 profiles. The exhibit lists at the end link to the figures and tables.')

    methods=reporting_paragraph(doc,'Within crops, the matched descriptive site difference')
    replace_reporting_text(methods,'The catalogue analyses used R 4.6.1. The matched descriptive site difference subtracts Essunza from Emmaloba for the same entry and season. For each crop, the fitted nursery analysis uses one record per batch, with the final recorded germinated count and the number of seeds sown without recorded germination as the two responses to a quasi-binomial model with a logit link. The reduced model has a site-season factor. The full model adds an entry factor. A nested-model F test assesses the overall entry term.')
    field_heading=reporting_paragraph(doc,'2.3.2 Field measurements')
    for wording in (
        'A crop was eligible with at least two entries and at least 10 batch-level residual degrees of freedom in the full design. African nightshade had five residual degrees of freedom and Ethiopian kales had one entry. Both are reported descriptively. Both fitted models had to converge with full rank, without warnings or a boundary fit. The full fit also required finite positive dispersion and a finite test p-value. All six eligible crops passed these checks. The overall p-values were Holm-adjusted across the six eligible crops.',
        'For each entry pair, predicted probabilities were averaged with equal weight across the six site-seasons. Differences are reported as first entry minus second in percentage points. Standard errors use the delta method with the fitted coefficient covariance. Approximate 95% limits use Student’s t critical values with the full model’s residual degrees of freedom and a Bonferroni adjustment across all pairs within that crop.',
        'Sensitivity analyses compare the same nested terms by an F test in unweighted linear models of batch germination fractions, then separately refit the quasi-binomial models after omitting each site-season in turn. Each sensitivity analysis applies Holm adjustment across the same six eligible crops. A change in whether the adjusted p-value was below 0.05, or an unavailable sensitivity result, marks sensitivity. With one batch per entry and setting, batch variation and entry-by-setting variation cannot be separated.'
    ):
        field_heading.insert_paragraph_before(wording)
    reporting_paragraph(doc,'2.3.3 Recorded descriptor agreement').insert_paragraph_before(
        'The leaf variation summary uses an additive partition of the observed sums of squares around each entry mean. For each measured organ it sums the squared differences between the observation and its bed mean, between the bed and its entry-by-setting mean, and between that setting mean and the entry mean. The three sums are pooled across entries within each crop and trait. Dividing each by the pooled within-entry total gives the shares among organs within beds, among beds within settings and among settings. These are descriptive shares of observed variation.')

    replace_reporting_text(reporting_paragraph(doc,'None of the six overall tests crossed'),
        'None of the six overall tests crossed 0.05 after Holm adjustment across crops. Pumpkin had the smallest adjusted p-value in the full count model (0.0684). The equal-batch linear-model sensitivity gave 0.0572. Refitting the count model without Essunza in Season 2 gave 0.0232. This omission changed whether the result crossed 0.05. The full six-setting result remains the principal comparison.')
    replace_reporting_text(reporting_paragraph(doc,'The pairwise limits and overall Holm tests'),
        'The pairwise limits and overall Holm tests address different comparison families. Four intervals excluded zero within their crops, including the two in the table. Crotalaria ochroleuca GBK 054083M1 was also 16.4 points higher than Milulu (95% limits 0.1 to 32.7). Cucurbita moschota GBK 054172M1 was 31.8 points lower than Pumpkin A (95% limits −63.6 to −0.1). Both intervals reach close to zero. These comparisons apply to the observed settings.')
    anchors=add_nursery_reporting_tables(doc,json.loads((OUT/'germination-evidence.json').read_text(encoding='utf-8')))
    summary=reporting_paragraph(doc,'3.2.19.1 What the nursery records').insert_paragraph_before()
    field(summary,f'REF {anchors[0]} \\h','Supplementary Table S37')
    summary.add_run(' gives the overall and sensitivity results. ')
    field(summary,f'REF {anchors[1]} \\h','Supplementary Table S38')
    summary.add_run(' through ')
    field(summary,f'REF {anchors[-1]} \\h','Supplementary Table S43')
    summary.add_run(' give all 124 pairwise differences and their intervals.')

    for prefix,old,new in (
        ('Figure 108 compares','the entry most affected by one omission in each crop','all 39 entries across the eight crops'),
        ('Figure 108  Observed','The tables identify the omitted settings','The accompanying table identifies the omitted settings'),
    ):
        p=reporting_paragraph(doc,prefix)
        run,=tuple(run for run in p.runs if old in run.text)
        run.text=run.text.replace(old,new)
    reporting_paragraph(doc,'Table 427 links').insert_paragraph_before(
        'The entry register gives recorded names and accession codes where available. Original collection localities and physical seed-lot identifiers are unavailable in the study records. Emmaloba and Essunza are the evaluation sites. The study instruments did not collect weather or soil covariates. Site-season differences describe the conditions and planting material evaluated, and cannot be attributed to particular weather, soil or seed-lot effects from these records.')

    refresh_navigation(doc,{})
    assert len(doc.comments)==17 and len(caption_anchors(doc))==743
    destination.mkdir(parents=True,exist_ok=True)
    report=destination/LAYOUT_PROOF.name
    doc.save(report)
    build_full_supplement(layout=True,source_path=report,output_path=destination/LAYOUT_SUPPLEMENT.name,table_count=43)


def cache_reporting_pages(doc_path, print_proof):
    """Fill native page fields from the corresponding Word print proof."""
    from pypdf import PdfReader
    from pypdfium2 import PdfDocument

    def outline_pages(items):
        for item in items:
            if isinstance(item,list):
                yield from outline_pages(item)
            else:
                yield ' '.join(item.title.split()), reader.get_destination_page_number(item)+1

    doc=Document(doc_path)
    reader=PdfReader(print_proof)
    outline=dict(outline_pages(reader.outline))
    pdf=PdfDocument(print_proof)
    exhibit_label=re.compile(r'^(?:Figure \d+|Table \d+|Supplementary Table S\d+)\b')
    exhibit_pages={}
    first_index=None
    for i in range(len(reader.pages)-1,-1,-1):
        page=pdf[i]
        text=page.get_textpage()
        for annotation in reader.pages[i].get('/Annots',[]):
            item=annotation.get_object()
            dest=item.get('/Dest')
            if not dest:
                continue
            x0,y0,x1,y1=map(float,item['/Rect'])
            if x0>55:
                continue
            line=text.get_text_bounded(x0-1,y0-1,x1+2,y1+1)
            label=exhibit_label.match(line)
            if label:
                exhibit_pages[label[0]]=reader.get_page_number(dest[0].get_object())+1
        starts_index='List of figures' in text.get_text_bounded()
        text.close()
        page.close()
        if starts_index:
            first_index=i
            break
    pdf.close()
    expected=set(caption_anchors(doc).values())
    assert first_index is not None and expected==set(exhibit_pages),(len(expected),len(exhibit_pages),expected-set(exhibit_pages))
    for p in doc.paragraphs:
        if p.style.name=='Exhibit index':
            label=exhibit_label.match(p.text)[0]
            node,=p._p.xpath('.//w:fldSimple[starts-with(normalize-space(@w:instr),"PAGEREF ")]|.//w:instrText[contains(.,"PAGEREF ")]')
            field_result(node,exhibit_pages[label])
        elif re.fullmatch(r'toc [123]',p.style.name):
            title=' '.join(p.text.rsplit('\t',1)[0].split())
            node,=p._p.xpath('.//w:fldSimple[starts-with(normalize-space(@w:instr),"PAGEREF ")]|.//w:instrText[contains(.,"PAGEREF ")]')
            field_result(node,outline[title])
    for part in doc.part.package.parts:
        if str(part.partname)=='/docProps/app.xml':
            properties=etree.fromstring(part.blob)
            page_nodes=properties.xpath('//*[local-name()="Pages"]')
            if page_nodes:
                page_nodes[0].text=str(len(reader.pages))
                part._blob=etree.tostring(properties,encoding='UTF-8',xml_declaration=True,standalone=True)
    doc.save(doc_path)
    print(f'Updated {len(exhibit_pages)} printed exhibit pages and the three-level Contents.')


def record_output_crosswalk():
    old=caption_anchors(Document(WORD))
    new=caption_anchors(Document(INTEGRATED))
    by_label={label:name for name,label in old.items()}
    replacements={}
    for first,second in ((3,4),(13,14),(22,23)):
        replacements[f"Figure {second}"]=[by_label[f"Figure {first}"]]
    replacements["Figure 56"]=["siteOutcome1Figure1"]
    for group in (*MAIN_TABLE_GROUPS,(9,11),(10,12),(32,34),(33,35),(62,64),(63,65)):
        for n in group[1:]:
            replacements[f"Table {n}"]=[by_label[f"Table {group[0]}"]]
    for _,n,full_table in FLOWER_SITE_EXHIBITS:
        replacements[f"Table {n}"]=[by_label[f"Table {full_table}"]]
    replacements["Table 64"]=replacements["Table 62"]
    original=Document(WORD)
    for group in profile_table_groups(original):
        for n,_,_,_ in group[1:]:
            replacements[f"Table {n}"]=[by_label[f"Table {group[0][0]}"]]
    field_specs=[spec for _,_,specs,_ in FIELD_SECTIONS for spec in specs]
    for i,(ids,*_) in enumerate(field_specs,1):
        for n in ids:
            replacements.setdefault(f"Table {n}",[]).append(f"fieldRefinedFigure{i}")
    for i,(n,*_) in enumerate(SEED_MATRICES,1):
        replacements[f"Table {n}"]=[f"seedRefinedFigure{i}"]
    post={
        162:["postRefinedTable1"],163:["postRefinedFigure1","postSuppTable1"],
        164:["postRefinedFigure2"],165:["postRefinedFigure3"],
        166:["postRefinedFigure4","postSuppTable2"],167:["postRefinedFigure4","postSuppTable2"],
        168:["postRefinedFigure5"],169:["postRefinedFigure6","postSuppTable3"],
        170:["postRefinedFigure7"],171:["postRefinedFigure8","postSuppTable4"],172:["postRefinedFigure9"],
        173:["postRefinedFigure10","postSuppTable5"],174:["postRefinedFigure11"],
        175:["postRefinedFigure12","postSuppTable6"],176:["postRefinedFigure13"],
        177:["postRefinedFigure14","postSuppTable7"],178:["postRefinedFigure15"],
        179:["postRefinedFigure16","postSuppTable8"],180:["postRefinedFigure17"],
        181:["postRefinedFigure9","postRefinedFigure13"],
    }
    replacements.update({f"Table {n}":anchors for n,anchors in post.items()})
    for n,i in zip(range(46,56),(1,4,4,6,7,8,10,12,14,16),strict=True):
        replacements[f"Figure {n}"]=[f"postRefinedFigure{i}"]
    replacements.update({
        "Table 78":["fieldRefinedFigure12","fieldRefinedFigure14"],
        "Table 135":["fieldRefinedFigure18"],"Table 136":[],
        "Table 161":["seedRefinedFigure2"],
    })
    path=OUT/"exhibit-crosswalk.csv"
    if not path.exists():
        copyfile(Path("outputs/catalogue/revision/exhibit-crosswalk.csv"),path)
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        rows=list(reader)
        names=reader.fieldnames
    if "Revised Word exhibit" not in names:
        names=names+["Revised Word exhibit","Verified disposition"]
    seen=0
    numeric_reasons={}
    for ids,reason in (
        ((1,2,3,26,59,90,137),"Retained for scope, source coverage, sampling units or applicability."),
        (range(4,7),"Retained for pooled crop summaries, crossing support or exact paired site contrasts."),
        (range(7,25),"Retained for exact batch counts, first and last event days, or threshold and mean timing."),
        ((25,),"Retained for fitted contrast estimates, intervals and adjusted tests."),
        ((28,29,32,33,34,35,38,39,42,43,45,46,49,50,53,54,57,58),
         "Retained for paired ratios, observed ranges and within-bed spread at the correct aggregation level."),
        ((61,63,65,67,69,71,73,75,77),
         "Retained for same-bed first-to-50% flowering intervals as well as event dates and support."),
        ((87,88,89),"Retained for measurement support, direct Season 1 values and repeat-based within-bed spread."),
        ((92,99,106,112,117,118,124,125,131),
         "Retained for paired within-bed intervals, including negative and unavailable intervals."),
        ((93,94,100,101,102,103,107,108,113,119,120,126,132,133),
         "Retained for metric-specific ranges, within-bed IQRs, sample sizes or separate protocols."),
        ((138,139,140,141,142,143,144,146,147,148,149,150,151,152,153),
         "Retained for support, paired ratios or nested spread not carried completely by the measurement plots."),
        ((145,162),"Retained for pooled crop medians, observed ranges and total measurement support."),
        ((182,183,184,185,186,187),"Retained for all four measures, exact entry contrasts or direction-reversal counts."),
        ((188,189,190),"Retained as one exact table for omitted settings and ties alongside the all-entry range figure."),
        ((191,),"Retained for selected pairwise agreement percentages and comparable choice periods."),
    ):
        numeric_reasons.update({f"Table {i}":reason for i in ids})
    moved={f"Table {n}" for _,n,_ in (*EVENT_DATE_EXHIBITS,*FLOWERING_EXHIBITS,*REPRODUCTIVE_INTERVAL_EXHIBITS)}
    moved.update(f"Table {n}" for n in range(183,188))
    for row in rows:
        if row["source"]!="Word":
            continue
        label=row["locator"]
        bookmark=by_label[label]
        anchors=replacements[label] if label in replacements else [bookmark]
        output=[new[k] for k in anchors]
        row["Revised Word exhibit"]=" | ".join(output)
        row["Verified disposition"]=(
            "Retained with an updated number" if anchors==[bookmark] and output[0].split()[0]==label.split()[0] else
            "Exact statistics moved to the supplement with an in-text figure reference" if anchors==[bookmark] and output[0].startswith("Supplementary") else
            "Exact responses shown in the profile bed matrix" if anchors==[bookmark] else
            "Meaningful choice changes stated with the relevant figures" if label in {"Table 78","Table 135","Table 161","Table 181"} else
            "Unchanged choice menus retained in the questionnaire and dictionary" if not anchors else
            "Replaced or combined as listed"
        )
        supplemental=any(k.startswith("Supplementary Table ") for k in output)
        if label in numeric_reasons and label not in moved and not supplemental:
            row["Verified disposition"]=numeric_reasons[label]
        elif supplemental and label in {"Table 65","Table 118","Table 125"}:
            row["Verified disposition"]="Combined with the preceding table in the referenced supplement."
        if label in {f"Table {n}" for _,n,_ in FLOWER_SITE_EXHIBITS}|{"Table 64"}:
            row["Verified disposition"]="Exact first-flowering differences consolidated into the named-entry synthesis supplement."
        seen+=1
    assert seen==len(old)==779
    with TemporaryDirectory(dir=OUT) as scratch:
        candidate=Path(scratch)/path.name
        with candidate.open("w",encoding="utf-8-sig",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=names)
            writer.writeheader()
            writer.writerows(rows)
        candidate.replace(path)
    print("Recorded verified dispositions for all 779 original Word exhibits.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node")
    parser.add_argument("--sharp")
    parser.add_argument("--source",type=Path)
    parser.add_argument("--destination",type=Path)
    parser.add_argument("--pagination-proof",type=Path)
    parser.add_argument("--section",choices=("post-harvest","seed-descriptors","field-descriptors","profiles","original-views","integration","crosswalk","supplement","supplement-layout","layout-review","reporting-corrections","reporting-pagination"),default="post-harvest")
    args=parser.parse_args()
    if args.section in {"post-harvest","seed-descriptors","field-descriptors","original-views"} and not (args.node and args.sharp):
        parser.error("This section requires --node and --sharp.")
    if args.section=="reporting-corrections":
        if not (args.source and args.destination) or args.source.parent.resolve()==args.destination.resolve():
            parser.error("Reporting corrections require --source and a separate --destination for verification.")
        if not args.destination.resolve().is_relative_to(OUT):
            parser.error("Reporting corrections must write inside TLV_CATALOGUE_BUILD.")
        build_reporting_corrections(args.destination,args.source)
    elif args.section=="reporting-pagination":
        if not (args.source and args.pagination_proof):
            parser.error("Reporting pagination requires --source and --pagination-proof.")
        if not args.source.resolve().is_relative_to(OUT):
            parser.error("Reporting pagination must update a review Word file inside TLV_CATALOGUE_BUILD.")
        cache_reporting_pages(args.source,args.pagination_proof)
    elif args.section=="profiles":
        build_profile_proof()
    elif args.section=="integration":
        build_integrated_checkpoint()
    elif args.section=="original-views":
        build_original_views(args.node,args.sharp)
    elif args.section=="field-descriptors":
        build_field_matrices(args.node,args.sharp)
    elif args.section=="crosswalk":
        record_output_crosswalk()
    elif args.section=="supplement":
        build_full_supplement()
    elif args.section=="supplement-layout":
        build_full_supplement(layout=True)
    elif args.section=="layout-review":
        build_layout_review()
    else:
        builder=build_seed_descriptors if args.section=="seed-descriptors" else build
        builder(args.node,args.sharp)
