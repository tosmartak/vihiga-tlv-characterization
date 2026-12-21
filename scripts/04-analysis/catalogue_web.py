"""Assemble the local companion from the governed R display export and current Word.

This is presentation code. It does not clean data or fit analytical models.
"""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
from copy import deepcopy
import csv
import html
import json
import re
import shutil
from lxml import etree as E

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
N = {'w': W}
SOURCE = 'outputs/catalogue/revision/print-proof/vihiga-tlv-catalogue-revised.docx'
SOURCE_HASH = '5d0159f919e935320525f5d165b649902417e5571dad02acabcc30baa78e6dea'
# The public browser payload retains its verified scientific-source hash.
# C248 changes reader navigation and separates the existing supplement only.
EDITORIAL_SOURCE_HASH = '22e1c2c7b27e2f679ce4a7638ea6b96d20c9a0b9fddddff3e2a16d9e78fec258'
SUPPLEMENT_SOURCE = 'outputs/catalogue/revision/print-proof/vihiga-tlv-catalogue-supplement-revised.docx'
SUPPLEMENT_HASH = '70e1bec011b1b0b9760e42da465a112f82f28fb1b6243010aec7f201f7d2cd5f'


def report_nodes(source):
    """Read the reviewed scientific tables from combined or separated sources."""
    payload=Path(source).read_bytes();digest=sha256(payload).hexdigest()
    assert digest in {SOURCE_HASH,EDITORIAL_SOURCE_HASH}, 'The report changed. Review its current content before rebuilding.'
    with ZipFile(source) as z:doc=E.fromstring(z.read('word/document.xml'))
    nodes=list(doc.find('w:body',N))[:-1]
    if digest==EDITORIAL_SOURCE_HASH:
        supplement=Path(SUPPLEMENT_SOURCE)
        assert sha256(supplement.read_bytes()).hexdigest()==SUPPLEMENT_HASH,'The separate supplement changed; review it before rebuilding.'
        with ZipFile(supplement) as z:doc=E.fromstring(z.read('word/document.xml'))
        nodes.extend(list(doc.find('w:body',N))[:-1])
    return nodes
TOPICS = [
    dict(id='overview', title='Characterization overview', section='3.2.1', figures=[2], tables=['9']),
    dict(id='nursery', title='Nursery germination', section='3.2.2', figures=[3], tables=['S1', 'S2']),
    dict(id='vegetative', title='Vegetative characteristics', section='3.2.3', figures=[4, 5], tables=['10', 'S3', 'S4']),
    dict(id='flowering', title='Flowering timing', section='3.2.4', figures=[6], tables=['S5']),
    dict(id='fruit', title='Fruit and reproductive development', section='3.2.5', figures=list(range(7, 12)), tables=['11', '12', 'S6', 'S7']),
    dict(id='architecture', title='Plant architecture', section='3.2.6', figures=[12, 13, 14], tables=['13']),
    dict(id='seed', title='Post-harvest seed characteristics', section='3.2.7', figures=[15], tables=['S8', 'S2']),
]
AMARANTH_TOPICS = [
    dict(id='overview', title='Characterization overview', section='3.3.1', figures=[], tables=['14','15','16','17','18']),
    dict(id='nursery', title='Nursery germination', section='3.3.2', figures=list(range(16,21)), tables=['S9','S10','S11','S12']),
    dict(id='vegetative', title='Vegetative characteristics', section='3.3.3', figures=list(range(21,25)), tables=['19','S13','S14','S4']),
    dict(id='flowering', title='Flowering and inflorescence', section='3.3.4', figures=list(range(25,29)), tables=['S15','S16']),
    dict(id='architecture', title='Plant architecture', section='3.3.5', figures=[29], tables=['S17']),
    dict(id='shattering', title='Seed shattering', section='3.3.6', figures=[30], tables=['18']),
    dict(id='seed', title='Post-harvest seed characteristics', section='3.3.7', figures=[31,32], tables=['S18','S10']),
]
PUMPKIN_TOPICS = [
    dict(id='overview', title='Characterization overview', section='3.8.1', figures=[], tables=[str(n) for n in range(43,54)]),
    dict(id='nursery', title='Nursery germination', section='3.8.2', figures=[114,115,116], tables=['S69','S70','S11','S53']),
    dict(id='vegetative', title='Vegetative characteristics', section='3.8.3', figures=list(range(117,122)), tables=['S71','S72','S4']),
    dict(id='flowering', title='Flowering and inflorescence', section='3.8.4', figures=[122,123,124], tables=['S65','S53']),
    dict(id='fruit', title='Fruit and reproductive development', section='3.8.5', figures=list(range(125,134)), tables=['47','S66','S67','S73','S74']),
    dict(id='organs', title='Seed and seed-bearing organs', section='3.8.6', figures=list(range(134,150)), tables=['51','S75','S76','S77','S78']),
    dict(id='seed', title='Post-harvest seed characteristics', section='3.8.7', figures=[150,151], tables=['S68','S53']),
]
COWPEA_TOPICS = [
    dict(id='overview', title='Characterization overview', section='3.4.1', figures=[], tables=[str(n) for n in range(20,25)]),
    dict(id='nursery', title='Nursery germination', section='3.4.2', figures=[33,34], tables=['S19','S20','S21','S11']),
    dict(id='vegetative', title='Vegetative characteristics', section='3.4.3', figures=list(range(35,40)), tables=['S22','S23','S4']),
    dict(id='flowering', title='Flowering and inflorescence', section='3.4.4', figures=[40,41], tables=['S24','S20']),
    dict(id='fruit', title='Fruit and reproductive development', section='3.4.5', figures=list(range(42,50)), tables=['S25','S26','S27','S28']),
    dict(id='organs', title='Seed shape and eye colour', section='3.4.6', figures=[50], tables=['24'], default_metric='descriptor:seed_shape'),
    dict(id='seed', title='Post-harvest seed characteristics', section='3.4.7', figures=[51,52], tables=['S29','S20']),
]
CROTALARIA_TOPICS = [
    dict(id='overview', title='Characterization overview', section='3.5.1', figures=[], tables=[str(n) for n in range(25,30)]),
    dict(id='nursery', title='Nursery germination', section='3.5.2', figures=[53,54], tables=['S30','S31','S11','S20']),
    dict(id='vegetative', title='Vegetative characteristics', section='3.5.3', figures=list(range(55,60)), tables=['S32','S33','S20','S4']),
    dict(id='flowering', title='Flowering and inflorescence', section='3.5.4', figures=[60], tables=['S34','S20']),
    dict(id='fruit', title='Fruit and reproductive development', section='3.5.5', figures=list(range(61,68)), tables=['S35','S36','S37','S38']),
    dict(id='organs', title='Seed and seed-bearing organs', section='3.5.6', figures=[68], tables=['S39','S40'], default_metric='seeds_per_reproductive_unit_mean'),
    dict(id='seed', title='Post-harvest seed characteristics', section='3.5.7', figures=[69,70], tables=['S41','S20']),
]
ETHIOPIAN_KALES_TOPICS = [
    dict(id='overview', title='Characterization overview', section='3.6.1', figures=[], tables=[str(n) for n in range(30,36)]),
    dict(id='nursery', title='Nursery germination', section='3.6.2', figures=[71], tables=['S42','S20']),
    dict(id='vegetative', title='Vegetative characteristics', section='3.6.3', figures=list(range(72,76)), tables=['S43','S20','S4']),
    dict(id='flowering', title='Flowering and inflorescence', section='3.6.4', figures=[76,77,78], tables=['S44','S45']),
    dict(id='fruit', title='Fruit and reproductive development', section='3.6.5', figures=list(range(79,85)), tables=['S46','S47','S48','S42']),
    dict(id='organs', title='Plant architecture and seeds per silique', section='3.6.6', figures=list(range(85,89)), tables=['S49','S50'], default_metric='plant_height_cm_mean'),
    dict(id='seed', title='Post-harvest seed characteristics', section='3.6.7', figures=[89,90], tables=['S51','S20']),
]
JUTE_MALLOW_TOPICS = [
    dict(id='overview', title='Characterization overview', section='3.7.1', figures=[], tables=[str(n) for n in range(36,43)]),
    dict(id='nursery', title='Nursery germination', section='3.7.2', figures=[91,92,93], tables=['S52','S53','S54','S11']),
    dict(id='vegetative', title='Vegetative characteristics at 50% flowering', section='3.7.3', figures=list(range(94,99)), tables=['S55','S56','S53','S4']),
    dict(id='flowering', title='Flowering and inflorescence', section='3.7.4', figures=[99,100], tables=['S57','S52','S53']),
    dict(id='fruit', title='Fruit and reproductive development', section='3.7.5', figures=list(range(101,107)), tables=['S58','S59','S60','S61','S52']),
    dict(id='architecture', title='Plant architecture at 50% flowering', section='3.7.6', figures=list(range(107,112)), tables=['S62','S63']),
    dict(id='seed', title='Post-harvest seed characteristics', section='3.7.7', figures=[112,113], tables=['S64','S53']),
]
SPIDER_PLANT_TOPICS = [
    dict(id='overview', title='Characterization overview', section='3.9.1', figures=[], tables=[str(n) for n in range(54,62)]),
    dict(id='nursery', title='Nursery germination', section='3.9.2', figures=[152,153], tables=['S84','S80','S11','S85']),
    dict(id='vegetative', title='Vegetative characteristics', section='3.9.3', figures=list(range(154,159)), tables=['S86','S87','S80','S4']),
    dict(id='flowering', title='Flowering and inflorescence', section='3.9.4', figures=[159,160], tables=['S79','S80','S84']),
    dict(id='fruit', title='Fruit and reproductive development', section='3.9.5', figures=list(range(161,169)), tables=['S81','S82','S88','S89','S84']),
    dict(id='architecture', title='Plant architecture', section='3.9.6', figures=[169], tables=['S90','S91']),
    dict(id='seed', title='Post-harvest seed characteristics', section='3.9.7', figures=[170,171], tables=['S80','S83']),
]
SYNTHESIS_TOPICS = [
    dict(id='nursery', title='Nursery germination', section='3.10.1', figures=[172], tables=['62','63','64','S11','S12','S21','S31','S54','S70','S85']),
    dict(id='flowering', title='Flowering and inflorescence', section='3.10.2', figures=[173,174], tables=['65','66','S92','S5','S16','S45']),
    dict(id='leaf', title='Sources of leaf variation', section='3.10.3', figures=[175], tables=['S4','S43']),
    dict(id='architecture', title='Coordinated plant responses', section='3.10.4', figures=[176], tables=['S93','S63']),
    dict(id='reproductive', title='Reproductive structures and seeds', section='3.10.5', figures=[177,178], tables=['67','68','S27','S28','S37','S38','S39','S48','S50','S75','S77','S88','S89']),
    dict(id='responses', title='Trait-specific site responses', section='3.10.6', figures=[179,180], tables=['69','70','S2','S10','S20','S53','S80']),
    dict(id='descriptors', title='Descriptor consistency and recognition', section='3.10.7', figures=[181], tables=['71','72','S94','S95','S23','S33']),
]

