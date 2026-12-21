"""Verify the local web presentation against its R export and unchanged report.

Run after the two existing catalogue entry points, with --prototype and --evidence.
No model fitting, cleaning or raw-data writes occur here.
"""
import argparse
import csv
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from statistics import median
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from lxml import etree as E, html


def verify(prototype, evidence):
    root = Path.cwd()
    sys.path.insert(0, str(root / 'scripts/04-analysis'))
    from catalogue_web import build_web_prototype, report_nodes, SOURCE, SOURCE_HASH, EDITORIAL_SOURCE_HASH, TOPICS, TABLE_KEYS, FIGURE_NUMBERS
    payload = (prototype / 'data.js').read_text(encoding='utf-8')
    data = json.loads(payload.removeprefix('window.TLV=').strip().removesuffix(';'))
    source = json.loads(evidence.read_text(encoding='utf-8'))
    assert set(data['crops']) == {'African Nightshade','Amaranth','Pumpkin','Cowpea','Crotalaria','Ethiopian kales','Jute mallow','Spider plant'}
    assert set(data['tables']) == TABLE_KEYS
    assert [f['number'] for f in data['figures']] == FIGURE_NUMBERS
    total_settings=total_days=total_answers=0
    expected={'African Nightshade':(36,12,103,39,12),'Amaranth':(234,78,510,15,6),'Pumpkin':(90,30,286,44,16),'Cowpea':(72,24,152,26,9),'Crotalaria':(72,24,153,26,7),'Ethiopian kales':(18,6,52,32,10),'Jute mallow':(126,42,313,26,5),'Spider plant':(54,18,137,26,6)}
    for crop,c in data['crops'].items():
        src=source['crops'][crop]
        nb,ng,nd,nm,nq=expected[crop]
        assert tuple(len(c[k]) for k in ['beds','batches','days','metrics','descriptors'])==(nb,ng,nd,nm,nq)
        for k in ['beds','batches','days','samples','settings']:assert c[k]==src[k],(crop,k)
        assert len({b['entry_name'] for b in c['beds']})==nb//18
        groups={}
        for b in c['beds']:groups.setdefault((b['entry_name'],b['season'],b['location']),[]).append(b)
        assert len(groups)==ng and all(len(v)==3 for v in groups.values())
        for setting in c['settings']:
            vals=[b[setting['metric']] for b in groups[setting['entry_name'],setting['season'],setting['location']] if b[setting['metric']] is not None]
            assert setting['n']==len(vals)
            if vals:
                assert math.isclose(setting['centre'],median(vals),abs_tol=1e-11)
                assert setting['low']==min(vals) and setting['high']==max(vals)
            else:assert all(setting[k] is None for k in ['centre','low','high'])
        for b in c['batches']:
            days=[d for d in c['days'] if all(d[k]==b[k] for k in ['entry_name','season','location'])]
            assert [d['day'] for d in days]==list(range(1,b['last_recorded_day']+1))
            assert sum(d['new_germinated'] for d in days)==b['final_recorded_germinated']
            positive=[d for d in days if d['new_germinated']>0]
            assert positive[0]['day']==b['first_positive_curve_day']
            assert (b['first_day_declared']!=b['first_positive_curve_day'])==b['first_day_disagrees']
            assert positive[-1]['day']==b['last_positive_curve_day']
            assert math.isclose(sum(d['day']*d['new_germinated'] for d in days)/b['final_recorded_germinated'],b['mean_recorded_germination_day'])
            for d in days:assert math.isclose(d['cumulative_percent'],100*d['cumulative_germinated']/b['seeds_sown'])
        for q,v in c['descriptors'].items():
            assert len(v['answers'])==nb and v['answers']==src['descriptors'][q]['answers']
            for a in v['answers']:
                assert isinstance(a['selected'],list)
                assert set(a['selected']) <= set(v['choices'][str(a['season'])]),(crop,q,a)
                assert v['multiple'] or len(a['selected'])==1
        for topic in c['topics']:
            assert all(k in data['tables'] for k in topic['tables'])
            assert all(any(f['number']==n for f in data['figures']) for n in topic['figures'])
            assert c['report'][topic['id']],(crop,topic['id'])
        total_settings+=len(c['settings']);total_days+=nd;total_answers+=nb*nq
    a=data['crops']['Amaranth']
    assert {t['id'] for t in a['topics']}=={'overview','nursery','vegetative','flowering','architecture','shattering','seed'}
    assert all(m['topic']!='fruit' for m in a['metrics'])
    assert {k:len(v) for k,v in a['samples'].items()}=={'leaf_samples':2340,'stalk_samples':1560,'plant_samples':2252}
    assert sum(b['plant_height_cm_iqr'] is not None for b in a['beds'])==232
    assert all(b['stalk_length_cm_iqr'] is None and b['stalk_length_cm_mean']==1 and b['stalk_measurement_basis']=='direct_S1_aggregate' for b in a['beds'] if b['season']==1)
    assert 'Purple' not in a['descriptors']['stalk_color']['choices']['1']
    assert all('Purple' in a['descriptors']['stalk_color']['choices'][s] for s in ['2','3'])
    disagreements=[b for b in a['batches'] if b['first_day_disagrees']]
    assert len(disagreements)==1
    b=disagreements[0]
    assert (b['entry_name'],b['season'],b['location'],b['first_day_declared'],b['first_positive_curve_day'])==('Livokoi',1,'Essunza',2,3)
    # Reproduce bed means/IQRs from individual samples, including reduced plant samples.
    def quantile(vals,p):
        v=sorted(vals);h=(len(v)-1)*p;lo=math.floor(h);hi=math.ceil(h)
        return v[lo]+(h-lo)*(v[hi]-v[lo])
    for table,keys in [('leaf_samples',['leaf_length_cm','leaf_width_cm','leaf_length_width_ratio']),('stalk_samples',['stalk_length_cm']),('plant_samples',['plant_height_cm'])]:
        for b in a['beds']:
            samples=[x for x in a['samples'][table] if all(x[k]==b[k] for k in ['entry_name','season','location','block'])]
            for key in keys:
                vals=[x[key] for x in samples if x[key] is not None]
                if not vals:
                    assert table=='stalk_samples' and b['season']==1
                    continue
                assert b[key+'_n_valid']==len(vals)
                assert math.isclose(b[key+'_mean'],sum(vals)/len(vals),abs_tol=.00015)
                if len(vals)>1:assert math.isclose(b[key+'_iqr'],quantile(vals,.75)-quantile(vals,.25),abs_tol=.00015)
                else:assert b[key+'_iqr'] is None
    p=data['crops']['Pumpkin']
    assert {t['id'] for t in p['topics']} == {'overview','nursery','vegetative','flowering','fruit','organs','seed'}
    assert {k:len(v) for k,v in p['samples'].items()} == {'leaf_samples':900,'plant_reproductive_samples':180,'seed_bearing_unit_samples':270,'seed_samples':1800,'seed_fruit_summary':270}
    assert all(b['date_50_flowering_das'] is None and b['first_to_50_flowering_days'] is None and b['flowering50_to_fruiting50_days'] is None for b in p['beds'] if b['season']==1)
    assert all(b['last_harvest_date'] is None for b in p['beds'])
    assert min(b['maturity_to_first_harvest_days'] for b in p['beds']) < 0
    identities=['entry_name','season','location','block']
    match=lambda a,b:all(a[k]==b[k] for k in identities)
    for b in p['beds']:
        plants=[r for r in p['samples']['plant_reproductive_samples'] if match(b,r)]
        fruits=[r for r in p['samples']['seed_bearing_unit_samples'] if match(b,r)]
        summaries=[r for r in p['samples']['seed_fruit_summary'] if match(b,r)]
        assert len(fruits)==len(summaries)==3
        assert len(plants)==(0 if b['season']==1 else 3)
        for key in ['main_vine_length_cm','laterals_per_plant']:
            if b['season']==1:assert b[key+'_n_valid'] is None and b[key+'_iqr'] is None
            else:
                values=[r[key] for r in plants]
                assert math.isclose(b[key+'_mean'],sum(values)/3)
                assert math.isclose(b[key+'_iqr'],quantile(values,.75)-quantile(values,.25))
        for trait in ['seed_length_cm','seed_width_cm','seed_length_width_ratio']:
            assert math.isclose(b[trait+'_mean'],sum(r[trait+'_mean'] for r in summaries)/3)
            means=[r[trait+'_mean'] for r in summaries]
            assert math.isclose(b[trait+'_iqr'],quantile(means,.75)-quantile(means,.25))
            if b['season']==1:assert b[trait+'_within_fruit_iqr'] is None
            else:assert math.isclose(b[trait+'_within_fruit_iqr'],sum(r[trait+'_iqr'] for r in summaries)/3)
        for fruit in fruits:
            assert math.isclose(fruit['seeds_per_kg_fruit'],1000*fruit['seeds_per_reproductive_unit']/fruit['fruit_mass_g'])
            summary=next(r for r in summaries if r['fruit_position']==fruit['sample_position'])
            seeds=[r for r in p['samples']['seed_samples'] if match(b,r) and r['fruit_position']==fruit['sample_position']]
            assert len(seeds)==(0 if b['season']==1 else 10)
            for trait in ['seed_length_cm','seed_width_cm','seed_length_width_ratio']:
                if b['season']==1:assert summary[trait+'_iqr'] is None and summary[trait+'_n_valid'] is None
                else:
                    values=[r[trait] for r in seeds]
                    assert math.isclose(summary[trait+'_mean'],sum(values)/10)
                    assert math.isclose(summary[trait+'_iqr'],quantile(values,.75)-quantile(values,.25))
    zero=[r for r in p['samples']['seed_fruit_summary'] if r['seed_length_cm_iqr']==0]
    assert len(zero)==13 and all(r['seed_length_cm_max']>r['seed_length_cm_min'] for r in zero)
    assert {r['state'] for r in p['descriptors']['sex_type']['answers']}=={'Dioecious'}
    assert {r['state'] for r in p['descriptors']['seed_color']['answers']}=={'White'}
    c=data['crops']['Cowpea']
    assert {t['id'] for t in c['topics']}=={'overview','nursery','vegetative','flowering','fruit','organs','seed'}
    assert {k:len(v) for k,v in c['samples'].items()}=={'leaf_samples':720,'pod_samples':720,'peduncle_samples':720,'plant_reproductive_samples':720}
    assert 'Cream-white' not in c['descriptors']['eye_color']['choices']['1']
    assert all('Cream-white' in c['descriptors']['eye_color']['choices'][s] for s in ['2','3'])
    assert all(r['state']==('Eye absent' if r['season']==1 else 'Cream-white') for r in c['descriptors']['eye_color']['answers'])
    assert sum(b['maturity_date_das']==455 for b in c['beds'])==1
    assert all(b['first_harvest_date'] is None and b['last_harvest_date'] is None for b in c['beds'])
    for table,traits in [('leaf_samples',['leaf_length_cm','leaf_width_cm','leaf_length_width_ratio']),('pod_samples',['pod_length_cm','pod_width_cm','pod_length_width_ratio']),('peduncle_samples',['pods_per_peduncle']),('plant_reproductive_samples',['reproductive_units_per_plant'])]:
        for b in c['beds']:
            rows=[r for r in c['samples'][table] if match(b,r)]
            assert len(rows)==10 and sorted(r['sample_position'] for r in rows)==list(range(1,11))
            for trait in traits:
                vals=[r[trait] for r in rows]
                assert b[trait+'_n_valid']==10
                assert math.isclose(b[trait+'_mean'],sum(vals)/10)
                assert math.isclose(b[trait+'_iqr'],quantile(vals,.75)-quantile(vals,.25))
    for m in c['metrics']:
        if m.get('sample_table'):assert all(r[m['sample_key']] is not None for r in c['samples'][m['sample_table']])
    assert {'Brown and tan','Cream + Grey black','Black + Cream + Grey'} <= {r['state'] for r in c['descriptors']['seed_color']['answers']}
    c=data['crops']['Crotalaria']
    assert {k:len(v) for k,v in c['samples'].items()}==dict.fromkeys(['leaf_samples','pod_samples','plant_reproductive_samples','seed_bearing_unit_samples'],720)
    assert all(b['first_harvest_date'] is None and b['last_harvest_date'] is None for b in c['beds'])
    assert 'Cream' not in c['descriptors']['seed_color']['choices']['1'] and 'Cream' in c['descriptors']['seed_color']['choices']['2']
    rare=[r for r in c['descriptors']['seed_color']['answers'] if r['state']=='Brown and tan']
    assert len(rare)==1 and (rare[0]['entry_name'],rare[0]['season'],rare[0]['location'],rare[0]['block'])==('Crotalaria lanceolata GBK 054123M1',3,'Essunza',2)
    for table,traits in [('leaf_samples',['leaf_length_cm','leaf_width_cm','leaf_length_width_ratio']),('pod_samples',['pod_length_cm','pod_width_cm','pod_length_width_ratio']),('plant_reproductive_samples',['reproductive_units_per_plant']),('seed_bearing_unit_samples',['seeds_per_reproductive_unit'])]:
        for bed in c['beds']:
            rows=[r for r in c['samples'][table] if match(bed,r)]
            assert len(rows)==10 and sorted(r['sample_position'] for r in rows)==list(range(1,11))
            for trait in traits:
                vals=[r[trait] for r in rows]
                assert bed[trait+'_n_valid']==10
                assert math.isclose(bed[trait+'_mean'],sum(vals)/10)
                assert math.isclose(bed[trait+'_iqr'],quantile(vals,.75)-quantile(vals,.25))
    high=next(b for b in c['beds'] if b['seeds_per_reproductive_unit_mean']==140.5)
    assert (high['entry_name'],high['season'],high['location'],high['block'])==('Crotalaria lanceolata GBK 054123M1',3,'Essunza',2)
    assert all(r['fruit_length_cm'] is None for r in c['samples']['seed_bearing_unit_samples'])
    assert all('Wakamba' not in m.get('sampling_note','') for m in c['metrics'])
    assert all(m.get('sample_table') in c['samples'] for m in c['metrics'] if m.get('sample_table'))
    assert set(c['report'])=={'overview','nursery','vegetative','flowering','fruit','organs','seed'}
    assert sum(map(len,c['report'].values()))==81
    # Prevent the separate seed-count collection from inheriting a peduncle note.
    script=(prototype/'app.js').read_text(encoding='utf-8')
    assert "state.crop==='Crotalaria'?'Individual observations are nested within beds. Leaves, pods measured for dimensions, plants assessed for pod counts and pods sampled for seed counts form separate collections." in script
    c=data['crops']['Ethiopian kales']
    # C252 preserves the owner's paragraph consolidations. Protect all words
    # within every theme instead of treating paragraph count as coverage.
    joined={k:re.sub(r'\s+',' ',' '.join(v)).strip()for k,v in c['report'].items()}
    assert sha256(json.dumps(joined,sort_keys=True,ensure_ascii=False).encode('utf-8')).hexdigest()=='3955af7ffe6cd5879a46944072f280d278472189464ecfd06efecfeef5fab93c'
    assert {r['entry_name'] for r in c['beds']}=={'Brassica carinata GBK 054178M1'}
    assert {k:len(v) for k,v in c['samples'].items()}=={'leaf_samples':180,'stalk_samples':120,'fruit_slq_samples':180,'plant_samples':180,'seed_bearing_unit_samples':180}
    assert 'Light-green' not in c['descriptors']['stalk_color']['choices']['1']
    assert all('Light-green' in c['descriptors']['stalk_color']['choices'][s] for s in ['2','3'])
    assert all(b['stalk_length_cm_mean']==1 and b['stalk_length_cm_iqr'] is None and b['stalk_length_cm_n_valid'] is None for b in c['beds'] if b['season']==1)
    assert all(b['first_harvest_date'] is None and b['last_harvest_date'] is None for b in c['beds'])
    for table,traits in [('leaf_samples',['leaf_length_cm','leaf_width_cm','leaf_length_width_ratio']),('stalk_samples',['stalk_length_cm']),('fruit_slq_samples',['fruit_slq_length_cm','fruit_slq_width_cm','fruit_slq_length_width_ratio']),('plant_samples',['plant_height_cm','plant_breadth_cm','plant_height_breadth_ratio']),('seed_bearing_unit_samples',['seeds_per_reproductive_unit'])]:
        for bed in c['beds']:
            rows=[r for r in c['samples'][table] if match(bed,r)]
            if table=='stalk_samples' and bed['season']==1:
                assert not rows;continue
            assert len(rows)==10 and sorted(r['sample_position'] for r in rows)==list(range(1,11))
            for trait in traits:
                vals=[r[trait] for r in rows]
                assert bed[trait+'_n_valid']==10
                assert math.isclose(bed[trait+'_mean'],sum(vals)/10)
                assert math.isclose(bed[trait+'_iqr'],quantile(vals,.75)-quantile(vals,.25))
    narrow=[r['leaf_width_cm'] for r in c['samples']['leaf_samples'] if r['season']==2 and r['location']=='Emmaloba']
    assert len(narrow)==30 and min(narrow)==.2 and max(narrow)==.6
    zero=[b for b in c['beds'] if b['fruit_slq_width_cm_iqr']==0]
    assert len(zero)==1 and (zero[0]['season'],zero[0]['location'],zero[0]['block'])==(3,'Essunza',3)
    assert {r['state'] for r in c['descriptors']['silique_shattering']['answers']}=={'No','Low','High'}
    assert all(r['fruit_length_cm'] is None for r in c['samples']['seed_bearing_unit_samples'])
    assert not any(m['key'].startswith(('fruit_slq_mass','primary_branches')) for m in c['metrics'])
    assert all('Wakamba' not in m.get('sampling_note','') and '140.5' not in m.get('sampling_note','') for m in c['metrics'])
    assert "state.crop==='Ethiopian kales'?'Individual observations are nested within beds. Leaves, stalks, dimensional siliques, plants and seed-count siliques are separate collections." in script
    c=data['crops']['Jute mallow']
    assert sum(map(len,c['report'].values()))==109
    assert {r['entry_name'] for r in c['beds']}=={'Corchorus olitorius GBK 054103M1','Corchorus tridens GBK 010918M1','Corchorus trilocularis GBK 010984M1','Green stem','Mtere 010983','Mtere 011002','Red stem'}
    assert {k:len(v) for k,v in c['samples'].items()}==dict.fromkeys(['leaf_samples','fruit_slq_samples','plant_samples'],1260)
    for table,traits in [('leaf_samples',['leaf_length_cm','leaf_width_cm','leaf_length_width_ratio']),('fruit_slq_samples',['fruit_slq_length_cm','fruit_slq_mass_g']),('plant_samples',['plant_height_cm','plant_breadth_cm','plant_height_breadth_ratio'])]:
        for bed in c['beds']:
            rows=[r for r in c['samples'][table] if match(bed,r)]
            assert len(rows)==10 and sorted(r['sample_position'] for r in rows)==list(range(1,11))
            for trait in traits:
                vals=[r[trait] for r in rows]
                assert bed[trait+'_n_valid']==10
                assert math.isclose(bed[trait+'_mean'],sum(vals)/10)
                assert math.isclose(bed[trait+'_iqr'],quantile(vals,.75)-quantile(vals,.25))
    assert all(r['fruit_slq_width_cm'] is None and r['fruit_slq_length_width_ratio'] is None for r in c['samples']['fruit_slq_samples'])
    assert not any(m['key'].startswith(('fruit_slq_width','fruit_slq_length_width','primary_branches','seeds_per_reproductive_unit','stalk_')) for m in c['metrics'])
    assert all(b['first_harvest_date'] is None and b['last_harvest_date'] is None for b in c['beds'])
    assert all('50% flowering' in m['basis'] for m in c['metrics'] if m['key'].startswith(('leaf_','plant_')))
    assert Counter(r['state'] for r in c['descriptors']['stem_color']['answers'])=={'Green':77,'Red purple':48,'Green + Red purple':1}
    assert Counter(r['state'] for r in c['descriptors']['fruit_color']['answers'])=={'Dark brown':123,'Pale brown':3}
    assert {r['state'] for r in c['descriptors']['seed_color']['answers']}=={'Brown'}
    assert set(c['descriptors']['seed_color']['choices']['1'])=={'Brown','Dark greyish blue'}
    assert all(set(c['descriptors']['seed_color']['choices'][s])=={'Black','Brown','Dark brown','Dark greyish blue'} for s in ['2','3'])
    narrow=next(r for r in c['samples']['plant_samples'] if (r['entry_name'],r['season'],r['location'],r['block'],r['sample_position'])==('Red stem',2,'Essunza',1,2))
    assert narrow['plant_height_cm']==70.1 and narrow['plant_breadth_cm']==6.5
    assert math.isclose(narrow['plant_height_breadth_ratio'],70.1/6.5)
    zero=[b for b in c['beds'] if b['flowering50_to_fruiting50_days']==0]
    assert len(zero)==1 and (zero[0]['entry_name'],zero[0]['season'],zero[0]['location'],zero[0]['block'])==('Red stem',2,'Essunza',2)
    assert "state.crop==='Jute mallow'?'Individual observations are nested within beds, with ten valid samples in each selected bed." in script
    c=data['crops']['Spider plant']
    assert {r['entry_name'] for r in c['beds']}=={'Cleome gynandra GBK 028542M1','Red stem','Tall broad leaves'}
    assert {k:len(v) for k,v in c['samples'].items()}=={'leaf_samples':540,'fruit_slq_samples':246,'pod_samples':351,'plant_samples':540}
    assert [len([r for r in c['samples']['fruit_slq_samples'] if r['season']==s]) for s in [1,2,3]]==[180,36,30]
    assert [len([r for r in c['samples']['pod_samples'] if r['season']==s]) for s in [1,2,3]]==[0,171,180]
    for table,traits in [('leaf_samples',['leaf_length_cm','leaf_width_cm','leaf_length_width_ratio']),('fruit_slq_samples',['fruit_slq_length_cm']),('pod_samples',['pod_length_cm','pod_width_cm','pod_length_width_ratio']),('plant_samples',['plant_height_cm'])]:
        for bed in c['beds']:
            rows=[r for r in c['samples'][table] if match(bed,r)]
            for trait in traits:
                vals=[r[trait] for r in rows if r[trait] is not None]
                if not vals:
                    assert table=='pod_samples' and bed['season']==1
                    assert bed[trait+'_mean'] is None and bed[trait+'_iqr'] is None
                    continue
                assert bed[trait+'_n_valid']==len(vals)
                assert math.isclose(bed[trait+'_mean'],sum(vals)/len(vals))
                if len(vals)>1:assert math.isclose(bed[trait+'_iqr'],quantile(vals,.75)-quantile(vals,.25))
                else:assert bed[trait+'_iqr'] is None
    assert sum(b['fruit_slq_length_cm_iqr'] is not None for b in c['beds'])==24
    assert sum(b['pod_length_cm_iqr'] is not None for b in c['beds'])==35
    assert sum(r['fruit_slq_length_cm']==1 for r in c['samples']['fruit_slq_samples'])==24
    single=next(b for b in c['beds'] if b['pod_length_cm_n_valid']==1)
    assert (single['entry_name'],single['season'],single['location'],single['block'])==('Red stem',2,'Essunza',3)
    assert single['pod_length_cm_mean']==single['pod_width_cm_mean']==single['pod_length_width_ratio_mean']==1
    assert all(r['fruit_slq_width_cm'] is None and r['fruit_slq_mass_g'] is None for r in c['samples']['fruit_slq_samples'])
    assert all(r['plant_breadth_cm'] is None for r in c['samples']['plant_samples'])
    assert not any(m['key'].startswith(('plant_breadth','plant_height_breadth','primary_branches','fruit_slq_width','fruit_slq_mass','seed_length','seed_width')) for m in c['metrics'])
    assert all(b['first_harvest_date'] is None and b['last_harvest_date'] is None for b in c['beds'])
    assert Counter(r['state'] for r in c['descriptors']['pod_shattering']['answers'])=={'No':45,'Low':9}
    assert all(set(c['descriptors']['pod_shattering']['choices'][str(s)])=={'No','Low','Medium/Average','High'} for s in [1,2,3])
    assert Counter(r['state'] for r in c['descriptors']['seed_color']['answers'])=={'Black':42,'Black + Brown':12}
    assert all(set(c['descriptors']['seed_color']['choices'][str(s)])=={'Black','Brown'} for s in [1,2,3])
    assert all('General reproductive-organ length' in m['label'] for m in c['metrics'] if m['key'].startswith('fruit_slq_'))
    assert sum(map(len,c['report'].values()))==97
    assert [t['section'] for t in c['topics']]==['3.9.'+str(n) for n in range(1,8)]
    assert {n for t in c['topics'] for n in t['figures']}==set(range(152,172))
    assert {k for t in c['topics'] for k in t['tables'] if k.startswith('S')}=={'S4','S11'}|{'S'+str(n) for n in range(79,92)}
    assert all(m['figures']==[163] for m in c['metrics'] if m['key'].startswith('fruit_slq_'))
    assert all('seed-stage assessment' in m['sampling_note'] for m in c['metrics'] if m['key'].startswith('plant_'))
    syn=data['synthesis']
    assert len(syn['topics'])==7 and len(syn['modes'])==22
    assert {k:len(v) for k,v in syn['report'].items()}=={'nursery':13,'flowering':13,'leaf':8,'architecture':5,'reproductive':13,'responses':11,'descriptors':12}
    assert [t['section'] for t in syn['topics']]==['3.10.'+str(i) for i in range(1,8)]
    assert {n for t in syn['topics'] for n in t['figures']}==set(range(172,182))
    for t in syn['topics']:
        assert syn['report'][t['id']] and all(k in data['tables'] for k in t['tables'])
    for k,v in source['synthesis'].items():assert syn[k]==v,(k,'Changed R-owned synthesis')
    assert {k:len(syn[k]) for k in ['nursery_extent','nursery_pace','nursery_difference','flowering_ranges','stalks','leaf_parts','leaf_sensitivity','architecture','organ_dimensions','fruit_mass','seed_counts','seed_mass','seeds_per_g','site_responses','descriptor_periods','recognition']}==dict(nursery_extent=282,nursery_pace=282,nursery_difference=141,flowering_ranges=39,stalks=28,leaf_parts=141,leaf_sensitivity=6,architecture=30,organ_dimensions=324,fruit_mass=252,seed_counts=180,seed_mass=47,seeds_per_g=47,site_responses=468,descriptor_periods=77,recognition=39)
    assert len([r for r in syn['descriptor_periods'] if r['seasons']==[1,2,3]])==65
    assert len({(r['crop'],r['question']) for r in syn['descriptor_periods'] if r['seasons']!=[1,2,3]})==6
    assert Counter(r['status'] for r in syn['recognition'])=={'shared':25,'separated':13,'sole entry':1}
    assert Counter(r['minimum_size'] for r in syn['recognition'])=={None:26,1:4,2:9}
    assert len({(r['crop'],r['entry']) for r in syn['architecture']})==10
    assert all(r['season']>1 for r in syn['stalks'])
    assert sum(r['direction']==0 for r in syn['site_responses'])==5
    from fractions import Fraction
    for row in syn['site_responses']:
        c=data['crops'][row['crop']];name=row['entry'];season=row['season'];metric=row['metric'];vals=[]
        for loc in ['Emmaloba','Essunza']:
            if metric=='germination':
                b=next(b for b in c['batches'] if (b['entry_name'],b['season'],b['location'])==(name,season,loc));v=Fraction(100*b['final_recorded_germinated'],b['seeds_sown'])
            elif metric=='leaf':
                z=[r for r in c['samples']['leaf_samples'] if (r['entry_name'],r['season'],r['location'])==(name,season,loc)];v=median(sum(Fraction(str(x['leaf_length_cm'])) for x in z if x['block']==block)/10 for block in [1,2,3])
            else:
                key='date_first_flower_das' if metric=='flowering' else 'seed_wt_1000';v=median(Fraction(str(b[key])) for b in c['beds'] if (b['entry_name'],b['season'],b['location'])==(name,season,loc))
            vals.append(v)
        delta=vals[0]-vals[1];assert row['direction']==(1 if delta>0 else -1 if delta<0 else 0)
        assert math.isclose(row['value'],float(delta),abs_tol=1e-11)
    for row in syn['flowering_ranges']:
        c=data['crops'][row['crop']];z=[r for r in c['settings'] if r['entry_name']==row['entry'] and r['metric']=='date_first_flower_das'];v=[r['centre'] for r in z]
        assert row['value']==max(v)-min(v)
        assert row['reduced']==min(max(v[:i]+v[i+1:])-min(v[:i]+v[i+1:]) for i in range(6))
    for row in syn['leaf_parts']+syn['leaf_sensitivity']:
        assert math.isclose(sum(row[k] for k in ['organs','beds','settings']),1,abs_tol=1e-12)
    for row in syn['nursery_extent']+syn['nursery_pace']:
        c=data['crops'][row['crop']];z=[b for b in c['batches'] if b['season']==row['season'] and b['location']==row['location'] and (row['entry']=='All entries' or b['entry_name']==row['entry'])]
        vals=[100*b['final_recorded_germinated']/b['seeds_sown'] if row in syn['nursery_extent'] else b['mean_recorded_germination_day'] for b in z]
        assert row['n']==len(vals) and math.isclose(row['value'],median(vals),abs_tol=1e-11)
        if len(vals)>1:
            assert math.isclose(row['q1'],quantile(vals,.25),abs_tol=1e-11) and math.isclose(row['q3'],quantile(vals,.75),abs_tol=1e-11)
        else:assert row['q1'] is None and row['q3'] is None
    for name in ['organ_dimensions','fruit_mass']:
        for r in syn[name]:
            c=data['crops'][r['crop']];b=next(b for b in c['beds'] if (b['entry_name'],b['season'],b['location'],b['block'])==(r['entry'],r['season'],r['location'],r['block']))
            prefix='fruit' if r['crop']=='Pumpkin' else 'pod' if r['crop'] in ['Cowpea','Crotalaria','Spider plant'] else 'fruit_slq'
            x=prefix+('_length_cm_mean' if name=='fruit_mass' else '_width_cm_mean');y=prefix+('_mass_g_mean' if name=='fruit_mass' else '_length_cm_mean')
            assert r['x']==b[x] and r['y']==b[y] and r['n']==b[x.replace('_mean','_n_valid')]
    for name,metric in [('seed_mass','seed_wt_1000'),('seeds_per_g','seeds_per_g')]:
        for r in syn[name]:
            vals=[b[metric] for b in data['crops'][r['crop']]['beds'] if r['entry']=='All entries' or b['entry_name']==r['entry']]
            assert r['n']==len(vals) and math.isclose(r['value'],median(vals)) and r['low']==min(vals) and r['high']==max(vals)
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    nodes = report_nodes(root / SOURCE)
    flatten = lambda s: re.sub(r'\s+', '', s)
    checked = []
    for i, p in enumerate(nodes):
        if p.tag != '{' + ns['w'] + '}p' or p.xpath('./w:pPr/w:pStyle/@w:val', namespaces=ns) != ['Caption']:
            continue
        txt = ''.join(p.xpath('.//w:t/text()', namespaces=ns))
        m = re.match(r'^(?:Supplementary Table (S\d+)|Table (\d+))\s', txt)
        if not m: continue
        key = m.group(1) or m.group(2)
        if key not in data['tables']: continue
        source_text = ''.join(nodes[i + 1].xpath('.//w:t/text()', namespaces=ns))
        actual_text = html.fromstring('<div>' + data['tables'][key]['html'] + data['tables'][key]['notes'] + '</div>').text_content()
        assert flatten(source_text) == flatten(actual_text), 'Table text changed: ' + key
        checked.append(key)
    assert len(checked) == 167
    assert sha256((root / SOURCE).read_bytes()).hexdigest() in {SOURCE_HASH,EDITORIAL_SOURCE_HASH}
    for f in data['figures']:
        for kind in ['svg', 'png']: assert (root / 'outputs/catalogue/interactive' / f[kind]).resolve().is_file()
        assert f['caption']
    # No immutable source locators or precise coordinates enter the display payload.
    for private in ['survey_id', 'row_uuid', 'latitude', 'longitude', 'bed_id', 'batch_id', 'sample_id', 'parent_fruit_id']:
        assert not re.search(r'"' + private + r'"\s*:', payload), private
    for file in ['app.js', 'app.css', 'data.js']:
        assert (prototype / file).is_file()
    with TemporaryDirectory(prefix='tlv-web-check-', dir=evidence.parent) as folder:
        folder = Path(folder)
        target = folder / 'repeat'
        build_web_prototype(root / SOURCE, evidence, target)
        for p in prototype.rglob('*'):
            if p.is_file():
                repeated = target / p.relative_to(prototype)
                assert repeated.is_file() and p.read_bytes() == repeated.read_bytes(), str(p.relative_to(prototype))
        try: build_web_prototype(root / SOURCE, evidence, target)
        except AssertionError: pass
        else: raise AssertionError('An occupied destination was accepted')
        bad = folder / 'wrong-source.docx';bad.write_bytes(b'not the reviewed report')
        try: build_web_prototype(bad, evidence, folder / 'bad-output')
        except AssertionError: pass
        else: raise AssertionError('A different report was accepted')
        assert not (folder / 'bad-output').exists()
    result = dict(numerical_and_units_pass=True, full_R_settings_checked=total_settings,
        preserved_table_texts=checked, daily_records=total_days, descriptor_responses=total_answers,
        original_figures=181, exact_repeat=True, source_destination_guards=True,
        protected_field_names_absent=True)
    print(json.dumps(result))
    return result


