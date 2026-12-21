"""Assemble the crop-first catalogue from the approved C55 Word source."""

from argparse import ArgumentParser
from collections import Counter
from copy import deepcopy
import csv
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from collections import defaultdict

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.table import Table
from PIL import Image, ImageChops

from refine_catalogue_exhibits import (
    COLS, INK, active_fields, all_amaranth_leaves, caption_anchors, prepend_legend,
    refresh_navigation,
)
from write_germination_proof import OUT, field


SOURCE_SHA = '2bb53a443786e6fed54e706c10a3d94cd9139734ae7e1b817afbd1ba1a5e6dd5'
CROPS = ('African nightshade', 'Amaranth', 'Cowpea', 'Crotalaria', 'Ethiopian kales',
         'Jute mallow', 'Pumpkin', 'Spider plant')
OPENINGS = (1194, 1320, 2026, 2280, 2540, 2616, 3039, 3399, 3596)
SYNTHESIS = (1174, 1176, 1178, 1180, 1183, 1185, 1187, 1189)
NURSERY = (279, 292, 305, 318, 331, 344, 357, 370, 383)
STAGES = (
    ('Nursery germination', tuple((a, b) for a, b in zip(NURSERY, NURSERY[1:]))),
    ('Vegetative characteristics', ((410,428),(428,452),(452,476),(476,497),(497,518),
                                    (518,539),(539,563),(563,587))),
    ('Flowering and inflorescence', ((598,604),((604,613),(651,656),(699,704)),((613,619),(656,661)),
                                   ((619,625),(661,666)),((625,631),(666,674),(704,712)),
                                   (631,637),((637,643),(674,682)),((643,649),(682,687)))),
    ('Fruit and reproductive development', ((729,756),(),(756,782),(782,809),(809,828),
                                           (828,850),(850,882),(882,906))),
    ('Seed and seed-bearing organs', ((924,933),((933,940),(1014,1019)),(1019,1027),(972,976),
                                      ((940,946),(976,980)),(946,956),((980,1014),(1027,1042)),(956,962))),
    ('Post-harvest seed characteristics', tuple((i, i+(13 if i == 1049 else 10))
                                               for i in (1049,1062,1072,1082,1092,1102,1112,1122))),
)
SETTINGS = tuple(f'{site} in Season {s}' for s in (1, 2, 3) for site in ('Emmaloba', 'Essunza'))
EXHIBIT = re.compile(r'^(Figure \d+|Table \d+|Supplementary Table S\d+)\b')
COMMENT_MARKERS = './/w:commentRangeStart|.//w:commentRangeEnd|.//w:commentReference'

COWPEA_LEADS = {
    307: 'The paired endpoints show a reversal for the crop between Seasons 1 and 3, with Elanda the only entry to favour Emmaloba in Season 2 ({ref}).',
    454: 'The states common to all 72 beds provide a baseline for recognizing differences in habit and leaflet form among the entries ({ref}).',
    457: 'The growth-habit contrast held in every block. The Twining responses are confined to Elanda ({ref}).',
    460: 'Elanda’s Ovate leaflet response was specific to two Essunza seasons. Its growth habit stayed Twining in those same beds ({ref}).',
    469: 'Pooling the 18 bed means per entry makes the separation in leaflet breadth visible while retaining the overlap in leaflet length ({ref}).',
    473: 'Within-bed spread is reported alongside the setting medians, so differences among entries can be read separately from differences among leaflets sampled on the same bed ({ref}).',
    615: 'The two-event display shows whether an earlier first flower also meant a shorter interval to half flowering. The lower panels use dates paired within beds ({ref}).',
    658: 'The bed-level colours distinguish Elanda’s uniform Mauve-pink from the varying responses of the other entries, including the paired Violet and White selection on Sword-like leaves ({ref}).',
    758: 'The upper panels show when fruiting and maturity occurred. The lower panels show the elapsed time on the same beds, including Wakamba’s unresolved late value ({ref}).',
    766: 'Length, breadth and the paired length-to-breadth ratio describe different aspects of pod form, with the observed ranges of the three bed means beside each setting median ({ref}).',
    770: 'Elanda’s higher pooled pod count per plant complements its shorter pooled pod length. The setting summaries show how that count varied among beds ({ref}).',
    774: 'Counts per peduncle come from a separate sample. Their setting medians and bed ranges give the corresponding measure at the peduncle scale ({ref}).',
    779: 'The setting display distinguishes beds scored Green or Light green alone from beds where Brown was selected together with another colour ({ref}).',
    1021: 'The change from Eye absent to Cream-white coincided with a change in the available choices. Within a choice period, all four entries gave the same recorded response ({ref}).',
    1024: 'Wakamba’s nine Rhomboid and nine Ovoid responses split by site in every season. The other three entries each kept the same shape across settings ({ref}).',
    1074: 'The mass ranges show that Elanda’s lighter seeds were distinct in the observed beds. The seeds-per-gram panel reports the reciprocal estimate derived on each bed ({ref}).',
    1079: 'Wakamba accounted for the cowpea beds with multiple seed-colour choices recorded together. Its Emmaloba Season 2 beds did not all show the same combination ({ref}).',
    2032: 'The field summary gives each supported setting one contribution per entry. It provides the common comparison before the stage results separate the six settings and the observed spread among beds ({ref}).',
    2060: 'Mauve-pink was recorded for Elanda in every block at both sites across all three seasons ({ref}).',
    2066: 'The median same-bed interval to 50% flowering was six days at both sites in Season 1 and lengthened to ten days at Emmaloba and eleven at Essunza in Season 3 ({ref}).',
    2075: 'In Season 2, Elanda reached 50% fruiting 22 days later after sowing at Emmaloba than at Essunza. By colour-change maturity the gap between site medians was five days ({ref}).',
    2078: 'In Season 2, the paired interval from 50% fruiting to colour-change maturity was 35 days at Essunza and 18 at Emmaloba. These are medians of within-bed intervals ({ref}).',
}

COWPEA_PROFILES = {
    2044: 'Elanda reached half of the seeds sown in every batch. Its lowest endpoint was at Essunza in Season 1, even though that batch reached the halfway threshold by Day 3 ({ref}).',
    2051: 'Elanda was Twining on all 18 beds. Its leaflet shape was Ovate on six beds, all at Essunza in Seasons 1 and 3, and Ovate lanceolate on the other 12 ({ref}).',
    2054: 'Elanda had broader median leaflets at Emmaloba than at Essunza in all three seasons. Both sites recorded their narrowest setting medians in Season 2, at 4.28 and 3.96 cm respectively ({ref}).',
    2063: 'Elanda’s first-flowering median occurred earlier after sowing at Essunza in all three seasons, by 8, 14 and 7 days respectively. Each comparison uses three beds per site ({ref}).',
    2072: 'All 18 beds recorded Green for fresh pod colour ({ref}).',
    2081: 'Elanda’s equal-setting median pod length was 13.48 cm, with six setting medians spanning 11.92 to 14.54 cm. In Season 2 the site medians for pods per plant were close, at 11.5 and 11.6, even though the median pod lengths differed ({ref}).',
    2085: 'Elanda’s seed shape was Ovoid on all 18 beds. All six Season 1 beds recorded Eye absent, and all 12 later beds recorded Cream-white once that choice became available ({ref}).',
    2090: 'All 18 beds recorded Black seed colour ({ref}).',
    2094: 'Elanda’s 1,000-seed mass medians were lower at Emmaloba in every season. The two sites’ observed bed ranges were separate in each season. Seed moisture and storage conditions were unrecorded ({ref}).',
    2105: 'In Season 3, the first recorded count at or above half of seeds sown was on Day 4 at Essunza and Day 5 at Emmaloba. The batches ended at 100% and 72.0% respectively ({ref}).',
    2112: 'Injofu was Erect on all 18 beds, a state shared by two other cowpeas. Ovate lanceolate was recorded on 12 of its 18 beds ({ref}).',
    2115: 'Injofu had broader median leaflets at Emmaloba in each season. Season 2 produced the narrowest medians at both sites, with 4.66 cm at Emmaloba and 4.04 cm at Essunza ({ref}).',
    2121: 'Injofu had nine Mauve-pink and nine Violet flower-colour responses across its 18 beds ({ref}).',
    2124: 'Injofu first flowered earlier after sowing at Essunza in all three seasons. The difference was largest in Season 2, when the site medians were Day 45 at Essunza and Day 67 at Emmaloba ({ref}).',
    2127: 'The median paired interval to half flowering was shorter at Essunza in each season. It reached seven days there in Season 3 and ten days at Emmaloba ({ref}).',
    2133: 'All 18 Injofu beds recorded Light green alone for fresh pod colour ({ref}).',
    2136: 'Season 2 had the latest median colour-change maturity at both sites, on Day 108 at Emmaloba and Day 92 at Essunza after sowing ({ref}).',
    2139: 'Injofu reached 50% fruiting earlier at Essunza in Seasons 2 and 3, yet the paired fruiting-to-maturity interval was longer there in both seasons. In Season 2 the interval medians were 36 days at Essunza and 27 at Emmaloba ({ref}).',
    2142: 'Injofu’s median pod length was greater at Emmaloba in all three seasons, with an equal-setting median of 15.18 cm. Pods per plant followed a different pattern. In Season 3, the longer Emmaloba pods accompanied a lower count per plant than at Essunza ({ref}).',
    2146: 'Injofu’s seed shape was Rhomboid on all 18 beds. Eye absent was recorded on all six Season 1 beds, and Cream-white on all 12 later beds once that choice became available ({ref}).',
    2151: 'Brown and tan was recorded as a single seed-colour choice on every Injofu bed ({ref}).',
    2155: 'Injofu was the only cowpea with higher 1,000-seed mass medians at Emmaloba in all three seasons. Its setting medians reached 201.60 g at Emmaloba in Season 2, while the Essunza medians stayed between 128.10 and 129.39 g ({ref}).',
    2165: 'The two Season 1 batches both began on Day 2. Half of seeds sown had germinated by Day 3 at Essunza and Day 6 at Emmaloba. All six batches eventually crossed that threshold within their recorded windows ({ref}).',
    2172: 'Every bed recorded Erect habit and Lineate leaflets. The Lineate scores correspond to the consistently narrow measured leaflets in this entry ({ref}).',
    2175: 'Leaflet breadth medians stayed between 1.80 and 2.16 cm across the six settings. Median lengths varied from 8.87 to 13.01 cm, so the paired ratio also varied while the Lineate score stayed the same ({ref}).',
    2181: 'Sword-like leaves was the only cowpea with Violet and White recorded together on the same bed. Six beds carried that response and the other 12 recorded Mauve-pink ({ref}).',
    2184: 'Sword-like leaves first flowered earlier after sowing at Emmaloba in Season 1, by seven days. Essunza was earlier by 16 days in Season 2 and three days in Season 3, comparing setting medians ({ref}).',
    2187: 'The two sites had the same five-day median paired interval in Season 1. In Season 2 the interval was 11 days at Emmaloba and four at Essunza ({ref}).',
    2193: 'All 18 Sword-like leaves beds recorded Green alone for fresh pod colour ({ref}).',
    2196: 'Essunza’s Season 2 median was Day 54 after sowing for 50% fruiting and Day 91 for colour-change maturity. Its early fruiting date did not carry through to an equally early maturity date ({ref}).',
    2199: 'At Essunza, the paired fruiting-to-maturity interval rose from six days in Season 1 to 37 in Season 2, then fell to 23 in Season 3. Each value is a median of intervals measured on the same beds ({ref}).',
    2202: 'The equal-setting median pod length was 13.85 cm. Median pods per peduncle stayed between 1.6 and 1.8, while the separate plant sample gave medians from 6.6 to 15.7 pods per plant ({ref}).',
    2206: 'All 18 beds recorded Ovoid seed shape. Eye absent was recorded on all six Season 1 beds, and Cream-white on all 12 later beds once that choice became available ({ref}).',
    2211: 'All 18 beds recorded the single seed-colour choice Brown and tan ({ref}).',
    2215: 'Essunza had the higher 1,000-seed mass median in every season. The corresponding bed-level estimates gave fewer seeds per gram at Essunza at the setting median ({ref}).',
    2227: 'Wakamba’s Essunza Season 1 batch ended at 44.0% by Day 4, so it never reached half of seeds sown. The Season 3 Essunza batch also ended on Day 4 and had reached 100%, showing how much final extent differed over the same recorded span ({ref}).',
    2234: 'Wakamba recorded Erect habit and Ovate leaflets on all 18 beds. Its recorded shape stayed consistent even where measured breadth changed ({ref}).',
    2237: 'At Essunza, median leaflet breadth fell from 6.82 cm in Season 1 to 3.27 cm in Season 2, then rose to 5.52 cm in Season 3. Emmaloba also had its narrowest median in Season 2 ({ref}).',
    2243: 'Nine Wakamba beds recorded Mauve-pink flowers and nine recorded White flowers ({ref}).',
    2246: 'Wakamba’s first-flowering median was ten days earlier after sowing at Emmaloba in Season 1. In Seasons 2 and 3, Essunza was earlier by 15 and four days respectively ({ref}).',
    2249: 'Essunza had the shorter median interval to half flowering in Seasons 1 and 2. In Season 3 its 13-day median was two days longer than at Emmaloba ({ref}).',
    2255: 'Wakamba recorded Brown together with Light green on 15 beds. The three exceptions were one Light green bed at Essunza in Season 1 and two beds at Essunza in Season 3, one with Brown and Green together and one with Green alone ({ref}).',
    2258: 'Wakamba’s unresolved Day 455 observation stretches the Season 3 Essunza maturity range. The median remained Day 90 with all three beds and was Day 89 with the other two ({ref}).',
    2261: 'The paired median interval from half fruiting to maturity was eight days at both sites in Season 1 and 26 and 35 days at Emmaloba and Essunza respectively in Season 2. The unresolved Season 3 date remains in the observed interval range ({ref}).',
    2264: 'Wakamba’s equal-setting median pod length was 15.86 cm. The Season 1 plant sample gave 21.5 pods per plant at the Emmaloba median and 8.2 at Essunza. The separately sampled pods-per-peduncle medians were 2.5 and 1.8 ({ref}).',
    2268: 'In every season, Wakamba’s three Emmaloba beds recorded Rhomboid seed shape and its three Essunza beds recorded Ovoid. Eye absent was recorded on the six Season 1 beds, and Cream-white on the 12 later beds once that choice became available ({ref}).',
    2273: 'Three Wakamba beds recorded the single choice Brown and tan, seven recorded Cream with Grey black, and eight recorded Black with Cream and Grey. The three Emmaloba beds in Season 2 recorded both multicolour combinations ({ref}).',
    2277: 'Wakamba’s 1,000-seed mass medians were higher at Essunza in all three seasons. The Emmaloba medians were relatively close together, from 160.27 to 164.70 g, while Essunza medians ranged from 204.24 to 209.14 g ({ref}).',
}

FOLDED_COWPEA = {
    2047: (2051,2085), 2049: (2054,), 2058: (2063,), 2059: (2066,),
    2070: (2081,), 2089: (2094,), 2093: (2081,2051),
    2108: (2112,2146), 2110: (2115,), 2119: (2124,), 2120: (2127,),
    2131: (2142,), 2132: (2139,), 2150: (2155,), 2154: (2142,2112),
    2168: (2172,2206), 2170: (2175,), 2179: (2184,), 2180: (2187,),
    2191: (2202,), 2192: (2199,), 2210: (2215,), 2214: (2202,2172),
    2230: (2234,2268), 2232: (2237,), 2241: (2246,), 2242: (2249,),
    2253: (2264,), 2254: (2261,), 2272: (2277,), 2276: (2264,2234),
}

ENTRY_FINDINGS = {
    97: 'In Season 2, Broad leaves reached 50% fruiting on median Day 68 after sowing at Essunza and Day 85 at Emmaloba. Colour-change maturity was nearly aligned, at Days 103 and 104 respectively ({ref}).',
    98: 'The paired interval explains a different part of that Season 2 calendar. Median time from half fruiting to colour-change maturity was 35 days at Essunza and 18 days at Emmaloba, based on intervals measured on the same beds ({ref}).',
    99: 'At Essunza, the median fruit count for Broad leaves fell from 952.67 per plant in Season 2 to 233.33 in Season 3. The three Season 2 bed means ranged from 219 to 1,173.67 fruits per plant, so the setting median conceals substantial spread ({ref}).',
    100: 'Broad leaves had wider median canopies in Season 3 than in Season 1 at both sites. Plant height did not increase at both sites over the same period, so the two dimensions show different seasonal patterns ({ref}).',
    108: 'Solanum scabrum had higher median fruit counts per plant at Emmaloba in every season. Its Emmaloba medians were 683.67, 497.67 and 697.33, compared with 260, 328.33 and 311.67 at Essunza. Broad leaves showed the opposite site ordering in Season 2 ({ref}).',
    110: 'Solanum scabrum had higher 1,000-seed mass medians at Essunza in every season, the opposite site ordering to its counts of fruits per plant. The two measurements describe distinct samples and outcomes ({ref}).',
    112: 'In Season 3 the Essunza batch for this entry recorded a lower final percentage than its Emmaloba counterpart, even though the mean day among the recorded germinants was earlier ({ref}).',
    118: 'The 1,000-seed mass medians for this entry stayed between 1.20 and 1.31 g across the six settings. Its median leaf length and plant height varied more widely across the same settings ({ref}).',
    121: 'In Season 3, this entry first flowered four days earlier after sowing at Essunza, yet both site medians reached 50% flowering on Day 71 ({ref}).',
    122: 'The Season 3 median paired interval to 50% flowering was 14 days at Essunza and ten at Emmaloba, using the first and 50% dates from each bed ({ref}).',
    125: 'The Season 3 Emmaloba median of 1.41 g per 1,000 seeds lies close to the upper end of its three-bed range of 0.49 to 1.45 g. The median alone hides the lighter bed record ({ref}).',
    128: 'The Season 3 medians were Day 59 after sowing at Emmaloba and Day 93 at Essunza. The calendar dates were 8 November and 7 November respectively. The sites had been sown on 10 September and 6 August, so the shorter elapsed time at Emmaloba coincided with a later calendar date ({ref}).',
    133: 'In Season 2, 41 of 81 seeds germinated at Emmaloba and 81 of 81 at Essunza. The corresponding mean times among recorded germinants were 8.20 and 5.16 days ({ref}).',
    138: 'Plant-height medians for this entry were higher at Emmaloba in all three seasons. The largest Emmaloba setting median was 182.01 cm in Season 2 ({ref}).',
    139: 'Seed mass for this entry had the opposite site ordering to plant height. The 1,000-seed mass median was higher at Essunza in every season ({ref}).',
    142: 'This accession first flowered later after sowing than Amaranthus hypochodriacus GBK 054193M1 in every setting. The differences between the respective setting medians ranged from three to 21 days ({ref}).',
    150: 'At Emmaloba in Season 1, the early onset on Day 23 was followed by a median paired interval of 16 days. At Essunza in Season 2, onset was Day 49 and the median paired interval was four days ({ref}).',
    157: 'In Season 3, first flowering occurred later after sowing at Essunza, but its median same-bed interval to 50% flowering was shorter than at Emmaloba ({ref}).',
    160: 'The setting medians for 1,000-seed mass stayed between 0.35 and 0.41 g even though the timing of recorded germination varied across settings ({ref}).',
    162: 'Paired length-to-breadth medians stayed between 1.38 and 1.44, even as median leaf length ranged from 7.88 to 12.89 cm and median breadth from 5.69 to 9.18 cm ({ref}).',
    168: 'Both Season 1 batches recorded early germination among the seeds that germinated. Neither reached half of the seeds sown within its recording window ({ref}).',
    170: 'At Essunza in Season 2 the first-flowering median was Day 46 after sowing, and one bed first flowered on Day 16. The range keeps that early record visible ({ref}).',
    171: 'The paired progression interval at Essunza in Season 2 ranged from six to 36 days across the beds, with a median of six days ({ref}).',
    177: 'First-flowering medians for this entry covered only Days 44 to 54 after sowing across the six settings. The time to reach 50% flowering still varied among settings ({ref}).',
    178: 'Median paired time from first flower to 50% flowering spanned three to 15 days, despite the relatively narrow range of first-flowering medians ({ref}).',
    184: 'In Season 3, Essunza’s median first flowering occurred six days earlier after sowing than Emmaloba’s. Its median 50% flowering occurred two days later ({ref}).',
    185: 'The Season 3 median paired interval to 50% flowering was 15 days at Essunza and seven at Emmaloba, calculated within beds ({ref}).',
    195: 'Livokoi’s 1,000-seed mass medians were higher at Essunza in all three seasons, while its paired nursery endpoint reversed site ordering across seasons ({ref}).',
    199: 'Both sites recorded a three-day median paired interval in Season 1. In Season 3 the corresponding medians were 11 days at Emmaloba and five at Essunza ({ref}).',
    202: 'Essunza’s setting median for 1,000-seed mass was higher in every season. The beds recorded Black seed colour, despite the entry name Reddish black ({ref}).',
    244: 'The median seed count for Crotalaria lanceolata at Essunza rose from 76.4 per sampled pod in Season 1 to 120.9 in Season 3, while the Emmaloba medians stayed between 69 and 71.6. Pod dimensions came from a separate sample ({ref}).',
    245: 'Essunza’s 1,000-seed mass medians stayed between 7.82 and 7.92 g and were higher than the Emmaloba medians in each season ({ref}).',
    253: 'Crotalaria ochroleuca had a higher median seed count per pod at Essunza in Season 1. Emmaloba was higher in Seasons 2 and 3, by 15.8 and 17.6 seeds per pod respectively ({ref}).',
    262: 'Milulu had higher median seed counts per sampled pod at Essunza in every season. Its largest observed site difference in the setting medians was 17.1 seeds per pod in Season 2 ({ref}).',
    271: 'Mioma’s Season 1 seed count medians differed by 28.5 seeds per pod in favour of Essunza. In Season 2 both site medians were 73.3, and in Season 3 the Emmaloba median was slightly higher ({ref}).',
    282: 'Ethiopian kales had the higher median plant height at Emmaloba in Season 1 and at Essunza in Seasons 2 and 3. Its seed counts use sampled siliques and describe a separate measure ({ref}).',
    283: 'For this single entry, the Emmaloba minus Essunza difference in 1,000-seed mass narrowed from 0.88 g in Season 1 to 0.33 and 0.30 g in Seasons 2 and 3. The Essunza medians stayed between 2.00 and 2.01 g ({ref}).',
    292: 'Corchorus olitorius GBK 054103M1 was taller and broader at the Emmaloba medians in Seasons 1 and 3, but shorter and narrower there in Season 2. All height and canopy measurements were requested at 50% flowering ({ref}).',
    301: 'In Season 2, Corchorus tridens GBK 010918M1 had median canopies of 34.59 cm at Emmaloba and 75.71 cm at Essunza. The height medians had the same site ordering, which was opposite to Seasons 1 and 3 for both measures ({ref}).',
    310: 'In Season 1, Corchorus trilocularis GBK 010984M1 had a broader median canopy at Emmaloba, but its median height was greater at Essunza. In Season 2 both medians were larger at Essunza. The two dimensions align only in some settings ({ref}).',
    319: 'Green stem had a broader median canopy at Emmaloba in all three seasons, including Season 1 when the median plant height was slightly greater at Essunza. These comparisons use measurements requested at 50% flowering ({ref}).',
    328: 'For Mtere 010983 the median height and breadth were greater at Emmaloba in Seasons 1 and 3 and at Essunza in Season 2. In Season 3, canopy breadth medians were 61.43 cm at Emmaloba and 26.41 cm at Essunza ({ref}).',
    337: 'Mtere 011002 was shorter and narrower at the Emmaloba medians in Season 2 and taller and broader there in Season 3. The Season 3 median canopy breadth was 57.48 cm at Emmaloba and 29.53 cm at Essunza ({ref}).',
    346: 'Red stem’s median canopy breadth was 82.90 cm at both sites in Season 1, and less than 30 cm at both in Season 3. The canopy ratio sensitivity is reported separately because one narrow plant reading materially affected the bed mean ({ref}).',
    355: 'In the repeat-based seasons, the median main vine of Cucurbita moschota GBK 054172M1 shortened from Season 2 to 3 at both sites, while median lateral counts increased at both. The Season 1 direct readings are listed separately ({ref}).',
    365: 'For Cucurbita pepo GBK 054190M1, repeat-based median main vines were shorter at both sites in Season 3 than in Season 2. Lateral counts increased from 12 per plant at each site to 14.67 at Emmaloba and 18 at Essunza ({ref}).',
    375: 'The repeat-based median main vine of Pumpkin A shortened substantially at Emmaloba between Seasons 2 and 3, from 791.37 to 644.77 cm. At Essunza, the corresponding medians were close at 540.60 and 539.87 cm, while the median lateral count rose from 13 to 16 per plant ({ref}).',
    386: 'For Pumpkin B, mature fruit mass medians were higher at Essunza in all three seasons, while the median count per sampled fruit was higher at Emmaloba in all three. Both measurements refer to the same sampled fruits. They describe separate traits ({ref}).',
    395: 'From Season 2 to 3 the repeat-based median main vine of Pumpkin C lengthened at Emmaloba and shortened at Essunza. Median lateral counts changed in the opposite directions at the two sites. Season 1 direct measurements are shown separately ({ref}).',
    406: 'The general Fruit/Silique block medians for this entry were 1 cm at both sites in Season 2. The separately sampled dedicated pod breadth medians for that season were 0.74 cm at Emmaloba and 1.08 cm at Essunza. The unresolved general-block readings are retained ({ref}).',
    415: 'Red stem’s general Fruit/Silique block length medians were 1 cm at both sites in Season 2. Its dedicated pod breadth medians were similar between sites that season, at 1.03 and 1.00 cm, and smaller at both sites in Season 3 ({ref}).',
    426: 'Tall broad leaves had nearly equal 1,000-seed mass medians across sites in Season 1. In Seasons 2 and 3 the Emmaloba medians were about 0.40 g higher, while the Essunza medians stayed near 1.48 g ({ref}).',
}

# The source paragraphs give the finding. The following line only introduces its exhibit.
COMPARATIVE_PAIRS = ((280,281),(293,294),(306,307),(319,320),(332,333),(345,346),(358,359),(371,372),
                     (416,417),(440,441),(485,486),(527,528),(551,552),(575,576),
                     (783,784),(810,811),(829,830),(851,852),(883,884),(843,847))

SYNTHESIS_LEADS = {
    720: 'Organ shape is visible in the paired measurements. For example, the Crotalaria panel shows two breadth groups at overlapping lengths. Compare positions within crop because the panel scales differ ({ref}).',
    723: 'The three panels use length and maturity mass measured on the same sampled fruits. They retain each bed mean so overlap and spread remain visible within each crop ({ref}).',
    726: 'Counts per plant and per peduncle are separate measures. Their panels show the observed spread among beds without combining the sampling units ({ref}).',
    915: 'The height panel separates the range among observed bed means from the median marked for each site and season ({ref}).',
    918: 'In jute mallow, the two architecture contrasts often have the same sign within a season. The signed axes show where a site was associated with both taller and broader measured plants ({ref}).',
    921: 'Paired height and breadth means show that plant stature and canopy spread can describe different aspects of the same bed ({ref}).',
    967: 'Crotalaria pod, Ethiopian kales silique and pumpkin fruit counts retain their own measurement bases. The distributions show how closely spaced entry medians can coexist with a broad range of bed means ({ref}).',
    1142: 'The paired nursery percentages show several reversals in site order, including Livokoi’s reversal from Season 1 to 3. Each dot compares one pair of batches ({ref}).',
    1145: 'All three spider plant entries had earlier first-flowering medians after sowing at Emmaloba in every season, giving negative differences throughout their panel ({ref}).',
    1148: 'Leaf and leaflet length differences can be positive, negative or close to zero for the same entry across seasons. The matched field medians use three beds per site ({ref}).',
    1151: 'For cowpea, Injofu’s seed-mass contrast stays positive in all three seasons while the other three entries stay negative. The contrast describes measured mass in these settings ({ref}).',
}