def synthesis_modes():
    def mode(id,topic,label,dataset,kind,unit,note,fixed=False,entry=True):
        return dict(id=id,topic=topic,label=label,dataset=dataset,kind=kind,unit=unit,note=note,fixed=fixed,entry=entry)
    paired='Differences are Emmaloba minus Essunza. Positive values mean a higher numerical value at Emmaloba; they do not indicate agronomic superiority or statistical significance.'
    parts='Shares partition squared deviations from each entry’s mean among sampled organs within beds, bed means within settings and setting means within entries. Crop shares pool squared deviations, so entries with greater variation contribute more. They are descriptive shares, not fitted or genetic variance components. Each complete partition uses all six settings; filtering selects existing partitions and does not recalculate them.'
    return [
        mode('extent','nursery','Final germination: site medians and IQR','nursery_extent','profile','%', 'Final germination uses each batch’s actual seeds-sown denominator through its last recorded new germination. Symbols show medians across entry batches; capped lines span their first and third quartiles, not confidence intervals. Single-entry selections have no among-entry IQR.'),
        mode('pace','nursery','Count-weighted germination timing','nursery_pace','profile','days after sowing','Each batch mean weights days by newly recorded germinants. Symbols show the median batch mean and lines the IQR among entry batches. Timing concerns germinants within the recorded observation window; it does not establish the time of later unrecorded germination.'),
        mode('nursery-difference','nursery','Matched entry differences in final germination','nursery_difference','difference','percentage points',paired+' Each crop symbol is the median of matched entry differences, calculated before aggregation. Capped lines span the smallest and largest matched entry differences; the coloured line joins zero to the median. These are observed ranges, not confidence intervals. The median difference is not the difference between separate site medians.'),
        mode('ranges','flowering','First-flowering range and omitted-setting sensitivity','flowering_ranges','range','days','Filled symbols show the latest minus earliest of six setting medians, each based on three beds. Open symbols show the smallest range after omitting one setting at a time; the connecting line joins two calculations, not an uncertainty interval. All six settings remain in the principal result. Pumpkin uses first female flowering.',True),
        mode('stalks','flowering','Later-season inflorescence stalk differences','stalks','difference','cm',paired+' Each site value is the median of three ten-stalk bed means. Season 1 direct records are retained separately in Table 66; no sampled stalk IQR is inferred for that season.'),
        mode('leaf-crop','leaf','Leaf variation by crop and measurement','leaf_parts','parts','%',parts,True,False),
        mode('leaf-entry','leaf','Leaf variation for every entry','leaf_parts','entry-parts','%',parts,True),
        mode('leaf-sensitivity','leaf','Ethiopian kales: omitted-setting sensitivity','leaf_sensitivity','sensitivity','%',parts+' The reduced calculation omits Season 2 Emmaloba only. All eighteen beds remain in the principal result; S43 retains the original narrow leaf breadths.',True,False),
        mode('architecture','architecture','Paired height and canopy-breadth site differences','architecture','scatter-difference','cm',paired+' Each coordinate compares medians of three ten-plant bed means. Only ten entries with paired height and canopy breadth are eligible. Dashed rules indicate zero; quadrants show agreement, opposite directions or ties. Jute mallow was measured at 50% flowering. Canopy breadth describes lateral spread, not stem diameter.'),
        mode('dimensions','reproductive','Paired reproductive-organ breadth and length','organ_dimensions','geometry','cm','Each symbol is a bed mean of paired dimensions of the same fruit, pod or silique. Crop panels retain separate organs and scales. The dashed line marks equal dimensions, not a fitted relationship. Dedicated Spider plant pods were measured only in Seasons 2 and 3; the unspecified general organ-length series remains separate in its crop chapter. Sample counts accompany each observation.'),
        mode('fruit-mass','reproductive','Paired fruit length and maturity mass','fruit_mass','geometry-mass','cm and g','Each symbol pairs length and maturity mass of the same sampled fruits: ten per bed for African nightshade and Jute mallow, three for Pumpkin. Pumpkin measurements accompanied seed assessment; the other crops used fruit assessment. Scales differ among crops. No equality line, regression or yield estimate is shown.'),
        mode('seed-counts','reproductive','Counted seeds per sampled organ','seed_counts','bed-profile','seeds per organ','Bed means use separately sampled pods in Crotalaria, siliques in Ethiopian kales and fruits in Pumpkin. Organ types remain separate. Dimensional and seed-count pods or siliques are not paired by repeat position. These counts do not measure seed yield.'),
        mode('seed-mass','reproductive','Post-harvest mass of 1,000 seeds','seed_mass','pooled-profile','g','Symbols show medians of bed-level 1,000-seed masses; capped lines span the observed minimum and maximum. Crop summaries use all beds; choosing one crop shows its entries. All six settings remain in these summaries. The horizontal axis is logarithmic: equal distances represent equal ratios of seed mass. These are observed ranges, not confidence intervals or a ranking of seed quality.',True),
        mode('seeds-g','reproductive','Estimated seeds per gram','seeds_per_g','pooled-profile','seeds/g','Each bed estimate is 1,000 divided by its measured 1,000-seed mass before aggregation. Symbols show the median and observed range. Estimates concern seed number per fixed mass, not viable seeds, germination capacity or harvested yield. All six settings remain in the summaries. The horizontal axis is logarithmic: equal distances represent equal ratios.',True),
        mode('direction','responses','Site ordering across four outcomes','site_responses','direction','mixed units',paired+' For first flowering, a higher value means later flowering. Green plus, brown minus and grey equals show direction only. Exact differences are classified before rounding. The four outcomes have different units and are not combined into a performance score.'),
        mode('difference-germination','responses','Final germination: exact site differences','site_responses','magnitude','percentage points',paired+' Each point is one entry and season. First flowering uses days after sowing and first female flowering for Pumpkin; a negative flowering difference means earlier flowering at Emmaloba.'),
        mode('difference-flowering','responses','First flowering: exact site differences','site_responses','magnitude','days',paired+' Each point is one entry and season. First flowering uses days after sowing and first female flowering for Pumpkin; a negative flowering difference means earlier flowering at Emmaloba.'),
        mode('difference-leaf','responses','Leaf length: exact site differences','site_responses','magnitude','cm',paired+' Each point is one entry and season. First flowering uses days after sowing and first female flowering for Pumpkin; a negative flowering difference means earlier flowering at Emmaloba.'),
        mode('difference-mass','responses','Mass of 1,000 seeds: exact site differences','site_responses','magnitude','g',paired+' Each point is one entry and season. First flowering uses days after sowing and first female flowering for Pumpkin; a negative flowering difference means earlier flowering at Emmaloba.'),
        mode('patterns','descriptors','Patterns of descriptor variation','descriptor_periods','patterns','questions','Across the full collection, 65 crop-specific questions had unchanged response choices across all three seasons; each displayed bar covers the questions for its crop. Shared, entry-only, setting-level and within-setting classes are assigned in that order. Six further questions with changed choices are assessed in separate periods in S94. Crops had different questions and numbers of entries; shares do not rank biological diversity.',True,False),
        mode('agreement','descriptors','Descriptor agreement within and between entries','descriptor_periods','agreement','% agreement','Each row refers to a crop-specific question and a period with the same offered choices. Within-setting agreement compares beds of the same entry and setting; same-entry agreement compares settings; between-entry agreement compares different entries across settings with equal weighting. Ethiopian kales has one entry, so between-entry agreement is unavailable. Full definitions and seasonal periods are retained in S94.',True,False),
        mode('recognition','descriptors','Recurring descriptors and entry recognition','recognition','recognition','descriptors','The screen uses descriptors with unchanged choices and responses constant across all eighteen beds of an entry. A separating response or two-response combination occurs on no bed of another entry in the same crop. Four entries separate with one descriptor and nine additional entries with two; 25 share their constant profiles. Ethiopian kales has no same-crop comparator. This within-collection screen does not establish genetic identity, purity or recognition in unobserved environments; S95 retains the full screen.',True),
    ]