def verify_interface(prototype, folder):
    """Reconcile browser-captured comparison cells with the R-owned payload."""
    data = json.loads((prototype / 'data.js').read_text(encoding='utf-8').removeprefix('window.TLV=').strip().removesuffix(';'))
    controls = cells = 0
    for crop, filename, count in [('Amaranth', 'Amaranth', 30), ('African Nightshade', 'African-Nightshade', 62), ('Pumpkin', 'Pumpkin', 76), ('Cowpea', 'Cowpea', 47), ('Crotalaria','Crotalaria',45), ('Ethiopian kales','Ethiopian-kales',57), ('Jute mallow','Jute-mallow',46), ('Spider plant','Spider-plant',45)]:
        c = data['crops'][crop]
        receipts = json.loads((folder / ('matrix-checks-' + filename + '.json')).read_text())
        assert len(receipts) == count
        settings = {(r['entry_name'], r['season'], r['location'], r['metric']): r for r in c['settings']}
        for receipt in receipts:
            assert not receipt['bad'] and receipt['crop'] == crop
            assert receipt['rows'] == len({b['entry_name'] for b in c['beds']})
            metric = receipt['metric']
            expected = len(c['days']) if metric == 'curves' else len(c['batches']) if metric in ['final', 'timing'] else len(c['beds'])
            if metric == 'geometry-raw':
                expected += len(c['samples']['leaf_samples'])
            if crop == 'African Nightshade' and metric == 'geometry':
                sample_table = 'fruit_slq_samples' if receipt['topic'] == 'fruit' else 'leaf_samples'
                expected += len(c['samples'][sample_table])
            if crop == 'Pumpkin' and metric.startswith('geometry'):
                expected = {'geometry':90, 'geometry-raw':990, 'geometry-vine':90,
                            'geometry-vine-raw':270, 'geometry-fruit':360,
                            'geometry-fruit-count':270, 'geometry-seed':270,
                            'geometry-seed-raw':1800}[metric]
                assert receipt['chart']['points'] == expected
            if crop in ['Cowpea','Crotalaria'] and metric.startswith('geometry'):
                expected=792 if metric.endswith('-raw') else 72
                assert receipt['chart']['points']==expected
            if crop=='Ethiopian kales' and metric.startswith('geometry'):
                expected=198 if metric.endswith('-raw') else 18
                assert receipt['chart']['points']==expected
            if crop=='Jute mallow' and metric.startswith('geometry'):
                expected=1386 if metric.endswith('-raw') else 126
                assert receipt['chart']['points']==expected
            if crop=='Spider plant' and metric.startswith('geometry'):
                expected={'geometry':54,'geometry-raw':594,'geometry-pod':36,'geometry-pod-raw':387}[metric]
                assert receipt['chart']['points']==expected
            assert receipt['records'] == expected, (crop, metric, receipt['records'], expected)
            if any(m['key']==metric for m in c['metrics']):
                assert receipt['chart']['points'] == sum(b[metric] is not None for b in c['beds'])
            for cell in receipt['numeric']:
                r = settings[cell['entry'], int(cell['season']), cell['site'], metric]
                for k in ['centre', 'low', 'high']:
                    actual = None if cell[k] in ['null', ''] else float(cell[k])
                    assert actual == r[k], (crop, metric, k, actual, r[k])
                assert int(cell['n']) == r['n'] and int(cell['recordCount']) == 3
                cells += 1
            controls += 1
    collisions = json.loads((folder / 'bar-collision-checks.json').read_text())
    assert len(collisions) == 24
    assert {(r['crop'], r['viewport']) for r in collisions} == {(c, w) for c in data['crops'] for w in [1024, 1280, 1440]}
    for r in collisions:
        assert not r['collisions'] and r['labels'] == len(data['crops'][r['crop']]['batches'])
    # Direct event/mass values must never be reported as sample counts.
    cards=json.loads((folder/'numeric-card-checks.json').read_text())
    visited=set()
    for card in cards:
        crop,metric=card['crop'],card['metric'];c=data['crops'][crop]
        m=next(m for m in c['metrics'] if m['key']==metric)
        parts=card['point'].split(';');entry=parts[0].strip()
        season=int(re.search(r'Season (\d+)',card['point'])[1])
        site=next(s for s in ['Emmaloba','Essunza'] if any(p.strip().startswith(s) for p in parts[1:]))
        block=int(re.search(r'Block (\d+)',card['point'])[1])
        bed=next(b for b in c['beds'] if (b['entry_name'],b['season'],b['location'],b['block'])==(entry,season,site,block))
        key=m.get('sample_count_key') or (re.sub(r'_(mean|iqr)$','_n_valid',metric) if re.search(r'_(mean|iqr)$',metric) else None)
        expected=bed.get(key) if key else None
        actual=[r['value'] for r in card['fields'] if r['label']=='Measurements in this bed']
        assert actual==([] if expected is None else [str(expected)]),(crop,metric,expected,actual)
        visited.add((crop,metric))
    assert visited=={(crop,m['key']) for crop,c in data['crops'].items() for m in c['metrics']}
    print(json.dumps(dict(interface_controls=controls,R_matrix_cells=cells,collision_viewports=24,numeric_characteristic_cards=len(visited))))


