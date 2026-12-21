"""Assemble the verified Results and crop catalogue into the written report."""

from collections import Counter
from copy import deepcopy
from datetime import date
from io import BytesIO
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import argparse

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor
from PIL import Image, ImageDraw
from pypdf import PdfReader

from write_entry_catalogue import WORD, coverage_read
from write_fruit_proof import FruitProof
from write_germination_proof import ORIGINAL_REPORT, OUT, field, public
from write_synthesis_proofs import evidence
from write_vegetative_proof import groups, setting


REPORT = OUT / "vihiga-tlv-catalogue.docx"
BASELINE = ORIGINAL_REPORT
AUTHOR = "Akingbemisilu, Tosin (Alliance Bioversity-CIAT)"
SECTIONS = (
    ("germination", "Nursery germination"),
    ("vegetative", "Vegetative characteristics"),
    ("inflorescence", "Inflorescence and flowering"),
    ("fruit", "Fruit and reproductive development"),
    ("seed", "Seed and seed-bearing organs"),
    ("post-harvest", "Post-harvest seed characteristics"),
    ("synthesis", "Synthesis across observed settings"),
)
REFS = {
    "wild": ("Wild, A.-S. (2022). Women and African Leafy Vegetables (ALVs): The Informal Seed System in Vihiga County, Kenya. Master’s thesis, University of Natural Resources and Life Sciences Vienna, May 2022.",
             "https://abstracts.boku.ac.at/download.php?dataset_id=21904&property_id=107"),
    "ng": ("Ngomuo, M., Stoilova, T., Feyissa, T., & Ndakidemi, P. A. (2017). Characterization of morphological diversity of jute mallow (Corchorus spp.). International Journal of Agronomy, 2017, 6460498.",
           "https://doi.org/10.1155/2017/6460498"),
    "on": ("Onofri, A., Mesgaran, M. B., & Ritz, C. (2022). A unified framework for the analysis of germination, emergence, and other time-to-event data in weed science. Weed Science, 70, 259–271.",
           "https://doi.org/10.1017/wsc.2022.8"),
    "bio": ("Bioversity International. (2007). Developing crop descriptor lists: Guidelines for developers. Bioversity Technical Bulletin 13. Bioversity International, Rome.",
            "https://alliancebioversityciat.org/publications-data/developing-crop-descriptor-lists-guidelines-developers"),
    "so": ("Sogbohossou, E. O. D., Kortekaas, D., Achigan-Dako, E. G., Maundu, P., Stoilova, T., Van Deynze, A., de Vos, R. C. H., & Schranz, M. E. (2019). Association between vitamin content, plant morphology and geographical origin in a worldwide collection of the orphan crop Gynandropsis gynandra (Cleomaceae). Planta, 250, 933–947.",
           "https://doi.org/10.1007/s00425-019-03142-1"),
}


def comment(doc,p,text):
    doc.add_comment(p.runs,text,author=AUTHOR,initials="TA")


def sourced(p,prose,*keys):
    para=p.para(prose)
    for k in keys:
        comment(p.doc,para,REFS[k][1])


def word_index(p,instruction,label):
    para=p.para()
    for part in ("begin","instruction","separate","placeholder","end"):
        run=para.add_run(label if part=="placeholder" else "")
        if part=="instruction":
            field=OxmlElement("w:instrText")
            field.set(qn("xml:space"),"preserve")
            field.text=f" {instruction} "
            run._r.append(field)
        elif part!="placeholder":
            field=OxmlElement("w:fldChar")
            field.set(qn("w:fldCharType"),part)
            run._r.append(field)


def exhibit_index_entries(doc):
    """Add concise navigation entries while keeping full native captions."""
    total=0
    for paragraph in doc.paragraphs:
        seq=[x for x in paragraph._p.xpath("./w:fldSimple")
             if x.get(qn("w:instr")).startswith("SEQ ")]
        if not seq:
            continue
        assert len(seq)==1
        name=seq[0].get(qn("w:instr")).split()[1]
        number=next(seq[0].iter(qn("w:t"))).text
        title=next(r.text.strip() for r in paragraph.runs if r.bold and r.text.startswith("  "))
        title=title.replace('"',"’").rstrip(".")
        code=f' TC "{name} {number}  {title}" \\f {name[0]} \\l 1 '
        for part in ("begin","instruction","end"):
            run=paragraph.add_run()
            run.font.hidden=True
            if part=="instruction":
                e=OxmlElement("w:instrText")
                e.set(qn("xml:space"),"preserve")
                e.text=code
            else:
                e=OxmlElement("w:fldChar")
                e.set(qn("w:fldCharType"),part)
            run._r.append(e)
        total+=1
    return total