def visible(node):
    return ''.join(node.xpath('.//w:t/text()'))


def set_heading(paragraph, text, level):
    texts = paragraph._p.xpath('./w:r/w:t')
    assert texts and not paragraph._p.xpath(COMMENT_MARKERS)
    texts[0].text = text
    for node in texts[1:]:
        node.text = ''
    paragraph.style = f'Heading {level}'
    paragraph.paragraph_format.keep_with_next = True


def replace_text(paragraph, wording, reference=None):
    assert not paragraph._p.xpath(COMMENT_MARKERS + '|.//w:bookmarkStart|.//w:hyperlink'), paragraph.text
    paragraph.clear()
    if reference:
        sentence, tail = wording.split('{ref}', 1)
        paragraph.add_run(sentence)
        field(paragraph, reference[0], reference[1])
        paragraph.add_run(tail)
    else:
        paragraph.add_run(wording)


def native_ref(paragraph):
    codes = [code for code, _ in active_fields(paragraph) if code.startswith('REF ')]
    label = re.search(r'\b(Figure \d+|Table \d+|Supplementary Table S\d+)\b',visible(paragraph._p))
    return (codes[0], label[0]) if len(codes) == 1 and label else None


def numeric_settings(row, date=False):
    values = []
    for cell in row.cells[1:]:
        parts = cell.text.splitlines()
        at = int(date)
        value = re.match(r'^[−-]?\d+(?:\.\d+)?\b', parts[at]) if len(parts) > at else None
        values.append(Decimal(value[0].replace('−', '-')) if value else None)
    return values


def site_pattern(values):
    assert len(values) == 6
    return [None if a is None or b is None else (a > b) - (a < b)
            for a, b in zip(values[::2], values[1::2])]


RANGE = re.compile(r'(.+?) had setting medians from (Day )?([\d.]+) at (Emmaloba|Essunza) in Season ([123]) '
                   r'to (?:Day )?([\d.]+) at (Emmaloba|Essunza) in Season ([123])\.')
INTERVAL = re.compile(r'For (.+?), the median of the same-bed intervals ranged from ([−\d.]+) to ([−\d.]+) days across (\d) settings\.')
CLOSING = re.compile(r'For repeat characterization, the observed (.+?) response for (.+?) provides a reference state\. '
                     r'The equal-setting median for (.+?) was ([\d.]+), with setting medians from ([\d.]+) to ([\d.]+) across (\d) settings\.')


def normalized_measure(value):
    base = re.sub(r' · S\d–S\d$', '', value.strip()).lower()
    base = base.replace('first female flowering', 'first female flower').replace('first flowering','first flower')
    return base.removesuffix(' (days)')


def pattern_statement(measure, values, day=False, interval=False):
    """Describe an observed site or seasonal pattern using verified setting medians."""
    unit_match=re.search(r'\((cm|g)\)',measure)
    unit=f' {unit_match[1]}' if unit_match else ' days' if day or interval else ''
    name=re.sub(r' \((?:cm|g|days)\)| · S\d–S\d','',measure)
    name=name[0].lower()+name[1:]
    if interval:
        noun='The median same-bed interval from '+name
    elif day:
        noun='Median '+name
    else:
        noun='Median '+name

    if values[0] is not None and values[1] is not None and values[4] is not None and values[5] is not None:
        a,b,c,d=(values[i] for i in (0,1,4,5))
        if (c-a)*(d-b)>0 and not day and not interval:
            direction='rose' if c>a else 'fell'
            return (f'{noun} {direction} from Season 1 to Season 3 at both sites. Emmaloba moved from '
                    f'{a:f} to {c:f}{unit} and Essunza from {b:f} to {d:f}{unit}')

    signs=site_pattern(values)
    if all(x is None or x==0 for x in signs):
        return None
    if 1 in signs and -1 in signs:
        if day:
            em=[str(i+1) for i,s in enumerate(signs) if s==-1]
            es=[str(i+1) for i,s in enumerate(signs) if s==1]
            def seasons(items):
                return ('Season ' if len(items)==1 else 'Seasons ')+' and '.join(items)
            return f'{noun} occurred earlier after sowing at Emmaloba in {seasons(em)} and at Essunza in {seasons(es)}'
        pairs=[(i, a-b) for i,(a,b) in enumerate(zip(values[::2],values[1::2]),1)
               if a is not None and b is not None and a!=b]
        first=pairs[0]
        reverse=next(pair for pair in pairs[1:] if pair[1]*first[1]<0)
        def side(pair):
            i,d=pair
            step_unit=' day' if interval and abs(d)==1 else unit
            direction='longer' if interval else 'higher'
            return f'{abs(d):f}{step_unit} {direction} at {"Emmaloba" if d>0 else "Essunza"} in Season {i}'
        return f'{noun} was {side(first)} and {side(reverse)}'

    comparable=[(i+1,a,b) for i,(a,b) in enumerate(zip(values[::2],values[1::2])) if a is not None and b is not None]
    if len(comparable) < 2 or 0 in signs:
        return None
    side='Emmaloba' if 1 in signs else 'Essunza'
    if day:
        side='Essunza' if side=='Emmaloba' else 'Emmaloba'
        comparison=f'occurred earlier after sowing at {side}'
    else:
        comparison=f'was {"longer" if interval else "higher"} at {side}'
    where='in all three seasons' if len(comparable)==3 else 'in both comparable seasons'
    diffs=[abs(a-b) for _,a,b in comparable]
    gap_unit=' day' if (day or interval) and set(diffs)=={1} else unit
    gap=f'{diffs[0]:f}{gap_unit}' if len(set(diffs))==1 else f'{min(diffs):f} to {max(diffs):f}{gap_unit}'
    return f'{noun} {comparison} {where}, by {gap}'


def nursery_insight(table):
    reached = sum(row.cells[4].text.startswith('After ') for row in table.rows[1:])
    assert len(table.rows) == 7
    if reached == 6:
        return 'All six batches reached half of the seeds sown during their recorded count windows'
    if reached == 0:
        return 'None of the six batches reached half of the seeds sown during its recorded count window'
    return f'{reached} of the six batches reached half of the seeds sown during their recorded count windows'


def descriptor_insight(alt):
    traits = []
    for m in re.finditer(r'([^.]+)\. ((?:Season [123], (?:Emmaloba|Essunza): [^.]+\. ?){6})', alt):
        name = m[1].strip()
        counts = Counter()
        settings = re.findall(r'Season ([123]), (Emmaloba|Essunza): ([^.]+)\.', m[2])
        assert len(settings) == 6
        for _,_,states in settings:
            states = states.split(', ')
            if len(states) != 3:
                break
            counts.update(states)
        if sum(counts.values()) == 18 and name and not name.startswith('Season '):
            traits.append((name,counts,settings))
    if not traits:
        return None
    name, counts, settings = max(traits, key=lambda t: len(t[1]) > 1)
    label = name[0].upper() + name[1:]
    if len(counts) == 1:
        return f'{label} was recorded as {next(iter(counts))} on all 18 beds'
    most, n = counts.most_common(1)[0]
    lone_settings = [(f'{site} in Season {season}', Counter(states.split(', ')))
                     for season,site,states in settings if most not in states.split(', ')]
    if len(lone_settings) == 1:
        setting, alternatives = lone_settings[0]
        if len(alternatives)==1:
            other=next(iter(alternatives))
            balance=f'The other 15 beds recorded {most}' if n==15 else f'{most} was recorded on {n} of 18 beds overall'
            return f'{label} was recorded as {other} on all three beds at {setting}. {balance}'
        mixed=any(' + ' in state for state in counts)
        def choice(state):
            return state+' alone' if mixed and ' + ' not in state else state
        details=[f'{choice(state)} on {number} {"bed" if number==1 else "beds"}'
                 for state,number in alternatives.items()]
        observed=' and '.join(details) if len(details)==2 else ', '.join(details[:-1])+', and '+details[-1]
        return f'{label} was recorded as {choice(most)} on {n} of 18 beds. At {setting}, the complete responses were {observed}'
    return f'{label} varied across the 18 beds, with {most} the most frequent complete response ({n} beds)' if len(counts.most_common()) == 1 or n > counts.most_common(2)[1][1] else f'{label} varied across the 18 beds, and {most} was recorded on {n}'


class CropFirst:
    def __init__(self, source):
        assert sha256(source.read_bytes()).hexdigest() == SOURCE_SHA, 'Reconcile any edits to the approved source before rebuilding.'
        self.doc = Document(source)
        self.old_labels = caption_anchors(self.doc)
        self.old = list(self.doc.element.body)
        assert len(self.old) == 4509 and len(self.doc.tables) == 470
        self.original = [visible(node) for node in self.old]
        self.styles = [self.p(i).style.name if node.tag == qn('w:p') else node.tag.rsplit('}',1)[1]
                       for i,node in enumerate(self.old)]
        self.order = []
        self.dest = {}
        self.notes = {}
        self.removed = {}
        self.remapped = {}

    def p(self, index):
        return Paragraph(self.old[index], self.doc._body)

    def add(self, start, stop, destination):
        for i in range(start,stop):
            assert i not in self.dest and i not in self.removed, i
            self.order.append(self.old[i])
            self.dest[i] = destination

    def retire(self, index, target, reason):
        assert index not in self.dest and index not in self.removed
        assert not self.old[index].xpath(COMMENT_MARKERS), index
        self.removed[index] = (target,reason)

    def edit(self, index, wording, reason, ref=False):
        reference = native_ref(self.p(index)) if ref else None
        if ref:
            assert reference, index
        replace_text(self.p(index), wording, reference)
        self.notes[index] = reason

    def head(self, index, wording, level):
        set_heading(self.p(index), wording, level)
        self.notes[index] = 'Renumbered or retitled for crop-first navigation'

    def new_heading(self, text, level):
        p = self.doc.add_heading(text, level=level)
        p.paragraph_format.keep_with_next = True
        self.order.append(p._p)

    def duplicate_nursery(self, crop, opener):
        retained = NURSERY[crop] + 4
        assert self.styles[retained] == self.styles[opener+5] == 'Caption'
        old_anchor, = self.old[opener+5].xpath('./w:bookmarkStart[not(starts-with(@w:name,"_Toc"))]/@w:name')
        keep_anchor, = self.old[retained].xpath('./w:bookmarkStart[not(starts-with(@w:name,"_Toc"))]/@w:name')
        before = self.old[retained-1].xpath('.//a:blip/@r:embed')
        after = self.old[opener+4].xpath('.//a:blip/@r:embed')
        assert before==after if crop!=1 else before!=after
        self.remapped[old_anchor]=keep_anchor
        self.p(retained).add_run(' Each point is the final recorded germination percentage of seeds sown for one batch.')
        self.notes[retained] = 'Retained paired chart with denominator from the redundant opener caption'
        for offset, match in ((3,-2),(4,-1),(5,0)):
            self.retire(opener+offset,retained+match,
                        'Same entry, site and season batch endpoints, denominator and paired comparison; retained chart and transferred caption definition')

    def remove_synthesis_copy(self, crop, opener):
        h = SYNTHESIS[crop]
        assert self.original[h+1] == self.original[opener+1]
        self.retire(opener+1,h+1,'Verbatim duplicate of the retained crop synthesis paragraph')

    def fix_nursery_fragments(self):
        for first, second, topic in (
            (288,289,'Mean day weights only the seeds that germinated within each batch’s recorded window'),
            (301,302,'The interval to half of recorded germinants separates the slower batch from the other settings'),
            (314,315,'The timing columns separate early accumulation from the final share of seeds sown'),
        ):
            first_text = self.original[first].rstrip()
            lead, separator, continuation = self.original[second].partition('batches.')
            assert separator and lead.startswith('Table ')
            self.edit(first,first_text+' '+continuation,'Restored the complete nursery result sentence from the broken adjacent callout')
            self.edit(second,topic+' ({ref}).','Repaired the callout and retained its native table reference',ref=True)

    def route(self):
        self.add(0,243,'Front matter, methods and Results opening')
        self.head(243,'3.1 Collection overview and shared measurement guide',2)
        self.add(243,251,'3.1 Collection overview and shared measurement guide')
        self.add(1192,1194,'3.1 Collection overview and shared measurement guide')
        self.retire(1191,242,'Superseded stand-alone catalogue heading. Its overview and all profiles are now in Results')
        for number,(heading,spans) in enumerate((
            ('Nursery observations and timing',((251,252),(253,261))),
            ('Vegetative descriptors and leaf measurements',((392,401),(402,405))),
            ('Flowering and stalk measurements',((589,598),(649,651))),
            ('Fruit and reproductive measurements',((712,720),)),
            ('Seed and plant measurements',((906,915),)),
            ('Post-harvest measurements and seed colour',((1042,1045),(1048,1049))),
        ),1):
            label = f'3.1.{number} {heading}'
            self.head(spans[0][0],label,3)
            for a,b in spans:
                for i in range(a+1 if a==spans[0][0] else a,b):
                    if self.styles[i] in ('Heading 3','Heading 4'):
                        self.head(i,self.original[i].split(' ',1)[1],4)
                self.add(a,b,label)
        for crop,(opener,stop) in enumerate(zip(OPENINGS,OPENINGS[1:])):
            n = crop+2
            chapter = f'3.{n} {CROPS[crop]}'
            self.head(opener,chapter,2)
            self.add(opener,opener+1,chapter)
            self.remove_synthesis_copy(crop,opener)
            self.add(opener+2,opener+3,chapter)
            self.duplicate_nursery(crop,opener)
            self.add(opener+6,opener+9,chapter)
            counter = 0
            for stage, ranges in STAGES:
                spans = ranges[crop]
                if not spans:
                    continue
                if isinstance(spans[0],int):
                    spans = (spans,)
                counter += 1
                label = f'3.{n}.{counter} {stage}'
                first = spans[0][0]
                first_title = self.original[first].split(' ',1)[1]
                reuse = stage == 'Nursery germination' or first_title.lower() == f'{CROPS[crop]} flowering'.lower()
                if reuse:
                    self.head(first,label,3)
                else:
                    self.new_heading(label,3)
                for a,b in spans:
                    for i in range(a,b):
                        if self.styles[i] in ('Heading 3','Heading 4') and not (i==first and reuse):
                            self.head(i,self.original[i].split(' ',1)[1],4)
                    self.add(a,b,label)
            counter += 1
            label = f'3.{n}.{counter} Crop synthesis'
            h = SYNTHESIS[crop]
            self.head(h,label,3)
            self.add(h,h+2,label)
            if crop == 2:
                self.add(1139,1140,label)
            for i in range(opener+9,stop):
                if self.styles[i]=='Heading 3':
                    counter += 1
                    label = f'3.{n}.{counter} '+self.original[i].split(' ',1)[1]
                    self.head(i,label,3)
                self.add(i,i+1,label)
        self.head(1132,'3.10 Cross-crop and cross-setting synthesis',2)
        self.add(1132,1134,'3.10 Cross-crop and cross-setting synthesis')
        for label, spans in (
            ('3.10.1 Nursery extent and timing across crops',((261,262),(252,253),(262,271))),
            ('3.10.2 Nursery site comparisons within season',((271,279),)),
            ('3.10.3 Modelled nursery differences among entries',((383,392),)),
            ('3.10.4 Leaf variation within entries',((405,410),)),
            ('3.10.5 Inflorescence stalk length across seasons',((687,699),)),
            ('3.10.6 Reproductive dimensions and organ counts',((720,729),)),
            ('3.10.7 Plant architecture across crops',((915,924),)),
            ('3.10.8 Seeds per sampled organ and seed mass',((962,972),(1045,1048))),
            ('3.10.9 Site contrasts across measured outcomes',((1140,1141),(1134,1139),(1141,1154))),
            ('3.10.10 Flowering range sensitivity',((1154,1164),)),
            ('3.10.11 Descriptor agreement and quantitative variation',((1164,1165),(401,402),(1165,1173),(587,589))),
        ):
            first=spans[0][0]
            reuse=self.styles[first].startswith('Heading')
            if reuse:
                self.head(first,label,3)
            else:
                self.new_heading(label,3)
            for a,b in spans:
                for i in range(a+1 if a==first and reuse else a,b):
                    if self.styles[i]=='Heading 4':
                        self.head(i,self.original[i].split(' ',1)[1],4)
                self.add(a,b,label)
        self.retire(1173,1174,'Superseded group heading; each crop synthesis now follows its own comparisons')
        self.retire(1182,1183,'Superseded continuation heading; each crop synthesis now follows its own comparisons')
        for i in range(3596,3763):
            if self.styles[i].startswith('Heading') and re.match(r'^[567](?:\.| )',self.original[i]):
                self.head(i,str(int(self.original[i][0])-1)+self.original[i][1:],int(self.styles[i][-1]))
        self.add(3596,4508,'Discussion, limits, conclusion, references, supplement and exhibit lists')
        self.add(4508,4509,'Document section settings')
        assert set(range(len(self.old))) == set(self.dest) | set(self.removed), sorted(set(range(len(self.old)))-set(self.dest)-set(self.removed))
        assert len(set(self.order)) == len(self.order)

    def reading_guide(self):
        self.edit(206,'Use Results to find a crop or a named entry. Each crop starts with comparisons across entries, sites and seasons. Its nursery figure pairs Emmaloba and Essunza within each season. The profiles then follow each entry from sowing through post-harvest. The nursery tables give exact counts and timing against seeds sown and against recorded germinants. The last positive count marks the end of the recorded window.', 'Updated reader guide and retained both timing denominators')
        self.edit(207,'Section 3.1 defines the shared measurements. Section 3.10 compares crops and settings. Field estimates usually summarize three bed values. A profile’s bed range gives the observed spread among contributing beds in one setting. An equal-setting median gives each eligible setting one contribution. The measurement notes distinguish direct readings from values derived from repeated samples.', 'Updated shared-measurement and synthesis pointers')
        self.edit(1193,'The crop chapters show the sampling depths and seasonal definitions for each comparison. Section 3.10 gives signed site differences and flowering-range sensitivity across crops.', 'Updated navigation to the relocated evidence')
        for i in (210,246,1919,2359,2421,2484,2555,2986,3055,3126,3199):
            for run in self.p(i).runs:
                new = (run.text.replace('Chapter 6 links','Section 5 links').replace('Chapter 4 gives','The crop chapters give')
                       .replace('Results 3.2 gives','Section 3.10.3 gives').replace('Results 3.3 keeps','Section 3.10.4 keeps')
                       .replace('See Results 3.6 for','See the jute mallow seed and plant measurements for'))
                if new!=run.text:
                    run.text=new
                    self.notes[i]='Updated the section pointer without changing the result'

    def profile_prose(self, crop):
        a,b=OPENINGS[crop],OPENINGS[crop+1]
        entries=[i for i in range(a+9,b) if self.styles[i]=='Heading 3']+[b]
        for start,stop in zip(entries,entries[1:]):
            tables=[]
            for i in range(start+1,stop-2):
                if self.old[i+2].tag==qn('w:tbl') and self.styles[i+1]=='Caption' and native_ref(self.p(i)):
                    table=Table(self.old[i+2],self.doc._body)
                    if len(table.columns)==7 and table.rows[0].cells[1].text=='S1\nEM':
                        tables.append((i,{normalized_measure(r.cells[0].text):r for r in table.rows[1:]}))
            for i in range(start+1,stop):
                original=self.original[i]
                match=RANGE.fullmatch(original) or INTERVAL.fullmatch(original)
                if match:
                    interval=match.re is INTERVAL
                    day=not interval and match[2] is not None
                    measure=match[1]
                    key=normalized_measure(measure)
                    for j,rows in tables:
                        if j<=i or key not in rows or self.notes.get(j):
                            continue
                        values=numeric_settings(rows[key],date=day)
                        actual=[x for x in values if x is not None]
                        if not actual:
                            continue
                        if interval:
                            if min(actual)!=Decimal(match[2].replace('−','-')) or max(actual)!=Decimal(match[3].replace('−','-')) or len(actual)!=int(match[4]):
                                continue
                        else:
                            lo,hi=(Decimal(match[k]) for k in (3,6))
                            loc0=SETTINGS.index(f'{match[4]} in Season {match[5]}')
                            loc1=SETTINGS.index(f'{match[7]} in Season {match[8]}')
                            if min(actual)!=lo or max(actual)!=hi or values[loc0]!=lo or values[loc1]!=hi:
                                continue
                        statement=pattern_statement(measure,values,day,interval)
                        if statement:
                            self.edit(j,statement+' ({ref}).','Explained matched site or seasonal differences from the exact setting table',ref=True)
                            self.fold(i,j,'Source extrema and their settings were verified against the complete retained exhibit; its linked paragraph explains the observed pattern')
                        break
                elif original.startswith('For repeat characterization'):
                    self.place_profile_summary(i,start,stop,tables)

            for i in range(start+1,stop-2):
                if i in self.removed or i in self.notes or not native_ref(self.p(i)):
                    continue
                if not self.original[i].startswith(('Table ','Figure ')) or ' presents ' not in self.original[i]:
                    continue
                answer=None
                if self.styles[i+1]=='Caption' and self.old[i+2].tag==qn('w:tbl'):
                    title=EXHIBIT.sub('',self.original[i+1]).strip()
                    if title.startswith('Six nursery batches'):
                        table=Table(self.old[i+2],self.doc._body)
                        answer=nursery_insight(table)
                elif self.old[i+1].xpath('.//a:blip'):
                    alt=self.old[i+1].xpath('.//wp:docPr/@descr')
                    answer=descriptor_insight(alt[0]) if alt else None
                    if answer and answer.endswith(' on all 18 beds'):
                        answer=None
                if answer:
                    self.edit(i,answer+' ({ref}).','Linked the entry’s threshold support or verified variable descriptor pattern to its exhibit',ref=True)

    def fold(self, index, target, reason):
        self.order.remove(self.old[index])
        del self.dest[index]
        self.retire(index,target,reason)

    def place_profile_summary(self,index,start,stop,tables):
        source=self.original[index]
        match=CLOSING.fullmatch(source)
        if not match:
            assert 'seeds counted per fruit profile' in source
            self.edit(index,'The recorded recognition traits vary by setting. The setting medians for seeds counted per fruit span 435.67 to 531.67.', 'Preserved the range and setting-specific recognition qualification')
            return
        state,trait,metric,value,lo,hi,support=match.groups()
        key=normalized_measure(metric)
        for j,rows in tables:
            if key not in rows:
                continue
            medians=[x for x in numeric_settings(rows[key]) if x is not None]
            if len(medians)!=int(support) or min(medians)!=Decimal(lo) or max(medians)!=Decimal(hi):
                continue
            unit=re.search(r'\((cm|g)\)$',metric)
            suffix=' '+unit[1] if unit else ''
            noun=re.sub(r' \((cm|g)\)$','',metric)
            summary=f'The median across the {support} setting medians for {noun} was {value}{suffix}.'
            reference=native_ref(self.p(j))
            old=visible(self.old[j]).replace(reference[1],'{ref}',1)
            self.edit(j,old+' '+summary,'Moved the distinct equal-setting median beside the matching measure and setting table',ref=True)
            quoted=re.escape(trait)+r' was recorded as '+re.escape(state)+r'\b'
            in_profile=' '.join(self.original[start:index])
            repeated_shattering=trait=='seed shattering' and f'Seed shattering was recorded as {state} on 18 of 18 beds' in in_profile
            repeated_scored_size=trait=='scored seed size (mm categories)' and self.styles[index-1]=='Caption' and state in in_profile
            if re.search(quoted,in_profile,re.IGNORECASE) or repeated_shattering or repeated_scored_size:
                self.fold(index,j,'Equal-setting median moved next to the retained table, which preserves the complete range and support. The recognition state also appears earlier in the same profile')
            else:
                self.edit(index,f'{trait[0].upper()+trait[1:]} included the recorded response {state}.','Retained the recognition state; moved the quantitative summary to its linked setting table')
            return
        self.edit(index,f'{trait[0].upper()+trait[1:]} included the recorded response {state}. '
                       f'Across {support} settings, the equal-setting median for {metric} was {value} (setting medians {lo} to {hi}).',
                  'Retained the distinct recognition state and full equal-setting summary with their original measurement basis')

    def authored_entry_prose(self):
        for number,wording in ENTRY_FINDINGS.items():
            caption,=tuple(i for i,x in enumerate(self.original) if self.styles[i]=='Caption' and x.startswith(f'Table {number}  '))
            i=caption-1
            assert native_ref(self.p(i))
            preserved=re.search(r' The median across the \d setting medians for .+?\.$',visible(self.old[i]))
            if preserved:
                wording+=preserved[0]
            self.edit(i,wording,'Entry-specific account checked against the complete linked setting table',ref=True)

    def comparison_prose(self):
        for lead,wording in SYNTHESIS_LEADS.items():
            self.edit(lead,wording,'Interpreted the collective comparison with its scope and sampling basis',ref=True)
        for prior,lead in COMPARATIVE_PAIRS:
            assert not list(active_fields(self.p(prior))) and self.styles[prior]=='Normal'
            result=self.original[prior].rstrip().removesuffix('.')+' ({ref}).'
            if 'Overlapping points have similar bed means.' in self.original[lead]:
                result+=' Overlapping points have similar bed means.'
            self.edit(lead,result,'Linked the complete observed result directly to its supporting exhibit',ref=True)
            self.fold(prior,lead,'Complete finding carried into the linked exhibit paragraph')

    def editorial_checks(self):
        self.edit(401,self.original[401].replace('123 entry–descriptor','123 vegetative entry–descriptor'),
                  'Restated the vegetative scope after moving this paragraph to the collective synthesis')
        self.edit(1759,'In Season 1, the mean recorded germination day was 4.40 at Emmaloba and 3.27 at Essunza ({ref}).',
                  'Verified mean timing against the six-batch table without repeating the threshold result',ref=True)
        self.edit(1943,'Inflorescence stalk colour was Green with Red on 14 beds and Green alone on four. The latter included all three Essunza beds in Season 1 ({ref}).',
                  'Consolidated repeated response counts and retained the distinct seasonal pattern',ref=True)
        self.fold(1942,1943,'The adjacent linked finding includes all response counts')

    def repair_amaranth_axis(self):
        index=442
        relation,=self.old[index].xpath('.//a:blip/@r:embed')
        assert len(self.doc.element.xpath(f'.//a:blip[@r:embed="{relation}"]'))==1
        part=self.doc.part.related_parts[relation]
        assert sha256(part.blob).hexdigest()=='91b43d85d42d33dc41559141a94b96ccad3a79808b0274e8ae6ca695bab451e8'
        evidence=json.loads((OUT/'vegetative-evidence.json').read_text(encoding='utf-8'))
        beds=[r for r in evidence['beds'] if r['species_group']=='Amaranth']
        names=sorted({r['entry_name'] for r in beds})
        assert len(beds)==234 and len(names)==13
        with TemporaryDirectory(dir=OUT) as directory:
            png=Path(directory)/'amaranth-leaf.png'
            all_amaranth_leaves(png,names,beds)
            prepend_legend(png,(('Solid: Emmaloba',COLS[0],'circle'),('Open: Essunza',COLS[1],'ring'),
                                ('Season 1',INK,'circle'),('Season 2',INK,'square'),('Season 3',INK,'triangle')))
            with Image.open(BytesIO(part.blob)) as original, Image.open(png) as repaired:
                assert original.size==repaired.size==(1500,1248)
                changed=ImageChops.difference(original.convert('RGB'),repaired.convert('RGB')).getbbox()
                assert changed and changed[0]>=0 and changed[2]<=35 and 480<=changed[1]<changed[3]<=750,changed
            part._blob=png.read_bytes()
        self.notes[index]='Restored the clipped vertical axis label. All pixels outside its margin match C55.'

    def cowpea_prose(self):
        self.edit(2041,self.original[2041].split(' The median of the six setting medians')[0],
                  'Retained the leaflet observation. The preceding crop synthesis explains the two estimators with the same numbers')
        for i,wording in (COWPEA_LEADS | COWPEA_PROFILES).items():
            self.edit(i,wording,'Cowpea narrative checked against the indicated crop or entry evidence',ref=True)
        for i,targets in FOLDED_COWPEA.items():
            self.fold(i,targets[0], 'Consolidated into the entry-specific account and its retained exhibit, which gives all exact setting values, range and support. Source callout items '+', '.join(map(str,targets)))

    def save(self, output, mapping):
        body=self.doc.element.body
        for node in self.old:
            body.remove(node)
        for node in self.order:
            body.append(node)
        refresh_navigation(self.doc,self.remapped)
        new_labels=caption_anchors(self.doc)
        assert len(new_labels)==735
        assert len(self.doc.tables)==470 and len(self.doc.comments)==17
        assert len(self.doc.element.xpath('.//a:blip'))==268
        output.parent.mkdir(parents=True,exist_ok=True)
        self.doc.save(output)
        with mapping.open('w',encoding='utf-8-sig',newline='') as stream:
            writer=csv.writer(stream)
            writer.writerow(('C55 body item','Type','C55 label or excerpt','Disposition','Draft body item before Contents refresh','New location or exhibit','Reason'))
            location={node:i for i,node in enumerate(self.doc.element.body)}
            for i,node in enumerate(self.old):
                target,reason=self.removed.get(i,(i,self.notes.get(i,'')))
                status='Consolidated' if i in self.removed else 'Revised' if i in self.notes else 'Retained'
                if self.styles[i].startswith('toc '):
                    writer.writerow((i,self.styles[i],self.original[i][:165],'Regenerated','','Contents','Refresh from the reorganized heading hierarchy'))
                    continue
                if self.styles[i]=='Exhibit index':
                    exhibit=EXHIBIT.match(self.original[i])
                    if exhibit:
                        anchor=next(key for key,value in self.old_labels.items() if value==exhibit[0])
                        label=new_labels[self.remapped.get(anchor,anchor)]
                        writer.writerow((i,self.styles[i],exhibit[0],'Regenerated','',label,'Refreshed index entry and link'))
                        continue
                anchors=self.old[target].xpath('./w:bookmarkStart/@w:name')
                label=next((new_labels[key] for key in anchors if key in new_labels),'')
                destination=self.dest[target]
                writer.writerow((i,self.styles[i],self.original[i][:165],status,location.get(self.old[target],''),
                                 ' · '.join((destination,label)) if label else destination,reason))