CROP_TOPICS = {'African Nightshade': TOPICS, 'Amaranth': AMARANTH_TOPICS, 'Pumpkin': PUMPKIN_TOPICS, 'Cowpea': COWPEA_TOPICS, 'Crotalaria': CROTALARIA_TOPICS, 'Ethiopian kales': ETHIOPIAN_KALES_TOPICS, 'Jute mallow': JUTE_MALLOW_TOPICS, 'Spider plant': SPIDER_PLANT_TOPICS}
TABLE_KEYS = {str(n) for n in range(1,73)} | {'S'+str(n) for n in range(1,96)}
FIGURE_NUMBERS = list(range(1,182))


def metric(key, label, unit, topic, figures, basis='One recorded value per bed', precision=1):
    return dict(key=key, label=label, unit=unit, topic=topic, figures=figures, basis=basis, precision=precision)


def metrics():
    out = []
    for prefix, topic, count, measures, figs in [
        ('leaf', 'vegetative', 10, [('length', 'Leaf blade length', 'cm'), ('width', 'Leaf blade breadth', 'cm'),
          ('length_width_ratio', 'Paired leaf length-to-breadth ratio', 'no units')], [4, 5]),
        ('fruit_slq', 'fruit', 10, [('length', 'Fruit length', 'cm'), ('width', 'Fruit breadth', 'cm'),
          ('length_width_ratio', 'Paired fruit length-to-breadth ratio', 'no units'), ('mass', 'Fruit mass at maturity', 'g')], [10, 11]),
        ('plant', 'architecture', 10, [('height', 'Plant height', 'cm'), ('breadth', 'Canopy breadth', 'cm'),
          ('height_breadth_ratio', 'Paired plant height-to-canopy ratio', 'no units')], [12, 14]),
    ]:
        for field, label, unit in measures:
            base = prefix + '_' + field + ('' if 'ratio' in field else '_cm' if unit == 'cm' else '_g')
            for suffix in ['mean', 'iqr']:
                precision = 2 if unit == 'no units' else 1
                out.append(metric(base + '_' + suffix, label + (' within-bed IQR' if suffix == 'iqr' else ''),
                    unit, topic, figs, ('IQR among' if suffix == 'iqr' else 'Mean of') + f' {count} sampled ' +
                    ('blades' if prefix == 'leaf' else 'fruits' if prefix == 'fruit_slq' else 'plants') + ' per bed', precision))
    for base, label, unit, count, topic, figs in [
        ('primary_branches_per_plant', 'Primary branches per plant', 'branches', 10, 'architecture', [13, 14]),
        ('reproductive_units_per_plant', 'Fruits per sampled plant', 'fruits', 3, 'fruit', [11]),
    ]:
        for suffix in ['mean', 'iqr']:
            out.append(metric(base + '_' + suffix, label + (' within-bed IQR' if suffix == 'iqr' else ''), unit,
                topic, figs, ('IQR among' if suffix == 'iqr' else 'Mean of') + f' {count} sampled plants per bed'))
    for key, label, topic, figures in [
        ('date_first_flower_das', 'First flowering', 'flowering', [6]),
        ('date_50_flowering_das', '50% flowering', 'flowering', [6]),
        ('first_to_50_flowering_days', 'First to 50% flowering', 'flowering', [6]),
        ('fruiting_date_das', '50% fruiting', 'fruit', [7]),
        ('maturity_date_das', 'Colour-change maturity', 'fruit', [7]),
        ('first_harvest_date_das', 'First harvest', 'fruit', [7]),
        ('last_harvest_date_das', 'Last harvest', 'fruit', [7]),
        ('flowering50_to_fruiting50_days', '50% flowering to 50% fruiting', 'fruit', [8]),
        ('fruiting50_to_maturity_days', '50% fruiting to colour-change maturity', 'fruit', [8]),
        ('first_flower_to_maturity_days', 'First flowering to colour-change maturity', 'fruit', [8]),
        ('first_flower_to_first_harvest_days', 'First flowering to first harvest', 'fruit', [8]),
        ('maturity_to_first_harvest_days', 'Colour-change maturity to first harvest', 'fruit', [8]),
        ('recorded_harvest_span_days', 'First to last recorded harvest', 'fruit', [8]),
    ]:
        out.append(metric(key, label, 'days after sowing' if key.endswith('_das') else 'days', topic,
            figures, 'Recorded event relative to sowing in the same bed' if key.endswith('_das') else 'Paired interval between events in the same bed', 0))
    out += [metric('seed_wt_1000', 'Mass of 1,000 seeds', 'g', 'seed', [15], 'One 1,000-seed mass measurement per bed', 2),
            metric('seeds_per_g', 'Estimated seeds per gram', 'seeds/g', 'seed', [15], '1,000 divided by the 1,000-seed mass in grams', 1)]
    return out