def link_exhibit_lists(word_path,pdf_path,output):
    """Materialize linked title-only lists from the printed caption pages."""
    doc=Document(word_path)
    season_header_margins(doc.tables[0])
    for p in doc.paragraphs:
        for run in p.runs:
            phrase="The measured leaves were longer than Livokoi’s in every observed bed."
            if phrase in run.text:
                run.text=run.text.replace(phrase,"Bed-mean leaf lengths were higher than Livokoi’s across all observed beds.")
    page_map={}
    indexed={}
    for n,p in enumerate(PdfReader(pdf_path).pages,1):
        text=p.extract_text()
        if re.search(r"(?m)^List of figures\s*$",text):
            break
        for kind,num in re.findall(r"(Table|Figure)\s+(\d+)",text):
            key=(kind,int(num))
            if key in page_map:
                assert page_map[key]==n,key
            page_map[key]=n
    for p in Document(REPORT).paragraphs:
        for node in p._p.xpath("./w:fldSimple"):
            if not node.get(qn("w:instr")).startswith("SEQ "):
                continue
            kind=node.get(qn("w:instr")).split()[1]
            num=int(next(node.iter(qn("w:t"))).text)
            bookmark=p._p.xpath("./w:bookmarkStart")[0].get(qn("w:name"))
            title=next(r.text.strip() for r in p.runs if r.bold and r.text.startswith("  ")).rstrip(".")
            indexed[kind,num]=(title,bookmark)
    assert set(indexed)==set(page_map) and len(indexed)==779, (len(indexed),len(page_map))
    anchors={n.get(qn("w:name")) for n in doc.element.xpath(".//w:bookmarkStart")}
    assert all(bookmark in anchors for _,bookmark in indexed.values())
    style=doc.styles.add_style("Exhibit index",WD_STYLE_TYPE.PARAGRAPH)
    style.base_style=doc.styles["Normal"]
    style.paragraph_format.space_before=Pt(0)
    style.paragraph_format.space_after=Pt(3)
    style.paragraph_format.keep_with_next=False
    style.paragraph_format.keep_together=True
    style.paragraph_format.tab_stops.add_tab_stop(Mm(173),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)
    ps=doc.paragraphs
    for marker,kind in (("List of figures","Figure"),("List of tables","Table")):
        heading=next(p for p in ps if p.text==marker and p.style.name=="Front Matter")
        target=heading._p.getnext()
        assert target is not None and target.tag==qn("w:p")
        target.getparent().remove(target)
        last=heading._p
        for key,(title,bookmark) in sorted(indexed.items()):
            if key[0]!=kind:
                continue
            para=doc.add_paragraph(style=style)
            link=OxmlElement("w:hyperlink")
            link.set(qn("w:anchor"),bookmark)
            link.set(qn("w:history"),"1")
            run=para.add_run(f"{kind} {key[1]}  {title}")
            link.append(run._r)
            para._p.append(link)
            para.add_run(" \t")
            field(para,f"PAGEREF {bookmark} \\h",page_map[key])
            last.addnext(para._p)
            last=para._p
    doc.save(output)
    result=Document(output)
    rows=[p for p in result.paragraphs if p.style.name=="Exhibit index"]
    assert len(rows)==779
    assert all(len(p._p.xpath("./w:hyperlink"))==1 for p in rows)
    print("Linked 779 exhibit titles to their Word bookmarks and printed pages.")


def cover_art():
    canvas=Image.new("RGB",(1500,545),"#123c32")
    d=ImageDraw.Draw(canvas)
    for x,y,w,h,colour,flip in (
        (190,420,165,300,"#70926c",-1),(420,370,150,270,"#c7bb79",1),
        (670,415,168,350,"#547e57",-1),(955,370,205,292,"#a8b680",1),
        (1270,410,175,360,"#84a587",-1),
    ):
        bend=w*.45*flip
        centre=lambda t:(x+bend*t*t,y-h*t)
        left,right=[],[]
        for k in range(81):
            t=k/80
            xx,yy=centre(t)
            shape=(4*t*(1-t))**.8*w/2
            left.append((xx-shape,yy))
            right.append((xx+shape,yy))
        d.polygon(left+right[::-1],fill=colour)
        d.line([centre(k/80) for k in range(81)]+[(x,y+38)],fill="#dce2c8",width=3)
        for k in (18,30,42,54,66):
            xx,yy=centre(k/80)
            for edge in (left,right):
                dx,dy=edge[min(80,k+13)]
                d.line((xx,yy,dx,dy),fill="#dce2c8",width=2)
    buffer=BytesIO()
    canvas.save(buffer,format="PNG")
    buffer.seek(0)
    return buffer