def verify_synthesis_interface(prototype, folder):
    data=json.loads((prototype/'data.js').read_text(encoding='utf-8').removeprefix('window.TLV=').strip().removesuffix(';'))
    syn=data['synthesis'];checks=json.loads((folder/'synthesis-controls-pass2.json').read_text())
    expected={'extent':48,'pace':48,'nursery-difference':24,'ranges':39,'stalks':28,'leaf-crop':24,'leaf-entry':117,'leaf-sensitivity':6,'architecture':30,'dimensions':324,'fruit-mass':252,'seed-counts':180,'seed-mass':8,'seeds-g':8,'direction':468,'difference-germination':117,'difference-flowering':117,'difference-leaf':117,'difference-mass':117,'patterns':77,'agreement':77,'recognition':39}
    assert len(checks)==22 and {r['mode'] for r in checks}==set(expected)
    point_count=0
    for r in checks:
        m=next(m for m in syn['modes'] if m['id']==r['mode']);chart=r['chart'];table=r['table']
        assert chart['title']==table['title']==m['label'] and table['rows']>0
        assert int(re.match(r'^(\d+)',chart['scope'])[1])==expected[r['mode']]
        assert not chart['bad'] and not table['bad'] and not chart['overflow'] and not table['overflow']
        if r['mode'] not in ['agreement','direction']:assert chart['svgs']>0
        rows=syn[m['dataset']]
        for p in chart['points']:
            if p.get('synthValue') not in [None,''] or p.get('synthX') not in [None,'']:
                candidates=[z for z in rows if z['crop']==p['synthCrop'] and z.get('entry','')==p['synthEntry'] and str(z.get('season',''))==p['synthSeason'] and z.get('location','')==p['synthSite'] and str(z.get('block',''))==p['synthBlock']]
                if m['kind']=='magnitude':candidates=[z for z in candidates if z['metric']==m['id'][11:]]
                assert candidates,(r['mode'],p)
                assert any(all(float(p['synth'+k.upper() if k in ['x','y'] else 'synthValue'])==z[k] for k in ['value','x','y'] if p.get('synth'+k.upper() if k in ['x','y'] else 'synthValue') not in [None,'']) for z in candidates),(r['mode'],p)
            point_count+=1
        if r['mode']=='direction':assert len(chart['cells'])==468
    cards=json.loads((folder/'synthesis-cards.json').read_text());assert len(cards)==21 and all(not r['bad'] and r['fields'] for r in cards)
    mobile=json.loads((folder/'mobile-controls-final.json').read_text());assert len(mobile)==44 and all(r['title'] and not r['overflow'] and not r['bad'] for r in mobile)
    panels=json.loads((folder/'synthesis-exhibit-panels.json').read_text());assert len(panels)==77 and all(not r['bad'] and r['text']>50 and all(i['complete'] and i['width'] for i in r['images']) for r in panels)
    layout=json.loads((folder/'support-layout-checks.json').read_text())
    assert len(layout)==65 and sum(r['width']==1280 for r in layout)==63
    assert all(r['belowIntro'] and r['alignedLeft'] and r['noForcedBreaks'] and not r['pageOverflow'] and r['allButtonsInside'] and abs(r['buttonsWidth']-r['sectionWidth'])<1 and r['titleHeight']<35 for r in layout)
    print(json.dumps(dict(synthesis_controls=22,point_marks=point_count,point_card_types=21,mobile_views=44,linked_exhibit_panels=77,support_layout_checks=65)))