def amaranth_metrics():
    keep = {'date_first_flower_das','date_50_flowering_das','first_to_50_flowering_days','seed_wt_1000','seeds_per_g'}
    out = [deepcopy(m) for m in metrics() if m['key'].startswith('leaf_') or m['key'] in keep]
    for m in out:
        m['figures'] = [22,23,24] if m['topic']=='vegetative' else [25,26] if m['topic']=='flowering' else [31]
        if m['topic']=='vegetative':
            m['label']=m['label'].replace('Leaf blade','Leaf')
            m['basis']=m['basis'].replace('blades','leaves')+' (6th or 8th leaf)'
    for suffix in ['mean','iqr']:
        m = metric('plant_height_cm_'+suffix, 'Plant height'+(' within-bed IQR' if suffix=='iqr' else ''),
            'cm','architecture',[29], 'IQR among measured plants in each bed' if suffix=='iqr' else 'Mean of the plants measured in each bed')
        m['sample_count_key']='plant_height_cm_n_valid'
        m['sampling_note']='Between 1 and 10 plants were measured per bed. A single-plant bed has no estimable IQR; missing IQRs are not zeros.'
        out.append(m)
        m = metric('stalk_length_cm_'+suffix, 'Inflorescence stalk length'+(' within-bed IQR' if suffix=='iqr' else ''),
            'cm','flowering',[28], 'Season 1: one direct stalk-length record per bed. Seasons 2 and 3: ten sampled stalks per bed')
        m['sample_count_key']='stalk_length_cm_n_valid'
        m['sampling_note']='Season 1 direct records and later ten-stalk means have different measurement bases. Season 1 has no individual stalk sample or within-bed IQR.'
        out.append(m)
    return out


def pumpkin_metrics():
    keep = {'date_first_flower_das','date_50_flowering_das','first_to_50_flowering_days',
            'fruiting_date_das','maturity_date_das','first_harvest_date_das',
            'flowering50_to_fruiting50_days','fruiting50_to_maturity_days','first_flower_to_maturity_days',
            'first_flower_to_first_harvest_days','maturity_to_first_harvest_days','seed_wt_1000','seeds_per_g'}
    out = [deepcopy(m) for m in metrics() if m['key'].startswith('leaf_') or m['key'] in keep]
    no50 = 'The 50% flowering assessment was not collected for Pumpkin in Season 1; it is available in Seasons 2 and 3.'
    direct = 'Season 1 uses direct bed records without sampled-plant IQRs. Seasons 2 and 3 use three individually measured plants per bed.'
    nested = 'Season 1 has one reported seed-dimension pair per sampled fruit. Seasons 2 and 3 have ten seeds within each fruit. Bed means give three fruits equal weight.'
    for m in out:
        m['label'] = m['label'].replace('First flowering','First female flowering').replace('First to 50%','First female to 50%').replace('first flowering','first female flowering').replace('First harvest','First commercial harvest').replace('first harvest','first commercial harvest')
        m['figures'] = list(range(118,122)) if m['topic']=='vegetative' else [122,123] if m['topic']=='flowering' else list(range(125,129)) if m['topic']=='fruit' else [150]
        if m['topic']=='vegetative': m['basis'] += ' (6th or 8th leaf)'
        if m['key'] in ['date_50_flowering_das','first_to_50_flowering_days','flowering50_to_fruiting50_days']:
            m.update(sampling_note=no50, unavailable_note=no50, unavailable_label='Not assessed in Season 1')
        if m['key']=='maturity_to_first_harvest_days':
            m['sampling_note']='A negative interval means commercial harvest preceded the colour-change maturity threshold; the two assessments use different event definitions.'
    for base, label, unit, figs in [('main_vine_length_cm','Main vine length','cm',[129,130,132]),('laterals_per_plant','Laterals per plant','laterals',[129,131,132])]:
        for suffix in ['mean','iqr']:
            m=metric(base+'_'+suffix,label+(' within-bed IQR' if suffix=='iqr' else ''),unit,'fruit',figs,direct)
            m.update(sample_count_key=base+'_n_valid', sampling_note=direct, protocol='pumpkin_plants')
            if suffix=='iqr':m.update(unavailable_note=direct, unavailable_label='No sampled-plant IQR in Season 1')
            out.append(m)
    for base,label,unit,figs in [('fruit_length_cm','Fruit length','cm',[134,135]),('fruit_width_cm','Fruit breadth','cm',[134,135]),('fruit_length_width_ratio','Paired fruit length-to-breadth ratio','no units',[136]),('fruit_mass_g','Whole-fruit mass at maturity','g',[137,138]),('seeds_per_reproductive_unit','Counted seeds per fruit','seeds',[138,139]),('seeds_per_kg_fruit','Counted seeds per kilogram of whole fruit','seeds/kg',[140])]:
        for suffix in ['mean','iqr']:
            out.append(metric(base+'_'+suffix,label+(' within-bed IQR' if suffix=='iqr' else ''),unit,'organs',figs,('IQR among' if suffix=='iqr' else 'Mean of')+' three paired sampled fruits per bed'+('; fruit-specific seed count divided by its whole-fruit mass in kilograms' if base=='seeds_per_kg_fruit' else ''),2 if unit=='no units' else 1))
    for base,label,unit,figs in [('seed_length_cm','Seed length','cm',[141,142,143,146]),('seed_width_cm','Seed breadth','cm',[141,142,144,146]),('seed_length_width_ratio','Paired seed length-to-breadth ratio','no units',[145,147])]:
        for suffix in ['mean','iqr']:
            m=metric(base+'_'+suffix,label+(' IQR among fruit summaries' if suffix=='iqr' else ''),unit,'organs',figs,('IQR among three fruit summaries per bed' if suffix=='iqr' else 'Equal-weight mean of three fruit summaries per bed'),2)
            m.update(sample_count_key=base+'_n_valid',sampling_note=nested,protocol='pumpkin_seed');out.append(m)
        m=metric(base+'_within_fruit_iqr',label+' IQR within fruits (bed average)',unit,'organs',[146,147],'Equal-weight mean of three fruit-specific IQRs per bed; each fruit IQR uses ten individual seeds',2)
        m.update(sampling_note='Available in Seasons 2 and 3 only. This differs from the IQR among three fruit summaries. A zero IQR can coexist with a nonzero full range.',unavailable_note='Individual seeds were not measured in Season 1, so within-fruit IQRs are unavailable.',unavailable_label='No within-fruit IQR in Season 1',protocol='pumpkin_seed');out.append(m)
    return out


def cowpea_metrics():
    keep = {'date_first_flower_das','date_50_flowering_das','first_to_50_flowering_days',
            'fruiting_date_das','maturity_date_das','flowering50_to_fruiting50_days',
            'fruiting50_to_maturity_days','first_flower_to_maturity_days','seed_wt_1000','seeds_per_g'}
    out=[deepcopy(m) for m in metrics() if m['key'].startswith('leaf_') or m['key'] in keep]
    for m in out:
        if m['topic']=='vegetative':
            m['label']=m['label'].replace('Leaf blade','Leaflet').replace('leaf length','leaflet length')
            m['basis']=m['basis'].replace('blades','leaflets')
            m['figures']=[36,37,38,39]
            m.update(sample_table='leaf_samples', sample_key=m['key'].rsplit('_',1)[0], sample_kind='leaflets', sample_label=m['label'].replace(' within-bed IQR',''))
        else:m['figures']=[40] if m['topic']=='flowering' else [42,43] if m['topic']=='fruit' else [51]
        m['label']=m['label'].replace('50% fruiting','50% podding')
        if m['key'] in ['maturity_date_das','fruiting50_to_maturity_days','first_flower_to_maturity_days']:
            m['sampling_note']='One retained Wakamba record (Season 3, Essunza, Block 3) has a maturity date of 17 December 2026, or 455 days after sowing. Interpret the extended range alongside the calendar records in Supplementary Table S25.'
    for base,label,unit,figures,organ in [('pod_length_cm','Pod length','cm',[45],'pods'),('pod_width_cm','Pod breadth','cm',[46],'pods'),('pod_length_width_ratio','Paired pod length-to-breadth ratio','no units',[47],'pods'),('reproductive_units_per_plant','Pods per sampled plant','pods/plant',[48],'plants'),('pods_per_peduncle','Pods per sampled peduncle','pods/peduncle',[49],'peduncles')]:
        for suffix in ['mean','iqr']:
            m=metric(base+'_'+suffix,label+(' within-bed IQR' if suffix=='iqr' else ''),unit,'fruit',figures,('IQR among' if suffix=='iqr' else 'Mean of')+' ten sampled '+organ+' per bed',2 if unit=='no units' else 1)
            m['sample_count_key']=base+'_n_valid'
            m.update(sample_table='pod_samples' if organ=='pods' else 'plant_reproductive_samples' if organ=='plants' else 'peduncle_samples', sample_key=base, sample_kind=organ, sample_label=label)
            if organ!='pods':m['sampling_note']='Pod dimensions, pods per plant and pods per peduncle come from separate samples; their repeat positions do not identify a shared plant or organ.'
            out.append(m)
    return out