def front_matter(p):
    doc=p.doc
    s=doc.sections[0]
    s.different_first_page_header_footer=True
    f=doc.styles.add_style("Front Matter",WD_STYLE_TYPE.PARAGRAPH)
    f.base_style=doc.styles["Heading 1"]
    level=OxmlElement("w:outlineLvl")
    level.set(qn("w:val"),"9")
    f._element.get_or_add_pPr().append(level)
    doc.styles["Title"].font.size=Pt(35)
    doc.styles["Title"].font.color.rgb=RGBColor.from_string("123C32")
    p.para("FIELD CHARACTERIZATION CATALOGUE","Caption")
    title=p.para("Multi-season characterization of traditional leafy vegetables in Vihiga County, Kenya","Title")
    comment(doc,title,"Confirm the report author list, affiliations, institutional credits and preferred citation before release.")
    p.para("Germination, phenology, and vegetative, reproductive, and seed traits","Subtitle")
    art=p.para()
    art.add_run().add_picture(cover_art(),width=Mm(174))._inline.docPr.set("descr","Decorative botanical illustration")
    p.para("39 entries  ·  8 crops  ·  2 sites  ·  3 seasons","Front Matter")
    p.para("Emmaloba and Essunza, Vihiga County, Kenya\nDataset version 1.0.0")
    source=Document(BASELINE)
    logos=source.paragraphs[8]._p.xpath(".//a:blip")
    assert len(logos)==2
    logo=p.para()
    logo.alignment=WD_ALIGN_PARAGRAPH.LEFT
    for i,element in enumerate(logos):
        blob=source.part.related_parts[element.get(qn("r:embed"))].blob
        pic=logo.add_run().add_picture(BytesIO(blob),height=Mm(17))
        pic._inline.docPr.set("descr",("Alliance of Bioversity International and CIAT","Biovision")[i])
        logo.add_run("        ")
    p.para("Contents","Front Matter").paragraph_format.page_break_before=True
    word_index(p,r'TOC \o "1-3" \h \z \u',"Contents")
    p.para("Executive summary","Front Matter").paragraph_format.page_break_before=True
    p.para("This catalogue characterizes 39 entries across eight traditional leafy vegetable crops at Emmaloba and Essunza in Vihiga County. Three seasons, 234 nursery batches and 702 field beds connect seed germination, vegetative form, developmental dates, fruit and seed traits in one record. The crop chapters give complete entry profiles for researchers, seed stewards and field teams.")
    p.para("Germination extent and timing carried different information. Of the 234 batches, 207 reached half of seeds sown and 78 reached 90% during the recorded window. An earlier crossing among recorded germinants was about as common in the higher-percentage site batch as in the lower-percentage one. In the field, all 13 amaranth entries flowered earlier at Emmaloba in Season 1 and at Essunza in Season 2. All three spider plant entries flowered earlier at Emmaloba in all three seasons.")
    p.para("Recorded recognition traits and measured differences were complementary. Spider plant type distinguished Tall broad leaves from both Spread entries even where leaflet dimensions overlapped. Cowpea Sword-like leaves had narrower measured leaflets across the observed beds. Ethiopian kales and the *Cucurbita pepo* accession had wide first-flowering ranges, but their ranges responded differently when the most influential setting was omitted. These comparisons describe observed material across six site-seasons and give concrete candidates for verification in new trials.".replace("*",""))
    p.para("How to use the catalogue","Front Matter").paragraph_format.page_break_before=True
    p.para("Start in Chapter 4 to find a named entry or compare entries within a crop. The opening figure pairs the two sites separately for each season. Follow the entry profile from sowing through post-harvest. Its nursery table gives the exact count out of seeds sown, timing among the observed germinants and timing against the sown total. The last positive count defines the recorded window.")
    p.para("Use Chapter 3 to compare a particular trait, inspect definitions and assess evidence across crops. Field estimates are usually medians of three bed summaries. A profile range marked as a bed range spans the observed bed summaries in that setting. An equal-setting median gives each eligible setting one contribution. The assessment and measurement notes identify what the questionnaire asked, including direct values and later repeats.")
    p.para("The searchable companion provides the daily count series, detailed recorded descriptor combinations and bed-level evidence. The written report contains the principal comparisons, interpretation and all 39 profiles. The exhibit lists at the end give another route to tables and figures.")
    p.para("For example, compare Elanda’s recorded growth habit with its leaflet shape across the six settings. The habit identifies the entry among the observed cowpeas, while the shape varies. For a nursery comparison, read the germination percentage beside the first and last positive days. Half of seeds sown and half of recorded germinants use different denominators and can give different answers for the same batch.")
    p.para("When deciding what to evaluate next, check the observed range and the protocol note before comparing settings. A missing date may identify a question the seasonal form did not ask. A direct first-season measurement may represent a different observation level from a later repeat-based mean. Chapter 6 links these distinctions to follow-up measurements.")