def verify_inline_details(prototype, folder):
    """Reject missing tables, misplaced panels and loss of batch/bed observations."""
    data=json.loads((prototype/'data.js').read_text(encoding='utf-8').removeprefix('window.TLV=').strip().removesuffix(';'))
    checks=json.loads((folder/'inline-all-crop-tables.json').read_text())
    assert len(checks)==408
    expected={}
    for crop in data['crops']:
        records=json.loads((folder/('matrix-checks-'+crop.replace(' ','-')+'.json')).read_text())
        expected.update({(crop,r['topic'],r['metric']):r for r in records})
    assert {(r['crop'],r['topic'],r['metric']) for r in checks}==set(expected)
    for r in checks:
        prior=expected[r['crop'],r['topic'],r['metric']]
        assert r['title'] and r['tables'] and r['rows']==prior['rows'] and r['records']==prior['records'],r
        assert not (r['nested'] or r['bad'] or r['overflow'])
    batches=json.loads((folder/'inline-batch-details.json').read_text())
    crops=json.loads((folder/'inline-crop-details.json').read_text())
    synthesis=json.loads((folder/'inline-synthesis-details.json').read_text())
    assert len(batches)==len(crops)==48 and len(synthesis)==24
    for r in batches+crops+synthesis:
        assert r['title'] and r['context'] and not any(r[k] for k in ['dialog','nestedMain','internalScroll','overflow','bad']),r
        assert r['bounds']['left']>=0 and r['bounds']['right']<=r['width']
        assert all(x<2 for x in r['buttons']) and len(r['basis'])<=1
        assert r['fields'] or r['rows']
    assert {(r['tag'].split('|')[0],r['tag'].split('|')[1],r['width']) for r in batches}=={(c,m,w) for c in data['crops'] for m in ['final','curves','timing'] for w in [390,1280]}
    for r in batches:
        crop,mode=r['tag'].split('|');_,entry,season,site=r['context'].split('; ')
        season=int(season.removeprefix('Season '));c=data['crops'][crop]
        b=next(b for b in c['batches'] if (b['entry_name'],b['season'],b['location'])==(entry,season,site))
        f=dict(r['fields'])
        assert int(f['Seeds sown'])==b['seeds_sown'] and int(f['Seeds germinated'])==b['final_recorded_germinated']
        assert abs(float(f['Final germination'].removesuffix('%'))-100*b['final_recorded_fraction'])<=.051
        assert int(f['First germination day'].split()[0])==b['first_positive_curve_day']
        assert int(f['Last recorded new germination'].split()[0])==b['last_positive_curve_day']
        assert abs(float(f['Mean germination time'].split()[0])-b['mean_recorded_germination_day'])<=.051
        days=[d for d in c['days'] if (d['entry_name'],d['season'],d['location'])==(entry,season,site)]
        assert len(r['rows'])==len(days)
        for row,day in zip(r['rows'],days):
            assert [int(v) for v in row[:3]]==[day['day'],day['new_germinated'],day['cumulative_germinated']]
            assert abs(float(row[3])-day['cumulative_percent'])<=.051
        if mode=='timing':
            for label,key in [('50% of seeds sown','t50_sown'),('50% of recorded germinants','t50_recorded'),('90% of seeds sown','t90_sown'),('90% of recorded germinants','t90_recorded')]:
                assert f[label]==('Day '+str(b[key+'_right_day']) if b[key+'_status']=='reached' else 'Not reached within the recorded window')
    for r in crops:
        crop,metric=r['tag'].split('|');_,entry,season,site=r['context'].split('; ');season=int(season.removeprefix('Season '))
        if metric=='leaf_length_cm_mean':
            assert r['headers'][0]==['Measurement','Block 1','Block 2','Block 3'] and len(r['basis'])==1
            vals=[b[metric] for b in sorted(data['crops'][crop]['beds'],key=lambda x:x['block']) if (b['entry_name'],b['season'],b['location'])==(entry,season,site)]
            assert all(abs(float(v)-z)<=.051 for v,z in zip(r['rows'][0][1:],vals))
        elif metric.startswith('descriptor:'):
            assert r['headers'][0]==['Measurement','Block 1','Block 2','Block 3']
            vals=[a['state'] for a in sorted(data['crops'][crop]['descriptors'][metric.split(':')[1]]['answers'],key=lambda x:x['block']) if (a['entry_name'],a['season'],a['location'])==(entry,season,site)]
            assert r['rows'][0][1:]==vals
        else:assert len(r['rows'])==30
    tables=json.loads((folder/'inline-synthesis-tables.json').read_text())
    assert len(tables)==44 and {r['mode'] for r in tables}=={m['id'] for m in data['synthesis']['modes']}
    assert all(r['rows'] and r['title'] and not (r['nested'] or r['bad'] or r['overflow']) for r in tables)
    edge=json.loads((folder/'inline-edge-checks.json').read_text())
    f=dict(edge['disagreement']['fields']);assert f['First germination day']=='3 days after sowing' and f['Entered first germination day']=='2 days after sowing'
    assert len(edge['seeds']['rows'])==90 and edge['seeds']['rows'][0][1:4]==['1','1','1']
    assert edge['keyboard']['open']==0 and edge['keyboard']['expanded']=='false' and edge['keyboard']['focused'] is not None
    print(json.dumps(dict(fresh_crop_table_views=408,inline_batch_views=48,inline_crop_views=48,inline_synthesis_views=24,synthesis_table_viewports=44)))