def crotalaria_metrics():
    out=[deepcopy(m) for m in cowpea_metrics() if not m['key'].startswith('pods_per_peduncle')]
    for m in out:
        m['label']=m['label'].replace('Leaflet','Leaf').replace('leaflet','leaf')
        m['basis']=m['basis'].replace('leaflets','leaves')
        if m.get('sample_kind')=='leaflets':m['sample_kind']='leaves'
        if 'sample_label' in m:m['sample_label']=m['sample_label'].replace('Leaflet','Leaf').replace('leaflet','leaf')
        m.pop('sampling_note',None)
        if m['topic']=='vegetative':m['figures']=[56,57,58,59]
        elif m['topic']=='flowering':m['figures']=[60]
        elif m['topic']=='seed':m['figures']=[69]
        elif m['key'].startswith('pod_length_width'):m['figures']=[66]
        elif m['key'].startswith('pod_length'):m['figures']=[64]
        elif m['key'].startswith('pod_width'):m['figures']=[65]
        elif m['key'].startswith('reproductive_units'):m['figures']=[67]
        else:m['figures']=[61,62]
        if m['topic']=='fruit':m['sampling_note']='Pod dimensions and pods per plant come from separate samples. The ten pods sampled for seed counts are also separate; repeat positions do not pair these collections.'
    for suffix in ['mean','iqr']:
        m=metric('seeds_per_reproductive_unit_'+suffix,'Seeds per sampled pod'+(' within-bed IQR' if suffix=='iqr' else ''),'seeds/pod','organs',[68],('IQR among' if suffix=='iqr' else 'Mean of')+' ten pods sampled for seed counts per bed')
        m.update(sample_count_key='seeds_per_reproductive_unit_n_valid',sample_table='seed_bearing_unit_samples',sample_key='seeds_per_reproductive_unit',sample_kind='seed-count pods',sample_label='Seeds per sampled pod',sampling_note='These seed-count pods were sampled separately from pods measured for dimensions. Repeat positions cannot be used to pair size and seed count. The retained Season 3 Essunza Block 2 Crotalaria lanceolata bed has a mean of 140.5 seeds per pod, with individual counts from 79 to 213 (Supplementary Table S40).')
        out.append(m)
    return out


def ethiopian_kales_metrics():
    keep={'date_first_flower_das','date_50_flowering_das','first_to_50_flowering_days','fruiting_date_das','maturity_date_das','flowering50_to_fruiting50_days','fruiting50_to_maturity_days','first_flower_to_maturity_days','seed_wt_1000','seeds_per_g'}
    out=[deepcopy(m) for m in metrics() if m['key'] in keep or m['key'].startswith(('leaf_','plant_')) or (m['key'].startswith('fruit_slq_') and '_mass_' not in m['key'])]
    for m in out:
        key=m['key']
        m['label']=m['label'].replace('Leaf blade','Leaf').replace('50% fruiting','50% silique bearing').replace('Fruit','Silique').replace('fruit','silique')
        m['basis']=m['basis'].replace('blades','leaves').replace('fruits','siliques')
        if key.startswith('leaf_'):
            m['figures']=[72,73,74,75]
            m.update(sample_table='leaf_samples',sample_kind='leaves',sample_key=key.rsplit('_',1)[0],sample_label=m['label'].replace(' within-bed IQR',''))
            if key.startswith(('leaf_width','leaf_length_width_ratio')):m['sampling_note']='Season 2 Emmaloba leaf breadths were 0.2–0.6 cm in all thirty samples. The original readings are retained; their cause remains unresolved (Supplementary Table S43).'
        elif key.startswith('plant_'):
            m.update(topic='organs',figures=[85,86,87],sample_table='plant_samples',sample_kind='plants',sample_key=key.rsplit('_',1)[0],sample_label=m['label'].replace(' within-bed IQR',''))
        elif key.startswith('fruit_slq_'):
            m.update(figures=[82,83,84],sample_table='fruit_slq_samples',sample_kind='dimensional siliques',sample_key=key.rsplit('_',1)[0],sample_label=m['label'].replace(' within-bed IQR',''),sampling_note='Silique dimensions and seeds per silique come from separate ten-silique samples per bed; matching repeat positions do not pair these collections.')
        else:m['figures']=[76] if m['topic']=='flowering' else [79,80] if m['topic']=='fruit' else [89]
        if key.endswith('_iqr') or m['unit']=='no units' or key.startswith('fruit_slq_width'):m['precision']=2
    for m in amaranth_metrics():
        if not m['key'].startswith('stalk_length_'):continue
        m=deepcopy(m);m['figures']=[78]
        m['basis']='Season 1: one direct record per bed. Seasons 2 and 3: '+('IQR among' if m['key'].endswith('_iqr') else 'mean of')+' ten sampled stalks per bed'
        m['sampling_note']='All six Season 1 direct stalk-length records are 1.0 cm; the reason remains unresolved. Seasons 2 and 3 use ten measured stalks per bed. These sampling bases differ; Season 1 has no sampled-stalk count or IQR (Supplementary Table S45).'
        m['precision']=2 if m['key'].endswith('_iqr') else 1
        m.update(sample_table='stalk_samples',sample_key='stalk_length_cm',sample_kind='stalks',sample_label='Inflorescence stalk length')
        if m['key'].endswith('_iqr'):m.update(unavailable_label='No sampled-stalk IQR in Season 1',unavailable_note=m['sampling_note'])
        out.append(m)
    for m in crotalaria_metrics():
        if not m['key'].startswith('seeds_per_reproductive_unit_'):continue
        m=deepcopy(m);m.update(label=m['label'].replace('pod','silique'),basis=m['basis'].replace('pods','siliques'),sample_kind='seed-count siliques',sample_label='Seeds per sampled silique',figures=[88],unit='seeds/silique',sampling_note='These seed-count siliques were sampled separately from siliques measured for dimensions. Matching repeat positions cannot pair size and seed count.')
        if m['key'].endswith('_iqr'):m['precision']=2
        out.append(m)
    assert len(out)==32
    return out