def sowing_calendar(p):
    rows=[]
    dates=evidence("germination")["batches"]
    for (season,site),z in sorted(groups(dates,setting).items()):
        common, n=Counter(r["sowing_date"] for r in z).most_common(1)[0]
        display=lambda d:date.fromisoformat(d).strftime("%d %b %Y").lstrip("0")
        others=[]
        for day,rr in sorted(groups([r for r in z if r["sowing_date"]!=common],lambda r:r["sowing_date"]).items()):
            others.append(display(day)+" · "+", ".join(sorted(public(r["entry_name"]) for r in rr)))
        rows.append([season,site,display(common),n,"\n".join(others) if others else "None"])
    p.ref("Table"," gives sowing dates for each site and season, with all entry exceptions.")
    p.table("Nursery sowing calendar by site and season",["Season","Site","Most common date","Batches on that date","Entry exceptions"],
            rows,[13,24,30,25,82],"Each site and season has 39 batches. A site contrast includes the observed difference in sowing date as well as setting and planting-material history.")
    season_header_margins(p.doc.tables[-1])


def season_header_margins(table):
    cell=table.rows[0].cells[0]
    assert cell.text=="Season"
    props=cell._tc.get_or_add_tcPr()
    margins=props.find(qn("w:tcMar"))
    if margins is None:
        margins=OxmlElement("w:tcMar")
        props.append(margins)
    for side in ("left","right"):
        m=margins.find(qn("w:"+side))
        if m is None:
            m=OxmlElement("w:"+side)
            margins.append(m)
        m.set(qn("w:w"),"24")
        m.set(qn("w:type"),"dxa")