def verify_final_review(prototype, folder, prior, overrides=None):
    """Reconcile fresh whole-dashboard receipts and real downloads with the release."""
    overrides=overrides or {}
    def read(name):
        return overrides[name] if name in overrides else json.loads((folder/name).read_text(encoding='utf-8'))
    payload=lambda p:json.loads(p.read_text(encoding='utf-8').removeprefix('window.TLV=').strip().removesuffix(';'))
    data=payload(prototype/'data.js')
    assert data==payload(folder/'recovery/outputs/catalogue/interactive/data.js')
    controls=read('all-crop-controls.json');assert len(controls)==408
    expected={}
    for crop in data['crops']:
        expected.update({(crop,r['topic'],r['metric']):r for r in json.loads((prior/('matrix-checks-'+crop.replace(' ','-')+'.json')).read_text())})
    assert {(r['crop'],r['topic'],r['metric']) for r in controls}==set(expected)
    cells=0
    for r in controls:
        ref=expected[r['crop'],r['topic'],r['metric']];chart=r['chart'];table=r['table']
        assert chart['title'] and (chart['svgs'] or chart['tables']) and not (chart['bad'] or chart['overflow'])
        assert chart['points']==ref['chart']['points'] and table['rows']==ref['rows'] and table['records']==ref['records'],r
        assert not (table['bad'] or table['overflow'] or table['nested'])
        source={(x['entry_name'],x['season'],x['location'],x['metric']):x for x in data['crops'][r['crop']]['settings']}
        for cell in table['numeric']:
            z=source[cell['entry'],int(cell['season']),cell['site'],r['metric']]
            for key in ['centre','low','high']:
                assert (None if cell[key] in [None,'null',''] else float(cell[key]))==z[key]
            assert int(cell['n'])==z['n'];cells+=1
    assert cells==7116
    selections=read('entry-filter-checks.json');assert len(selections)==39
    for r in selections:
        assert r['allChart']['points']==6 and r['oneChart']['points']==1 and r['table']['rows']==1 and len(r['table']['cells'])==1
        c=r['table']['cells'][0];assert (c['entry'],c['site'],c['season'],c['records'])==(r['entry'],'Essunza',2,1)
        b=next(b for b in data['crops'][r['crop']]['batches'] if (b['entry_name'],b['location'],b['season'])==(r['entry'],'Essunza',2))
        assert abs(float(c['value'].removesuffix('%'))-100*b['final_recorded_fraction'])<=.051
    settings=read('setting-filter-checks.json');assert len(settings)==48
    for r in settings:
        n=len({b['entry_name'] for b in data['crops'][r['crop']]['beds']})
        assert r['table']['rows']==r['table']['records']==n and not (r['table']['bad'] or r['table']['overflow'])
    synthesis=read('all-synthesis-controls.json');assert len(synthesis)==22
    for r in synthesis:
        assert r['chart']['title']==r['table']['title']==next(m['label'] for m in data['synthesis']['modes'] if m['id']==r['mode'])
        assert (r['chart']['svgs'] or r['chart']['tables']) and r['table']['rows'] and not any(x[k] for x in [r['chart'],r['table']] for k in ['bad','overflow'])
    filters=read('synthesis-filter-checks.json');assert len(filters)==22
    for r in filters:
        m=next(m for m in data['synthesis']['modes'] if m['id']==r['mode']);rows=data['synthesis'][m['dataset']]
        crops={x['crop'] for x in rows};entries={x['crop']+'::'+x['entry'] for x in rows if x.get('entry') not in [None,'All entries']} if m['entry'] else set()
        assert set(r['original']['crop'])=={'all'}|crops and set(r['original']['entries'])=={'all'}|entries
        seasons={str(x['season']) for x in rows if isinstance(x.get('season'),int)}
        assert set(r['original']['seasons'])=={'all'}|seasons
        flags=dict(r['original']['disabled']);paired=m['kind'] in ['difference','scatter-difference','direction','magnitude']
        assert flags==dict(synCrop=len(crops)==1,synEntry=not m['entry'],synSeason=m['fixed'],synSite=m['fixed'] or paired)
        assert r['filtered']['rows'] and not r['filtered']['overflow'] and not r['chart']['bad']
    mobile=read('mobile-crop-themes.json');assert len(mobile)==56
    mobile_syn=read('mobile-synthesis-controls.json');assert len(mobile_syn)==22
    for r in mobile+mobile_syn:
        assert r['chart']['title'] and (r['chart']['svgs'] or r['chart']['tables']) and r['table']['rows']
        assert not any(x[k] for x in [r['chart'],r['table']] for k in ['bad','overflow'])
        if r.get('detail'):
            z=r['detail'];assert z['title'] and z['left']>=0 and z['right']<=390 and not z['nestedScroll'] and z['basis']<=1
    mobile_filters=read('mobile-filter-checks.json');assert len(mobile_filters)==8
    assert all(r['open']['expanded']=='true' and r['open']['label']=='Done' and not r['open']['overflow'] and r['table']['rows']==r['table']['records']==1 for r in mobile_filters)
    bars=read('responsive-bars-and-filters.json');assert len(bars)==48
    assert all(not (r['collisions'] or r['clipped'] or r['overflow']) and abs(r['filterLeft']-r['mainLeft'])<1 and abs(r['filterRight']-r['mainRight'])<1 for r in bars)
    tablet=read('tablet-stack-checks.json');assert len(tablet)==8
    assert all(len(r['svg'])==3 and all(x['width'] and x['height'] for x in r['svg']) and not r['overflow'] and max(r['barWidths'])>100 for r in tablet)
    typography=read('tablet-synthesis-typography.json')
    assert all(r['width']/float(r['viewBox'].split()[2])>.9 for r in typography['svg'])
    tables=read('canonical-table-panels.json');assert len(tables)==167 and {r['id'] for r in tables}==set(data['tables'])
    assert all(r['title'] and r['rows'] and r['text'] and not r['overflow'] for r in tables)
    nav=read('navigation-and-hovers.json');assert nav['legacy']['compareLinks']==0 and nav['legacy']['active']==['Explore crops']
    assert nav['legacy']['entry']=='Elanda' and nav['legacy']['site']=='Essunza' and nav['legacy']['season']=='2'
    assert len(nav['hovers'])==11 and all(r['background']=='rgb(17, 76, 63)' and r['shadow']!='none' and all(c=='rgb(255, 255, 255)' for c in r['children']) for r in nav['hovers'])
    colour=read('colour-consistency.json');assert colour['activeNavigation']==colour['hoverCard']=='rgb(17, 76, 63)' and colour['token']=='#114c3f'
    assert colour['siteColours']==['#176453','#9B501D'] and 'blur(18px)' in colour['filterBackdrop']
    layout=read('final-glass-layout.json');assert not layout['overflow'] and layout['filter']['left']==layout['main']['left'] and layout['filter']['right']==layout['main']['right'] and layout['filter']['top']==layout['header']['bottom'] and 'blur(18px)' in layout['blur']
    history=read('saved-link-and-history-checks.json')
    for key in ['recovery','back']:assert history[key]['season']=='all' and history[key]['scope'].startswith('30 ')
    for key in ['explicit','forward']:assert history[key]['season']=='3' and history[key]['scope'].startswith('10 ')
    assert history['default']['scope'].startswith('48 ') and history['default']['season']=='all'
    copied=read('copy-link-check.json');assert copied['copied'] and copied['restored']['entry']=='Elanda' and copied['restored']['rows']==1
    search=read('search-checks.json');assert search['entry']['crop']=='Amaranth' and search['entry']['entry']=='all' and 'Livokoi' in search['entry']['focus']
    assert search['within']['matches']==1 and search['library']==['S95'] and search['pointer']['style']=='none'
    assert not read('final-browser-errors.json')['errors']
    script=(prototype/'app.js').read_text(encoding='utf-8');assert script.index('function supportingCSV')<script.rindex('})();')
    # Real downloaded files, not fabricated export fixtures.
    csv_rows=lambda name:list(csv.reader((folder/name).open(encoding='utf-8-sig',newline='')))
    for crop,c in data['crops'].items():
        file=crop.replace(' ','-')+'-nursery.csv';records=csv_rows(file);start=next(i for i,r in enumerate(records) if r and r[0]=='Entry');records=records[start+1:]
        assert len(records)==len(c['batches'])
        for r,b in zip(records,c['batches']):
            assert r[:5]==[b['entry_name'],str(b['season']),b['location'],str(b['seeds_sown']),str(b['final_recorded_germinated'])]
            for v,z in zip(r[5:],[100*b['final_recorded_fraction'],b['first_positive_curve_day'],b['last_positive_curve_day'],b['mean_recorded_germination_day']]):assert abs(float(v)-z)<=.051
        svg=E.parse(str(folder/(crop.replace(' ','-')+'-leaf.svg')));assert 'Arial' in svg.getroot().get('font-family','') and not svg.xpath('//*[local-name()="image" or local-name()="foreignObject"]')
    for crop in ['Cowpea','Crotalaria','Ethiopian kales','Jute mallow','Spider plant']:
        records=csv_rows(crop.replace(' ','-')+'-samples.csv');start=next(i for i,r in enumerate(records) if r and r[0]=='Entry');records=records[start+1:];c=data['crops'][crop]
        metric='reproductive_units_per_plant_mean' if crop in ['Cowpea','Crotalaria'] else 'plant_height_cm_mean';m=next(m for m in c['metrics'] if m['key']==metric);samples=c['samples'][m['sample_table']]
        assert len(records)==len(samples)
        for r,b in zip(records,samples):
            assert r[:5]==[b['entry_name'],str(b['season']),b['location'],str(b['block']),str(b['sample_position'])] and math.isclose(float(r[5]),b[m['sample_key']],rel_tol=1e-13)
    records=csv_rows('Pumpkin-individual-seeds.csv');start=next(i for i,r in enumerate(records) if 'Entry' in r and 'Observation level' in r);assert len(records[start+1:])==1800
    records=csv_rows('supporting-table-S4.csv');t=data['tables']['S4'];assert records[3:3+len(t['cells'])]==t['cells']
    note_container=html.fromstring('<div>'+t['notes']+'</div>');notes=note_container.xpath('.//p') or [note_container];normal=lambda s:' '.join(s.split())
    assert records[-len(notes)-1]==['Table notes'] and [normal(r[0]) for r in records[-len(notes):]]==[normal(n.text_content()) for n in notes]
    records=csv_rows('synthesis-stalks.csv');assert dict(r for r in records[1:7] if len(r)==2)['Assessment period']=='Seasons 2, 3' and len(records[9:])==28
    svg=E.parse(str(folder/'single-entry-architecture.svg'));assert svg.getroot().get('viewBox').split()[2]=='500';text=' '.join(svg.getroot().itertext());assert 'Season 3' in text and 'Season 1' not in text and 'Season 2' not in text
    index=list(csv.DictReader(Path('outputs/catalogue/figures/crop-comparisons/figure-index.csv').open(encoding='utf-8-sig',newline='')))
    assert sha256((folder/'original-figure-001.png').read_bytes()).hexdigest()==index[0]['PNG SHA-256']
    print(json.dumps(dict(final_crop_controls=408,fresh_R_cells=cells,entry_filters=39,setting_filters=48,synthesis_filters=22,mobile_themes=78,canonical_panels=167,responsive_width_checks=48,tablet_rechecks=8,real_crop_CSV_SVG_downloads=16,individual_sample_downloads=6)))