def transfer_contents(report, refreshed, destination):
    """Transfer the refreshed Word Contents without changing comments or other parts."""
    source, fresh = Document(report), Document(refreshed)
    head_styles = {f'Heading {n}' for n in (1, 2, 3)}
    original_toc = [p for p in source.paragraphs if p.style.name.startswith('toc ')]
    updated_toc = [p for p in fresh.paragraphs if p.style.name.startswith('toc ')]
    headings = [p for p in source.paragraphs if p.style.name in head_styles]
    fresh_headings = [p for p in fresh.paragraphs if p.style.name in head_styles]
    assert [p.text for p in headings] == [p.text for p in fresh_headings] == [
        p.text.rsplit('\t', 1)[0] for p in updated_toc
    ]
    names = [p._p.xpath('.//w:hyperlink/@w:anchor')[0] for p in updated_toc]
    assert len(set(names)) == len(names)
    assert not set(names).intersection(source.element.xpath('.//w:bookmarkStart/@w:name'))
    highest_id = max(int(x) for x in source.element.xpath('.//w:bookmarkStart/@w:id'))
    for number, (heading, fresh_heading, name) in enumerate(
        zip(headings, fresh_headings, names, strict=True), highest_id + 1
    ):
        assert name in fresh_heading._p.xpath('./w:bookmarkStart/@w:name')
        start, end = OxmlElement('w:bookmarkStart'), OxmlElement('w:bookmarkEnd')
        start.set(qn('w:name'), name)
        for marker in (start, end):
            marker.set(qn('w:id'), str(number))
        heading._p.insert(1 if heading._p.pPr is not None else 0, start)
        heading._p.append(end)
    for paragraph in updated_toc:
        original_toc[0]._p.addprevious(deepcopy(paragraph._p))
    for paragraph in original_toc:
        paragraph._p.getparent().remove(paragraph._p)
    assert len(source.comments) == 17 and len(source.tables) == 470
    source.save(destination)
    print(f'Transferred {len(updated_toc)} linked Contents entries.')