def jute_mallow_metrics():
    keep={'date_first_flower_das','date_50_flowering_das','first_to_50_flowering_days','fruiting_date_das','maturity_date_das','flowering50_to_fruiting50_days','fruiting50_to_maturity_days','first_flower_to_maturity_days','seed_wt_1000','seeds_per_g'}
    out=[deepcopy(m) for m in metrics() if m['key'] in keep or m['key'].startswith(('leaf_','plant_','fruit_slq_length_cm_','fruit_slq_mass_g_'))]
    for m in out:
        key=m['key']
        m['label']=m['label'].replace('Leaf blade','Leaf').replace('50% fruiting','50% fruit bearing')
        if key.startswith(('leaf_','plant_')):
            m['basis']=m['basis'].replace('blades','leaves')+'; measured at 50% flowering'
            m.update(figures=[95,96,97,98] if key.startswith('leaf_') else [107,109,110,111],sample_table='leaf_samples' if key.startswith('leaf_') else 'plant_samples',sample_key=key.rsplit('_',1)[0],sample_kind='leaves' if key.startswith('leaf_') else 'plants',sample_label=m['label'].replace(' within-bed IQR',''))
            if key.startswith('plant_height_breadth_ratio'):
                m['sampling_note']='One retained Red stem plant at Season 2 Essunza Block 1 was 70.1 cm tall and 6.5 cm broad (ratio 10.78). Its ten-plant bed mean is 2.46; the nine-plant sensitivity mean is 1.54. The three-bed setting median stays 1.50. Displayed results retain all ten plants; Supplementary Table S63 provides the sensitivity calculation.'
        elif key.startswith('fruit_slq_'):
            m.update(figures=[105] if key.startswith('fruit_slq_length') else [106],sample_table='fruit_slq_samples',sample_key=key.rsplit('_',1)[0],sample_kind='fruits',sample_label=m['label'].replace(' within-bed IQR',''),sampling_note='Length and mass were recorded for the same ten fruits per bed. Fruit breadth was not measured; no breadth or length-to-breadth ratio is inferred.')
        else:m['figures']=[99,100] if m['topic']=='flowering' else [101,102,103] if m['topic']=='fruit' else [112]
        if m.get('sample_key'):m['sample_count_key']=m['sample_key']+'_n_valid'
        if key=='plant_height_breadth_ratio_mean':m['sampling_note']+=' The gold outline identifies the affected bed mean.'
        if key.endswith('_iqr') or key.startswith('fruit_slq_mass') or m['unit']=='no units':m['precision']=2
        if key=='flowering50_to_fruiting50_days':m['sampling_note']='Red stem, Season 2 Essunza Block 2, reached both events on 25 August 2025. Its zero-day paired interval is retained (Supplementary Table S59).'
    assert len(out)==26
    return out


def spider_plant_metrics():
    keep={'date_first_flower_das','date_50_flowering_das','first_to_50_flowering_days','fruiting_date_das','maturity_date_das','flowering50_to_fruiting50_days','fruiting50_to_maturity_days','first_flower_to_maturity_days','seed_wt_1000','seeds_per_g'}
    out=[deepcopy(m) for m in metrics() if m['key'] in keep or m['key'].startswith(('leaf_','plant_height_cm_','fruit_slq_length_cm_'))]
    general='General reproductive-organ lengths are a separate measurement series; organ identity was not specified for Spider plant. Samples per bed vary from 1 to 10. Twenty-four individual readings are 1.0 cm and are retained. These observations are not paired with the dedicated pod samples (Supplementary Tables S88 and S89).'
    pods='Dedicated paired pod dimensions were collected only in Seasons 2 and 3. Thirty-five beds have ten paired pods; Red stem, Season 2 Essunza Block 3, has one 1.0 by 1.0 cm pod. This retained single observation has no estimable within-bed IQR (Supplementary Table S89).'
    for m in out:
        key=m['key']
        if key.startswith('leaf_'):
            m['label']=m['label'].replace('Leaf blade','Leaflet').replace('leaf length','leaflet length')
            m['basis']=m['basis'].replace('blades','leaflets')
            m.update(figures=[155,156,157,158],sample_table='leaf_samples',sample_key=key.rsplit('_',1)[0],sample_kind='leaflets',sample_label=m['label'].replace(' within-bed IQR',''))
            m['sampling_note']='Ten paired leaflets were measured in each bed. One Tall broad leaves leaflet (Season 1, Essunza, Block 1, Sample 5) was shorter than broad; all bed-mean paired ratios exceeded one (Supplementary Table S87).'
        elif key.startswith('fruit_slq_'):
            m['label']='General reproductive-organ length'+(' within-bed IQR' if key.endswith('_iqr') else '')
            m.update(figures=[163],basis='IQR among sampled reproductive organs in each bed' if key.endswith('_iqr') else 'Mean of the reproductive organs measured in each bed',sample_table='fruit_slq_samples',sample_key='fruit_slq_length_cm',sample_kind='reproductive organs',sample_label='General reproductive-organ length',sampling_note=general)
            if key.endswith('_iqr'):m.update(unavailable_label='IQR not estimable',unavailable_note='Single-observation beds have no estimable within-bed IQR; missing IQRs are not zeros.')
        elif key.startswith('plant_'):
            m.update(figures=[169],sample_table='plant_samples',sample_key='plant_height_cm',sample_kind='plants',sample_label='Plant height',sampling_note='Ten plant heights were measured per bed at the seed-stage assessment. No flowering threshold or separate measurement date was specified for Spider plant. Canopy breadth and branch counts were not measured.')
        else:
            m['label']=m['label'].replace('50% fruiting','50% pod bearing')
            m['figures']=[159] if m['topic']=='flowering' else [161,162] if m['topic']=='fruit' else [170]
        if m.get('sample_key'):m['sample_count_key']=m['sample_key']+'_n_valid'
        if m['topic']=='fruit' and key.endswith('_das'):m['sampling_note']='Pod bearing: 50% of plants had pods. Colour-change maturity: reproductive organs changed colour on more than half of plants. Event ages use the sowing date for the same bed.'
        if key.endswith('_iqr') or m['unit']=='no units':m['precision']=2
    for base,label,unit,figs in [('pod_length_cm','Dedicated pod length','cm',[164,165]),('pod_width_cm','Dedicated pod breadth','cm',[164,166]),('pod_length_width_ratio','Paired dedicated pod length-to-breadth ratio','no units',[167])]:
        for suffix in ['mean','iqr']:
            m=metric(base+'_'+suffix,label+(' within-bed IQR' if suffix=='iqr' else ''),unit,'fruit',figs,'IQR among paired pods measured within each bed' if suffix=='iqr' else 'Mean of paired pod measurements in each bed',2 if suffix=='iqr' or unit=='no units' else 1)
            m.update(sample_table='pod_samples',sample_key=base,sample_kind='pods',sample_label=label,sample_count_key=base+'_n_valid',sampling_note=pods,unavailable_label='Not assessed / IQR unavailable' if suffix=='iqr' else 'Not assessed in Season 1',unavailable_note='No dedicated pod dimensions were collected in Season 1.'+(' A single-pod bed in Season 2 has no estimable IQR.' if suffix=='iqr' else ''))
            out.append(m)
    assert len(out)==26
    return out


def text(node):
    return ''.join(node.xpath('.//w:t/text()', namespaces=N))


def cell_content(cell):
    paras = []
    for p in cell.findall('w:p', N):
        bits = []
        for el in p.iter():
            if el.tag == '{' + W + '}t':
                value = html.escape(el.text or '')
                italic = el.getparent().find('w:rPr/w:i', N)
                if italic is not None and italic.get('{' + W + '}val') not in ['0', 'false']:
                    value = '<i>' + value + '</i>'
                bits.append(value)
            elif el.tag in ['{' + W + '}br', '{' + W + '}cr']: bits.append('<br>')
        paras.append(''.join(bits))
    return '<br>'.join(p for p in paras if p)