def verify_credits(prototype, folder):
    """Check original branding, supported years, placement and hovered text gutters."""
    data = json.loads((prototype/'data.js').read_text(encoding='utf-8').removeprefix('window.TLV=').strip().removesuffix(';'))
    assert (prototype/'data.js').read_bytes() == (folder/'recovery/outputs/catalogue/interactive/data.js').read_bytes()
    sowing = {b['sowing_date'][:4] for c in data['crops'].values() for b in c['batches']}
    years = {v[:4] for c in data['crops'].values() for b in c['beds'] for k,v in b.items() if k.endswith('_date') and isinstance(v,str)}
    assert sowing == {'2024','2025'} and years == {'2024','2025','2026'}
    logos = json.loads((folder/'logo-provenance.json').read_text())
    assert {x['file'] for x in logos} == {'alliance-cgiar.jpg','biovision.jpg'}
    for x in logos:
        for p in [prototype/'assets'/x['file'], Path('scripts/04-analysis/catalogue-assets')/x['file']]:
            assert sha256(p.read_bytes()).hexdigest() == x['sha256']
    layout = json.loads((folder/'responsive-credits-checks.json').read_text())
    assert len(layout)==12 and {(x['page'],x['width']) for x in layout}=={(p,w) for p in ['home','about'] for w in [320,390,540,768,1024,1440]}
    for r in layout:
        assert not r['overflow'] and r['period'] and r['positionCorrect'],r
        assert len(r['logos'])==2 and all(x['loaded'] and x['inBounds'] and x['width']>50 for x in r['logos'])
        assert all(abs(x['width']/x['height']-x['naturalWidth']/x['naturalHeight'])<.02 for x in r['logos'])
        assert all(c['paddingLeft']>=18 and c['paddingRight']>=18 and c['childrenInside'] for c in r['cards'])
    hovers=json.loads((folder/'hover-padding-checks.json').read_text());assert len(hovers)==6
    for r in hovers:
        assert r['hover'] and r['background']=='rgb(17, 76, 63)' and r['shadow']!='none'
        assert r['paddingLeft']>=18 and r['paddingRight']>=18
        assert all(x['left']>=18 and x['right']>=18 and x['color']=='rgb(255, 255, 255)' for x in r['children'])
    footers=json.loads((folder/'footer-regression-checks.json').read_text());assert len(footers)==20
    for r in layout+footers:
        assert all(s in r['footer'] for s in ['Alliance of Bioversity International and CIAT','Biovision Foundation','2024–2026','39 entries'])
    assert all(not r['overflow'] and r['contentPresent'] for r in footers)
    hover=json.loads((folder/'observation-hover-check.json').read_text());assert hover['visible'] and '53 days after sowing' in hover['text'] and hover['left']>=0 and hover['right']<=hover['width']
    assert not json.loads((folder/'browser-errors.json').read_text())
    print(json.dumps(dict(branding_viewports=12,padded_real_hovers=6,footer_regressions=20,original_logo_files=2,data_unchanged=True,observation_pointer_hover=True)))