def introduction_and_methods(p):
    p.heading("1 Introduction",new=True)
    sourced(p,"An analysis of a 2018 survey of 431 households in Vihiga identified local markets, farm-saved seed and exchanges with other farmers or relatives as the predominant reported seed sources for six commonly cultivated African leafy vegetables (Wild, 2022). A seed or crop name helps locate planting material, while a documented phenotype establishes what was observed after it was planted.", "wild")
    sourced(p,"Trait inventories can reveal distinctions that names alone leave open. For example, Ngomuo et al. (2017) documented variation in jute mallow leaf form, stem colour and reproductive traits across accessions. A catalogue that follows individual entries across several settings adds a second dimension to this description. It shows which recorded features recur and which shift with the observed site and season.", "ng")
    p.para("This study documents nursery germination, vegetative and reproductive development, and seed traits for 39 entries across eight crops. It describes how timing and measured traits varied among entries and settings, identifies combinations that can help recognise entries, and records where sampling or questionnaire changes affect comparisons. The report supports entry selection for further evaluation and the interpretation of named planting material in Vihiga.")
    p.heading("2 Materials and methods",new=True)
    p.heading("2.1 Sites and field design",2)
    p.para("The study took place at Emmaloba in Luanda Sub-county and Essunza in Emuhaya Sub-county, Vihiga County, Kenya. Each of the three seasons included both sites. In each of the six settings, all 39 entries were randomized to beds within each of three complete spatial blocks. This gave 117 beds per setting and 702 beds overall. Randomization was repeated between seasons. Field assessments within a season refer to the same bed for an entry, site and block.")
    x=p.para("The experimental field unit was the bed. Plants, leaves, fruits, pods and seeds sampled from it were subsamples. The nursery unit was the tray batch for an entry, site and season. The one batch in each such combination supplied its three field beds. The seasonal material was regenerated. A seasonal contrast can therefore reflect both changes in setting and changes in planting material.")
    comment(p.doc,x,"Add confirmed season names and dates, plot and bed dimensions, spacing, orientation, randomization procedure, and crop-specific field management.")
    sowing_calendar(p)
    p.heading("2.2 Collection and seasonal instruments",2)
    x=p.para("The entry register uses the labels in the deployed choice lists and gives accession codes where recorded. Crop names identify the recorded crop groups. The questionnaire logic defines which stages, questions and response choices applied to a crop in each season. Source records, interpreted units, approved corrections and exclusions are traceable in the governed release v1.0.0.")
    comment(p.doc,x,"Add verified acquisition history, regeneration records and seed storage details where available. Confirm credits and deposit details before release.")
    p.para("Vegetative measurements used ten paired dimensions per bed, recorded on the crop-specific leaf, blade or leaflet. The jute mallow leaf and architecture measurements refer to 50% flowering. Direct inflorescence stalk and pumpkin vine measurements in Season 1 were kept distinct from means of the later repeated samples. Pumpkin seed dimensions used a direct pair per sampled fruit in Season 1 and ten seeds within each sampled fruit in Seasons 2 and 3. Three fruits contributed per bed. Crop-specific sampling depths and the exact roles of Fruit, Seed and Post-harvest appear beside their Results.")
    x=p.para("Daily nursery records contain cumulative germination from the first count day through the entered last-germination day. First and last positive count increments establish the observed events for the summaries. The separately entered Day 2 for the Livokoi batch at Essunza in Season 1 is preserved alongside the Day 3 count-based onset. Four earlier-form cowpea nursery submissions in Season 1 retain bounded instrument-provenance uncertainty.")
    comment(p.doc,x,"Add the confirmed tray format, substrate, sowing and counting procedures, and observer training if recorded. The report’s observation window is defined by the recorded daily series.")
    p.heading("2.3 Data summaries and comparisons",2)
    p.heading("2.3.1 Nursery extent and timing",3)
    sourced(p,"Each batch percentage is the final cumulative count divided by seeds sown. Mean germination time uses the day of each newly recorded germinant and is conditional on the recorded germinants. Thresholds use either seeds sown or the batch’s final recorded germinants as explicitly labelled. A crossing falls after the preceding count day through the first count day meeting the threshold (Onofri et al., 2022). An unreached threshold has no crossing time. Daily displays end at the recorded boundary.", "on")
    p.para("Within crops, the matched descriptive site difference subtracts Essunza from Emmaloba for the same entry and season. The fitted nursery comparison uses one germinated and remaining count per batch in an additive quasi-binomial model with entry and site-season terms. The comparison uses crops with at least 10 residual degrees of freedom. Entry contrasts average the fitted probabilities equally across the six settings and report percentage-point differences. Pairwise 95% limits are Bonferroni simultaneous within crop. Holm adjustment applies separately to the overall crop tests. One batch per entry and setting leaves entry-by-setting variation inseparable from batch variation.")
    p.heading("2.3.2 Field measurements and developmental intervals",3)
    p.para("Valid subsamples are summarized within each bed. Paired length-to-breadth ratios are calculated on each paired observation first. Later pumpkin seeds are summarized within fruit before fruits receive equal weight within bed. Setting medians summarize the bed values. Observed minimum and maximum describe spread among contributing beds, and interquartile range describes middle-50% spread at the stated sampling level. Compact profile summaries use the median of eligible setting medians. Any pooled bed median is separately labelled.")
    p.para("Days after sowing are measured from the date of the linked nursery batch. Intervals subtract the two dates on the same bed before summarization. Pumpkin onset refers to the first female flower, and its first harvest refers to commercial stage. The maturity event uses colour change in more than half the plants where requested. Date, categorical state and quantitative measurement summaries retain the eligibility and sample support of the original question.")
    p.heading("2.3.3 Recorded descriptor agreement",3)
    p.para("A multiple-selection response is the complete recorded set. Agreement is the share of eligible bed pairs with identical full responses, comparing beds within an entry and setting, within an entry across settings, or across different entries and settings. Settings and eligible entry pairs receive equal weight. Comparisons are split where offered choices change. Field variation and cross-setting differences are descriptive.")