def table_html(table, label):
    """Preserve native merged headers, metric bands, notes and every cell value."""
    rows, active = [], {}
    native_rows = table.findall('w:tr', N)
    notes = ''
    final_cells = native_rows[-1].findall('w:tc', N)
    if len(final_cells) == 1 and final_cells[0].xpath('./w:tcPr/w:gridSpan', namespaces=N):
        assert len(text(final_cells[0])) > 100, 'Review the final merged row before treating it as notes: ' + label
        notes = cell_content(final_cells[0])
        native_rows = native_rows[:-1]
    for tr in native_rows:
        cells, col = [], 0
        header = bool(tr.xpath('./w:trPr/w:tblHeader', namespaces=N))
        for tc in tr.findall('w:tc', N):
            span = int((tc.xpath('./w:tcPr/w:gridSpan/@w:val', namespaces=N) or ['1'])[0])
            merge = tc.find('w:tcPr/w:vMerge', N)
            if merge is not None and merge.get('{' + W + '}val') != 'restart':
                assert col in active, ('Unmatched vertical merge', label, col)
                active[col]['rowspan'] += 1
            else:
                c = dict(body=cell_content(tc), colspan=span, rowspan=1, header=header, col=col)
                cells.append(c)
                if merge is not None: active[col] = c
                else: active.pop(col, None)
            col += span
        rows.append((header, cells))
    if not any(h for h, _ in rows): rows[0] = (True, rows[0][1])
    output = ['<table><thead>'];body = False
    for header, cells in rows:
        if not header and not body: output.append('</thead><tbody>');body = True
        band = len(cells) == 1 and cells[0]['colspan'] > 1
        output.append('<tr' + (' class="table-band"' if band else '') + '>')
        for c in cells:
            tag = 'th' if header or c['col'] == 0 or band else 'td'
            attrs = (f' colspan="{c["colspan"]}"' if c['colspan'] > 1 else '') + (f' rowspan="{c["rowspan"]}"' if c['rowspan'] > 1 else '')
            if tag == 'th': attrs += ' scope="' + ('col' if header else 'row') + '"'
            output.append(f'<{tag}{attrs}>{c["body"]}</{tag}>')
        output.append('</tr>')
    output.append('</tbody></table>' if body else '</thead></table>')
    return ''.join(output), notes