def verify_publication_downloads(prototype, folder):
    """Reconcile C244 historical cleanup receipts; C245 supersedes its status UI."""
    assert (prototype/'data.js').read_bytes()==(folder/'recovery/outputs/catalogue/interactive/data.js').read_bytes()
    source=(prototype/'app.js').read_text(encoding='utf-8')
    assert not re.search(r'href=[\"\'][^\"\']*\.docx',source)
    checks=json.loads((folder/'publication-layout-checks.json').read_text())
    assert len(checks)==12 and {(r['view'],r['width']) for r in checks}=={(p,w) for p in ['home','about'] for w in [320,390,540,768,1024,1440]}
    for r in checks:
        assert not (r['wordLinks'] or r['emptyLinks'] or r['overflow']),r
        assert len(r['pending'])==1 and all(x['text']=='Publication forthcoming' and x['inBounds'] and not x['interactive'] for x in r['pending'])
        assert len(r['pdfLinks'])==(1 if r['view']=='about' else 0)
        assert all(x['label']=='Complete supplementary tables (PDF)' and x['href'].endswith('vihiga-tlv-catalogue-supplement-revised-print.pdf') for x in r['pdfLinks'])
    hover=json.loads((folder/'forthcoming-hover.json').read_text());assert hover['hover'] and hover['noticeColor']=='rgb(255, 255, 255)'
    smoke=json.loads((folder/'static-data-smoke-checks.json').read_text());assert len(smoke)==18
    assert all(r['title'] and r['svgs'] and not r['wordLinks'] and not r['overflow'] and set(r['scripts'])=={'data.js','app.js'} for r in smoke)
    downloaded=json.loads((folder/'pdf-download-verification.json').read_text())
    pdf=Path('outputs/catalogue/revision/print-proof/vihiga-tlv-catalogue-supplement-revised-print.pdf')
    assert downloaded['sha256']==sha256(pdf.read_bytes()).hexdigest() and downloaded['bytes']==pdf.stat().st_size
    assert downloaded['pages']==123 and downloaded['tables']==[f'S{i}' for i in range(1,96)]
    assert not json.loads((folder/'browser-errors.json').read_text())
    rename=json.loads((folder/'report-rename.json').read_text());assert not Path(rename['former']).exists() and sha256(Path(rename['current']).read_bytes()).hexdigest()==rename['sha256']
    manifest=list(csv.DictReader(Path('outputs/catalogue/revision/file-manifest.csv').open(encoding='utf-8-sig',newline='')));assert len(manifest)==36
    for r in manifest:
        p=Path(r['Path from repository root']);assert p.is_file() and p.stat().st_size==int(r['Bytes']) and sha256(p.read_bytes()).hexdigest()==r['SHA-256'],str(p)
    retired=json.loads((folder/'retired-proof-records.json').read_text());assert len(retired)==8
    for r in retired:
        p=Path(r['FormerPath']);assert not p.exists() or sha256(p.read_bytes()).hexdigest()!=r['SHA256']
        assert r['RecoveryStatus']=='Not retained'
    print(json.dumps(dict(publication_layouts=12,static_site_smoke_checks=18,working_Word_links=0,complete_supplement_tables=95,renamed_report_unchanged=True,retired_documents=8,manifest_records=36)))