def identification(p):
    p.heading("3 Results",new=True)
    p.heading("3.1 Identification and evidence coverage",2)
    ev=evidence("synthesis")
    coverage=coverage_read()
    by=groups(ev["entries"],lambda r:r["species_group"])
    p.para("All 39 entries contributed six nursery batches and 18 field beds. The same roster was present at both sites in all three seasons. All 702 beds contributed Vegetative, Inflorescence, Seed and Post-harvest assessments. The 468 beds for the seven non-amaranth crops contributed Fruit assessments.")
    p.ref("Table"," gives the full entry register by crop.")
    p.table("Entry register for the Vihiga characterization collection",["Crop","Entries","Recorded entry names"],
            [[public(c),len(rows),"\n".join(public(r["entry_name"]) for r in rows)] for c,rows in by.items()],[36,18,120],
            "The site and season roster is shared. Chapter 4 gives the recorded form labels where they differ from the display name.")
    p.ref("Table"," gives the assessment counts by crop.")
    p.table("Nursery and field assessment coverage",["Crop","Nursery batches","Field beds","Fruit assessments"],
            [[public(c),len(rows)*6,len(rows)*18,sum(coverage[x["entry_name"]]["stages"]["fruit"][1] for x in rows)] for c,rows in by.items()],
            [58,38,39,39],"Each eligible field assessment contributes one record per bed. The Fruit assessment did not apply to amaranth.")


def append(p,path,section=None):
    """Carry paragraphs, tables, drawings and native exhibit links into the report."""
    source=Document(path)
    id_map={}
    image_map={}
    offsets=p.n.copy()
    added=Counter()
    primary=secondary=0
    major_seen=False
    source_refs={f.get(qn("w:instr")).split()[1] for f in source.element.xpath(".//w:fldSimple")
                 if f.get(qn("w:instr")).startswith("REF ")}
    for element in source.element.body:
        if element.tag==qn("w:sectPr"):
            continue
        style=element.find("w:pPr/w:pStyle",element.nsmap)
        sty=style.get(qn("w:val")) if style is not None else None
        text="".join(element.xpath("./w:r/w:t/text()"))
        if sty=="Caption" and text.startswith("VIHIGA TLV CATALOGUE"):
            continue
        if sty=="Title":
            continue
        node=deepcopy(element)
        if sty=="Heading2" and text=="4.1 African nightshade":
            br=node.find("w:pPr/w:pageBreakBefore",node.nsmap)
            if br is not None:
                br.getparent().remove(br)
        if section and sty in ("Heading1","Heading2","Heading3"):
            if sty=="Heading1":
                major_seen=True
            if sty=="Heading1" or not major_seen:
                primary+=1
                secondary=0
                level=3
                number=f"3.{section}.{primary}"
            else:
                secondary+=1
                level=4
                number=f"3.{section}.{primary}.{secondary}"
            node.find("w:pPr/w:pStyle",node.nsmap).set(qn("w:val"),f"Heading{level}")
            first=next(node.iter(qn("w:t")))
            first.text=number+" "+first.text
        for item in node.xpath(".//w:commentRangeStart|.//w:commentRangeEnd|.//w:commentReference"):
            item.getparent().remove(item)
        for item in node.xpath(".//w:bookmarkStart|.//w:bookmarkEnd"):
            old=item.get(qn("w:id"))
            if old not in id_map:
                id_map[old]=p.next_bookmark
                p.next_bookmark+=1
            item.set(qn("w:id"),str(id_map[old]))
        for item in node.xpath(".//a:blip"):
            key=item.get(qn("r:embed"))
            if key not in image_map:
                image_map[key]=p.doc.part.get_or_add_image(BytesIO(source.part.related_parts[key].blob))[0]
            item.set(qn("r:embed"),image_map[key])
        for item in node.xpath(".//wp:docPr"):
            item.set("id",str(p.next_drawing))
            p.next_drawing+=1
        for item in node.xpath(".//w:fldSimple"):
            instruction=item.get(qn("w:instr"))
            bits=instruction.split()
            val=next(item.iter(qn("w:t")))
            if bits[0]=="SEQ":
                kind=bits[1]
                added[kind]+=1
                val.text=str(offsets[kind]+added[kind])
            elif bits[0]=="REF":
                kind,num=re.search(r"(Table|Figure)(\d+)$",bits[1]).groups()
                val.text=f"{kind} {offsets[kind]+int(num)}"
            else:
                raise ValueError(instruction)
        for item in node.xpath(".//w:bookmarkStart"):
            name=item.get(qn("w:name"))
            if name not in source_refs:
                kind,num=re.search(r"(Table|Figure)(\d+)$",name).groups()
                lead=p.para()
                lead.paragraph_format.keep_with_next=True
                field(lead,f"REF {name} \\h",f"{kind} {offsets[kind]+int(num)}")
                lead.add_run(" gives the crop-level nursery summaries.")
        p.doc.element.body.insert(len(p.doc.element.body)-1,node)
    p.n.update(added)