def consolidate_crop_exhibits(source, destination, node, sharp, reuse_figures=None):
    """Consolidate the saved report without revising its scientific narrative.

    Each source profile cell has a verified crop/characteristic destination,
    preserving values, existing finer precision and protocol eligibility.
    Descriptor duplication is checked against bed-level evidence and the actual
    retained SVG, not inferred from its title. The input Word is never saved.
    """
    import math
    import shutil
    from zipfile import ZipFile, ZIP_DEFLATED
    from lxml import etree
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
    from export_catalogue_figures import read_report, render_pngs
    from write_germination_proof import public

    source_bytes = read_report(source)
    source_sha = sha256(source_bytes).hexdigest()
    assert destination.resolve().is_relative_to(OUT.resolve())
    assert not destination.exists(), 'Use an unoccupied comparison destination.'
    destination.mkdir(parents=True)
    doc = Document(BytesIO(source_bytes))
    original = list(doc.element.body)
    labels = caption_anchors(doc)
    bookmark_id = max(map(int, doc.element.xpath('.//w:bookmarkStart/@w:id')), default=0) + 1
    comments = [(c.comment_id, c.author, c.initials, c.text) for c in doc.comments]
    new_tables, audit, remapped, omitted = [], [], {}, set()
    deferred_prose=[]
    old_figures, captions, sections = {}, {}, []
    evidence = json.loads((OUT/'synthesis-evidence.json').read_text(encoding='utf-8'))
    germ = json.loads((OUT/'germination-evidence.json').read_text(encoding='utf-8'))
    assert evidence['freeze'] == germ['freeze'] == '1.0.0'
    master_folder = Path('outputs/catalogue/figures')
    with (master_folder/'figure-index.csv').open(encoding='utf-8-sig', newline='') as stream:
        master = {int(r['Figure'].split()[1]): r for r in csv.DictReader(stream)}
    image_by_caption = {}
    for i, el in enumerate(original):
        if el.tag != qn('w:p'):
            continue
        p = Paragraph(el, doc._body)
        t = ' '.join(p.text.split())
        if p.style.name == 'Heading 2' and re.match(r'^3\.[2-9] ', t):
            sections.append((i, t.split(' ', 1)[1]))
        if p.style.name == 'Caption':
            b = el.xpath('./w:bookmarkStart/@w:name')
            if b:
                captions[b[0]] = el
            m = re.match(r'^Figure (\d+) ', t)
            if m:
                number = int(m[1]); image_by_caption[el] = original[i-1]
                old_figures[el] = number
    assert [c for _, c in sections] == list(CROPS)
    end = next(i for i, el in enumerate(original) if el.tag == qn('w:p') and
               Paragraph(el, doc._body).style.name == 'Heading 2' and
               visible(el).startswith('3.10 '))
    table_no = 0
    settings = ('Season 1\nEmmaloba', 'Season 1\nEssunza', 'Season 2\nEmmaloba',
                'Season 2\nEssunza', 'Season 3\nEmmaloba', 'Season 3\nEssunza')
    stage_map = {'Leaf and leaflet geometry': 'Vegetative characteristics',
                 'Flowering and inflorescence': 'Flowering and inflorescence',
                 'Fruit and reproductive development': 'Fruit and reproductive development',
                 'Seed and seed-bearing organs': 'Seed and seed-bearing organs',
                 'Post-harvest seed measurements': 'Post-harvest seed characteristics'}

    def paragraph(text='', style=None):
        p = doc.add_paragraph(text, style=style)
        doc.element.body.remove(p._p)
        return p._p

    def heading(text, level):
        p = paragraph(text, f'Heading {level}')
        Paragraph(p, doc._body).paragraph_format.keep_with_next = True
        return p

    def anchor(el):
        return el.xpath('./w:bookmarkStart/@w:name')[0]

    def caption(kind, title, note):
        nonlocal bookmark_id, table_no
        p = doc.add_paragraph(style='Caption')
        doc.element.body.remove(p._p)
        b = f'cropComparison{bookmark_id}'
        start = OxmlElement('w:bookmarkStart'); start.set(qn('w:id'), str(bookmark_id)); start.set(qn('w:name'), b)
        stop = OxmlElement('w:bookmarkEnd'); stop.set(qn('w:id'), str(bookmark_id)); bookmark_id += 1
        p._p.append(start); p.add_run(kind+' ')
        field(p, f'SEQ {kind} \\* ARABIC', '0')
        p._p.append(stop)
        r = p.add_run('  '+title); r.bold = True
        p.add_run('  '+note)
        p.paragraph_format.keep_with_next = kind == 'Table'
        p.paragraph_format.keep_together = True
        return p._p, b

    def table(title, names, cells, note):
        nonlocal table_no
        assert len(names) == len(cells) and all(len(x) == 6 for x in cells)
        cp, b = caption('Table', title, note)
        t = doc.add_table(rows=1, cols=7)
        doc.element.body.remove(t._tbl)
        t.autofit = False
        widths = [Inches(1.88), *([Inches(.825)]*6)]
        for c, w in zip(t.columns, widths): c.width = w
        metric_header=title.split(' across entries, sites and seasons')[0]
        for i, text in enumerate(('Entry\n'+metric_header, *settings)):
            t.rows[0].cells[i].text = text
        t.rows[0]._tr.get_or_add_trPr().append(OxmlElement('w:tblHeader'))
        for j, (name, values) in enumerate(zip(names, cells)):
            row = t.add_row()
            for c, text, width in zip(row.cells, (name, *values), widths):
                c.text = text; c.width = width
            trpr = row._tr.get_or_add_trPr(); trpr.append(OxmlElement('w:cantSplit'))
        for j, row in enumerate(t.rows):
            for k, c in enumerate(row.cells):
                # Word resolves fixed-layout columns from the first row as well
                # as the grid. Default header widths otherwise expand the table.
                c.width = widths[k]
                tcpr = c._tc.get_or_add_tcPr()
                shd = OxmlElement('w:shd'); shd.set(qn('w:fill'), 'E2EDE6' if j == 0 else ('F1F6F3' if j % 2 else 'FFFFFF')); tcpr.append(shd)
                for p in c.paragraphs:
                    p.paragraph_format.space_before = Pt(2)
                    p.paragraph_format.space_after = Pt(2)
                    p.paragraph_format.line_spacing = 1
                    p.paragraph_format.keep_with_next = j == 0 or (len(t.rows)<=7 and j<len(t.rows)-1)
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if k else WD_ALIGN_PARAGRAPH.LEFT
                    for r in p.runs:
                        r.font.name = 'Arial'; r.font.size = Pt(8.5)
                        r.font.color.rgb = RGBColor.from_string('18352E')
                        if j == 0: r.bold = True
        table_no += 1
        new_tables.append({'bookmark': b, 'title': title, 'entries': names, 'cells': cells})
        return [cp, t._tbl], b

    def remove_exhibit(block, cap, target):
        """Retire only the caption, object and a directly linked bare callout."""
        idx = block.index(cap)
        obj = block[idx-1] if cap in old_figures else block[idx+1]
        for el in (cap, obj):
            assert not el.xpath(COMMENT_MARKERS)
            omitted.add(el)
        remapped[anchor(cap)] = target
        lead = block[idx-2] if cap in old_figures else block[idx-1]
        if lead.tag == qn('w:p'):
            text = visible(lead)
            if re.match(r'^(Figure|Table) \d+ (gives|shows|presents|lists)\b', text) and not lead.xpath(COMMENT_MARKERS):
                omitted.add(lead)

    def field_note(metric, old_note, values):
        if metric.startswith('Seed ') and 'spread' in metric and 'among its three fruit summaries' in old_note:
            return ('Each cell gives the median and minimum to maximum of three bed values. Each bed value is the interquartile range among its three fruit summaries. '
                    'Season 1 uses one direct value per fruit; Seasons 2 and 3 use fruit means of ten seeds.'
                    + (' The ratio has no units.' if 'ratio' in metric.lower() else ''))
        if metric in ('First flower', 'First female flower', '50% flowering', '50% fruiting', 'Colour-change maturity', 'First harvest', 'Last harvest', 'First commercial-stage harvest'):
            return ('Each cell gives the median calendar date, then the median days after sowing and the minimum to maximum days among the three beds. '
                    'n/a means the seasonal questionnaire did not request the event. Calendar dates and elapsed days describe the same recorded event.')
        if metric.endswith('(days)'):
            return ('Each cell gives the median and minimum to maximum of intervals calculated from paired event dates on the same three beds. '
                    'Values are days. Negative values retain the recorded event order. n/a means the seasonal questionnaire did not request both events.')
        if metric.startswith('Within-fruit'):
            basis = ('Within-fruit variation is the interquartile range of ten measured seeds per fruit; the bed summary gives the three sampled fruits equal weight. ')
        elif metric.startswith('Within-bed'):
            basis = ('Within-bed variation is the interquartile range of the eligible subsample measurements within each bed. ')
        elif 'S1 direct' in metric:
            basis = 'Season 1 used a direct questionnaire measurement rather than the later repeated-sample protocol. '
        elif 'Pumpkin seed' in metric:
            basis = 'Seasons 2 and 3 used ten seeds per sampled fruit and three fruits per bed, with fruits given equal weight. '
        else:
            basis = ''
        flat=' '.join(v for row in values for v in row)
        note='Each cell gives the median, then minimum to maximum, of the three bed summaries. '+basis
        if 'n/a' in flat:note+='n/a means the question or measurement protocol did not apply. '
        if 'Insufficient repeats' in flat:note+='Insufficient repeats means the recorded sample could not support an interquartile range. '
        if re.search(r'\b[12] beds?\b',flat):note+='Smaller contributing bed counts are stated in the cells. '
        if 'ratio' in metric.lower():note+='The ratio has no units.'
        return note.strip()

    def crop_curve(crop, names, path):
        """A separate panel per entry prevents pooling unlike entry trajectories."""
        svg_ns = 'http://www.w3.org/2000/svg'
        bs = [r for r in germ['batches'] if public(r['species_group']) == crop]
        assert len(bs) == len(names)*6
        days = defaultdict(list)
        for r in germ['days']: days[r['batch_id']].append(r)
        cols = min(3, len(names)); rows = math.ceil(len(names)/cols)
        width, height = (1480 if cols == 3 else 1120 if cols == 2 else 850), 100+rows*255
        root = etree.Element('{'+svg_ns+'}svg', nsmap={None: svg_ns}, width=str(width), height=str(height), viewBox=f'0 0 {width} {height}')
        def add(tag, text=None, **attrs):
            x = etree.SubElement(root, '{'+svg_ns+'}'+tag, {k.replace('_','-'):str(v) for k,v in attrs.items()})
            if tag == 'text': x.set('font-family', 'Arial')
            if text is not None: x.text = text
            return x
        def text(t, x, y, size=21, **a): return add('text', t, x=x, y=y, font_size=size, fill='#18352e', **a)
        add('rect',x=0,y=0,width=width,height=height,fill='white')
        palette = ('#237060', '#a55e08', '#7961a2')
        for j, colour in enumerate(palette):
            x = 55+j*175
            add('line', x1=x, y1=22, x2=x+28, y2=22, stroke=colour, stroke_width=3)
            text(f'Season {j+1}', x+36, 29)
        for j, (site, dash) in enumerate((('Emmaloba', False), ('Essunza', True))):
            x = 55+j*240
            a = dict(x1=x, y1=55, x2=x+35, y2=55, stroke='#18352e', stroke_width=3)
            if dash: a['stroke_dasharray']='9 5'
            add('line', **a); text(site, x+44, 62)
        maxday = max(r['last_recorded_day'] for r in bs)
        xmax = math.ceil(maxday/5)*5
        panelw = (width-65)/cols
        for j, name in enumerate(names):
            col, row = j%cols, j//cols; left = 58+col*panelw; top = 88+row*255
            words = name.split(); lines = ['']
            from PIL import ImageFont
            face = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 21)
            for word in words:
                proposed=(lines[-1]+' '+word).strip()
                if face.getlength(proposed)>panelw-22 and lines[-1]: lines.append(word)
                else: lines[-1]=proposed
            assert len(lines)<=2, name
            for k, line in enumerate(lines): text(line, left+7, top+k*24, 21, font_weight='bold')
            x0,y0 = left+38,top+58; pw,ph=panelw-65,145
            for v in (0,50,100):
                yy=y0+ph-v*ph/100
                add('line', x1=x0, y1=yy, x2=x0+pw, y2=yy, stroke='#d7e2db', stroke_width=1)
                text(str(v), x0-8, yy+6, 18, text_anchor='end')
            for v in range(0,xmax+1,5 if xmax<=25 else 10):
                xx=x0+v*pw/xmax
                add('line', x1=xx, y1=y0, x2=xx, y2=y0+ph, stroke='#e1e8e3', stroke_width=1)
                text(str(v), xx, y0+ph+24, 18, text_anchor='middle')
            for b in sorted([b for b in bs if public(b['entry_name']) == name], key=lambda b:(b['season'],b['location'])):
                ds=sorted(days[b['batch_id']], key=lambda r:r['day'])
                assert len(ds)==b['n_recorded_days'] and ds[-1]['day']==b['last_recorded_day']
                points=[(x0+r['day']*pw/xmax,y0+ph-r['cumulative_germinated']/b['seeds_sown']*ph) for r in ds]
                attrs=dict(points=' '.join(f'{x:.5f},{y:.5f}' for x,y in points), fill='none', stroke=palette[b['season']-1], stroke_width=2.7)
                if b['location']=='Essunza': attrs['stroke_dasharray']='8 4'
                curve=add('polyline', **attrs); curve.set('data-batch', b['batch_id'])
                curve.set('data-counts', json.dumps([(r['day'],r['cumulative_germinated'],b['seeds_sown']) for r in ds], separators=(',',':')))
                x,y=points[-1]
                if b['location']=='Emmaloba':add('circle', cx=x, cy=y, r=3.7, fill=palette[b['season']-1])
                else:add('polygon', points=f'{x},{y-5} {x+5},{y} {x},{y+5} {x-5},{y}', fill=palette[b['season']-1])
        text('Days after sowing', width/2, height-5, 23, text_anchor='middle')
        text('Germination (% of seeds sown)', 18, height/2, 23, text_anchor='middle', transform=f'rotate(-90 18 {height/2})')
        path.write_bytes(etree.tostring(root, encoding='UTF-8', xml_declaration=True))
        return len(bs)

    finer_precision={}
    def matches_display(entry,stage,metric,setting,value,bookmark,actual):
        if bookmark not in finer_precision:
            return actual==value or actual.startswith(value+'\n')
        if value=='n/a':
            return ('S1 direct' in metric and setting>=2) or ('S2–S3' in metric and setting<2)
        def numbers(text):return [Decimal(x.replace('−','-')) for x in re.findall(r'[−-]?\d+(?:\.\d+)?',text)]
        original=numbers(value);shown=numbers(re.split(r'IQR|Within:|Among:',actual)[0])
        return len(original)==len(shown)==3 and all(abs(a-b)<=Decimal('.0051') for a,b in zip(original,shown))

    output = original[:sections[0][0]]
    crop_checks = []
    figure_sources = {}
    for pos, (start, crop) in enumerate(sections):
        stop = sections[pos+1][0] if pos+1 < len(sections) else end
        block = original[start:stop]
        synthesis = next(i for i, el in enumerate(block) if el.tag == qn('w:p') and
                         Paragraph(el, doc._body).style.name == 'Heading 3' and 'Crop synthesis' in visible(el))
        first_profile = next(i for i in range(synthesis+1,len(block)) if block[i].tag == qn('w:p') and Paragraph(block[i],doc._body).style.name == 'Heading 3')
        crop_block, profile_block = block[:first_profile], block[first_profile:]
        names, metrics, nursery, source_tables = [], defaultdict(dict), {}, []
        current, stage, previous = None, 'Nursery germination', None
        for el in profile_block:
            if el.tag == qn('w:p'):
                p = Paragraph(el, doc._body); t=' '.join(p.text.split())
                if p.style.name == 'Heading 3':
                    current=t.split(' ',1)[1]; names.append(current); stage='Nursery germination'
                elif p.style.name == 'Heading 4': stage=stage_map[t]
                if p.style.name == 'Caption': previous=el
            elif el.tag == qn('w:tbl'):
                assert previous is not None
                rows=[[c.text for c in row.cells] for row in Table(el,doc._body).rows]
                source_tables.append((previous,current,stage,rows))
                if rows[0][0] == 'Setting':
                    assert len(rows)==7
                    nursery[current]=rows
                else:
                    assert len(rows[0])==7 and rows[0][0] in ('Event','Measure')
                    for row in rows[1:]:
                        key=(stage,row[0]); assert current not in metrics[key], (crop,current,key)
                        metrics[key][current]=(row[1:],previous)
        assert len(names)==len(set(names)) and len(nursery)==len(names)
        expected_names={public(r['entry_name']) for r in evidence['entries'] if public(r['species_group'])==crop}
        assert set(names)==expected_names, (crop,names,expected_names)
        # Pass 1: verify every categorical response at its retained crop destination.
        responses=[r for r in evidence['responses'] if public(r['species_group'])==crop]
        by_question=defaultdict(list)
        for r in responses: by_question[r['question']].append(r)
        retained_matrices=[]; uniform=[]
        for el in crop_block:
            if el in old_figures:
                n=old_figures[el]; row=master[n]
                path=master_folder/row['SVG']
                assert sha256(path.read_bytes()).hexdigest()==row['SVG SHA-256']
                tree=etree.parse(str(path))
                raw=tree.xpath('//*[local-name()="title"]/text()')
                tuples={(public(parts[0]),*parts[1:]) for x in raw if ' · Bed ' in x
                        for parts in [x.split(' · ',4)]}
                if tuples: retained_matrices.append((anchor(el),n,tuples))
            elif el.tag==qn('w:tbl'):
                rows=[[c.text for c in row.cells] for row in Table(el,doc._body).rows]
                if rows[0][0]=='Descriptor': uniform.extend(rows[1:])
        categorical=[]
        aliases={'Fruit flavor':'Fruit flavour','Recorded fruit length-to-breadth ratio':'Scored fruit proportion',
                 'Scored seed size (mm categories)':'Scored seed size','Cowpea seed eye colour':'Seed eye colour',
                 'Fruit set':'Fruit set score','Flesh flavor':'Recorded flesh flavour','Flesh moisture':'Recorded flesh moisture',
                 'Seed shattering':'Seed shattering score','Pods shattering':'Pod shattering'}
        for q, records in by_question.items():
            expected={(public(r['entry_name']),f"Season {r['season']}",r['location'],f"Bed {r['block']}",r['state']) for r in records}
            found=[(b,n) for b,n,values in retained_matrices if values==expected]
            label=records[0]['descriptor']
            preferred=aliases.get(label,label).lower()
            found.sort(key=lambda x: preferred not in visible(captions[x[0]]).lower())
            if found: target=found[0][0]; representation='All-entry bed matrix'
            else:
                matching=[r for r in uniform if r[1] in {x['state'] for x in records} and len({x['state'] for x in records})==1
                          and r[2]==f'{len(records)}/{len(records)}' and
                          (r[0].lower()==preferred or r[0].lower()==label.lower() or r[0]=='Scored fruit proportion' and q=='fruit_shape')]
                assert len(matching)==1, (crop,q,label,'No complete crop display')
                target=next(anchor(crop_block[j-1]) for j,x in enumerate(crop_block) if x.tag==qn('w:tbl') and matching[0] in [[c.text for c in row.cells] for row in Table(x,doc._body).rows])
                representation='State shared by every bed, entry and setting'
            categorical.append({'question':q,'descriptor':label,'responses':len(records),'destination':target,'representation':representation})
        expected_cells=[]
        additions=defaultdict(list); stage_targets=defaultdict(list); metric_targets={}
        metric_caption={}; metric_table={}
        for (stage,metric), entries in metrics.items():
            assert set(entries)==set(names), (crop,metric,'Entry missing from source profile table')
            vals=[entries[n][0] for n in names]
            old_note=visible(entries[names[0]][1])
            clean_metric=metric.replace('Within-bed spread · ','Within-bed variation in ').replace(' spread',' variation')
            if metric.startswith('Seed ') and 'spread' in metric and 'among its three fruit summaries' in old_note:
                clean_metric={'Seed length spread (cm)':'Variation in seed length among sampled fruits (cm)',
                              'Seed breadth spread (cm)':'Variation in seed breadth among sampled fruits (cm)',
                              'Seed ratio spread':'Variation in seed length-to-breadth ratio among sampled fruits'}[metric]
            nodes,b=table(f'{clean_metric} across entries, sites and seasons for {crop}',names,vals,field_note(metric,old_note,vals))
            additions[stage].extend(nodes); stage_targets[stage].append(b); metric_targets[stage,metric]=b
            metric_caption[stage,metric]=nodes[0]
            metric_table[stage,metric]=nodes[1]
            for name in names:
                for k,val in enumerate(entries[name][0]): expected_cells.append((name,stage,metric,k,val,b))
        if crop=='Pumpkin':
            # Pivot the finer-precision original tables, rather than repeating
            # rounded profile copies of the same seed dimensions.
            precise=defaultdict(dict);precise_caps=[]
            for j,el in enumerate(crop_block):
                if el.tag!=qn('w:tbl'):continue
                rows=[[c.text for c in row.cells] for row in Table(el,doc._body).rows]
                if rows[0][:2]!=['Entry','Measure'] or len(rows[0]) not in (4,6):continue
                cap=crop_block[j-1];precise_caps.append(cap);name=None
                offset=0 if len(rows[0])==4 else 2
                for row in rows[1:]:
                    name=row[0] or name
                    for s,v in enumerate(row[2:],offset):precise[row[1]][name,s]=v
            assert len(precise_caps)==2 and len(precise)==3
            for old_label,base in (('Seed length (cm)','Pumpkin seed length (cm)'),('Seed breadth (cm)','Pumpkin seed breadth (cm)'),('Length/breadth','Pumpkin seed length-to-breadth ratio')):
                stage='Seed and seed-bearing organs'
                insertion=min(additions[stage].index(metric_caption[stage,base+suffix]) for suffix in (' · S1 direct',' · S2–S3'))
                old_bookmarks=[]
                for suffix in (' · S1 direct',' · S2–S3'):
                    key=stage,base+suffix
                    cp=metric_caption[key];tb=metric_table[key];b=metric_targets[key]
                    additions[stage].remove(cp);additions[stage].remove(tb);old_bookmarks.append(b)
                    new_tables[:]=[r for r in new_tables if r['bookmark']!=b]
                def readable_seed_cell(value):
                    centre,spread=value.split('IQR ',1)
                    centre=centre.strip().replace(' [','\n').replace(']','')
                    spread=spread.strip()
                    if '/' in spread:
                        among,within=spread.split('/')
                        return centre+f'\nWithin: {within}\nAmong: {among}'
                    return centre+'\nAmong: '+spread
                values=[[readable_seed_cell(precise[old_label][n,s]) for s in range(6)] for n in names]
                nodes,b=table(f'{base} across entries, sites and seasons for {crop}',names,values,
                    'The first line gives the median and the second the minimum to maximum of three bed summaries. Season 1 uses one direct pair of seed dimensions per sampled fruit. Seasons 2 and 3 use means of ten measured seeds per fruit, with three fruits given equal weight per bed. '
                    'Within is the median within-fruit interquartile range; Among is the median interquartile range among fruit summaries within a bed. Within-fruit variation was not measured in Season 1.'+(' The ratio has no units.' if 'ratio' in base else ''))
                additions[stage][insertion:insertion]=nodes;finer_precision[b]=base
                for suffix in (' · S1 direct',' · S2–S3'):metric_targets[stage,base+suffix]=b
                expected_cells=[(n,st,m,s,v,b if dest in old_bookmarks else dest) for n,st,m,s,v,dest in expected_cells]
            for cap in precise_caps:remove_exhibit(crop_block,cap,next(b for b,m in finer_precision.items() if m=='Pumpkin seed length (cm)'))
        # Nursery tables are transposed without changing their recorded strings.
        heads=nursery[names[0]][0]
        nursery_names={'Sowing date':'Nursery sowing dates', 'Germinated':'Recorded germination counts and final percentages',
                       'First to last positive day':'First and last days with recorded germination',
                       'Half of seeds sown':'Time to germination of half the seeds sown',
                       'Half of recorded germinants':'Time to half the recorded germinants', 'Mean day':'Mean recorded germination day'}
        nursery_target={}
        for k,metric in enumerate(heads[1:],1):
            vals=[[nursery[n][i][k] for i in range(1,7)] for n in names]
            note=('One batch per entry, site and season. ')
            if metric=='Germinated': note+='Each cell gives seeds germinated / seeds sown and the percentage of seeds sown that germinated within the recorded window.'
            elif metric=='Sowing date': note+='Dates are the recorded sowing dates in year-month-day format.'
            elif metric=='First to last positive day': note+='Each cell gives the first and last days after sowing with a positive increment in the daily counts. These are event days, not a standardized follow-up period.'
            elif metric=='Mean day': note+='Values are days after sowing, weighted by the newly germinated seeds recorded on each day; ungerminated seeds do not contribute to this mean.'
            else: note+='Intervals are days after sowing: a crossing occurred after the earlier day and by the later day. Not reached means the batch did not reach the stated threshold within its recorded window.'
            nodes,b=table(f'{nursery_names[metric]} across entries, sites and seasons for {crop}',names,vals,note)
            additions['Nursery germination'].extend(nodes); stage_targets['Nursery germination'].append(b); nursery_target[metric]=b
            for n in names:
                for s,v in enumerate(vals[names.index(n)]): expected_cells.append((n,'Nursery germination',metric,s,v,b))
        # The crop timing table also carries S90, absent from profile tables.
        timing_cap=next(el for el in crop_block if el.tag==qn('w:p') and Paragraph(el,doc._body).style.name=='Caption' and 'Mean germination day and threshold intervals' in visible(el))
        ti=crop_block.index(timing_cap); timing=Table(crop_block[ti+1],doc._body)
        s90={row.cells[0].text:[next(t for t in c.text.splitlines() if t.startswith('S90 '))[4:] for c in row.cells[1:]] for row in timing.rows[1:]}
        nodes,s90_target=table(f'Time to germination of 90% of seeds sown across entries, sites and seasons for {crop}',names,[s90[n] for n in names],
                              'One batch per entry, site and season. Values bracket the first recorded crossing in days after sowing: after the earlier day and by the later day. NR means 90% of seeds sown was not reached within the recorded window.')
        additions['Nursery germination'].extend(nodes); stage_targets['Nursery germination'].append(s90_target)
        for n in names:
            for s,v in enumerate(s90[n]):expected_cells.append((n,'Nursery germination','90% of seeds sown',s,v,s90_target))
        # Preserve source-specific interpretation notes beside the matching data.
        note_rules={
            ('Amaranth','First to last positive day'):('Livokoi','At Essunza in Season 1, the separately entered onset was Day 2.'),
            ('Cowpea','Colour-change maturity'):('Wakamba','The Essunza Season 3 Block 3 bed records maturity'),
            ('Ethiopian kales','Leaf or leaflet breadth (cm)'):('Brassica carinata GBK 054178M1','The 30 leaf breadth readings'),
            ('Jute mallow','Height-to-breadth ratio'):('Red stem','At Essunza in Season 2, Block 1, one plant'),
            ('Spider plant','Pod length (cm)'):('Red stem','The dedicated Pod block contains'),
            ('Pumpkin','Seeds counted per fruit'):('Cucurbita pepo GBK 054190M1','A 1.95 kg fruit'),
            ('Crotalaria','Seeds counted per pod'):('Crotalaria lanceolata GBK 054123M1','One bed at Essunza in Season 3 averaged'),
        }
        for (nc,metric),(entry,prefix) in note_rules.items():
            if nc!=crop:continue
            found=[visible(el) for el in profile_block if el.tag==qn('w:p') and visible(el).startswith(prefix)]
            assert len(found)==1,(crop,metric,'Source-specific note missing')
            if metric=='First to last positive day':
                target=next(x for x in additions['Nursery germination'] if x.tag==qn('w:p') and x.xpath('./w:bookmarkStart') and anchor(x)==nursery_target[metric])
            else:
                target=next(v for (s,m),v in metric_caption.items() if m==metric)
            # Drop only the obsolete section locator, retaining the complete observation.
            wording=re.sub(r' See Results 3\.\d+ for [^.]+\.', '', found[0])
            wording=re.sub(r' The sensitivity comparison in Results 3\.\d+ [^.]+\.', '', wording)
            Paragraph(target,doc._body).add_run(f' {entry}: {wording}')
        # Replace compact setting tables only where full detail is now together.
        superseded=('Batch endpoints and event days','Mean germination day and threshold intervals',
                    'Setting medians and within-bed spread','Repeat-based stalk lengths by setting')
        current_stage=None
        for j,el in enumerate(crop_block):
            if el.tag!=qn('w:p'):continue
            p=Paragraph(el,doc._body);t=' '.join(p.text.split())
            if p.style.name=='Heading 3':current_stage=t.split(' ',1)[1]
            if p.style.name!='Caption' or not t.startswith('Table '):continue
            title=re.sub(r'^Table \d+\s+','',t)
            is_setting_measure=(j+1<len(crop_block) and crop_block[j+1].tag==qn('w:tbl') and
                len(Table(crop_block[j+1],doc._body).rows[0].cells)==8 and
                [c.text for c in Table(crop_block[j+1],doc._body).rows[0].cells][:2]==['Entry','Measure'])
            if title.startswith(superseded) or is_setting_measure:
                assert stage_targets[current_stage],(crop,current_stage,title)
                target=stage_targets[current_stage][0]
                if title.startswith('Batch endpoints'):target=nursery_target['Germinated']
                if title.startswith('Mean germination'):target=nursery_target['Mean day']
                if title.startswith('Repeat-based stalk'):target=metric_targets[current_stage,'Inflorescence stalk length (cm) · S2–S3']
                if is_setting_measure:
                    # A compact source table includes sampling counts and median
                    # IQRs in addition to the central estimates. Match all central
                    # values and carry the count qualifier into its new cell.
                    tr=Table(crop_block[j+1],doc._body);name=None;first_target=None
                    for row in tr.rows[1:]:
                        name=row.cells[0].text or name
                        source_vals=[c.text for c in row.cells[2:]]
                        assert len(source_vals)==6
                        def nums(v):
                            return [Decimal(s.replace('−','-')) for s in re.findall(r'[−-]?\d+(?:\.\d+)?',v)]
                        candidates=[]
                        for (st,metric), entries in metrics.items():
                            if st!=current_stage or metric.startswith(('Within-bed','Within-fruit')) or metric.startswith('Seed ') and 'spread' in metric:continue
                            comparisons=[(nums('\n'.join(v.splitlines()[:2])),nums('\n'.join(entries[name][0][k].splitlines()[:2]))) for k,v in enumerate(source_vals)]
                            if any(b for a,b in comparisons) and all(a==b for a,b in comparisons if b):
                                candidates.append((metric,entries))
                        assert candidates,(crop,name,row.cells[1].text,'No numerical source-table match')
                        for k,val in enumerate(source_vals):
                            if not nums('\n'.join(val.splitlines()[:2])):
                                assert val in ('Not asked','n/a'),(crop,name,val)
                                continue
                            eligible=[(m,e) for m,e in candidates if nums('\n'.join(e[name][0][k].splitlines()[:2]))]
                            assert len(eligible)==1,(crop,name,row.cells[1].text,k,'Ambiguous source-table cell',[(m) for m,_ in eligible])
                            metric,entries=eligible[0];b=metric_targets[current_stage,metric]
                            if first_target is None:first_target=b
                            extras=[line for line in val.splitlines()[2:] if 'sampled' in line]
                            if extras:
                                entries[name][0][k]+='\n'+'\n'.join(extras)
                                cell=Table(metric_table[current_stage,metric],doc._body).rows[names.index(name)+1].cells[k+1]
                                r=cell.paragraphs[0].add_run('\n'+'\n'.join(extras));r.font.name='Arial';r.font.size=Pt(8.5)
                            iqr=[line for line in val.splitlines()[2:] if line.startswith('IQR ')]
                            if iqr and nums(iqr[0]):
                                candidates_iqr=[r[name][0][k] for (st,m),r in metrics.items() if st==current_stage and m.startswith(('Within-bed','Within-fruit')) and name in r]
                                assert any(nums(iqr[0])[0]==nums(v)[0] for v in candidates_iqr if nums(v)),(crop,name,metric,iqr)
                    target=first_target
                # Retain the sampling-definition text once, immediately before
                # the new detailed tables that replace this compact display.
                pp=Paragraph(el,doc._body)
                note_runs=[r.text for r in pp.runs if not r.bold and r.text.startswith('  ')]
                if note_runs and is_setting_measure:
                    additions[current_stage].insert(0,paragraph('Sampling for '+title.split(' Each ')[0]+': '+note_runs[-1].strip()))
                remove_exhibit(crop_block,el,target)
        # Preserve every profile caption reference at its crop-level destination.
        for cp,name,stage,rows in source_tables:
            remapped[anchor(cp)]=(nursery_target['Sowing date'] if rows[0][0]=='Setting' else metric_targets[stage,rows[1][0]])
        for el in profile_block:
            assert not el.xpath(COMMENT_MARKERS), 'A profile contains a comment that needs explicit relocation.'
            if el in old_figures:
                n=old_figures[el]
                if 'Cumulative germination' in visible(el): continue
                # Descriptor figures may include several questions, all verified above.
                remapped[anchor(el)]=categorical[0]['destination']
        # Preserve the removed prose as an indexed drafting resource, without
        # rewriting it or adding it back to the public report at this stage.
        entry=None;source_heading=None;prose_stage='Entry overview and nursery observations'
        for el in profile_block:
            if el.tag!=qn('w:p'):continue
            p=Paragraph(el,doc._body);text=visible(el)
            if p.style.name=='Heading 3':
                source_heading=text;entry=' '.join(text.split()).split(' ',1)[1];prose_stage='Entry overview and nursery observations'
            elif p.style.name=='Heading 4':prose_stage=stage_map[' '.join(text.split())]
            elif p.style.name=='Normal' and text.strip() and not re.match(r'^(Figure|Table) \d+ (presents|shows|gives|lists)\b',text):
                deferred_prose.append({'record_type':'Deferred narrative','crop':crop,'entry':entry,'stage':prose_stage,
                    'characteristic':'Source paragraph for the later narrative pass','setting':'',
                    'source_exhibit':source_heading,'source_value':text,'destination_bookmark':'',
                    'presentation_match':'Original wording retained for later crop-level narrative revision',
                    'destination_exhibit':f'3.{pos+2} {crop}'})
        # Curves are now available for every entry, never just one selected example.
        curve_path=destination/f'{crop.lower().replace(" ","-")}-curves.svg'
        curve_count=crop_curve(crop,names,curve_path)
        curve_title=(f'Cumulative germination across all {len(names)} {crop} entries, sites and seasons' if len(names)>1
                     else f'Cumulative germination in the six nursery batches of the {crop} entry')
        cp,cb=caption('Figure',curve_title,
            'Each panel identifies one entry and includes its six nursery batches. Colour identifies season; solid lines and circular endpoints identify Emmaloba, and dashed lines and diamond endpoints identify Essunza. '
            'Lines connect recorded daily cumulative counts as percentages of seeds sown in each batch and stop at that batch’s last recorded day. Coincident trajectories can overlap. The axes use the same scales across entries within this crop.')
        im=paragraph(); ip=Paragraph(im,doc._body)
        # An ordinary placeholder is immediately replaced by the SVG relationship.
        from docx.opc.part import Part
        from docx.opc.packuri import PackURI
        rid=doc.part.relate_to(Part(PackURI('/word/media/crop-curves-'+str(pos)+'.svg'),'image/svg+xml',curve_path.read_bytes(),doc.part.package),
                              'http://schemas.openxmlformats.org/officeDocument/2006/relationships/image')
        template=deepcopy(next(el for el in crop_block if el.xpath('.//wp:inline')))
        w=6.75;root=etree.parse(str(curve_path)).getroot();vw,vh=map(float,root.get('viewBox').split()[2:])
        for blip in template.xpath('.//a:blip'):blip.set(qn('r:embed'),rid)
        for ext in template.xpath('.//wp:extent|.//a:xfrm/a:ext'):ext.set('cx',str(round(w*914400)));ext.set('cy',str(round(w*914400*vh/vw)))
        for prop in template.xpath('.//wp:docPr'):prop.set('descr',f'Daily cumulative germination for all {len(names)} {crop} entries, six batches per entry.');prop.set('id',str(50000+pos))
        for ext in template.xpath('.//a:extLst'):
            ext.getparent().remove(ext)
        additions['Nursery germination'][0:0]=[heading(f'Daily germination trajectories of {crop}',4),template,cp]
        additions['Nursery germination'].insert(3,heading(f'Nursery batch dates, counts and germination timing of {crop}',4))
        figure_sources[cp]=curve_path
        for el in profile_block:
            if el in old_figures and 'Cumulative germination' in visible(el):remapped[anchor(el)]=cb
        # Pass 2: prove that the newly built table cells equal every source cell.
        table_lookup={r['bookmark']:r for r in new_tables}
        for n,stage,metric,s,val,b in expected_cells:
            target=table_lookup[b];actual=target['cells'][target['entries'].index(n)][s]
            assert matches_display(n,stage,metric,s,val,b,actual),(crop,n,metric,s,val,actual)
        profile_record_count=sum((len(rows)-1)*6 if rows[0][0]!='Setting' else 36 for _,_,_,rows in source_tables)
        assert len(expected_cells)-len(names)*6==profile_record_count
        crop_checks.append({'crop':crop,'entries':names,'profile_cells_preserved':profile_record_count,
                            'additional_s90_cells':len(names)*6,'descriptor_records_preserved':len(responses),
                            'descriptors':categorical,'daily_batch_curves':curve_count})
        print(f'Verified {crop}: {len(names)} entries, {profile_record_count} profile cells, {len(responses)} descriptor records and {curve_count} batch curves.',flush=True)
        # Insert each full comparison at the end of its existing thematic section.
        current_stage=None
        for j,el in enumerate(crop_block):
            if el.tag==qn('w:p') and Paragraph(el,doc._body).style.name=='Heading 3':
                if current_stage in additions:
                    if current_stage!='Nursery germination':
                        seed_titles={'African nightshade':'Plant dimensions and primary branches',
                                     'Amaranth':'Plant height and within-bed variation',
                                     'Crotalaria':'Seed counts per sampled pod and within-bed variation',
                                     'Ethiopian kales':'Plant dimensions and seed counts per sampled silique',
                                     'Jute mallow':'Plant dimensions at 50% flowering',
                                     'Pumpkin':'Fruit dimensions, seed counts and seed geometry',
                                     'Spider plant':'Plant height and within-bed variation'}
                        stalks=any('stalk length' in m.lower() for st,m in metrics)
                        subtitles={'Vegetative characteristics':('Leaflet' if crop in ('Cowpea','Spider plant') else 'Leaf')+' dimensions and within-bed variation',
                                   'Flowering and inflorescence':('Flowering dates, intervals and stalk measurements' if stalks else 'Flowering dates and developmental intervals'),
                                   'Fruit and reproductive development':'Reproductive dates, intervals and measurements',
                                   'Seed and seed-bearing organs':seed_titles.get(crop,'Seed measurements'),
                                   'Post-harvest seed characteristics':'Seed mass and estimated seeds per gram'}
                        output.append(heading(f'{subtitles[current_stage]} of {crop}',4))
                    output.extend(additions.pop(current_stage))
                current_stage=' '.join(visible(el).split()).split(' ',1)[1]
            if el not in omitted:output.append(el)
        assert not additions,(crop,additions.keys())
        source_exhibits={}
        for cp,name,stage,rows in source_tables:
            for metric in (rows[0][1:] if rows[0][0]=='Setting' else [r[0] for r in rows[1:]]):
                source_exhibits[name,stage,metric]=labels[anchor(cp)]
        for n in names:source_exhibits[n,'Nursery germination','90% of seeds sown']=labels[anchor(timing_cap)]
        audit.extend({'record_type':'Numerical comparison cell','crop':crop,'entry':n,'stage':stage,'characteristic':metric,'setting':settings[s].replace('\n',' '),
                      'source_exhibit':source_exhibits[n,stage,metric],
                      'source_value':v,'destination_bookmark':b,
                      'presentation_match':('Protocol-specific non-applicability' if v=='n/a' else 'Same quantity at finer source precision') if b in finer_precision else 'Exact source value'} for n,stage,metric,s,v,b in expected_cells)
    output.extend(original[end:])
    for el in original:
        if el.getparent() is doc.element.body:doc.element.body.remove(el)
    for el in output:doc.element.body.append(el)
    # A retired exhibit must not leave its old subsection heading empty.
    for p in list(doc.paragraphs):
        if p.style.name!='Heading 4':continue
        cursor=p._p.getnext();has_content=False
        while cursor is not None:
            if cursor.tag==qn('w:tbl'):has_content=True;break
            if cursor.tag==qn('w:p'):
                q=Paragraph(cursor,doc._body)
                if q.style.name.startswith('Heading'):break
                if visible(cursor).strip() or cursor.xpath('.//w:drawing'):has_content=True;break
            cursor=cursor.getnext()
        if not has_content:p._p.getparent().remove(p._p)
    # Heading titles name the crop; body paragraphs are retained as written.
    crop=None;h3=None;h4=0
    explicit_titles={
        'Nursery extent and timing':'Nursery germination extent and timing',
        'Nursery observations and the recording window':'Nursery germination observations and the recorded time window',
        'How timing and thresholds are read':'Definitions of germination timing and percentage thresholds',
        'Sampling and coverage':'Sampling and coverage of vegetative descriptors and leaf measurements',
        'How states and measurements are compared':'Comparing vegetative descriptor responses and paired leaf measurements',
        'Flowering records and how to read them':'Definitions of recorded flowering events and their timing',
        'Stem/stalk descriptors':'Coverage of flowering-stalk and floral descriptors',
        'Plant stature and canopy branching':'Measurement stages for plant stature, canopy dimensions and branching',
        'What the nursery comparisons do and do not establish':'Scope of inference from the nursery germination comparisons',
        'What the nursery records tell us about the field collection':'Scope of nursery germination evidence for the field collection',
        'Site differences under the repeat protocol':'Site differences in repeated-sample stalk length of Amaranth and Ethiopian kales',
        'Flowering ranges and omitted settings':'First-flowering ranges and the settings omitted in the sensitivity calculation',
        'What these traits establish':'Interpretation of descriptor agreement and measured trait variation across the collection',
        'Reading flowering alongside later development':'Flowering and subsequent reproductive development',
    }
    for p in doc.paragraphs:
        t=' '.join(p.text.split())
        if p.style.name=='Heading 2':
            crop=t.split(' ',1)[1] if re.match(r'^3\.[2-9] ',t) else None
        if p.style.name=='Heading 3':
            m=re.match(r'^(\d+(?:\.\d+){2})\s+(.+)$',t)
            assert m,(p.style.name,t)
            h3=m[1];h4=0;title=explicit_titles.get(m[2],m[2])
            if crop and crop.lower() not in title.lower():title+=f' of {crop}'
            if title!=m[2]:set_heading(p,f'{h3} {title}',3)
        elif p.style.name=='Heading 4' and h3:
            h4+=1;t=re.sub(r'^\d+(?:\.\d+)+\s+','',t)
            t=explicit_titles.get(t,t)
            if crop and crop.lower() not in t.lower():t+=f' for {crop}'
            set_heading(p,f'{h3}.{h4} {t}',4)
        elif p.style.name=='Heading 1':h3=None
    # Apply minimal mechanical reference repair, not a narrative rewrite.
    for p in doc.paragraphs:
        if p.style.name=='Caption':
            for t in p._p.xpath('.//w:t'):
                if t.text:
                    t.text=t.text.replace('Entry profiles give full calendars and exact setting ranges.',
                                          'The crop comparison tables give full calendars and exact setting ranges.')
                    t.text=t.text.replace('Entry profiles give','Crop comparison tables give')
                    if 'Equal-setting field comparisons' in visible(p._p) and 'for Pumpkin' not in visible(p._p):
                        t.text=t.text.replace('Pumpkin uses first female flowering. ','')
    refresh_navigation(doc,remapped)
    print('Refreshed caption numbering and cross-references.',flush=True)
    current_labels=caption_anchors(doc)
    old_text_to_new={old:current_labels[remapped.get(b,b)] for b,old in labels.items() if remapped.get(b,b) in current_labels}
    depth=0
    for p in doc.paragraphs:
        excluded=p.style.name in ('Caption','Exhibit index') or p.style.name.startswith('toc ')
        for el in p._p:
            if el.tag!=qn('w:r'):continue
            chars=el.xpath('./w:fldChar/@w:fldCharType')
            if 'begin' in chars:depth+=1
            if not excluded and depth==0 and not chars and not el.xpath('./w:instrText'):
                for text in el.xpath('./w:t'):
                    text.text=re.sub(r'\b(Figure \d+|Table \d+)\b',lambda m:old_text_to_new.get(m[0],m[0]),text.text or '')
            if 'end' in chars:depth-=1
    assert depth==0,'Unbalanced source fields during reference maintenance.'
    # Stale Contents is rebuilt using the established three-level depth.
    stack=[]
    for p in doc.paragraphs:
        for x in list(p._p.iter()):
            if x.tag==qn('w:fldChar'):
                typ=x.get(qn('w:fldCharType'))
                if typ=='begin':stack.append({'code':'','nodes':[x]})
                elif typ=='separate' and stack:stack[-1]['nodes'].append(x)
                elif typ=='end':
                    f=stack.pop();f['nodes'].append(x)
                    if f['code'].strip().startswith('TOC '):
                        for marker in f['nodes']:marker.getparent().remove(marker)
            elif x.tag==qn('w:instrText') and stack:
                stack[-1]['code']+=x.text or '';stack[-1]['nodes'].append(x)
    assert not stack
    for p in list(doc.paragraphs):
        if p.style.name.startswith('toc '):p._p.getparent().remove(p._p)
    toc_head=next(p._p for p in doc.paragraphs if p.style.name=='Front Matter' and p.text=='Contents')
    last=toc_head
    for j,p in enumerate(list(doc.paragraphs)):
        if p.style.name not in ('Heading 1','Heading 2','Heading 3'):continue
        bid=bookmark_id;bookmark_id+=1;b=f'cropContents{bid}'
        st=OxmlElement('w:bookmarkStart');st.set(qn('w:id'),str(bid));st.set(qn('w:name'),b)
        en=OxmlElement('w:bookmarkEnd');en.set(qn('w:id'),str(bid));p._p.insert(1,st);p._p.append(en)
        tp=doc.add_paragraph(style=f'toc {p.style.name[-1]}');link=OxmlElement('w:hyperlink');link.set(qn('w:anchor'),b)
        tp.paragraph_format.tab_stops.clear_all()
        tp.paragraph_format.tab_stops.add_tab_stop(Inches(6.75),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)
        tp.paragraph_format.keep_together=True
        run=tp.add_run(p.text);link.append(run._r);tp._p.append(link);tp.add_run('\t');field(tp,f'PAGEREF {b} \\h','')
        last.addnext(tp._p);last=tp._p
    assert [p.text for p in doc.paragraphs if p.style.name in ('Heading 1','Heading 2','Heading 3')]==[
        visible(p._p).split('\t',1)[0] for p in doc.paragraphs if p.style.name.startswith('toc ')]
    # Export renumbered masters for this comparison, retaining the previous set.
    figures=destination/'figures';figures.mkdir()
    new_index=[];png_jobs=[];kept_figures=[]
    for p in doc.paragraphs:
        if p.style.name!='Caption' or not p.text.startswith('Figure '):continue
        n=int(visible(p._p).split()[1]);cp=p._p
        title=next(r.text.strip().rstrip('.') for r in p.runs if r.bold and r.text.startswith('  '))
        slug=re.sub(r'[^a-z0-9]+','-',title.lower()).strip('-')[:125]
        stem=f'figure-{n:03d}-{slug}';svg=figures/(stem+'.svg');png=figures/(stem+'.png')
        if cp in figure_sources:
            svg.write_bytes(figure_sources[cp].read_bytes());source_num='New crop-wide daily curves'
        else:
            old=old_figures[cp];m=master[old];shutil.copyfile(master_folder/m['SVG'],svg);shutil.copyfile(master_folder/m['PNG'],png);source_num=f'Figure {old}'
        tree=etree.parse(str(svg));root=tree.getroot()
        titles=root.xpath('./*[local-name()="title"]')
        if not titles:
            titles=[etree.Element('{http://www.w3.org/2000/svg}title')];root.insert(0,titles[0])
        titles[0].text=f'Figure {n}. {title}'
        svg.write_bytes(etree.tostring(root,encoding='UTF-8',xml_declaration=True))
        image=cp.getprevious();width=int(image.xpath('.//wp:extent/@cx')[0])/914400
        vw,vh=map(float,root.get('viewBox').split()[2:]);w=round(width*600);h=round(w*vh/vw)
        if not png.exists() and reuse_figures is not None:
            previous_svg=reuse_figures/svg.name;previous_png=reuse_figures/png.name
            if previous_svg.exists() and previous_png.exists() and previous_svg.read_bytes()==svg.read_bytes():
                with Image.open(previous_png) as cached:
                    assert cached.size==(w,h) and all(abs(v-600)<.01 for v in cached.info['dpi'])
                shutil.copyfile(previous_png,png)
        if not png.exists():png_jobs.append({'svg':str(svg.resolve()),'png':str(png.resolve()),'width':w,'height':h})
        else:
            with Image.open(png) as preserved:w,h=preserved.size
        row={'Figure':f'Figure {n}','Title':title,'Previous figure':source_num,'SVG':svg.name,'PNG':png.name,
             'Font':'Arial','PNG dpi':600,'PNG width (px)':w,'PNG height (px)':h,'Source Word SHA-256':source_sha,
             'SVG SHA-256':sha256(svg.read_bytes()).hexdigest()}
        new_index.append(row)
        # Always insert the same verified SVG into the Word copy, without PNG duplication.
        from docx.opc.part import Part
        from docx.opc.packuri import PackURI
        rid=doc.part.relate_to(Part(PackURI(f'/word/media/crop-comparison-{n:03d}.svg'),'image/svg+xml',svg.read_bytes(),doc.part.package),
                              'http://schemas.openxmlformats.org/officeDocument/2006/relationships/image')
        for blip in image.xpath('.//a:blip'):blip.set(qn('r:embed'),rid)
        for ext in image.xpath('.//a:extLst'):ext.getparent().remove(ext)
        for ext in image.xpath('.//wp:extent|.//a:xfrm/a:ext'):ext.set('cy',str(round(width*914400*vh/vw)))
        kept_figures.append((n,source_num,title))
    print(f'Prepared {len(new_index)} native SVGs; rendering {len(png_jobs)} new PNGs.',flush=True)
    render_pngs(figures,png_jobs,node,sharp)
    for row in new_index:
        row['PNG SHA-256']=sha256((figures/row['PNG']).read_bytes()).hexdigest()
    with (figures/'figure-index.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(new_index[0]));w.writeheader();w.writerows(new_index)
    # Remove unreferenced old figure relationships so discarded PNGs do not bloat the copy.
    referenced=set(doc.element.xpath('//@r:embed|//@r:id|//@r:link'))
    for rid, rel in list(doc.part.rels.items()):
        if rel.reltype.endswith('/image') and rid not in referenced:doc.part.drop_rel(rid)
    assert comments==[(c.comment_id,c.author,c.initials,c.text) for c in doc.comments]
    headings=[p.text for p in doc.paragraphs if p.style.name.startswith('Heading')]
    assert not any(re.search(r'^3\.[2-9]\.\d+ '+re.escape(n)+r'$',h) for c in crop_checks for n in c['entries'] for h in headings)
    assert sum(len(c['entries']) for c in crop_checks)==39
    assert sum(c['descriptor_records_preserved'] for c in crop_checks)==len(evidence['responses'])==5562
    assert sum(c['daily_batch_curves'] for c in crop_checks)==234
    result=destination/'vihiga-tlv-catalogue-crop-comparisons.docx'
    doc.save(result)
    # Word may have retained an occupied relationship chain. Check no broken references.
    outdoc=Document(result);outlabels=caption_anchors(outdoc)
    for p in outdoc.paragraphs:
        for code,_ in active_fields(p):
            if code.startswith('REF '):assert code.split()[1] in outlabels,(code,p.text)
    assert len(outdoc.comments)==len(comments)
    # Reopen the actual file and check every source-to-destination cell again.
    saved_tables={}
    for p in outdoc.paragraphs:
        if p.style.name!='Caption' or p._p.getnext() is None or p._p.getnext().tag!=qn('w:tbl'):continue
        names=p._p.xpath('./w:bookmarkStart/@w:name')
        if not names:continue
        rows=[[c.text for c in row.cells] for row in Table(p._p.getnext(),outdoc._body).rows]
        saved_tables[names[0]]={r[0]:r[1:] for r in rows[1:]}
    for record in audit:
        s=settings.index(record['setting'].replace(' Emmaloba','\nEmmaloba').replace(' Essunza','\nEssunza'))
        actual=saved_tables[record['destination_bookmark']][record['entry']][s]
        assert matches_display(record['entry'],record['stage'],record['characteristic'],s,record['source_value'],record['destination_bookmark'],actual),record
        record['destination_exhibit']=outlabels[record['destination_bookmark']]
    with (destination/'crop-comparison-coverage.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(audit[0]));w.writeheader();w.writerows(audit+deferred_prose)
    manifest={'source':str(source.resolve()),'source_sha256':source_sha,'output_sha256':sha256(result.read_bytes()).hexdigest(),
              'crops':crop_checks,'numerical_cells_preserved':len(audit),'figures':len(new_index),'tables':len(outdoc.tables),
              'comments_preserved':len(comments),'deferred_source_paragraphs':len(deferred_prose),'new_tables':new_tables,'figure_crosswalk':kept_figures}
    (destination/'consolidation-verification.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    assert sha256(read_report(source)).hexdigest()==source_sha,'Source changed during build; do not install.'
    print(f'Comparison built: {len(new_index)} figures, {len(outdoc.tables)} tables, {len(audit)} checked numerical cells. Source preserved.',flush=True)


def revise_methods(source, destination):
    """Integrate the 2026-12-03 approved text into a separate review copy.

    Existing captions keep their bookmarks, so all subsequent references remain
    native Word fields. Images and unedited tables are verified on reopening.
    """
    from lxml import etree
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
    from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
    from export_catalogue_figures import read_report

    assert destination.resolve().is_relative_to(OUT.resolve())
    assert not destination.exists(), 'Use an unoccupied Methods review destination.'
    source_bytes=read_report(source); source_sha=sha256(source_bytes).hexdigest()
    doc=Document(BytesIO(source_bytes)); original=list(doc.element.body)
    comments=[(c.comment_id,c.author,c.initials,c.text) for c in doc.comments]
    markers=Counter(doc.element.xpath('.//w:commentRangeStart/@w:id|.//w:commentRangeEnd/@w:id|.//w:commentReference/@w:id'))
    labels=caption_anchors(doc); by_label={v:k for k,v in labels.items()}
    caps={}
    for p in doc.paragraphs:
        if p.style.name=='Caption':
            names=p._p.xpath('./w:bookmarkStart/@w:name')
            if names and names[0] in labels:caps[labels[names[0]]]=p._p
    start=next(i for i,x in enumerate(original) if x.tag==qn('w:p') and Paragraph(x,doc._body).text=='2 Materials and methods')
    end=next(i for i,x in enumerate(original) if x.tag==qn('w:p') and Paragraph(x,doc._body).style.name=='Heading 2' and Paragraph(x,doc._body).text.startswith('3.2 '))
    removed=original[start:end]
    old_tables={k:caps[f'Table {k}'].getnext() for k in range(1,8)}
    original_tables={b:[[c.text for c in row.cells] for row in Table(caps[label].getnext(),doc._body).rows]
                     for b,label in labels.items() if label.startswith(('Table ','Supplementary'))}
    image_nodes={label:caps[label].getprevious() for label in labels.values() if label.startswith('Figure ')}
    image_fingerprints={label:etree.tostring(x) for label,x in image_nodes.items()}
    moved_comment_ids=set(x for node in removed for x in node.xpath('.//w:commentRangeStart/@w:id'))
    assert moved_comment_ids=={'13','19','20','27'},moved_comment_ids
    anchor_id=max(map(int,doc.element.xpath('.//w:bookmarkStart/@w:id')),default=0)+1
    authored=[]; expected_prose=[]

    def para(text,style='Normal'):
        p=doc.add_paragraph(style=style)
        p.paragraph_format.page_break_before=False
        p.paragraph_format.keep_together=style.startswith('Heading')
        p.paragraph_format.keep_with_next=style.startswith('Heading')
        parts=re.split(r'((?:Table|Figure) [1-8])\b',text)
        for t in parts:
            if re.fullmatch(r'(?:Table|Figure) [1-8]',t):
                b='methodsSamplingTable' if t=='Table 4' else by_label[t]
                if t.startswith('Table ') and int(t.split()[1])>=5:b=by_label[f'Table {int(t.split()[1])-1}']
                field(p,f'REF {b} \\h',t)
            elif t:p.add_run(t)
        if text.startswith('[Team completion:'):
            for r in p.runs:r.bold=True
        expected_prose.append(text)
        authored.append(p._p)
        return p

    def attach_comment(p,ident):
        st=OxmlElement('w:commentRangeStart');st.set(qn('w:id'),str(ident))
        en=OxmlElement('w:commentRangeEnd');en.set(qn('w:id'),str(ident))
        rr=OxmlElement('w:r');ref=OxmlElement('w:commentReference');ref.set(qn('w:id'),str(ident));rr.append(ref)
        p._p.insert(1,st);p._p.append(en);p._p.append(rr)

    def caption(old,title,note):
        nonlocal anchor_id
        if old:
            el=deepcopy(caps[f'Table {old}']);p=Paragraph(el,doc._body)
            keep=[deepcopy(x) for x in el if x.tag in (qn('w:pPr'),qn('w:bookmarkStart'))]
            b=by_label[f'Table {old}']
            endmarks=[deepcopy(x) for x in el if x.tag==qn('w:bookmarkEnd')]
            for x in list(el):el.remove(x)
            for x in keep:el.append(x)
        else:
            p=doc.add_paragraph(style='Caption');b='methodsSamplingTable';el=p._p
            st=OxmlElement('w:bookmarkStart');st.set(qn('w:id'),str(anchor_id));st.set(qn('w:name'),b);el.append(st)
            en=OxmlElement('w:bookmarkEnd');en.set(qn('w:id'),str(anchor_id));anchor_id+=1;endmarks=[en]
        p.add_run('Table ');field(p,'SEQ Table \\* ARABIC','0')
        for x in endmarks:el.append(x)
        p.add_run('  '+title).bold=True
        if note:p.add_run('  '+note)
        p.paragraph_format.keep_with_next=True;p.paragraph_format.keep_together=True
        p.paragraph_format.page_break_before=False
        authored.append(el)
        return b

    def table(headers,rows,widths):
        t=doc.add_table(rows=1,cols=len(headers));t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
        for c,w in zip(t.columns,widths):c.width=Inches(w)
        for j,v in enumerate(headers):t.rows[0].cells[j].text=str(v)
        for values in rows:
            row=t.add_row()
            for j,v in enumerate(values):row.cells[j].text=str(v)
        pr=t._tbl.tblPr
        for tag in ['tblBorders','tblCellMar']:
            for x in pr.findall(qn('w:'+tag)):pr.remove(x)
        borders=OxmlElement('w:tblBorders')
        for side in ['top','left','bottom','right','insideH','insideV']:
            x=OxmlElement('w:'+side);x.set(qn('w:val'),'single');x.set(qn('w:sz'),'3');x.set(qn('w:color'),'D9D9D9');borders.append(x)
        pr.append(borders)
        margins=OxmlElement('w:tblCellMar')
        for side,n in [('top',65),('bottom',65),('left',75),('right',75)]:
            x=OxmlElement('w:'+side);x.set(qn('w:w'),str(n));x.set(qn('w:type'),'dxa');margins.append(x)
        pr.append(margins)
        for i,row in enumerate(t.rows):
            for j,cell in enumerate(row.cells):
                cell.width=Inches(widths[j]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'E2EDE7' if i==0 else ('F2F6F3' if i%2 else 'FFFFFF'));cell._tc.get_or_add_tcPr().append(shade)
                for p in cell.paragraphs:
                    p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(0);p.paragraph_format.line_spacing=1.05
                    p.alignment=WD_ALIGN_PARAGRAPH.LEFT if j==0 or len(str(cell.text))>28 else WD_ALIGN_PARAGRAPH.CENTER
                    for r in p.runs:r.font.name='Calibri';r.font.size=Pt(9);r.font.color.rgb=RGBColor.from_string('18352E');r.bold=i==0
        authored.append(t._tbl)
        return t

    calendar=[['1','Emmaloba','19 September 2024','32','Remaining 32 entries'],
              ['1','Emmaloba','20 September 2024','4','Cucurbita moschota GBK 054172M1; Pumpkin A; Pumpkin B; Pumpkin C'],
              ['1','Emmaloba','21 September 2024','1','Milulu'],
              ['1','Emmaloba','5 November 2024','2','Cucurbita pepo GBK 054190M1; Sword-like leaves'],
              ['1','Essunza','12 October 2024','39','All entries'],['2','Emmaloba','3 May 2025','39','All entries'],
              ['2','Essunza','3 June 2025','39','All entries'],['3','Emmaloba','10 September 2025','39','All entries'],
              ['3','Essunza','6 August 2025','1','Amaranthus cruentus GBK 043257M1'],['3','Essunza','18 September 2025','38','Remaining 38 entries']]
    allocation=[['African nightshade',2,12,36,36],['Amaranth',13,78,234,'Not applicable'],['Cowpea',4,24,72,72],
                ['Crotalaria',4,24,72,72],['Ethiopian kales',1,6,18,18],['Jute mallow',7,42,126,126],
                ['Pumpkin',5,30,90,90],['Spider plant',3,18,54,54],['Total',39,234,702,468]]
    sampling=[
        ['Paired leaf, leaflet or leaf-blade dimensions','All eight crops','Ten paired organ measurements','Individual paired observations in all seasons'],
        ['Inflorescence stalk length','Amaranth; Ethiopian kales','One direct bed value in Season 1; ten sampled stalks in later seasons','Within-bed stalk variation available in Seasons 2 and 3'],
        ['Fruit or silique measurements','African nightshade; jute mallow; Ethiopian kales','Ten sampled organs','Crop-specific dimensions and mass retained where recorded'],
        ['General reproductive-length series','Spider plant','Ten observations in Season 1; one to ten in later seasons','Kept separate from the dedicated pod measurements'],
        ['Dedicated pod dimensions','Cowpea; Crotalaria; spider plant','Ten pods per bed, except one spider plant bed with one recorded pod','Cowpea and Crotalaria in all seasons; spider plant in Seasons 2 and 3'],
        ['Fruits or pods per sampled plant','African nightshade; cowpea; Crotalaria','Three plants for African nightshade; ten for cowpea and Crotalaria','Counts describe the sampled plants'],
        ['Pods per peduncle','Cowpea','Ten sampled peduncles','Separate from the plant sample'],
        ['Main vine length and lateral count','Pumpkin','One direct bed value in Season 1; three sampled plants in later seasons','Direct records and repeated-sample means identified separately'],
        ['Plant height, with canopy breadth or primary branches where applicable','African nightshade; amaranth; Ethiopian kales; jute mallow; spider plant','Ten sampled plants, except some Season 1 amaranth beds with one to nine','Actual sample counts retained'],
        ['Seeds per sampled organ','Crotalaria; Ethiopian kales; pumpkin','Ten pods for Crotalaria; ten siliques for Ethiopian kales; three fruits for pumpkin','Organ types retained separately'],
        ['Fruit dimensions and maturity mass','Pumpkin','Three sampled fruits','Same sampled fruits as the fruit-level seed counts'],
        ['Seed dimensions','Pumpkin','One reported pair per sampled fruit in Season 1; ten seeds within each of three fruits in later seasons','Within-fruit seed variation available in Seasons 2 and 3'],
        ['Seed colour, 1,000-seed mass and applicable seed-size class','All crops; seed-size class for African nightshade','One recorded colour response and one mass per bed; one applicable size class','Laboratory preparation and weighing procedures described separately']]
    text='''# 2 Materials and methods
## 2.1 Study locations and seasonal calendar
The characterization study evaluated traditional leafy vegetables at Emmaloba in Luanda Sub-county and Essunza in Emuhaya Sub-county, Vihiga County, Kenya, over three evaluation seasons. Both locations were included in every season. Each combination of a location and a season is termed a site–season setting, giving six settings.
The locations were deliberately selected. Comparisons therefore describe the entries evaluated at these two locations rather than a random sample of growing environments throughout Vihiga County. Table 1 presents the recorded nursery sowing dates, including entries sown on different dates within the same setting. These dates provide the starting point for germination and developmental timing.
[Team completion: provide the site-selection rationale, relevant site characteristics, confirmed season names and the fieldwork calendar, including transplanting dates. Distinguish measured site information from general descriptions of the area.]
@TABLE1
## 2.2 Planting material and entry identification
The collection comprised 39 entries in eight crop groups: African nightshade, amaranth, cowpea, Crotalaria, Ethiopian kales, jute mallow, pumpkin and spider plant. The term entry identifies the material evaluated under a particular accession code or recorded name. It accommodates the different forms of identification represented in the collection without treating every entry as a formally registered variety.
Table 2 lists all entries by crop, retaining their recorded names and accession codes where available. The same entry roster was evaluated at both locations in all three seasons.
@TABLE2
Seeds were regenerated between seasons. Consequently, comparisons across seasons concern the same named entries but do not represent repeated evaluation of one unchanged physical seed batch. Seasonal differences may reflect both growing conditions and the history of the planting material.
[Team completion: provide acquisition sources, collection or accession history, the basis for selecting the entries, regeneration procedures and dates, and seed storage and handling before sowing. Identify any available seed-batch records.]
## 2.3 Experimental design and crop management
A randomized complete block design was used within each location and season. Each experimental site contained three complete spatial blocks, with one bed for every entry in each block. The 39 entries therefore occupied 117 beds per setting, 234 beds per season and 702 beds across the study. Table 3 gives the distribution of entries, nursery batches and field beds by crop.
@TABLE3
Entries were allocated to beds within blocks, and their positions were randomized again in each season. The bed was the field experimental unit. Vegetative, flowering, reproductive, seed and post-harvest assessments for the same entry, location and block within a season referred to that seasonal bed. Repeated block labels across seasons do not identify one physical bed followed throughout the study.
Plants and organs sampled within a bed were subsamples of that experimental unit. They increased the detail available for characterizing a bed but did not constitute additional independent field replicates. Figure 1 shows the relationship between nursery batches, field blocks, beds and sampled plants or organs.
@FIGURE1
[Team completion: describe the randomization procedure, block arrangement, bed dimensions, plant spacing, numbers of plants established per bed, transplanting procedures, and relevant border arrangements. Specify crop management, including irrigation, fertility management, weeding, pest management and any departures from the intended common practices.]
## 2.4 Nursery establishment and germination assessment
One nursery batch was recorded for each entry at each location in each season. Each batch supplied seedlings to the three field beds for that entry and setting. The nursery design therefore comprised 78 batches per season and 234 batches overall. The three field blocks were not independent replicates of the nursery germination assessment.
The sowing date, number of seeds sown, first-germination day and last-germination day were recorded for each batch. Daily observations contained cumulative germination counts from Day 1 after sowing through the recorded last-germination day. The number of seeds sown was retained separately for every batch.
The analytical observation window was the period represented by these daily counts. Germination percentages and timing summaries refer to germination recorded within that window. The series does not provide an additional standardized period of observation after the last recorded germination event.
[Team completion: describe tray format, substrate, sowing depth and arrangement, watering and nursery conditions, any seed pretreatments, the criterion used to count germination, and the counting procedure.]
## 2.5 Field characterization and sampling
Field characterization combined categorical descriptors, developmental dates, quantitative measurements and organ or seed counts. Measurements were retained at the level at which they were recorded: bed, sampled plant, sampled organ or seed within a sampled fruit. Table 4 summarizes the sampling structure and the principal seasonal differences.
Crop-specific descriptors and measurement instructions defined the relevant organs, categories and developmental stages. Seasonal changes in sampling and response options were retained when preparing comparisons.
[Team completion: describe how plants and organs were selected within beds, whether sampled plants were tagged or changed between assessments, measurement positions, equipment and precision, observer training and scoring procedures, and measurement stages not specified below.]
@TABLE4
### 2.5.1 Vegetative descriptors and leaf dimensions
Vegetative characterization recorded the applicable plant, stem and leaf descriptors for each crop. These included growth habit, branching class, stem characteristics, leaf colour and form, and crop-specific characters such as spines, tendrils or lodging.
Paired length and breadth measurements were recorded on sampled leaves, leaflets or leaf blades. Cowpea and spider plant measurements referred to leaflets, while African nightshade measurements referred to leaf blades. Amaranth measurements specified the sixth or eighth leaf. Jute mallow leaf dimensions were assessed at 50% flowering.
Ten valid paired organ measurements contributed to each bed’s leaf-dimension summaries. The same paired observations were used to calculate length-to-breadth ratios.
### 2.5.2 Flowering and inflorescence characteristics
First-flowering dates were recorded at bed level for all crops. For pumpkin, first flowering referred to the first female flower. Dates at 50% flowering were recorded for all other crops in all three seasons and for pumpkin in Seasons 2 and 3.
Flower colour and other applicable flowering or inflorescence descriptors were recorded using the crop-specific categories. These included inflorescence stalk colour and branching habit, time of flowering and the recorded pumpkin sex-type category.
Inflorescence stalk length was recorded for amaranth and Ethiopian kales. Season 1 provided a direct bed-level value. Seasons 2 and 3 provided individual measurements from ten sampled stalks per bed. The direct values and later sample means were identified separately, and within-bed stalk variation was summarized only for the seasons with individual stalk measurements.
### 2.5.3 Fruiting, maturity, harvest and reproductive measurements
The date at 50% fruiting was defined as the date when half the plants had fruits, pods or siliques. Colour-change maturity was defined by a change in the colour of these organs in more than half the plants. These events were recorded separately.
First and last harvest dates were recorded for African nightshade. Pumpkin first harvest referred to harvesting at the commercial stage. Commercial harvest and colour-change maturity were treated as distinct events.
Reproductive measurements included the applicable fruit, pod or silique dimensions, fruit mass, counts of fruits or pods per sampled plant, and cowpea pods per sampled peduncle. The sample used for one measurement was not assumed to be the same sample used for another unless the records established that relationship.
Spider plant had two separately recorded reproductive-length series. The general Fruit/Silique series covered all three seasons, while the dedicated pod series began in Season 2. They were summarized separately, with their respective sample counts.
Pumpkin main vine length and lateral counts were direct bed-level records in Season 1. In Seasons 2 and 3, these measurements were recorded on three sampled plants per bed.
### 2.5.4 Plant architecture and seed-bearing organs
Plant height was recorded for African nightshade, amaranth, Ethiopian kales, jute mallow and spider plant. Canopy breadth was recorded for African nightshade, Ethiopian kales and jute mallow, and primary branches were counted for African nightshade.
The amaranth height descriptor referred to mature plants, as did the African nightshade height and breadth descriptors. Jute mallow height and canopy breadth referred to 50% flowering. These developmental definitions were retained independently of the questionnaire section used to store the measurements.
Seeds were counted in sampled Crotalaria pods, Ethiopian kale siliques and pumpkin fruits. Pumpkin fruit length, breadth and maturity mass were recorded on the same sampled fruits used for the fruit-level seed counts. Three fruits contributed to each pumpkin bed.
Pumpkin seed dimensions had different sampling depths between seasons. Season 1 provided one reported length-and-breadth pair per sampled fruit. Seasons 2 and 3 provided measurements of ten seeds within each of the three sampled fruits per bed. The later seed measurements therefore retained both fruit and bed identities.
Applicable seed and fruit descriptors included amaranth seed shattering, cowpea seed shape and eye colour, and pumpkin fruit rib and flesh characteristics.
### 2.5.5 Post-harvest seed characteristics
Seed colour and the mass of 1,000 seeds were recorded for every field bed. African nightshade also had a scored seed-size class. The size classes were retained as categories rather than treated as individual seed-dimension measurements.
Colour responses retained their complete recorded selections. For Ethiopian kales and pumpkin, the colour descriptor referred to primary seed-coat colour.
[Team completion: describe seed extraction, cleaning and drying; preparation of the 1,000-seed mass measurement; weighing equipment and precision; any repeated weighings; and seed moisture, storage duration and storage conditions before weighing, where recorded.]
## 2.6 Data checking and preparation
Records were checked against the seasonal questionnaires, including crop applicability, response options, measurement units, repeat structure and calculations. Nursery batches were distinguished from field beds, and sampled plants, organs and seeds were linked to their appropriate parent units.
Twelve additional copies of nursery records in Season 2 represented duplicate submissions of six batches. Each verified batch was represented once in the analysis. One confirmed erroneous extra leaf measurement was excluded, and bed summaries were recalculated from the valid measurements rather than relying on previously stored means.
Confirmed field units were used throughout. Pod breadth and pumpkin seed dimensions were expressed in centimetres, and African nightshade primary branching was expressed as a count. Original records and the basis of documented corrections or exclusions were retained for traceability.
Missing observations, measurements not collected for a crop or season, true zero values and literal descriptor responses were distinguished. Unusual recorded values were not removed solely because they were extreme. Qualifications affecting interpretation were retained beside the relevant results.
First-germination timing for the daily-series analyses was derived from the first positive increase in the cumulative counts. The separately entered first-germination value was preserved where it differed. This retained the original information without altering the daily count sequence.
Four Season 1 cowpea nursery records carried an earlier electronic questionnaire identifier whose exact original definition could not be verified. Their recorded counts and dates were retained, with this provenance limitation documented.
## 2.7 Statistical summaries and comparisons
Analyses were conducted in R 4.6.1. Nursery batches and field beds were analysed at their respective observational levels. Field comparisons were descriptive; the focused nursery comparisons used the models described below.
### 2.7.1 Nursery germination extent and timing
Final recorded germination percentage was calculated as the last cumulative number germinated divided by the number of seeds sown, multiplied by 100. Daily increments were obtained from successive cumulative counts.
The first and last days with positive increments identified the first and last recorded germination events. Mean recorded germination time was calculated by weighting each count day by the number of newly recorded germinants and dividing by the final number germinated. It describes the germinants observed within the recorded window.
Timing thresholds used the denominator identified in each display. A threshold based on seeds sown describes when that proportion of the starting seeds had germinated. A threshold based on the final recorded germinants describes when that proportion of the observed germination had accumulated.
Threshold times were reported as crossing intervals between the preceding count day and the first day meeting the threshold. For example, “after Day 3 through Day 4” means that the threshold had not been reached on Day 3 and had been reached by Day 4. No crossing time was assigned when the threshold was not reached within the recorded window.
Daily curves ended at each batch’s recorded boundary. Across-entry summaries gave each contributing batch one observation; their medians and interquartile ranges described the observed batch percentages.
### 2.7.2 Nursery comparisons among entries
Entry comparisons were fitted separately within crops using one record per nursery batch. A quasi-binomial model with a logit link represented the final recorded germinated count and the remaining number of seeds without recorded germination. The model included entry and a six-level site–season factor, allowing comparisons among entries after adjustment for the observed settings.
An overall entry effect was assessed by an F test comparing the model containing site–season alone with the model also containing entry. A crop required at least two entries and at least ten residual batch-level degrees of freedom in the full design. African nightshade and Ethiopian kales were reported descriptively because they did not meet these criteria.
Models were retained only when they converged without warnings or boundary fits, had full rank, and produced finite positive dispersion and a finite test probability. Overall test probabilities were adjusted by the Holm method across the six eligible crops.
For pairwise comparisons, each entry’s predicted germination probability was averaged with equal weight across the six settings. Differences were expressed in percentage points as the first entry minus the second. Standard errors were calculated by the delta method using the fitted coefficient covariance. Approximate simultaneous 95% confidence limits used Student’s t critical values and a Bonferroni adjustment across the entry pairs within each crop.
Sensitivity analyses repeated the entry tests using unweighted linear models of batch germination fractions and refitted the quasi-binomial models after omitting each site–season in turn. Holm adjustment was applied separately within each sensitivity analysis. Changes in the result at the adjusted 0.05 threshold, or an unavailable sensitivity result, were identified.
With one batch per entry and setting, entry-by-setting variation could not be separated from variation among batches. The fitted comparisons therefore describe average entry differences across the observed settings and recorded germination windows.
### 2.7.3 Field summaries and developmental intervals
Quantitative subsamples were first summarized within their field bed. Ratios of paired dimensions were calculated for each paired observation before averaging. Consequently, the mean of individual length-to-breadth ratios was distinguished from the ratio of mean length to mean breadth.
For later-season pumpkin seed dimensions, individual seeds were summarized within each fruit before the three fruits received equal weight in the bed mean. Season 1 used the reported fruit-level dimension pairs. Seeds per kilogram of pumpkin fruit were calculated from each sampled fruit’s seed count and its own mass in kilograms before bed-level summarization.
A setting median summarized the contributing bed values for an entry at one site in one season. The accompanying minimum and maximum described the observed range among those beds. Pooled entry summaries used the individual bed values over the stated period. Summaries across setting medians were identified separately.
Interquartile ranges described the distance between the 25th and 75th percentiles at the stated sampling level. Quartiles used R’s default linear interpolation method. Within-bed variation, variation among sampled fruits and variation among individual seeds within fruits were retained as distinct quantities.
Days after sowing were calculated from the sowing date of the linked nursery batch. Developmental intervals were calculated by subtracting the two event dates on the same bed before summarizing across beds. This preserved paired event histories rather than estimating an interval by subtracting separately summarized dates.
Estimated seeds per gram were calculated for each bed as 1,000 divided by its recorded 1,000-seed mass in grams. Medians of these bed-level estimates were then reported.
### 2.7.4 Descriptor frequencies and agreement
Descriptor frequencies used the number of beds with an applicable recorded response as the denominator. Named categories were preserved, including compound names that represented one response option.
For multiple-selection descriptors, the complete set selected on a bed was retained. Agreement required identical complete responses. It was evaluated among beds of the same entry within a setting, among beds of the same entry across settings, and among different entries across settings. Settings and eligible entry pairs received equal weight within their respective comparisons.
Comparisons were separated where the available response choices changed between seasons. A category unavailable in one season was not treated as an observed absence in that season.
### 2.7.5 Site differences, observed variation and sensitivity
Descriptive site differences subtracted the Essunza value from the Emmaloba value for the same entry and season. Nursery contrasts compared batch percentages; field contrasts compared site medians of the bed values. Positive values indicated a higher measurement at Emmaloba. For developmental dates expressed as days after sowing, negative values indicated earlier development at Emmaloba.
A reversal in site ordering required at least one positive and one negative seasonal difference. A zero difference alone did not constitute a reversal.
Leaf variation was partitioned using squared deviations around each entry mean. The partition separated variation among organs within beds, among beds within settings, and among settings within entries. Contributions were pooled across entries within each crop and trait and expressed as percentages of the total observed within-entry variation. These percentages describe the recorded variation and do not estimate heritability.
The observed first-flowering range was the latest minus the earliest of an entry’s six setting medians. Sensitivity was examined by omitting each setting in turn and identifying the smallest range among the six resulting five-setting comparisons. All settings remained in the principal results.
Additional record-specific comparisons examined how unusual recorded values affected particular summaries. These comparisons retained the original observations in the principal results and identified the observations omitted from each diagnostic calculation.
Observed ranges and interquartile ranges describe the spread of recorded measurements. Confidence limits from the nursery models describe uncertainty in estimated entry differences.
## 2.8 Organization and interpretation of the catalogue
The Results begin with the coverage of the characterization observations, followed by eight crop chapters. Each crop chapter follows the material from nursery germination through its applicable vegetative, flowering, reproductive, seed and post-harvest characteristics. Entries are compared within these thematic sections across both locations and all three seasons. Collection-wide comparisons follow the crop chapters.
To compare entries for a characteristic, use the corresponding crop section and read the setting columns in season order, with Emmaloba followed by Essunza within each season. Retain the measurement basis when comparing values, particularly where Season 1 used direct records and later seasons used repeated samples.
Descriptor matrices show the three bed responses within each setting in block order. Split colour swatches represent options selected together on one bed. Shared responses are reported with their bed denominators. Quantitative displays identify whether points represent sampled organs, bed means, setting medians or differences between sites.
The written catalogue contains the comparative findings and the sampling information needed to interpret them. The searchable HTML companion provides access to named entries, detailed daily records and supporting observations. The comparisons provide a characterization reference for identification, conservation and future evaluation under the conditions studied.
# 3 Results
## 3.1 Coverage of the characterization observations
All 39 entries were represented at both locations in all three seasons. Each entry contributed six nursery batches and 18 seasonal field beds, giving 234 nursery batches and 702 field beds overall.
Vegetative, inflorescence, seed and post-harvest assessments were available for all 702 beds. Reproductive assessments in the Fruit stage covered 468 beds belonging to the 26 entries in the seven non-amaranth crops. The entry register and distribution of experimental units are presented in Tables 2 and 3.
### 3.1.1 Nursery germination records
The 234 nursery batches contributed 1,706 daily cumulative counts. Recorded series extended from Day 1 after sowing through the last recorded germination day, with series lengths ranging from three to 13 days.
All batches had observations through Day 3. The number with recorded observations declined to 173 on Day 6, 73 on Day 9 and two on Day 13 as the individual series ended. This changing support reflects the different recorded windows. The crop chapters retain each batch’s window in the daily germination displays and timing tables.
### 3.1.2 Vegetative descriptors and leaf measurements
All 702 beds contributed ten valid paired leaf, leaflet or leaf-blade measurements, giving 7,020 paired observations. All 2,214 applicable bed-level vegetative descriptor responses were represented.
Table 5 gives the sampled organ, bed count, number of paired measurements and descriptor-response coverage for each crop. The quantitative comparisons therefore retain both the 18-bed representation of every entry and the variation among organs sampled within each bed.
@TABLE5
### 3.1.3 Flowering and reproductive event records
First-flowering dates were available for all 702 beds. Dates at 50% flowering and paired first-to-50% flowering intervals were available for 672 beds. The remaining 30 beds were the Season 1 pumpkin beds, for which the 50% flowering date was not collected. Table 6 presents this coverage by crop.
@TABLE6
Inflorescence stalk measurements comprised 84 direct bed-level records in Season 1 and 1,680 individual stalk measurements from 168 beds in Seasons 2 and 3. These observations covered amaranth and Ethiopian kales.
Dates at 50% fruiting and colour-change maturity were available for all 468 beds assessed in the Fruit stage. First-harvest dates covered the 36 African nightshade beds and 90 pumpkin beds, while last-harvest dates covered the 36 African nightshade beds. Table 7 identifies the event and paired-interval coverage.
@TABLE7
### 3.1.4 Plant architecture and seed-related measurements
Plant architecture records included 4,592 sampled plants across 468 beds of African nightshade, amaranth, Ethiopian kales, jute mallow and spider plant. The number of sampled plants was smaller in some Season 1 amaranth beds; the corresponding measurements retained their actual sample counts.
Seed counts were available from 720 Crotalaria pods, 180 Ethiopian kale siliques and 270 pumpkin fruits. The pumpkin fruits also supplied fruit dimensions and maturity mass.
Pumpkin seed-dimension records comprised 90 direct fruit-level pairs in Season 1 and 1,800 individual seeds measured within 180 sampled fruits in Seasons 2 and 3. The direct pairs and individual-seed measurements provide different levels of information and are presented with their seasonal sampling basis.
Table 8 summarizes the plant, seed-bearing organ and pumpkin seed-dimension observations, together with the 828 applicable descriptor responses recorded in the Seed stage.
@TABLE8
### 3.1.5 Post-harvest observations
All 702 field beds contributed a recorded 1,000-seed mass and a seed-colour response. Seed-size classes were also available for all 36 African nightshade beds.
These records provide post-harvest comparisons for every entry across the six settings. Seed moisture at weighing and storage conditions were not recorded in the analytical dataset; their influence on the observed mass differences cannot be separated using these records alone.'''
    # Build approved prose and place every exhibit immediately after its callout.
    for line in text.splitlines():
        if not line:continue
        if line.startswith('@TABLE'):
            n=int(line[6:])
            if n==1:
                caption(1,'Recorded nursery sowing dates by site, season and entry group',
                        'Each entry contributed one nursery batch in each site and season. “Remaining entries” identifies all entries in Table 2 except those named on the other date rows for the same site and season. These are recorded nursery sowing dates, not field transplanting dates.')
                table(['Season','Site','Nursery sowing date','Number of entries','Entries represented'],calendar,[.58,.79,1.24,.76,3.46])
            elif n==2:
                caption(2,'Entry register for the Vihiga characterization collection',
                        'All entries were evaluated at both sites in all three seasons. Recorded names and accession codes are retained.')
                authored.append(deepcopy(old_tables[2]))
            elif n==3:
                caption(3,'Distribution of entries, nursery batches and field beds across the six site–season settings',
                        'Each entry contributed one nursery batch and three field beds per setting. Every field bed contributed Vegetative, Inflorescence, Seed and Post-harvest assessments. The Fruit stage did not apply to amaranth.')
                table(['Crop','Entries','Nursery batches','Field beds','Beds with Fruit-stage assessments'],allocation,[2.15,.7,1.1,.95,1.93])
            elif n==4:
                caption(None,'Sampling structure for quantitative and post-harvest characterization',
                        'Sampling counts identify recorded observations. They do not establish how plants or organs were selected within beds. Plants and organs are subsamples; the field bed remains the experimental unit. Some sampled units contributed more than one measurement.')
                table(['Measurement','Crops','Sampling recorded per bed','Seasonal distinction'],sampling,[1.53,1.27,2.25,1.78])
            elif n==5:
                caption(4,'Vegetative sampling and recorded descriptor responses by crop',
                        'Each entry contributed 18 beds across the six settings. Counts of descriptor responses refer to complete bed-level answers, including complete multiple-selection responses.')
                rows=original_tables[by_label['Table 4']]
                body=rows[1:]+[['All crops','Crop-specific organs','39','702','7020','Varies by crop','2214']]
                table(['Crop','Sampled organ','Entries','Beds','Paired organ measurements','Descriptors per bed','Recorded descriptor responses'],body,[1.3,1.04,.5,.55,1.0,.83,1.61])
            elif n==6:
                caption(5,'Availability of flowering dates and paired intervals by crop',
                        'Counts are field beds. Pumpkin first flowering refers to the first female flower. Its 50% flowering date was not collected in Season 1; all 672 beds with that event also had first-flowering dates.')
                rows=original_tables[by_label['Table 5']]
                table(['Crop','Entries','Beds','Beds with first-flowering dates','Beds with 50% flowering dates','Beds with paired intervals'],rows[1:],[1.6,.55,.55,1.35,1.4,1.38])
            elif n==7:
                caption(6,'Availability of reproductive event dates and paired intervals by crop',
                        'Counts are field beds. “Not collected for this crop” identifies an event not included in that crop’s assessment. The pumpkin 50% flowering-to-fruiting interval uses the 60 beds from Seasons 2 and 3.')
                rows=original_tables[by_label['Table 6']]
                body=[[v.replace('Not asked','Not collected for this crop') for v in r] for r in rows[1:]]
                table(['Crop','Entries','Beds with 50% fruiting dates','Beds with colour-change maturity dates','Beds with first-harvest dates','Beds with last-harvest dates','Beds with paired 50% flowering-to-fruiting intervals'],body,[1.12,.58,.92,1.15,1.0,1.0,1.06])
            elif n==8:
                caption(7,'Recorded plant and seed-related observations by measurement and crop',
                        'Some beds and sampled fruits contributed to more than one measurement; counts across rows are not additional independent samples. Plant architecture includes crop-specific height, breadth or primary-branch measurements. Direct Season 1 seed-dimension pairs are distinct from later individual-seed measurements.')
                rows=[['Plant architecture','African nightshade; amaranth; Ethiopian kales; jute mallow; spider plant','468','4,592 plants'],
                      ['Seeds per sampled pod','Crotalaria','72','720 pods'],['Seeds per sampled silique','Ethiopian kales','18','180 siliques'],
                      ['Seeds per sampled fruit','Pumpkin','90','270 fruits'],['Fruit dimensions and maturity mass','Pumpkin','90','270 fruits'],
                      ['Seed length and breadth, Season 1','Pumpkin','30','90 direct fruit-level pairs'],
                      ['Seed length and breadth, Seasons 2 and 3','Pumpkin','60','1,800 seeds in 180 fruits'],
                      ['Bed-level descriptors','Amaranth; cowpea; pumpkin','396','828 recorded responses']]
                table(['Measurement','Crop','Beds','Recorded plants, organs or seeds'],rows,[2.0,2.04,.45,2.34])
        elif line=='@FIGURE1':
            authored.extend([deepcopy(image_nodes['Figure 1']),deepcopy(caps['Figure 1'])])
        elif line.startswith('#'):
            level=len(line)-len(line.lstrip('#'));para(line[level+1:],f'Heading {level}')
        else:
            p=para(line)
            if line.startswith('[Team completion: describe the randomization'):attach_comment(p,13)
            elif line.startswith('[Team completion: provide acquisition'):attach_comment(p,19)
            elif line.startswith('[Team completion: describe tray'):attach_comment(p,20)
            elif line.startswith('Threshold times were reported'):attach_comment(p,27)
    pivot=original[end]
    for el in authored:pivot.addprevious(el)
    for el in removed:el.getparent().remove(el)

    # Carry the approved displaced findings to their named synthesis destinations.
    target=next(p._p for p in doc.paragraphs if p.style.name=='Heading 3' and p.text.startswith('3.10.1 Nursery extent and timing'))
    p=doc.add_paragraph('Across all 234 nursery batches, the median final recorded germination was 83.4% of seeds sown, with a range of 10.0% to 100.0%. All sown seeds had recorded germination in 21 batches. These percentages refer to each batch’s recorded observation window.')
    target.addnext(p._p)
    target=next(p._p for p in doc.paragraphs if p.style.name=='Heading 3' and p.text.startswith('3.10.4 Leaf variation'))
    heading=doc.add_paragraph('3.10.4 Paired flowering intervals across entries and settings',style='Heading 3')
    heading.paragraph_format.page_break_before=False
    target.addprevious(heading._p)
    p=doc.add_paragraph('Across the 224 entry-by-setting comparisons with both flowering dates, the median same-bed interval differed from subtracting the two event medians in 62 comparisons. The paired intervals preserve the developmental histories of the same beds.')
    target.addprevious(p._p)
    section_count=0;sub_count=0;in_synthesis=False
    for p in doc.paragraphs:
        if p.style.name=='Heading 2':in_synthesis=p.text.startswith('3.10 ')
        elif p.style.name=='Heading 1':in_synthesis=False
        elif in_synthesis and p.style.name=='Heading 3':
            section_count+=1;sub_count=0
            for t in p._p.xpath('.//w:t'):
                if t.text and re.match(r'^3\.10\.\d+ ',t.text):t.text=re.sub(r'^3\.10\.\d+',f'3.10.{section_count}',t.text,count=1)
        elif in_synthesis and p.style.name=='Heading 4':
            sub_count+=1
            for t in p._p.xpath('.//w:t'):
                if t.text and re.match(r'^3\.10\.\d+\.\d+ ',t.text):t.text=re.sub(r'^3\.10\.\d+\.\d+',f'3.10.{section_count}.{sub_count}',t.text,count=1)
    # Remove obsolete profile guidance while preserving hyperlinks and other runs.
    replacements={
        'The profiles then follow each entry from sowing through post-harvest.':'The thematic sections compare all entries within each crop from sowing through post-harvest.',
        'Compact profile summaries use the median of eligible setting medians.':'Compact entry summaries use the median of eligible setting medians.',
        'The crop catalogue gives equal weight to setting medians in its compact profiles.':'The crop catalogue gives equal weight to setting medians in its compact entry summaries.',
        'The crop chapters give complete entry profiles for researchers, seed stewards and field teams.':'The crop chapters compare all entries by developmental stage for researchers, seed stewards and field teams.',
        'Section 3.1 defines the shared measurements.':'Section 2 explains the measurements and summaries; Section 3.1 reports observation coverage.',
        'A profile’s bed range':'A reported bed range',
        'The written report gives the principal comparisons and all 39 profiles.':'The written report gives the principal comparisons for all 39 entries.',
        'Section 3.10.4 keeps this setting':'Section 3.10.5 keeps this setting',
    }
    for p in doc.paragraphs:
        # Match across runs without discarding comments, fields or hyperlinks.
        for old,new in replacements.items():
            nodes=p._p.xpath('.//w:t')
            full=''.join(t.text or '' for t in nodes)
            pos=full.find(old)
            if pos<0:continue
            cursor=0;inserted=False
            for node in nodes:
                val=node.text or '';end=cursor+len(val)
                left=max(pos,cursor);right=min(pos+len(old),end)
                if left<right:
                    node.text=val[:left-cursor]+('' if inserted else new)+val[right-cursor:]
                    inserted=True
                cursor=end
    # Remove Office-added PNG fallbacks without touching the native SVGs.
    svg_ns='http://schemas.microsoft.com/office/drawing/2016/SVG/main'
    for blip in doc.element.xpath('.//a:blip'):
        svgs=blip.findall('.//{'+svg_ns+'}svgBlip')
        if svgs:
            assert len(svgs)==1
            blip.set(qn('r:embed'),svgs[0].get(qn('r:embed')))
            for x in list(blip):
                if x.tag==qn('a:extLst'):blip.remove(x)
    referenced=set(doc.element.xpath('//@r:embed|//@r:id|//@r:link'))
    for rid,rel in list(doc.part.rels.items()):
        if rel.reltype.endswith('/image') and rid not in referenced:doc.part.drop_rel(rid)

    refresh_navigation(doc,{})
    current=caption_anchors(doc)
    old_to_new={v:current[b] for b,v in labels.items()}
    # Repair literal references in retained source prose, outside field results.
    for p in doc.paragraphs:
        if p._p in authored or p.style.name in ('Caption','Exhibit index') or p.style.name.startswith('toc '):continue
        depth=0
        for el in p._p:
            if el.tag!=qn('w:r'):continue
            chars=el.xpath('./w:fldChar/@w:fldCharType')
            if 'begin' in chars:depth+=1
            if not depth and not chars and not el.xpath('./w:instrText'):
                for t in el.xpath('./w:t'):t.text=re.sub(r'\bTable \d+\b',lambda m:old_to_new.get(m[0],m[0]),t.text or '')
            if 'end' in chars:depth-=1
    # Rebuild three-level Contents from the final heading order.
    stack=[]
    for p in doc.paragraphs:
        for x in list(p._p.iter()):
            if x.tag==qn('w:fldChar'):
                typ=x.get(qn('w:fldCharType'))
                if typ=='begin':stack.append({'code':'','nodes':[x]})
                elif typ=='separate' and stack:stack[-1]['nodes'].append(x)
                elif typ=='end':
                    f=stack.pop();f['nodes'].append(x)
                    if f['code'].strip().startswith('TOC '):
                        for node in f['nodes']:node.getparent().remove(node)
            elif x.tag==qn('w:instrText') and stack:stack[-1]['code']+=x.text or '';stack[-1]['nodes'].append(x)
    for p in list(doc.paragraphs):
        if p.style.name.startswith('toc '):p._p.getparent().remove(p._p)
    last=next(p._p for p in doc.paragraphs if p.style.name=='Front Matter' and p.text=='Contents')
    for p in list(doc.paragraphs):
        if p.style.name not in ('Heading 1','Heading 2','Heading 3'):continue
        b=f'methodsContents{anchor_id}';st=OxmlElement('w:bookmarkStart');st.set(qn('w:id'),str(anchor_id));st.set(qn('w:name'),b)
        en=OxmlElement('w:bookmarkEnd');en.set(qn('w:id'),str(anchor_id));anchor_id+=1;p._p.insert(1,st);p._p.append(en)
        tp=doc.add_paragraph(style=f'toc {p.style.name[-1]}');link=OxmlElement('w:hyperlink');link.set(qn('w:anchor'),b)
        tp.paragraph_format.tab_stops.clear_all();tp.paragraph_format.tab_stops.add_tab_stop(Inches(6.75),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)
        tp.paragraph_format.keep_together=True;run=tp.add_run(p.text);link.append(run._r);tp._p.append(link);tp.add_run('\t');field(tp,f'PAGEREF {b} \\h','')
        last.addnext(tp._p);last=tp._p

    # Let text and tables flow naturally. Keep table captions and headers attached,
    # but permit row-boundary page breaks instead of forcing entire tables over.
    for p in doc.paragraphs:
        if p.style.name=='Heading 1' and p.text!='1 Introduction':p.paragraph_format.page_break_before=False
        if p.style.name=='Caption' and p.text.startswith('Table '):p.paragraph_format.keep_with_next=True;p.paragraph_format.keep_together=True
        if p.style.name=='Normal' and len(visible(p._p))>200 and not p._p.xpath('.//w:drawing'):
            p.paragraph_format.keep_with_next=False;p.paragraph_format.keep_together=False
    # Remove empty main-text spacer paragraphs, preserving cover composition and
    # every paragraph with a field, anchor, image, comment or section boundary.
    main_text=False
    for p in list(doc.paragraphs):
        if p.style.name=='Heading 1' and p.text=='1 Introduction':main_text=True
        if p.style.name=='Front Matter' and p.text=='List of figures':main_text=False
        if main_text and not visible(p._p).strip() and not p._p.xpath('.//w:drawing|.//w:pict|.//w:fldChar|.//w:fldSimple|.//w:commentReference|.//w:commentRangeStart|.//w:commentRangeEnd|.//w:bookmarkStart|.//w:bookmarkEnd|.//w:sectPr|.//w:br'):
            p._p.getparent().remove(p._p)
    for t in doc.tables:
        for i,row in enumerate(t.rows):
            trpr=row._tr.get_or_add_trPr()
            if i==0 and trpr.find(qn('w:tblHeader')) is None:trpr.append(OxmlElement('w:tblHeader'))
            if trpr.find(qn('w:cantSplit')) is None:trpr.append(OxmlElement('w:cantSplit'))
            for cell in row.cells:
                for p in cell.paragraphs:p.paragraph_format.keep_with_next=i==0;p.paragraph_format.page_break_before=False
    destination.mkdir(parents=True)
    output=destination/'vihiga-tlv-catalogue-revised.docx';doc.save(output)
    saved=Document(output);saved_labels=caption_anchors(saved)
    assert len(saved.tables)==388 and len(saved_labels)==504
    saved_prose=[visible(p._p) for p in saved.paragraphs]
    for text in expected_prose:assert text in saved_prose,text
    synthesis_start=next(i for i,p in enumerate(saved.paragraphs) if p.style.name=='Heading 2' and p.text.startswith('3.10 '))
    synthesis_end=next(i for i,p in enumerate(saved.paragraphs) if i>synthesis_start and p.style.name=='Heading 1')
    for prefix in ['Across all 234 nursery batches, the median final recorded germination','Across the 224 entry-by-setting comparisons with both flowering dates']:
        matches=[i for i,p in enumerate(saved.paragraphs) if p.text.startswith(prefix)]
        assert len(matches)==1 and synthesis_start<matches[0]<synthesis_end,prefix
    synth_headings=[p.text.split()[0] for p in saved.paragraphs[synthesis_start:synthesis_end] if p.style.name=='Heading 3']
    assert synth_headings==[f'3.10.{i}' for i in range(1,len(synth_headings)+1)]
    assert [(c.comment_id,c.author,c.initials,c.text) for c in saved.comments]==comments
    assert Counter(saved.element.xpath('.//w:commentRangeStart/@w:id|.//w:commentRangeEnd/@w:id|.//w:commentReference/@w:id'))==markers
    saved_caps={}
    saved_figures={}
    for p in saved.paragraphs:
        if p.style.name!='Caption':continue
        for b in p._p.xpath('./w:bookmarkStart/@w:name'):saved_caps[b]=p
        label=re.match(r'^Figure \d+',visible(p._p))
        if label:saved_figures[label[0]]=p
    for b,rows in original_tables.items():
        if labels[b] in {f'Table {i}' for i in [1,3,4,5,6,7]}:continue
        cap=saved_caps[b]
        assert [[c.text for c in row.cells] for row in Table(cap._p.getnext(),saved._body).rows]==rows,labels[b]
    for label,data in image_fingerprints.items():
        p=saved_figures[label]
        # Drawing XML may only differ by fallback removal; SVG payload is checked
        # separately against the original native relationship below.
        assert p._p.getprevious().xpath('.//w:drawing'),label
    ns={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','svg':svg_ns}
    def native_images(d):
        out=[]
        for p in d.paragraphs:
            if p.style.name=='Caption' and p.text.startswith('Figure '):
                node=p._p.getprevious();bs=node.xpath('.//a:blip')
                assert len(bs)==1
                b=bs[0];s=b.findall('.//{'+svg_ns+'}svgBlip');rid=(s[0] if s else b).get(qn('r:embed'))
                out.append(sha256(d.part.related_parts[rid].blob).hexdigest())
        return out
    assert native_images(saved)==native_images(Document(BytesIO(source_bytes)))
    assert sha256(read_report(source)).hexdigest()==source_sha
    (destination/'methods-verification.json').write_text(json.dumps({'source_sha256':source_sha,'output_sha256':sha256(output.read_bytes()).hexdigest(),
        'approved_prose_paragraphs':expected_prose,'tables':len(saved.tables),'captions':len(saved_labels),'figures':116,'comments':len(comments),
        'unchanged_table_matrices':len(original_tables)-6,'new_sampling_rows':len(sampling)},ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Methods revision saved: {output}; 116 native figures, 388 tables, 17 comments; source unchanged.')


def revise_nightshade_nursery(source, destination):
    """Integrate the accepted C66 text and single nursery comparison table.

    Work from the owner's saved Word. Only document XML changes; figures,
    current comments, styles and every other package part stay intact.
    """
    from zipfile import ZipFile
    from lxml import etree
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT

    assert destination.resolve().is_relative_to(OUT.resolve())
    assert not destination.exists(), 'Use an unoccupied nursery build destination.'
    payload=source.read_bytes();source_sha=sha256(payload).hexdigest()
    doc=Document(BytesIO(payload));body=doc.element.body;original=list(body)
    labels=caption_anchors(doc);by_label={v:k for k,v in labels.items()}
    caps={}
    for p in doc.paragraphs:
        if p.style.name=='Caption':
            for b in p._p.xpath('./w:bookmarkStart/@w:name'):
                if b in labels:caps[labels[b]]=p._p
    assert len(doc.tables)==388 and len(labels)==504, 'Inspect a changed source before integration.'
    assert doc.styles['Normal'].font.name=='Abadi'
    start=next(i for i,x in enumerate(original) if x.tag==qn('w:p') and Paragraph(x,doc._body).style.name=='Heading 2' and Paragraph(x,doc._body).text=='3.2 African nightshade')
    stop=next(i for i,x in enumerate(original) if i>start and x.tag==qn('w:p') and Paragraph(x,doc._body).style.name=='Heading 3' and Paragraph(x,doc._body).text.startswith('3.2.2 '))
    removed=original[start+1:stop]
    assert not any(x.xpath('.//w:commentRangeStart|.//w:commentRangeEnd|.//w:commentReference') for x in removed)
    assert all(caps[f'Table {i}'] in removed for i in range(9,17))
    saved_tables=[deepcopy(t._tbl) for t in doc.tables]
    saved_table_xml=[etree.tostring(t._tbl) for t in doc.tables]
    note_template=deepcopy(doc.tables[2].rows[-1]._tr)
    new_elements=[];prose=[]
    normal_template=original[start+2]

    def rich(p,text):
        for part in re.split(r'((?:Table 10|Table 9|Figure 2|Figure 3)\b|Solanum scabrum|S\. scabrum)',text):
            if part in ('Table 9','Table 10','Figure 2','Figure 3'):
                field(p,f'REF {by_label[part]} \\h',part)
            elif part:
                r=p.add_run(part);r.font.name='Abadi'
                if part in ('Solanum scabrum','S. scabrum'):r.italic=True

    def para(text):
        el=deepcopy(normal_template)
        for child in list(el):
            if child.tag!=qn('w:pPr'):el.remove(child)
        p=Paragraph(el,doc._body);rich(p,text)
        p.paragraph_format.keep_with_next=False;p.paragraph_format.keep_together=False
        p.paragraph_format.page_break_before=False
        new_elements.append(el);prose.append(text)
        return p

    def caption(label,title,note=''):
        old=caps[label];el=deepcopy(old)
        for child in list(el):
            if child.tag!=qn('w:pPr'):el.remove(child)
        # Keep only number bookmarks. They retain every original public anchor.
        starts=old.xpath('./w:bookmarkStart');ends=old.xpath('./w:bookmarkEnd')
        for x in starts:el.append(deepcopy(x))
        p=Paragraph(el,doc._body);kind,number=label.split()
        p.add_run(kind+' ');field(p,f'SEQ {kind} \\* ARABIC',number)
        for x in ends:el.append(deepcopy(x))
        p.add_run('  '+title).bold=True;p.add_run('.')
        if note:p.add_run('  '+note)
        for r in p.runs:r.font.name='Abadi'
        p.paragraph_format.keep_with_next=kind=='Table'
        p.paragraph_format.keep_together=True;p.paragraph_format.page_break_before=False
        new_elements.append(el)
        return p

    def table_font(t):
        for row in t.rows:
            trpr=row._tr.get_or_add_trPr()
            if trpr.find(qn('w:cantSplit')) is None:trpr.append(OxmlElement('w:cantSplit'))
            for j,cell in enumerate(row.cells):
                for p in cell.paragraphs:
                    p.alignment=WD_ALIGN_PARAGRAPH.LEFT if j==0 else WD_ALIGN_PARAGRAPH.CENTER
                    for r in p.runs:r.font.name='Abadi';r.font.size=Pt(9.5);r.font.color.rgb=RGBColor(0,0,0)

    def note(t,texts):
        row=deepcopy(note_template);tc=row.tc_lst[0]
        tc.tcPr.find(qn('w:gridSpan')).set(qn('w:val'),str(len(t.columns)))
        tc.tcPr.find(qn('w:tcW')).set(qn('w:w'),str(sum(int(x.get(qn('w:w'))) for x in t._tbl.tblGrid)))
        for old in list(tc):
            if old.tag!=qn('w:tcPr'):tc.remove(old)
        for text in texts:
            pp=OxmlElement('w:p');tc.append(pp);p=Paragraph(pp,doc._body)
            p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(2)
            p.paragraph_format.keep_with_next=text!=texts[-1];p.paragraph_format.keep_together=True
            p.paragraph_format.line_spacing=1.0
            rr=p.add_run(text);rr.font.name='Abadi';rr.font.size=Pt(8);rr.font.color.rgb=RGBColor(0,0,0)
        t._tbl.append(row)
        for cell in t.rows[-2].cells:
            for p in cell.paragraphs:p.paragraph_format.keep_with_next=True

    para('The two African nightshade entries differed across the measured field characteristics (Table 9). The median of the six site–season medians for first flowering was 60.5 days after sowing for Broad leaves and 65.5 days for Solanum scabrum GBK 054177M1. Broad leaves had smaller corresponding leaf dimensions, measuring 9.32 × 7.08 cm compared with 10.41 × 7.45 cm, but a higher fruit count per plant, at 506.17 compared with 413.00. The corresponding mass of 1,000 seeds was 1.23 g and 1.29 g, respectively.')
    caption('Table 9','Field characteristics of African nightshade across six site–season settings')
    t9=Table(deepcopy(saved_tables[8]),doc._body);table_font(t9)
    for c in t9.rows[0].cells:
        for p in c.paragraphs:
            for r in p.runs:r.bold=True
    note(t9,['Each value is the median of setting medians. Six settings contribute unless a count appears in parentheses. Each setting median uses three beds. Crop comparison tables give setting values and observed bed ranges.'])
    new_elements.append(t9._tbl)
    heading=next(x for x in removed if x.tag==qn('w:p') and Paragraph(x,doc._body).style.name=='Heading 3')
    new_elements.append(deepcopy(heading))
    para('Broad leaves and Solanum scabrum GBK 054177M1 were each evaluated in six nursery batches, covering both sites in all three seasons. Within each setting, the entries shared the same sowing date: 19 September and 12 October 2024 at Emmaloba and Essunza, respectively, in Season 1; 3 May and 3 June 2025 in Season 2; and 10 and 18 September 2025 in Season 3.')
    para('Final germination differed between sites, and the entry with the higher percentage changed across settings (Figure 2). In Season 1, S. scabrum GBK 054177M1 exceeded Broad leaves at both sites, with the larger difference at Emmaloba: 81.2% compared with 51.6%. At Essunza, both entries approached complete germination, reaching 98.8% and 97.5%, respectively. Broad leaves had the higher percentage at both sites in Season 2, reaching 93.8% at Emmaloba and 100.0% at Essunza, compared with 88.9% and 92.6% for S. scabrum GBK 054177M1. In Season 3, Broad leaves remained higher at Emmaloba, whereas S. scabrum GBK 054177M1 was higher at Essunza. Each entry therefore had the higher final percentage in three of the six settings.')
    for number,title,explanation in [
        (2,'Final germination of African nightshade at Emmaloba and Essunza across three seasons','Each point represents one nursery batch. Connectors join the two sites for the same entry and season. Values are percentages of seeds sown that germinated within each batch’s recorded observation window.'),
        (3,'Cumulative germination of the two African nightshade entries across sites and seasons','Each panel shows one entry’s six nursery batches. Colours distinguish seasons; solid lines identify Emmaloba and dashed lines identify Essunza. Circular and diamond endpoints mark the final recorded observations at the respective sites. Lines connect daily cumulative germination percentages and end on each batch’s last recorded germination day. Both panels use the same axis scales.'),
    ]:
        if number==3:
            para('The daily trajectories show how these final percentages accumulated (Figure 3). Both entries germinated earlier and had shorter recorded germination periods at Emmaloba in Season 3 than in either preceding season. Broad leaves began germinating on Day 4 and last recorded new germination on Day 6; the corresponding days for S. scabrum GBK 054177M1 were Day 3 and Day 5. At Essunza in the same season, both entries began on Day 6, with new germination continuing through Day 9 for Broad leaves and Day 8 for S. scabrum GBK 054177M1. Earlier germination did not consistently correspond to a higher final percentage: the Season 3 Emmaloba batch of S. scabrum GBK 054177M1 germinated earliest but finished at 85.2%, below the 98.8% recorded at Essunza in Season 1.')
        image=deepcopy(caps[f'Figure {number}'].getprevious());assert image.xpath('.//w:drawing')
        new_elements.append(image);caption(f'Figure {number}',title,explanation)
    para('All 12 batches reached germination of at least half the seeds sown, but only six reached 90%: four Broad leaves batches and two S. scabrum GBK 054177M1 batches (Table 10). The longest mean germination time was 7.98 days for Broad leaves at Essunza in Season 2 and 8.92 days for S. scabrum GBK 054177M1 at Emmaloba in the same season. Their shortest means occurred at Emmaloba in Season 3, at 4.69 and 3.62 days, respectively.')
    para('Reaching half the seeds sown and reaching half the final recorded germination count describe different aspects of germination. For Broad leaves at Emmaloba in Season 1, half the final germination count had accumulated by Day 7, whereas half the seeds sown had germinated by Day 8. The batch ultimately reached only 51.6%. For S. scabrum GBK 054177M1 at Emmaloba in Season 3, the corresponding thresholds were recorded on Days 3 and 4. The two thresholds were first recorded on the same day in the other ten batches.')
    cp=caption('Table 10','Final germination and germination timing of African nightshade across sites and seasons')
    # Preserve old table anchors for existing local or external links, while
    # redirecting all in-document references to the consolidated table number.
    remapped={by_label[f'Table {n}']:by_label['Table 10'] for n in range(11,17)}
    for n in range(11,17):
        for child in caps[f'Table {n}']:
            if child.tag in (qn('w:bookmarkStart'),qn('w:bookmarkEnd')):cp._p.append(deepcopy(child))
    t=doc.add_table(rows=2,cols=7);t.autofit=False;t.alignment=WD_TABLE_ALIGNMENT.CENTER
    widths=[3600,1039,1039,1039,1039,1039,1040]
    for col,w in zip(t.columns,widths):col.width=Pt(w/20)
    for row in t.rows:
        for cell,w in zip(row.cells,widths):cell.width=Pt(w/20)
    t.cell(0,0).merge(t.cell(1,0)).text='Characteristic and entry'
    for k in range(3):
        t.cell(0,1+2*k).merge(t.cell(0,2+2*k)).text=f'Season {k+1}'
        for j,site in enumerate(['Emm','Ess']):t.cell(1,1+2*k+j).text=f'{site}\n(n = {64 if k==0 and j==0 else 81})'
    names=['Broad leaves','Solanum scabrum GBK 054177M1']
    metrics=[
        ('Final germination (%)',[['51.6','97.5','93.8','100.0','95.1','82.7'],['81.2','98.8','88.9','92.6','85.2','87.7']]),
        ('First germination (day)',[[6,5,5,6,4,6],[6,5,5,4,3,6]]),
        ('Last germination (day)',[[9,10,10,9,6,9],[11,6,12,8,5,8]]),
        ('50% of seeds sown germinated (first recorded day)',[[8,5,6,8,5,9],[6,6,10,7,4,7]]),
        ('50% of final germination count reached (first recorded day)',[[7,5,6,8,5,9],[6,6,10,7,3,7]]),
        ('Germination time (mean, days)',[['6.79','5.37','7.05','7.98','4.69','7.91'],['6.56','5.90','8.92','6.97','3.62','6.90']]),
        ('90% of seeds sown germinated (first recorded day)',[['Not reached',6,10,9,6,'Not reached'],['Not reached',6,'Not reached',8,'Not reached','Not reached']]),
    ]
    bands=[]
    for label,values in metrics:
        row=t.add_row();row.cells[0].merge(row.cells[-1]).text=label;bands.append(row._tr)
        for name,vs in zip(names,values):
            row=t.add_row()
            for c,val in zip(row.cells,[name,*vs]):c.text=str(val)
    t._tbl.tblPr.clear()
    layout=OxmlElement('w:tblLayout');layout.set(qn('w:type'),'fixed');t._tbl.tblPr.append(layout)
    mar=OxmlElement('w:tblCellMar')
    for side,n in [('top',45),('bottom',45),('left',65),('right',65)]:
        e=OxmlElement('w:'+side);e.set(qn('w:w'),str(n));e.set(qn('w:type'),'dxa');mar.append(e)
    t._tbl.tblPr.append(mar)
    borders=OxmlElement('w:tblBorders')
    for side in ['top','left','bottom','right','insideH','insideV']:
        e=OxmlElement('w:'+side);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'3');e.set(qn('w:color'),'D9D9D9');borders.append(e)
    t._tbl.tblPr.append(borders)
    for i,row in enumerate(t.rows):
        band=row._tr in bands;header=i<2
        pr=row._tr.get_or_add_trPr();pr.append(OxmlElement('w:cantSplit'))
        if header:pr.append(OxmlElement('w:tblHeader'))
        cursor=0
        for tc in row._tr.tc_lst:
            span=int(tc.tcPr.gridSpan.val) if tc.tcPr.gridSpan is not None else 1
            tc.tcPr.get_or_add_tcW().set(qn('w:w'),str(sum(widths[cursor:cursor+span])));cursor+=span
            sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'E2EDE7' if header or band else ('F2F6F3' if (i-2)%3==1 else 'FFFFFF'));tc.tcPr.append(sh)
        for j,c in enumerate(row.cells):
            c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            for p in c.paragraphs:
                p.paragraph_format.space_before=Pt(0);p.paragraph_format.space_after=Pt(0);p.paragraph_format.line_spacing=1.0
                p.paragraph_format.keep_with_next=header or band or (i-2)%3==1
                p.paragraph_format.keep_together=True
                p.alignment=WD_ALIGN_PARAGRAPH.LEFT if j==0 or band else WD_ALIGN_PARAGRAPH.CENTER
                for r in p.runs:r.font.name='Abadi';r.font.size=Pt(9.5);r.font.color.rgb=RGBColor(0,0,0);r.bold=header or band
    # Italicize the species without changing the accession identity or font.
    for row in t.rows[2:]:
        p=row.cells[0].paragraphs[0]
        if p.text==names[1]:
            for r in list(p.runs):p._p.remove(r._r)
            for text,italic in [('Solanum scabrum',True),(' GBK 054177M1',False)]:
                r=p.add_run(text);r.italic=italic;r.font.name='Abadi';r.font.size=Pt(9.5);r.font.color.rgb=RGBColor(0,0,0)
    note(t,[
        'Notes: Emm = Emmaloba; Ess = Essunza. Each value represents one nursery batch; n is the number of seeds sown in that batch.',
        'All timing values are days after sowing. First and last germination identify the first and last daily increases in cumulative germination counts. Final percentages refer to germination recorded through the last germination day.',
        'For each percentage threshold, the reported day is the first daily observation meeting or exceeding that threshold. For example, Day 7 means the threshold had not been reached on Day 6 and had been reached by Day 7. “Not reached” means the threshold was not attained within that batch’s recorded window.',
        'Mean germination time weights each observation day by the number of newly germinated seeds recorded that day. It includes only seeds that germinated within the recorded window.',
    ])
    new_elements.append(t._tbl)
    for el in removed:body.remove(el)
    after=original[start]
    for el in new_elements:after.addnext(el);after=el
    # Scope the clarified display convention to this revised crop. Other
    # crops still display interval bounds and keep their existing definition.
    method=next(p for p in doc.paragraphs if p.style.name=='Normal' and 'Threshold times were reported as crossing intervals' in p.text)
    method.add_run(' In the African nightshade nursery table, threshold times are displayed as the first observation day meeting the threshold, with the preceding daily observation defining the lower boundary.').font.name='Abadi'
    refresh_navigation(doc,remapped)
    now=caption_anchors(doc);old_to_new={old:now[remapped.get(b,b)] for b,old in labels.items()}
    for p in doc.paragraphs:
        if p._p in new_elements or p.style.name in ('Caption','Exhibit index') or p.style.name.startswith('toc '):continue
        depth=0
        for child in p._p:
            if child.tag!=qn('w:r'):continue
            chars=child.xpath('./w:fldChar/@w:fldCharType')
            if 'begin' in chars:depth+=1
            if not depth and not chars and not child.xpath('./w:instrText'):
                for txt in child.xpath('./w:t'):
                    txt.text=re.sub(r'\bTable \d+\b',lambda m:old_to_new.get(m[0],m[0]),txt.text or '')
            if 'end' in chars:depth-=1
            for txt in child.xpath('./w:instrText'):
                if (txt.text or '').strip().startswith('TC '):
                    txt.text=re.sub(r'\bTable \d+\b',lambda m:old_to_new.get(m[0],m[0]),txt.text)
    # All old anchors stay resolvable, including anchors in removed headings.
    existing=set(doc.element.xpath('.//w:bookmarkStart/@w:name'))
    for el in removed:
        for bm in el.xpath('.//w:bookmarkStart'):
            if bm.get(qn('w:name')) not in existing:
                target=cp._p;target.append(deepcopy(bm))
                end=OxmlElement('w:bookmarkEnd');end.set(qn('w:id'),bm.get(qn('w:id')));target.append(end)
                existing.add(bm.get(qn('w:name')))
    assert len(doc.tables)==382 and len(now)==498
    for i,old in enumerate(saved_tables):
        if i in range(8,16):continue
        ni=i if i<8 else i-6
        assert etree.tostring(doc.tables[ni]._tbl)==saved_table_xml[i],i+1
    assert [''.join(x.xpath('.//w:t/text()')) for x in new_elements if x.tag==qn('w:p') and Paragraph(x,doc._body).style.name=='Normal' and not x.xpath('.//w:drawing')]==prose
    destination.mkdir(parents=True);output=destination/source.name
    xml=etree.tostring(doc.element,xml_declaration=True,encoding='UTF-8',standalone=True)
    with ZipFile(BytesIO(payload)) as a,ZipFile(output,'w') as z:
        for info in a.infolist():z.writestr(info,xml if info.filename=='word/document.xml' else a.read(info.filename))
    with ZipFile(BytesIO(payload)) as a,ZipFile(output) as b:
        assert {n for n in a.namelist() if a.read(n)!=b.read(n)}=={'word/document.xml'}
    assert sha256(source.read_bytes()).hexdigest()==source_sha
    (destination/'nursery-verification.json').write_text(json.dumps({'source_sha256':source_sha,'output_sha256':sha256(output.read_bytes()).hexdigest(),
        'unchanged_tables':380,'figures':116,'tables':382,'main_tables':339,'supplementary_tables':43,'comments':len(doc.comments),
        'approved_paragraphs':prose,'old_to_new_exhibits':old_to_new,'threshold_display':'first observation meeting threshold; stored interval unchanged'},ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Approved nightshade nursery saved: {output}; 380 other tables and all non-document package parts unchanged.')


def style_method_tables(source, destination):
    """Match Tables 4-8 to the owner's saved Tables 1-3, preserving the package.

    Explanatory text moves from each caption into the same full-width final
    note row used by the owner. Native data cells, numbering and anchors stay.
    This scoped, repeatable edit deliberately leaves the crop tables alone.
    """
    from zipfile import ZipFile
    from lxml import etree
    from docx.shared import Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    assert destination.resolve().is_relative_to(OUT.resolve())
    assert not destination.exists(), 'Use an unoccupied table-style build destination.'
    payload=source.read_bytes();source_sha=sha256(payload).hexdigest()
    doc=Document(BytesIO(payload))
    titles={
        4:'Sampling structure for quantitative and post-harvest characterization',
        5:'Vegetative sampling and recorded descriptor responses by crop',
        6:'Availability of flowering dates and paired intervals by crop',
        7:'Availability of reproductive event dates and paired intervals by crop',
        8:'Recorded plant and seed-related observations by measurement and crop',
    }
    notes={
        4:'Sampling counts identify recorded observations. They do not establish how plants or organs were selected within beds. Plants and organs are subsamples; the field bed remains the experimental unit. Some sampled units contributed more than one measurement.',
        5:'Each entry contributed 18 beds across the six settings. Counts of descriptor responses refer to complete bed-level answers, including complete multiple-selection responses.',
        6:'Counts are field beds. Pumpkin first flowering refers to the first female flower. Its 50% flowering date was not collected in Season 1; all 672 beds with that event also had first-flowering dates.',
        7:'Counts are field beds. “Not collected for this crop” identifies an event not included in that crop’s assessment. The pumpkin 50% flowering-to-fruiting interval uses the 60 beds from Seasons 2 and 3.',
        8:'Some beds and sampled fruits contributed to more than one measurement; counts across rows are not additional independent samples. Plant architecture includes crop-specific height, breadth or primary-branch measurements. Direct Season 1 seed-dimension pairs are distinct from later individual-seed measurements.',
    }
    text=lambda el:''.join(el.xpath('.//w:t/text()'))
    assert doc.styles['Normal'].font.name=='Abadi','Inspect the saved reference font before applying this style.'
    ref=doc.tables[2]
    assert len(ref.rows[-1]._tr.tc_lst)==1 and len(ref.columns)==5
    note_template=deepcopy(ref.rows[-1]._tr)
    reference_header=deepcopy(ref.rows[0].cells[0].paragraphs[0].runs[0]._r.rPr)
    reference_body=deepcopy(ref.rows[1].cells[0].paragraphs[0].runs[0]._r.rPr)
    assert reference_body.find(qn('w:sz')).get(qn('w:val'))=='19'
    baseline_tables=[etree.tostring(t._tbl) for t in doc.tables]
    baseline_cells=[[[c.text for c in r.cells] for r in t.rows] for t in doc.tables]
    targets=[]
    for p in doc.paragraphs:
        match=re.match(r'^Table ([4-8])\s+',p.text)
        if p.style.name!='Caption' or not match:continue
        n=int(match[1]);assert n not in targets;targets.append(n)
        assert p._p.getnext().tag==qn('w:tbl')
        t=Table(p._p.getnext(),doc._body)
        if n==5:
            widths=[int(x.get(qn('w:w'))) for x in t._tbl.tblGrid]
            delta=max(0,864-widths[2]);widths[2]+=delta;widths[-1]-=delta
            for cell,width in zip(t._tbl.tblGrid,widths):cell.set(qn('w:w'),str(width))
            for row in t.rows:
                if len(row._tr.tc_lst)!=len(widths):continue
                for cell,width in zip(row._tr.tc_lst,widths):cell.tcPr.find(qn('w:tcW')).set(qn('w:w'),str(width))
        existing_note=len(t.rows[-1]._tr.tc_lst)==1 and text(t.rows[-1]._tr)==notes[n]
        note_runs=[r for r in p.runs if r.text.strip()==notes[n]]
        if not existing_note:
            assert len(note_runs)==1,(n,p.text)
            note_runs[0]._r.getparent().remove(note_runs[0]._r)
            row=deepcopy(note_template);tc=row.tc_lst[0]
            tc.tcPr.find(qn('w:gridSpan')).set(qn('w:val'),str(len(t.columns)))
            tc.tcPr.find(qn('w:tcW')).set(qn('w:w'),str(sum(int(x.get(qn('w:w'))) for x in t._tbl.tblGrid)))
            texts=tc.xpath('.//w:t');assert len(texts)==1;texts[0].text=notes[n]
            t._tbl.append(row)
        else:assert not note_runs,'The explanatory note must not be duplicated.'
        title_run,=[r for r in p.runs if r.text.strip().rstrip('.')==titles[n]]
        if not p.text.endswith('.'):
            p.add_run('.')
        assert p.text.strip()==f'Table {n}  {titles[n]}.',p.text
        for r in p.runs:
            r.font.name='Abadi'
        # Match the reference's 9.5-point black lettering and emphasis, with
        # descriptive columns left-aligned and comparable counts centered.
        for i,row in enumerate(t.rows[:-1]):
            is_total=row.cells[0].text in ('Total','All crops')
            for col,cell in enumerate(row.cells):
                for para in cell.paragraphs:
                    text_columns={4:{0,1,2,3},5:{0,1},6:{0},7:{0},8:{0,1}}
                    para.alignment=WD_ALIGN_PARAGRAPH.LEFT if col in text_columns[n] else WD_ALIGN_PARAGRAPH.CENTER
                    for run in para.runs:
                        old=run._r.rPr
                        preserve=[deepcopy(x) for x in old if x.tag in (qn('w:i'),qn('w:iCs'),qn('w:vertAlign'))] if old is not None else []
                        if old is not None:run._r.remove(old)
                        run._r.insert(0,deepcopy(reference_header if i==0 or is_total else reference_body))
                        for x in preserve:run._r.rPr.append(x)
                        run.font.name='Abadi'
        for para in t.rows[-1].cells[0].paragraphs:
            for run in para.runs:run.font.name='Abadi'
        # Keep the last data row and its note together without holding the
        # whole table on one page. Header repeat and intact-row rules remain.
        for cell in t.rows[-2].cells:
            for para in cell.paragraphs:para.paragraph_format.keep_with_next=True
        for cell in t.rows[-1].cells:
            for para in cell.paragraphs:para.paragraph_format.keep_with_next=False
        following=t._tbl.getnext()
        if following.tag==qn('w:p'):
            next_para=Paragraph(following,doc._body)
            if next_para.style.name=='Normal':next_para.paragraph_format.space_before=Pt(6)
        assert [[c.text for c in r.cells] for r in t.rows[:-1]]==baseline_cells[n-1][:len(t.rows)-1]
    assert targets==[4,5,6,7,8]
    for i,t in enumerate(doc.tables):
        if i not in range(3,8):assert etree.tostring(t._tbl)==baseline_tables[i],i+1
    assert len(doc.tables)==388
    xml=etree.tostring(doc.element,xml_declaration=True,encoding='UTF-8',standalone=True)
    destination.mkdir(parents=True)
    output=destination/source.name
    with ZipFile(BytesIO(payload)) as zin,ZipFile(output,'w') as zout:
        for info in zin.infolist():zout.writestr(info,xml if info.filename=='word/document.xml' else zin.read(info.filename))
    with ZipFile(BytesIO(payload)) as a,ZipFile(output) as b:
        assert set(n for n in a.namelist() if a.read(n)!=b.read(n))<={'word/document.xml'}
    assert sha256(source.read_bytes()).hexdigest()==source_sha
    print(f'Styled Tables 4-8: {output}; original Tables 1-3, later tables and all other package parts unchanged.')


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,required=True)
    parser.add_argument('--pilot',action='store_true',help='Edit only the Cowpea profiles in the integrated review copy')
    parser.add_argument('--destination',type=Path,help='Separate destination folder inside the review workspace')
    parser.add_argument('--revise-conclusion',action='store_true',help='Integrate the approved four-paragraph Conclusion, preserving the existing report and native targets')
    parser.add_argument('--annotate-reference-dois',action='store_true',help='Enrich the eight existing bibliography comments with verified DOIs or institutional identifiers; preserve every other package part')
    parser.add_argument('--revise-introduction',action='store_true',help='Integrate the approved six-paragraph Introduction and its new reference with owner-authored DOI comments')
    parser.add_argument('--revise-executive-summary',action='store_true',help='Integrate the eight approved Executive Summary paragraphs under the existing unnumbered front-matter heading')
    parser.add_argument('--revise-reading-guide',action='store_true',help='Integrate the eight approved How-to-use paragraphs with bold lead-ins under the existing unnumbered heading')
    parser.add_argument('--apply-final-consistency-corrections',action='store_true',help='Apply the approved nursery threshold Methods wording and local paragraph/figure flow corrections without changing analytical results or artwork')
    parser.add_argument('--revise-field-to-seed-cover',action='store_true',help='Implement the approved Field to seed cover with an editable Authors placeholder and adjacent right-aligned supplied logos')
    parser.add_argument('--refine-owner-layout',action='store_true',help='Preserve the owner-edited report while applying native table autofit geometry, centred figures and continuous caption notes')
    parser.add_argument('--web-prototype',action='store_true',help='Build the approved local African nightshade and Amaranth interactive companion without changing the report or historical HTML')
    parser.add_argument('--web-evidence',type=Path,help='Governed R display export from catalogue.R --web-prototype-evidence')
    parser.add_argument('--pages-package',type=Path,metavar='WEB_FOLDER',help='Package the verified local dashboard and approved supplementary PDF for GitHub Pages')
    parser.add_argument('--move-exhibit-lists-front',action='store_true',help='Move the existing native figure and complete table lists immediately after Contents without recreating their entries')
    parser.add_argument('--integrate-online-supplement',action='store_true',help='Link the approved supplementary citations/index to the live catalogue and add the accepted reader guidance')
    parser.add_argument('--finalize-catalogue-navigation',action='store_true',help='Apply the approved aligned navigation, closing supplementary index and fresh-page Introduction')
    parser.add_argument('--flow-catalogue-tables',action='store_true',help='Allow catalogue tables to continue at row boundaries with repeated native column headers')
    parser.add_argument('--match-caption-notes',action='store_true',help='Match explanatory notes in Figures 74–181 to the owner-formatted Figure 73')
    parser.add_argument('--native-autofit-source',type=Path,help='Private copy saved after native Word AutoFit to Contents; only table sizing properties are transferred')
    parser.add_argument('--layout-move-evidence',type=Path,help='Source-hash-matched native Word page-gap receipt for bounded text placement refinements')
    parser.add_argument('--revise-use-limits',action='store_true',help='Integrate the approved Section 5, revised Table 73 and native Contents/reference targets')
    parser.add_argument('--revise-discussion',action='store_true',help='Integrate the approved Discussion, native owner-authored reference comments and matching bibliography')
    parser.add_argument('--contents-from',type=Path,help='Import the refreshed Contents from a copy saved in Word')
    parser.add_argument('--consolidate-crops',action='store_true',help='Consolidate the current saved report into crop-wide thematic comparisons')
    parser.add_argument('--revise-methods',action='store_true',help='Integrate the approved 2026-12-03 Methods and observation-coverage text')
    parser.add_argument('--style-method-tables',action='store_true',help='Match Tables 4-8 to the owner-edited Abadi tables and move caption explanations below their data')
    parser.add_argument('--revise-nightshade-nursery',action='store_true',help='Integrate accepted C66 text and consolidate African nightshade nursery Tables 10-16')
    parser.add_argument('--redesign-nightshade',action='store_true',help='Apply the approved complete overview, combined nursery figure and first-citation supplement order')
    parser.add_argument('--refine-nightshade',action='store_true',help='Interpret overview findings, remove the repeated main nursery table and apply shared SVG-only figure standards')
    parser.add_argument('--polish-nightshade-prose',action='store_true',help='Revise nightshade overview prose and match its table borders to the saved Methods tables')
    parser.add_argument('--revise-nightshade-vegetative',action='store_true',help='Integrate the approved leaf comparisons, consolidated table and within-bed variation figure')
    parser.add_argument('--refine-nightshade-variation',action='store_true',help='Refine Figure 5 with grouped season labels and observed ranges while preserving all bed IQRs')
    parser.add_argument('--revise-nightshade-flowering',action='store_true',help='Implement the approved flowering narrative, Figure 6 and complete S5 without repeated main tables')
    parser.add_argument('--revise-nightshade-fruit',action='store_true',help='Implement the approved fruit narrative, five figures, two consolidated tables and complete S6/S7')
    parser.add_argument('--refine-nightshade-fruit-colour',action='store_true',help='Use the owner-approved purple-left/black-right key for the single Purple black category in Figure 9')
    parser.add_argument('--revise-nightshade-architecture',action='store_true',help='Implement the approved plant architecture narrative, three figures and consolidated Table 13')
    parser.add_argument('--revise-nightshade-postharvest',action='store_true',help='Implement the approved post-harvest narrative, full bed-mass figure and refined S8 without duplicate exhibits')
    parser.add_argument('--refine-nightshade-grouping',action='store_true',help='Refine Figures 11, 13 and 15 with shared grouped displays and the approved plain seed findings')
    parser.add_argument('--emphasize-nightshade-medians',action='store_true',help='Draw clearly visible setting-median ticks over diamonds in Figures 11 and 13 without changing layout')
    parser.add_argument('--remove-crop-summaries',action='store_true',help='Remove the eight approved crop-closing summaries while retaining the unique Cowpea aggregation example beside its overview')
    parser.add_argument('--revise-amaranth-overview',action='store_true',help='Integrate the approved complete Amaranth overview as consecutive Tables 14-18')
    parser.add_argument('--revise-amaranth-nursery',action='store_true',help='Integrate the approved all-entry Amaranth nursery figures and complete batch supplement')
    parser.add_argument('--revise-amaranth-vegetative',action='store_true',help='Integrate the approved Amaranth leaf figures, branching table and complete leaf support')
    parser.add_argument('--refine-amaranth-leaf-spacing',action='store_true',help='Separate Amaranth entry labels with clear spacing and faint rules in Figures 21-24')
    parser.add_argument('--revise-amaranth-flowering',action='store_true',help='Integrate approved Amaranth flowering, stalk-colour and stalk-length findings and complete support')
    parser.add_argument('--revise-amaranth-architecture',action='store_true',help='Integrate approved Amaranth height findings and support, preserving seed shattering separately')
    parser.add_argument('--revise-amaranth-shattering',action='store_true',help='Integrate approved Amaranth seed-shattering findings and complete bed-class Figure 30')
    parser.add_argument('--refine-amaranth-shattering-caption',action='store_true',help='Join Figure 30 legend to its native caption and shorten its source comment')
    parser.add_argument('--revise-amaranth-postharvest',action='store_true',help='Integrate approved Amaranth post-harvest comparisons, complete figures and refined S10/S18')
    parser.add_argument('--revise-ethiopian-kales-reproductive',action='store_true',help='Integrate approved Ethiopian kales reproductive findings, six figures and complete S46–S48')
    parser.add_argument('--revise-jute-mallow-overview',action='store_true',help='Integrate the approved Jute mallow overview, seven complete tables and native numbering updates')
    parser.add_argument('--revise-nursery-synthesis',action='store_true',help='Integrate the approved cross-crop nursery synthesis, Figure 172, three tables and S11 refinements')
    parser.add_argument('--revise-flowering-synthesis',action='store_true',help='Integrate the approved flowering synthesis, two figures, two tables and complete S92')
    parser.add_argument('--revise-leaf-synthesis',action='store_true',help='Integrate the approved leaf synthesis, Figure 175, expanded S4 and section reference')
    parser.add_argument('--revise-reproductive-synthesis',action='store_true',help='Integrate the approved reproductive synthesis, Figures 177/178, Tables 67/68 and native numbering')
    parser.add_argument('--revise-site-response-synthesis',action='store_true',help='Integrate approved site-response matrices, Tables 69/70, Methods clarification and five exact supports')
    parser.add_argument('--revise-descriptor-synthesis',action='store_true',help='Integrate approved descriptor consistency, Figure 181, Tables 71/72 and complete S94/S95')
    parser.add_argument('--rscript',type=Path,help='Project R runtime for guarded descriptor evidence')
    parser.add_argument('--revise-architecture-synthesis',action='store_true',help='Integrate the approved architecture synthesis, Figure 176, S93 and native numbering')
    parser.add_argument('--revise-spider-plant-postharvest',action='store_true',help='Integrate approved Spider plant post-harvest findings, Figures 170/171 and S80/S83 refinements')
    parser.add_argument('--revise-spider-plant-architecture',action='store_true',help='Integrate approved Spider plant height, two-panel figure and complete setting/individual supports')
    parser.add_argument('--revise-spider-plant-fruit',action='store_true',help='Integrate approved Spider reproductive prose, eight figures and complete support')
    parser.add_argument('--revise-spider-plant-flowering',action='store_true',help='Integrate approved Spider flowering prose, two complete figures and expanded S79')
    parser.add_argument('--revise-spider-plant-vegetative',action='store_true',help='Integrate approved Spider vegetative prose, five figures and complete leaflet support')
    parser.add_argument('--revise-spider-plant-nursery',action='store_true',help='Integrate approved Spider nursery prose, both complete figures and ordered batch support')
    parser.add_argument('--revise-spider-plant-overview',action='store_true',help='Integrate approved Spider plant overview, eight native tables and numbering updates')
    parser.add_argument('--revise-pumpkin-overview',action='store_true',help='Integrate the approved Pumpkin overview, eleven native tables and verified numbering updates')
    parser.add_argument('--revise-pumpkin-nursery',action='store_true',help='Integrate approved Pumpkin nursery prose, three complete figures and ordered batch support')
    parser.add_argument('--revise-pumpkin-flowering',action='store_true',help='Integrate approved Pumpkin flowering prose, three figures and complete existing S65')
    parser.add_argument('--revise-pumpkin-fruit',action='store_true',help='Integrate approved Pumpkin reproductive findings, nine figures and ordered support')
    parser.add_argument('--revise-pumpkin-postharvest',action='store_true',help='Integrate approved Pumpkin post-harvest findings, both figures and S53/S68 refinements')
    parser.add_argument('--revise-pumpkin-seed',action='store_true',help='Integrate approved Pumpkin seed findings, sixteen figures, corrected labels and complete support')
    parser.add_argument('--revise-pumpkin-vegetative',action='store_true',help='Integrate approved Pumpkin vegetative prose, five complete figures and ordered leaf support')
    parser.add_argument('--revise-jute-mallow-nursery',action='store_true')
    parser.add_argument('--revise-jute-mallow-vegetative',action='store_true')
    parser.add_argument('--revise-jute-mallow-flowering',action='store_true')
    parser.add_argument('--revise-jute-mallow-fruit',action='store_true')
    parser.add_argument('--revise-jute-mallow-postharvest',action='store_true',help='Integrate approved Jute mallow post-harvest findings, Figures 112/113 and S53/S64 refinements')
    parser.add_argument('--revise-jute-mallow-architecture',action='store_true')
    parser.add_argument('--revise-ethiopian-kales-postharvest',action='store_true',help='Integrate approved Ethiopian kales post-harvest findings, Figures 89/90 and S20/S51 refinements')
    parser.add_argument('--revise-ethiopian-kales-seed-stage',action='store_true',help='Integrate approved Ethiopian kales architecture and seed counts, four figures and complete S49/S50')
    parser.add_argument('--revise-ethiopian-kales-flowering',action='store_true',help='Integrate approved Ethiopian kales flowering, three figures and complete S44/S45')
    parser.add_argument('--revise-ethiopian-kales-vegetative',action='store_true',help='Integrate approved Ethiopian kales leaf findings, four figures and complete ordered S43')
    parser.add_argument('--revise-ethiopian-kales-nursery',action='store_true',help='Integrate approved Ethiopian kales nursery Figure 71 and complete ordered S42')
    parser.add_argument('--revise-ethiopian-kales-overview',action='store_true',help='Integrate approved Ethiopian kales overview, six native tables and numbering updates')
    parser.add_argument('--revise-crotalaria-overview',action='store_true',help='Integrate the approved complete Crotalaria overview, five native tables and numbering updates')
    parser.add_argument('--revise-cowpea-overview',action='store_true',help='Integrate the approved complete Cowpea overview, five native tables and consistent display rounding')
    parser.add_argument('--revise-cowpea-nursery',action='store_true',help='Integrate the approved Cowpea nursery prose, two figures and complete ordered batch supplement')
    parser.add_argument('--revise-crotalaria-nursery',action='store_true',help='Integrate the approved Crotalaria nursery prose, two figures and complete ordered batch supplement')
    parser.add_argument('--revise-cowpea-vegetative',action='store_true',help='Integrate approved Cowpea vegetative findings, five complete figures and S22/S23 support')
    parser.add_argument('--revise-crotalaria-vegetative',action='store_true',help='Integrate approved Crotalaria vegetative findings, five complete figures and S22/S23 support')
    parser.add_argument('--revise-cowpea-flowering',action='store_true',help='Integrate approved Cowpea flowering prose, two complete figures and expanded S24 calendar')
    parser.add_argument('--revise-crotalaria-flowering',action='store_true',help='Integrate approved Crotalaria flowering, Figure 60 and expanded S34 calendar')
    parser.add_argument('--revise-crotalaria-fruit',action='store_true',help='Integrate approved Crotalaria reproductive results, Figures 61–67 and complete S35–38')
    parser.add_argument('--revise-crotalaria-seed-counts',action='store_true',help='Integrate approved Crotalaria seed counts, Figure 68 and complete S39/S40')
    parser.add_argument('--revise-crotalaria-postharvest',action='store_true',help='Integrate approved Crotalaria post-harvest findings, Figures 69/70 and S20/S41 refinements')
    parser.add_argument('--revise-cowpea-fruit',action='store_true',help='Integrate approved Cowpea reproductive findings, eight figures and complete S25–S28')
    parser.add_argument('--revise-cowpea-seed',action='store_true',help='Integrate approved Cowpea seed descriptors and complete combined Figure 50')
    parser.add_argument('--revise-cowpea-postharvest',action='store_true',help='Integrate approved Cowpea post-harvest findings, two figures and S20/S29 refinements')
    parser.add_argument('--node',type=Path)
    parser.add_argument('--sharp',type=Path)
    parser.add_argument('--reuse-comparison-figures',type=Path,help='Reuse byte-identical SVG and dimension-checked PNG pairs from an earlier temporary comparison')
    args=parser.parse_args()
    source_path=args.source
    folder=args.destination or OUT/('pilot-revised' if args.pilot else 'review')
    if args.pages_package:
        if not args.destination:parser.error('Pages packaging requires an explicit unoccupied --destination.')
        from catalogue_web import build_pages_package
        build_pages_package(args.pages_package,folder)
        raise SystemExit
    if args.web_prototype:
        if not args.web_evidence or not args.destination:
            parser.error('The local web prototype requires --web-evidence and an explicit unoccupied --destination.')
        from catalogue_web import build_web_prototype
        build_web_prototype(source_path,args.web_evidence,folder)
        raise SystemExit
    if not folder.resolve().is_relative_to(OUT.resolve()):
        parser.error('The destination must be inside TLV_CATALOGUE_BUILD.')
    if args.flow_catalogue_tables:
        from catalogue_presentation import flow_catalogue_tables
        flow_catalogue_tables(source_path,folder)
        raise SystemExit
    if args.match_caption_notes:
        from catalogue_presentation import match_caption_notes
        match_caption_notes(source_path,folder)
        raise SystemExit
    if args.finalize_catalogue_navigation:
        from catalogue_presentation import finalize_catalogue_navigation
        finalize_catalogue_navigation(source_path,folder)
        raise SystemExit
    if args.integrate_online_supplement:
        from catalogue_presentation import integrate_online_supplement
        integrate_online_supplement(source_path,folder)
        raise SystemExit
    if args.move_exhibit_lists_front:
        from catalogue_presentation import move_exhibit_lists_front
        move_exhibit_lists_front(source_path,folder)
        raise SystemExit
    if args.refine_owner_layout:
        if not args.native_autofit_source or not args.layout_move_evidence:parser.error('Owner layout requires native AutoFit geometry and source-matched page-gap evidence.')
        from catalogue_presentation import refine_owner_layout
        refine_owner_layout(source_path,folder,args.native_autofit_source,args.layout_move_evidence)
        raise SystemExit
    if args.revise_reading_guide:
        from catalogue_presentation import revise_reading_guide
        revise_reading_guide(source_path,folder)
        raise SystemExit
    if args.apply_final_consistency_corrections:
        from catalogue_presentation import apply_final_consistency_corrections
        apply_final_consistency_corrections(source_path,folder)
        raise SystemExit
    if args.revise_field_to_seed_cover:
        from catalogue_presentation import revise_field_to_seed_cover
        revise_field_to_seed_cover(source_path,folder)
        raise SystemExit
    if args.revise_executive_summary:
        from catalogue_presentation import revise_executive_summary
        revise_executive_summary(source_path,folder)
        raise SystemExit
    if args.revise_introduction:
        from catalogue_presentation import revise_introduction
        revise_introduction(source_path,folder)
        raise SystemExit
    if args.annotate_reference_dois:
        from catalogue_presentation import annotate_reference_dois
        annotate_reference_dois(source_path,folder)
        raise SystemExit
    if args.revise_conclusion:
        from catalogue_presentation import revise_conclusion
        revise_conclusion(source_path,folder)
        raise SystemExit
    if args.revise_use_limits:
        from catalogue_presentation import revise_use_limits
        revise_use_limits(source_path,folder)
        raise SystemExit
    if args.revise_discussion:
        from catalogue_presentation import revise_discussion
        revise_discussion(source_path,folder)
        raise SystemExit
    if args.revise_descriptor_synthesis:
        if not args.node or not args.sharp or not args.rscript:parser.error('The descriptor synthesis requires --node, --sharp and --rscript.')
        from catalogue_presentation import revise_descriptor_synthesis
        revise_descriptor_synthesis(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures,args.rscript)
        raise SystemExit
    if args.revise_site_response_synthesis:
        if not args.node or not args.sharp:parser.error('The site-response synthesis requires --node and --sharp.')
        from catalogue_presentation import revise_site_response_synthesis
        revise_site_response_synthesis(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_reproductive_synthesis:
        if not args.node or not args.sharp:parser.error('The reproductive synthesis requires --node and --sharp.')
        from catalogue_presentation import revise_reproductive_synthesis
        revise_reproductive_synthesis(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_architecture_synthesis:
        if not args.node or not args.sharp:parser.error('The architecture synthesis requires --node and --sharp.')
        from catalogue_presentation import revise_architecture_synthesis
        revise_architecture_synthesis(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_leaf_synthesis:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import revise_leaf_synthesis
        revise_leaf_synthesis(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_flowering_synthesis:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import revise_flowering_synthesis
        revise_flowering_synthesis(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_nursery_synthesis:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import revise_nursery_synthesis
        revise_nursery_synthesis(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_spider_plant_postharvest:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import revise_spider_plant_postharvest
        revise_spider_plant_postharvest(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_spider_plant_architecture:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import revise_spider_plant_architecture
        revise_spider_plant_architecture(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_spider_plant_fruit:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import revise_spider_plant_fruit
        revise_spider_plant_fruit(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_spider_plant_flowering:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import revise_spider_plant_flowering
        revise_spider_plant_flowering(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_spider_plant_vegetative:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import revise_spider_plant_vegetative
        revise_spider_plant_vegetative(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_spider_plant_nursery:
        if not args.node or not args.sharp:parser.error('The nursery figure export requires --node and --sharp.')
        from catalogue_presentation import revise_spider_plant_nursery
        revise_spider_plant_nursery(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_spider_plant_overview:
        from catalogue_presentation import revise_spider_plant_overview
        revise_spider_plant_overview(source_path,folder)
        raise SystemExit
    if args.revise_crotalaria_nursery:
        if not args.node or not args.sharp:parser.error('The nursery figure export requires --node and --sharp.')
        from catalogue_presentation import revise_crotalaria_nursery
        revise_crotalaria_nursery(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_pumpkin_vegetative:
        if not args.node or not args.sharp:parser.error('The vegetative figure export requires --node and --sharp.')
        from catalogue_presentation import revise_pumpkin_vegetative
        revise_pumpkin_vegetative(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_pumpkin_nursery:
        if not args.node or not args.sharp:parser.error('The nursery figure export requires --node and --sharp.')
        from catalogue_presentation import revise_pumpkin_nursery
        revise_pumpkin_nursery(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_jute_mallow_postharvest:
        if not args.node or not args.sharp:parser.error('The post-harvest figure export requires --node and --sharp.')
        from catalogue_presentation import revise_jute_mallow_postharvest
        revise_jute_mallow_postharvest(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_jute_mallow_architecture:
        if not args.node or not args.sharp:parser.error('The architecture figure export requires --node and --sharp.')
        from catalogue_presentation import revise_jute_mallow_architecture
        revise_jute_mallow_architecture(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_jute_mallow_fruit:
        if not args.node or not args.sharp:parser.error('The fruit figure export requires --node and --sharp.')
        from catalogue_presentation import revise_jute_mallow_fruit
        revise_jute_mallow_fruit(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_pumpkin_flowering:
        if not args.node or not args.sharp:parser.error('The flowering figure export requires --node and --sharp.')
        from catalogue_presentation import revise_pumpkin_flowering
        revise_pumpkin_flowering(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_pumpkin_fruit:
        if not args.node or not args.sharp:parser.error('The fruit figure export requires --node and --sharp.')
        from catalogue_presentation import revise_pumpkin_fruit
        revise_pumpkin_fruit(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_pumpkin_postharvest:
        if not args.node or not args.sharp:parser.error('The post-harvest figure export requires --node and --sharp.')
        from catalogue_presentation import revise_pumpkin_postharvest
        revise_pumpkin_postharvest(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_pumpkin_seed:
        if not args.node or not args.sharp:parser.error('The seed figure export requires --node and --sharp.')
        from catalogue_presentation import revise_pumpkin_seed
        revise_pumpkin_seed(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_jute_mallow_flowering:
        if not args.node or not args.sharp:parser.error('The flowering figure export requires --node and --sharp.')
        from catalogue_presentation import revise_jute_mallow_flowering
        revise_jute_mallow_flowering(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_jute_mallow_vegetative:
        if not args.node or not args.sharp:parser.error('The vegetative figure export requires --node and --sharp.')
        from catalogue_presentation import revise_jute_mallow_vegetative
        revise_jute_mallow_vegetative(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_jute_mallow_nursery:
        if not args.node or not args.sharp:parser.error('The publication export requires --node and --sharp.')
        from catalogue_presentation import revise_jute_mallow_nursery
        revise_jute_mallow_nursery(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_jute_mallow_overview:
        from catalogue_presentation import revise_jute_mallow_overview
        revise_jute_mallow_overview(source_path,folder)
        raise SystemExit
    if args.revise_pumpkin_overview:
        from catalogue_presentation import revise_pumpkin_overview
        revise_pumpkin_overview(source_path,folder)
        raise SystemExit
    if args.revise_ethiopian_kales_postharvest:
        if not args.node or not args.sharp:parser.error('The post-harvest figure export requires --node and --sharp.')
        from catalogue_presentation import revise_ethiopian_kales_postharvest
        revise_ethiopian_kales_postharvest(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_ethiopian_kales_seed_stage:
        if not args.node or not args.sharp:parser.error('The seed-stage figure export requires --node and --sharp.')
        from catalogue_presentation import revise_ethiopian_kales_seed_stage
        revise_ethiopian_kales_seed_stage(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_ethiopian_kales_reproductive:
        if not args.node or not args.sharp:parser.error('The reproductive figure export requires --node and --sharp.')
        from catalogue_presentation import revise_ethiopian_kales_reproductive
        revise_ethiopian_kales_reproductive(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_ethiopian_kales_flowering:
        if not args.node or not args.sharp:parser.error('The flowering figure export requires --node and --sharp.')
        from catalogue_presentation import revise_ethiopian_kales_flowering
        revise_ethiopian_kales_flowering(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_ethiopian_kales_vegetative:
        if not args.node or not args.sharp:parser.error('The leaf figure export requires --node and --sharp.')
        from catalogue_presentation import revise_ethiopian_kales_vegetative
        revise_ethiopian_kales_vegetative(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_ethiopian_kales_nursery:
        if not args.node or not args.sharp:parser.error('The nursery figure export requires --node and --sharp.')
        from catalogue_presentation import revise_ethiopian_kales_nursery
        revise_ethiopian_kales_nursery(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_ethiopian_kales_overview:
        from catalogue_presentation import revise_ethiopian_kales_overview
        revise_ethiopian_kales_overview(source_path,folder)
        raise SystemExit
    if args.revise_crotalaria_overview:
        from catalogue_presentation import revise_crotalaria_overview
        revise_crotalaria_overview(source_path,folder)
        raise SystemExit
    if args.revise_cowpea_overview:
        from catalogue_presentation import revise_cowpea_overview
        revise_cowpea_overview(source_path,folder)
        raise SystemExit
    if args.revise_cowpea_nursery:
        if not args.node or not args.sharp:parser.error('The nursery figure export requires --node and --sharp.')
        from catalogue_presentation import revise_cowpea_nursery
        revise_cowpea_nursery(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_cowpea_postharvest:
        if not args.node or not args.sharp:parser.error('The post-harvest figure export requires --node and --sharp.')
        from catalogue_presentation import revise_cowpea_postharvest
        revise_cowpea_postharvest(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_cowpea_seed:
        if not args.node or not args.sharp:parser.error('The seed descriptor figure export requires --node and --sharp.')
        from catalogue_presentation import revise_cowpea_seed
        revise_cowpea_seed(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_cowpea_fruit:
        if not args.node or not args.sharp:parser.error('The reproductive figure export requires --node and --sharp.')
        from catalogue_presentation import revise_cowpea_fruit
        revise_cowpea_fruit(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_crotalaria_postharvest:
        if not args.node or not args.sharp:parser.error('The post-harvest figure export requires --node and --sharp.')
        from catalogue_presentation import revise_crotalaria_postharvest
        revise_crotalaria_postharvest(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_crotalaria_seed_counts:
        if not args.node or not args.sharp:parser.error('The seed-count figure export requires --node and --sharp.')
        from catalogue_presentation import revise_crotalaria_seed_counts
        revise_crotalaria_seed_counts(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_crotalaria_fruit:
        if not args.node or not args.sharp:parser.error('The reproductive figure export requires --node and --sharp.')
        from catalogue_presentation import revise_crotalaria_fruit
        revise_crotalaria_fruit(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_crotalaria_flowering:
        if not args.node or not args.sharp:parser.error('The flowering figure export requires --node and --sharp.')
        from catalogue_presentation import revise_crotalaria_flowering
        revise_crotalaria_flowering(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_cowpea_flowering:
        if not args.node or not args.sharp:parser.error('The flowering figure export requires --node and --sharp.')
        from catalogue_presentation import revise_cowpea_flowering
        revise_cowpea_flowering(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_crotalaria_vegetative:
        if not args.node or not args.sharp:parser.error('The vegetative figure export requires --node and --sharp.')
        from catalogue_presentation import revise_crotalaria_vegetative
        revise_crotalaria_vegetative(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_cowpea_vegetative:
        if not args.node or not args.sharp:parser.error('The vegetative figure export requires --node and --sharp.')
        from catalogue_presentation import revise_cowpea_vegetative
        revise_cowpea_vegetative(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_amaranth_postharvest:
        if not args.node or not args.sharp:parser.error('The post-harvest figure export requires --node and --sharp.')
        from catalogue_presentation import revise_amaranth_postharvest
        revise_amaranth_postharvest(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_amaranth_shattering:
        if not args.node or not args.sharp:parser.error('The shattering figure export requires --node and --sharp.')
        from catalogue_presentation import revise_amaranth_shattering
        revise_amaranth_shattering(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.refine_amaranth_shattering_caption:
        from catalogue_presentation import refine_amaranth_shattering_caption
        refine_amaranth_shattering_caption(source_path,folder)
        raise SystemExit
    if args.revise_amaranth_architecture:
        if not args.node or not args.sharp:parser.error('The architecture figure export requires --node and --sharp.')
        from catalogue_presentation import revise_amaranth_architecture
        revise_amaranth_architecture(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_amaranth_flowering:
        if not args.node or not args.sharp:parser.error('The flowering figure export requires --node and --sharp.')
        from catalogue_presentation import revise_amaranth_flowering
        revise_amaranth_flowering(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.refine_amaranth_leaf_spacing:
        if not args.node or not args.sharp:parser.error('The figure refinement requires --node and --sharp.')
        from catalogue_presentation import refine_amaranth_leaf_spacing
        refine_amaranth_leaf_spacing(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_amaranth_vegetative:
        if not args.node or not args.sharp:parser.error('The vegetative figure export requires --node and --sharp.')
        from catalogue_presentation import revise_amaranth_vegetative
        revise_amaranth_vegetative(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_amaranth_nursery:
        if not args.node or not args.sharp:parser.error('The nursery figure export requires --node and --sharp.')
        from catalogue_presentation import revise_amaranth_nursery
        revise_amaranth_nursery(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_methods:
        revise_methods(source_path,folder)
        raise SystemExit
    if args.style_method_tables:
        style_method_tables(source_path,folder)
        raise SystemExit
    if args.revise_nightshade_nursery:
        revise_nightshade_nursery(source_path,folder)
        raise SystemExit
    if args.redesign_nightshade:
        if not args.node or not args.sharp:parser.error('The presentation build requires --node and --sharp for the matching 600 dpi PNGs.')
        from catalogue_presentation import redesign_nightshade
        redesign_nightshade(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_nightshade_vegetative:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import revise_nightshade_vegetative
        revise_nightshade_vegetative(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.refine_nightshade_variation:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import refine_nightshade_variation
        refine_nightshade_variation(source_path,folder,args.node,args.sharp)
        raise SystemExit
    if args.revise_nightshade_flowering:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import revise_nightshade_flowering
        revise_nightshade_flowering(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_nightshade_fruit:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import revise_nightshade_fruit
        revise_nightshade_fruit(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.refine_nightshade_fruit_colour:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import refine_nightshade_fruit_colour
        refine_nightshade_fruit_colour(source_path,folder,args.node,args.sharp)
        raise SystemExit
    if args.revise_nightshade_architecture:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import revise_nightshade_architecture
        revise_nightshade_architecture(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.remove_crop_summaries:
        from catalogue_presentation import remove_crop_summaries
        remove_crop_summaries(source_path,folder)
        raise SystemExit
    if args.revise_amaranth_overview:
        from catalogue_presentation import revise_amaranth_overview
        revise_amaranth_overview(source_path,folder)
        raise SystemExit
    if args.emphasize_nightshade_medians:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import emphasize_nightshade_medians
        emphasize_nightshade_medians(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.refine_nightshade_grouping:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import refine_nightshade_grouping
        refine_nightshade_grouping(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.revise_nightshade_postharvest:
        if not args.node or not args.sharp:parser.error('The figure export requires --node and --sharp.')
        from catalogue_presentation import revise_nightshade_postharvest
        revise_nightshade_postharvest(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.polish_nightshade_prose:
        from catalogue_presentation import polish_nightshade_prose
        polish_nightshade_prose(source_path,folder)
        raise SystemExit
    if args.refine_nightshade:
        if not args.node or not args.sharp:parser.error('The publication export requires --node and --sharp.')
        from catalogue_presentation import refine_nightshade
        refine_nightshade(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.consolidate_crops:
        if not args.node or not args.sharp:
            parser.error('Crop consolidation requires --node and --sharp for the matching 600 dpi PNG exports.')
        consolidate_crop_exhibits(source_path,folder,args.node,args.sharp,args.reuse_comparison_figures)
        raise SystemExit
    if args.contents_from:
        if not args.destination or folder.resolve()==source_path.parent.resolve():
            parser.error('Contents transfer needs a separate destination from the report source.')
        folder.mkdir(parents=True,exist_ok=True)
        transfer_contents(source_path,args.contents_from,folder/source_path.name)
        raise SystemExit
    review=CropFirst(source_path)
    review.route()
    review.reading_guide()
    review.fix_nursery_fragments()
    if not args.pilot:
        for i in range(len(CROPS)):
            if i != 2:
                review.profile_prose(i)
        review.authored_entry_prose()
    review.cowpea_prose()
    if not args.pilot:
        review.comparison_prose()
        review.editorial_checks()
        review.repair_amaranth_axis()
    review.save(folder/'vihiga-tlv-catalogue-revised.docx',folder/'crop-first-content-map.csv')