def build_web_prototype(source, evidence_path, destination):
    root = Path.cwd();source, destination = Path(source), Path(destination)
    payload = source.read_bytes()
    nodes=report_nodes(source)
    assert not destination.exists(), 'Use an unoccupied prototype destination.'
    evidence = json.loads(Path(evidence_path).read_text(encoding='utf-8'))
    assert set(evidence['crops']) == set(CROP_TOPICS)
    night = evidence['crops']['African Nightshade']
    assert len(night['beds']) == 36 and len(night['batches']) == 12 and len(night['days']) == 103
    amaranth = evidence['crops']['Amaranth']
    assert len(amaranth['beds']) == 234 and len(amaranth['batches']) == 78 and len(amaranth['descriptors']) == 6
    pumpkin = evidence['crops']['Pumpkin']
    assert len(pumpkin['beds']) == 90 and len(pumpkin['batches']) == 30 and len(pumpkin['descriptors']) == 16
    cowpea = evidence['crops']['Cowpea']
    assert len(cowpea['beds'])==72 and len(cowpea['batches'])==24 and len(cowpea['descriptors'])==9
    cowpea['descriptors']['leaf_shape']['label']='Leaflet shape'
    cowpea['descriptors']['eye_color']['label']='Seed eye colour'
    cowpea['descriptors']['pod_color']['label']='Fresh pod colour'
    crotalaria=evidence['crops']['Crotalaria']
    assert len(crotalaria['beds'])==72 and len(crotalaria['batches'])==24 and len(crotalaria['days'])==153 and len(crotalaria['descriptors'])==7
    crotalaria['descriptors']['leaf_shape']['label']='Leaf shape'
    crotalaria['descriptors']['pod_color']['label']='Fresh pod colour'
    crotalaria['descriptors']['pod_shattering']['label']='Pod shattering'
    kales=evidence['crops']['Ethiopian kales']
    assert len(kales['beds'])==18 and len(kales['batches'])==6 and len(kales['days'])==52 and len(kales['descriptors'])==10
    kales['descriptors']['leaf_shape']['label']='Leaf shape'
    jute=evidence['crops']['Jute mallow']
    assert len(jute['beds'])==126 and len(jute['batches'])==42 and len(jute['days'])==313 and len(jute['descriptors'])==5
    spider=evidence['crops']['Spider plant']
    assert len(spider['beds'])==54 and len(spider['batches'])==18 and len(spider['days'])==137 and len(spider['descriptors'])==6
    spider['descriptors']['pod_shattering']['label']='Pod shattering'
    spider['descriptors']['leaf_color']['label']='Leaflet colour'
    amaranth['descriptors']['leaf_shape']['label']='Leaf shape'
    assert evidence['source_rds_sha256'] == sha256((root / 'data/processed/tlv_analysis_ready.rds').read_bytes()).hexdigest(), 'The display export does not match the governed dataset.'
    night['descriptors']['fruit_lb_ratio']['label'] = 'Fruit length-to-breadth class (scored)'
    night['descriptors']['seed_size']['label'] = 'Seed-size class (approximate mm)'
    for crop, c in evidence['crops'].items():
        c['topics']=CROP_TOPICS[crop]
        c['metrics']=metrics() if crop=='African Nightshade' else amaranth_metrics() if crop=='Amaranth' else pumpkin_metrics() if crop=='Pumpkin' else cowpea_metrics() if crop=='Cowpea' else crotalaria_metrics() if crop=='Crotalaria' else ethiopian_kales_metrics() if crop=='Ethiopian kales' else jute_mallow_metrics() if crop=='Jute mallow' else spider_plant_metrics()
        c['name']='African nightshade' if crop=='African Nightshade' else crop
        for m in c['metrics']:
            assert all(m['key'] in b for b in c['beds']), (crop,m['key'])
    tables = {}
    reports = {crop: {t['id']: [] for t in topics} for crop,topics in CROP_TOPICS.items()}
    full_text = ' '.join(text(n) for n in nodes)
    for claim in ['207 of 234 batches (88.5%)', '13 could be separated', 'For every entry, the site with the higher value changed']:
        assert claim in full_text, 'Review the collection overview against the current report: ' + claim
    overview_findings = [
        dict(title='Germination extent and pace provide complementary information',
             body='Within the recorded observation windows, 207 of 234 nursery batches (88.5%) reached 50% of seeds sown. Final percentages and the timing of germination describe different aspects of establishment.', section='3.10.1'),
        dict(title='Site responses depend on the characteristic and season',
             body='Every entry changed which site had the higher value between seasons for at least one of four outcomes: final germination, days to first flowering, leaf length and 1,000-seed mass.', section='3.10.6'),
        dict(title='Complementary descriptors support entry recognition',
             body='Among 38 entries with same-crop comparators, 13 had one descriptor response or a pair of responses on all 18 of their beds and on no bed of another entry in that crop. Ethiopian kales had only one entry.', section='3.10.7'),
    ]
    reports['comparative']={t['id']:[] for t in SYNTHESIS_TOPICS}
    owners={**CROP_TOPICS,'comparative':SYNTHESIS_TOPICS}
    current = None
    figure_captions = {}
    for i, node in enumerate(nodes):
        if node.tag != '{' + W + '}p': continue
        value = text(node);style = node.xpath('./w:pPr/w:pStyle/@w:val', namespaces=N)
        if style in (['Heading1'], ['Heading2']): current = None
        if style == ['Heading3']:
            current = next(((crop,t['id']) for crop,topics in owners.items() for t in topics if value.startswith(t['section'] + ' ')), None)
        if current and style in ([], ['Normal']) and value.strip(): reports[current[0]][current[1]].append(value)
        if style != ['Caption']: continue
        fig_match = re.match(r'^Figure (\d+)\s+(.+)', value)
        if fig_match: figure_captions[int(fig_match[1])] = fig_match[2]
        match = re.match(r'^(Supplementary Table S\d+|Table \d+)\s+(.+)', value)
        if not match: continue
        name, caption = match.groups();key = name.split()[-1]
        if key not in TABLE_KEYS: continue
        nxt = nodes[i + 1];assert nxt.tag == '{' + W + '}tbl', name
        plain_cells = [[text(c) for c in tr.findall('w:tc', N)] for tr in nxt.findall('w:tr', N)]
        table_markup, notes = table_html(nxt, name)
        tables[key] = dict(id=key, label=name, title=caption.rstrip('.'), html=table_markup, notes=notes,
            cells=plain_cells, scope='Full study' if key in [str(n) for n in range(1, 9)] or key in ['S4','S11'] else
            ('Cross-crop and cross-setting synthesis' if key in {str(n) for n in range(62,73)} | {'S92','S93','S94','S95'} else 'Cowpea, Crotalaria and Ethiopian kales' if key=='S20' else 'Cowpea' if key in {str(n) for n in range(20,25)} | {'S'+str(n) for n in range(19,30)} else 'Crotalaria' if key in {str(n) for n in range(25,30)} | {'S'+str(n) for n in range(30,42)} else 'Ethiopian kales' if key in {str(n) for n in range(30,36)} | {'S'+str(n) for n in range(42,52)} else 'Jute mallow' if key in {str(n) for n in range(36,43)} | {'S52'} | {'S'+str(n) for n in range(54,65)} else 'Jute mallow and Pumpkin' if key=='S53' else 'Pumpkin' if key in {str(n) for n in range(43,54)} | {'S'+str(n) for n in range(65,79)} else 'Spider plant' if key in {str(n) for n in range(54,62)} | {'S'+str(n) for n in range(79,92)} else 'African nightshade' if key in [str(n) for n in range(9,14)]+['S'+str(n) for n in range(1,9)] else 'Amaranth')+', both sites and all three seasons')
    assert set(tables) == TABLE_KEYS
    idx = root / 'outputs/catalogue/figures/crop-comparisons/figure-index.csv'
    figures = []
    for row in csv.DictReader(idx.open(encoding='utf-8-sig')):
        n = int(row['Figure'].split()[-1])
        if n not in FIGURE_NUMBERS: continue
        for kind in ['SVG', 'PNG']:
            assert sha256((idx.parent / row[kind]).read_bytes()).hexdigest() == row[kind + ' SHA-256']
        figures.append(dict(number=n, title=row['Title'], caption=figure_captions[n], svg='../figures/crop-comparisons/' + row['SVG'],
            png='../figures/crop-comparisons/' + row['PNG']))
    assert [f['number'] for f in figures] == FIGURE_NUMBERS
    for crop,c in evidence['crops'].items():
        c['report']=reports[crop]
        assert all(c['report'].values()), crop
    syn=evidence['synthesis']
    if isinstance(syn['descriptor_periods'],dict):syn['descriptor_periods']=list(syn['descriptor_periods'].values())
    assert len(syn['site_responses'])==468 and len(syn['recognition'])==39 and len(syn['descriptor_periods'])==77
    topics=deepcopy(SYNTHESIS_TOPICS)
    for t in topics:
        for para in reports['comparative'][t['id']]:
            if 'Supplementary Table' in para:
                for ref in re.findall(r'\bS\d+\b',para):
                    if ref in tables and ref not in t['tables']:t['tables'].append(ref)
        assert reports['comparative'][t['id']]
    syn.update(topics=topics,modes=synthesis_modes(),report=reports['comparative'])
    data = dict(evidence, tables=tables, figures=figures,
        overview_findings=overview_findings, report_sha256=SOURCE_HASH)
    destination.mkdir(parents=True)
    assets = Path(__file__).parent
    for src, target in [('catalogue_web.js', 'app.js'), ('catalogue_web.css', 'app.css')]:
        shutil.copyfile(assets / src, destination / target)
    (destination / 'assets').mkdir()
    for logo in ['alliance-cgiar.jpg', 'biovision.jpg', 'favicon.svg', 'favicon.ico']:
        shutil.copyfile(assets / 'catalogue-assets' / logo, destination / 'assets' / logo)
    encoded = json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False).replace('</', '<\\/')
    (destination / 'data.js').write_text('window.TLV=' + encoded + ';\n', encoding='utf-8')
    (destination / 'index.html').write_text('''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="Explore traditional leafy vegetable characteristics across entries, sites and seasons in Vihiga County, Kenya.">
<title>Vihiga leafy vegetable catalogue</title><link rel="stylesheet" href="app.css">
<link rel="icon" href="assets/favicon.ico" sizes="16x16 32x32 48x48">
<link rel="icon" type="image/svg+xml" href="assets/favicon.svg">
<script src="data.js" defer></script><script src="app.js" defer></script></head>
<body><a class="skip" href="#main">Skip to catalogue</a><div id="app"></div>
<div id="toast" role="status" aria-live="polite"></div><noscript>This interactive preview requires JavaScript. The written catalogue provides the complete report.</noscript></body></html>''', encoding='utf-8')
    receipt = dict(source_report_sha256=sha256(payload).hexdigest(), scientific_baseline_sha256=SOURCE_HASH, source_evidence_sha256=sha256(Path(evidence_path).read_bytes()).hexdigest(),
        crops={crop:dict(metrics=len(c['metrics']),beds=len(c['beds']),batches=len(c['batches']),daily_records=len(c['days']),descriptors=len(c['descriptors'])) for crop,c in evidence['crops'].items()}, figures=len(figures),
        tables=list(tables), synthesis_topics=len(topics), synthesis_modes=len(syn["modes"]), original_outputs_unchanged=True)
    (destination / 'verification.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    assert source.read_bytes() == payload
    print(json.dumps(receipt))


def build_pages_package(prototype, destination):
    """Publish only the approved browser payload, artwork, logos and supplement."""
    import runpy
    from tempfile import TemporaryDirectory
    prototype, destination = Path(prototype).resolve(), Path(destination).resolve()
    root = Path(__file__).resolve().parents[2]
    assert prototype == root/'outputs/catalogue/interactive', 'Use the verified local dashboard.'
    assert not destination.exists(), 'Do not overwrite an existing verified package.'
    assert destination.parent.is_dir(), 'The package parent must already exist.'
    data_bytes = (prototype/'data.js').read_bytes()
    data = json.loads(data_bytes.decode('utf-8').removeprefix('window.TLV=').strip().removesuffix(';'))
    assert data['report_sha256'] == SOURCE_HASH and len(data['figures']) == 181
    assert set(data['tables']) == TABLE_KEYS
    for source_name, installed_name in [('catalogue_web.js','app.js'),('catalogue_web.css','app.css')]:
        assert (Path(__file__).parent/source_name).read_bytes() == (prototype/installed_name).read_bytes(), 'Rebuild the local dashboard before packaging.'
    pdf = root/'outputs/catalogue/revision/print-proof/vihiga-tlv-catalogue-supplement-revised-print.pdf'
    assert sha256(pdf.read_bytes()).hexdigest() == '550dc146ba60dff4cf12ca1dce9e79eb6a55c89ffc5fe024c21b4f446efc2214'
    inputs = {name:prototype/name for name in ['app.js','app.css','data.js']}
    inputs.update({f'assets/{name}':prototype/'assets'/name for name in ['alliance-cgiar.jpg','biovision.jpg','favicon.svg','favicon.ico']})
    inputs['downloads/'+pdf.name] = pdf
    for figure in data['figures']:
        for kind in ['svg','png']:
            relative = figure[kind]
            assert relative.startswith('../figures/crop-comparisons/') and '..' not in relative[3:].split('/')
            inputs[relative[3:]] = prototype/relative
    with TemporaryDirectory(prefix='tlv-pages-',dir=destination.parent) as temporary:
        stage = Path(temporary)
        for name, source in inputs.items():
            assert source.is_file() and not source.is_symlink(), str(source)
            target = stage/name
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target)
            assert sha256(target.read_bytes()).digest() == sha256(source.read_bytes()).digest()
        markup = (prototype/'index.html').read_text(encoding='utf-8')
        assert '<html lang="en">' in markup
        markup = markup.replace('<html lang="en">','<html lang="en" data-release="public">').replace('This interactive preview requires JavaScript.','This interactive catalogue requires JavaScript.')
        (stage/'index.html').write_text(markup,encoding='utf-8')
        assets = [dict(path=p.relative_to(stage).as_posix(),bytes=p.stat().st_size,sha256=sha256(p.read_bytes()).hexdigest()) for p in sorted(stage.rglob('*')) if p.is_file()]
        manifest = dict(dataset_version=data['freeze'],report_sha256=SOURCE_HASH,data_sha256=sha256(data_bytes).hexdigest(),figures=181,supplementary_tables=95,assets=assets,table_links={k:'#view=tables&table='+k for k in data['tables']})
        (stage/'release-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
        validator = runpy.run_path(str(root/'tests/test_pages_package.py'))['verify_package']
        receipt = validator(stage)
        stage.rename(destination)
    print(json.dumps(receipt))