def discussion_and_use(p):
    p.heading("5 Discussion",new=True)
    p.heading("5.1 Recognition depends on the trait",2)
    sourced(p,"The catalogue separates repeatable recognition cues from traits that vary enough to blur an entry’s distinction. Elanda’s Twining habit was recorded on all 18 beds, while its leaflet-shape response differed between settings. Tall broad leaves was the only spider plant scored Upright, yet its leaflet breadth overlapped the two Spread entries. In jute mallow, the stem-colour distinction between the Green stem and Red stem entries coexisted with overlapping leaf geometry and overlapping fruit dimensions. Morphological characterization of a larger jute mallow collection likewise distinguished stem, leaf and fruit characters (Ngomuo et al., 2017). In Vihiga, the setting records show which characters remain useful when other traits overlap.", "ng")
    p.para("For identification, these results favour a short combination of independently described traits. Cowpea Sword-like leaves is distinguished by its consistently narrow leaflets in these beds. Livokoi and Amaranthus spinosus GBK 054186M1 overlap in leaf length but separate in recorded 1,000-seed mass. Seed mass adds a comparison at a different stage, with seed moisture and storage conditions relevant to future confirmation. These observations describe the material evaluated and support targeted checks of entry identity.")
    sourced(p,"In a worldwide spider plant collection, Sogbohossou et al. (2019) combined morphological descriptions with separate laboratory nutrient measurements. The Vihiga plant-type and leaflet contrasts provide field recognition cues. Nutritional comparisons require assays of the edible tissue. The flowering calendars also use different starting points. The Vihiga catalogue measures from sowing, while Sogbohossou et al. measured from germination.", "so")
    p.heading("5.2 Germination extent and field timing answer different questions",2)
    sourced(p,"A batch can have a rapid early rise while leaving many of the sown seeds without recorded germination. The near-even split of earlier, later and tied half-of-recorded-germinants crossings among site pairs shows why an endpoint percentage alone cannot guide nursery scheduling. In pumpkin, the fitted difference between Cucurbita pepo GBK 054190M1 and Pumpkin A describes an average across six settings. Their observed order reversed at Essunza in Season 2, and the overall pumpkin result was sensitive to omitting that setting. The short count windows and the absence of independently replicated trays constrain both estimates. Standardized end-of-monitoring dates and replicate trays would support a time-to-event analysis that separates delayed events from unobserved follow-up (Onofri et al., 2022).", "on")
    p.para("Early field flowering also has crop-specific implications. All amaranth entries changed the direction of the site contrast between Seasons 1 and 2, whereas all spider plant entries flowered earlier at Emmaloba in all three seasons. The first female flowering range in the Cucurbita pepo accession remained 48 days after its most influential setting was omitted. For Ethiopian kales the comparable range fell to eight days. These contrasts are a basis for designing staggered observations or follow-up trials. Timing of flowering and commercial harvest describes the crop calendar, while the quantity and quality of edible leaf harvest require their own measurements.")
    p.heading("5.3 Measurement design governs comparisons",2)
    p.para("A change in measurement depth changes what a bed value represents. The first-season pumpkin seed dimensions describe direct fruit-level observations. The later seasons characterize seeds within each fruit and variation among fruits. Averaging over the three fruits preserves the bed as the experimental unit and the two spread estimates show where heterogeneity arises. The uniform first-season stalk lengths, narrow kale leaf readings and Wakamba maturity date illustrate a related principle. Keeping the observed values visible beside their sensitivity comparisons makes their effects on the reported summaries inspectable.")
    sourced(p,"Crop descriptor guidance emphasizes the object measured, developmental stage, units and sample selection (Bioversity International, 2007). In jute mallow, measurements at 50% flowering put height and canopy breadth on a shared developmental basis. In pumpkin, retaining the two seasonal protocols keeps the changes in sampling depth visible. Those distinctions matter when reusing the catalogue to design repeat measurements.", "bio")
    sourced(p,"The catalogue documents phenotypic diversity in named material in Vihiga, where the 2018 household survey recorded several local seed channels (Wild, 2022). That documentation can help seed stewards compare entries before regeneration, researchers define contrasting material for validation and field teams plan stage-specific observations. Seed regeneration between seasons and the two selected sites define the scope of the comparisons. Molecular relatedness, local adaptation and selection response require separate evidence.", "wild")
    p.heading("6 Use limits and future evaluation",new=True)
    p.para("Use the observed trait combinations as reference descriptions for these entries and settings. For seed production or agronomic decisions, carry the actual batch counts, observed range, stage of measurement and sample support into the comparison. Where a single setting accounts for much of an apparent contrast, prioritize a trial that repeats the measurement across independently replicated settings.")
    p.ref("Table"," links the findings and evidence boundaries to follow-up measurements.")
    p.table("Follow-up evaluation informed by the catalogue",
            ["Question","Basis in this catalogue","Future evaluation"],
            [["Nursery performance","Extent and pace describe different aspects of germination. One batch per setting and entry.","Replicate trays, record seed lot and handling, use a common observation schedule and record the final monitoring date."],
             ["Field establishment and leaf harvest","The field calendar starts from linked sowing dates. Edible leaf yield and quality were outside the measured outcomes.","Track transplant survival and repeated edible leaf harvest with a consistent harvest criterion."],
             ["Recognition and phenotypic variation","Some descriptors distinguish entries despite overlap in dimensions.","Repeat clear descriptors across observers and settings. Record labelled photographs and reference material."],
             ["Seed production and identity","Nested fruit and seed measurements show several sources of variation.","Retain fruit and seed hierarchy, document moisture at weighing and record generation and storage."],
             ["Season and planting material","Seeds were regenerated between seasons. Locations were deliberately selected.","Use documented seed lots across multiple seasons and locations with comparable protocols."],
             ["Unresolved records","Some values have disproportionate effects or uncertain field interpretation.","Verify source dates, direct measurements and recorded sex categories with the field team. Preserve provenance for any correction."]],
            [40,63,71],"These evaluations require new observations or source confirmation.")
    p.heading("7 Conclusion",new=True)
    p.para("The Vihiga collection contains entries that are distinguishable by recorded trait combinations and entries whose measured ranges overlap despite different names or descriptor states. Connecting nursery batches, field beds and sampled organs makes those distinctions interpretable. It also shows where the comparison changes with the setting, the observation window or the measurement protocol. The catalogue gives each entry a traceable baseline for conservation, field verification and targeted evaluation.")
    p.para("References","Front Matter").paragraph_format.page_break_before=True
    for key in ("bio","ng","on","so","wild"):
        reference,url=REFS[key]
        para=p.para(reference)
        comment(p.doc,para,url)
    p.para("List of figures","Front Matter").paragraph_format.page_break_before=True
    word_index(p,r'TOC \h \z \f F \l "1-1"',"List of figures")
    p.para("List of tables","Front Matter").paragraph_format.page_break_before=True
    word_index(p,r'TOC \h \z \f T \l "1-1"',"List of tables")