def verify_download_cards(prototype, folder):
    """Verify real placeholder clicks, shared hover surfaces and responsive cards."""
    source=(prototype/'app.js').read_text(encoding='utf-8')
    assert not re.search(r'href=[\"\'][^\"\']*\.docx',source)
    assert 'data-publication-pending' in source and "e.preventDefault();toast('Publication forthcoming." in source
    records=json.loads((folder/'download-card-checks.json').read_text())
    assert {(r['view'],r['width']) for r in records}=={(v,w) for v in ['home','about'] for w in [320,390,540,768,1024,1440]}
    for r in records:
        assert not r['overflow'] and not r['wordLinks']
        assert r['placeholderLinks']==1 and r['placeholderHref']=='#'
        assert r['clickPreservedURL'] and r['clickPreservedScroll'] and r['keyboardPreservedView'] and r['noticeVisible']
        if r['view']=='about':
            assert len(r['cards'])==2
            assert all(c['inBounds'] and c['paddingLeft']>=18 and c['paddingRight']>=18 and c['childrenInside'] for c in r['cards'])
            assert r['pdfHref'].endswith('vihiga-tlv-catalogue-supplement-revised-print.pdf')
            assert r['cardColumns']==(1 if r['width']<=760 else 2)
    hovers=json.loads((folder/'card-hover-checks.json').read_text())
    assert {'download-publication','download-supplement','home-publication','crop','finding','route','about','support','original','library'}.issubset({r['kind'] for r in hovers})
    for r in hovers:
        assert r['hover'] and r['background']=='rgb(17, 76, 63)' and r['shadow']!='none',r
        assert all(c=='rgb(255, 255, 255)' for c in r['textColors']),r
    assert not json.loads((folder/'browser-errors.json').read_text())
    print(json.dumps(dict(current_download_layouts=12,placeholder_clicks_preserve_view=True,shared_hover_cards=len(hovers),working_Word_links=0)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--prototype', type=Path, required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--interface-evidence', type=Path)
    parser.add_argument('--review-evidence', type=Path)
    parser.add_argument('--credits-evidence', type=Path)
    parser.add_argument('--publication-evidence', type=Path)
    parser.add_argument('--download-card-evidence', type=Path)
    args = parser.parse_args()
    verify(args.prototype, args.evidence)
    if args.interface_evidence:
        verify_interface(args.prototype, args.interface_evidence)
        verify_synthesis_interface(args.prototype, args.interface_evidence)
        verify_inline_details(args.prototype, args.interface_evidence)
    if args.review_evidence:
        assert args.interface_evidence, 'The source-reconciled earlier interface receipts are required.'
        verify_final_review(args.prototype, args.review_evidence, args.interface_evidence)
    if args.credits_evidence:
        verify_credits(args.prototype, args.credits_evidence)
    if args.publication_evidence:
        verify_publication_downloads(args.prototype, args.publication_evidence)
    if args.download_card_evidence:
        verify_download_cards(args.prototype, args.download_card_evidence)