def build():
    p=FruitProof("Vihiga TLV characterization catalogue","report")
    p.next_bookmark,p.next_drawing=10000,100
    front_matter(p)
    introduction_and_methods(p)
    identification(p)
    for i,(name,label) in enumerate(SECTIONS,2):
        p.heading(f"3.{i} {label}",2,new=True)
        append(p,OUT/f"{name}-section.docx",section=i)
    p.heading("4 Crop and entry catalogue",new=True)
    append(p,WORD)
    discussion_and_use(p)
    assert exhibit_index_entries(p.doc)==sum(p.n.values())
    with TemporaryDirectory(dir=OUT) as d:
        f=Path(d)/REPORT.name
        p.doc.save(f)
        result=Document(f)
        el=result.element
        fields=[x.get(qn("w:instr")).split() for x in el.xpath(".//w:fldSimple")]
        captions=Counter(parts[1] for parts in fields if parts[0]=="SEQ")
        refs={parts[1] for parts in fields if parts[0]=="REF"}
        bookmarks=el.xpath(".//w:bookmarkStart")
        names={b.get(qn("w:name")) for b in bookmarks}
        assert names==refs,(names-refs,refs-names)
        assert len(bookmarks)==len({b.get(qn("w:id")) for b in bookmarks})
        assert captions==p.n and len(result.tables)==p.n["Table"]
        assert len(result.inline_shapes)==p.n["Figure"]+3
        assert len([x for x in result.paragraphs if re.match(r"4\.\d+\.\d+ ",x.text)])==39
        assert all(c.author==AUTHOR and c.initials=="TA" for c in result.comments)
        assert "Â·" not in el.xml and "\ufffd" not in el.xml
        f.replace(REPORT)
    print(dict(p.n),len(result.comments),"comments",REPORT)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--index-from-pdf",nargs=3,type=Path,metavar=("WORD","PDF","OUTPUT"))
    args=parser.parse_args()
    if args.index_from_pdf:
        word,pdf,output=args.index_from_pdf
        if output.resolve()==word.resolve() or not output.resolve().is_relative_to(OUT):
            parser.error("The indexed Word output must be a separate file inside TLV_CATALOGUE_BUILD.")
        link_exhibit_lists(word,pdf,output)
    else:
        build()
