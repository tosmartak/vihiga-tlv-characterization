# Catalogue refinement crosswalk

8 November 2026. This checkpoint compares the current Word catalogue with the verified local HTML companion, both based on scientific freeze v1.0.0. Exhibit numbers below refer to the current Word report. The approved chapter sequence and all unique scientific content carry forward.

## Inputs and reconciliation

| Source | Checked fingerprint |
| --- | --- |
| `outputs/catalogue/tlv_catalogue.html` | SHA-256 `87a7c69024e6dfb4c0573851492bdc1bd0eef60aba5d09ab2631d10765776f59` matches the earlier baseline copy. The Library attachment has the same reported size. Byte identity with that attachment remains unverified. |
| `data/external/catalogue/catalogue-c49-editorial.docx` | SHA-256 `934c054cae1500d0c6f5fd6e28afb952b11e7d863a895d64f294151c23ee0383`. The saved file differs from the initial C49 accepted Word fingerprint and is preserved as the working source. |
| C49 superseded print proof | Historical SHA-256 `169cf9f3795f3dc3102d2d583dd33e4efe4b6ba439c0766481e0dd19c5b5e125`. See the [recovery ledger](../outputs/catalogue/revision/cleanup-recovery.csv). |

Compared the current Word with the saved indexed precursor. The sole detected body-text difference is the accepted correction describing the A. cruentus comparison at bed-mean level. All 714 table-cell matrices, embedded image bytes and 17 comment texts and authors match. The current Word has no tracked insertions or deletions and no highlighted text. Its formatting and field state remain the source for subsequent edits. The indexed precursor is a distinct build artifact and is not a byte-for-byte copy of the accepted C49 Word file.

The detailed [exhibit inventory](../outputs/catalogue/revision/exhibit-crosswalk.csv) gives one row for each of 779 Word exhibits and 3,354 HTML components across all 12 chapters. The HTML count includes 1,442 tables, 371 figure elements, 607 SVGs and 934 expandable wrappers within the chapters. Nested panels and navigation wrappers are marked separately. Word rows identify the chapter, profile or subsection and exhibit number. HTML rows identify the nearest anchor and within-chapter position. Candidate links are topical pointers. An exhibit earns a duplicate or supplement classification only after its values and observation levels match.

The Library materialization failed on Windows at metadata installation because the supported helper calls an unavailable `os.setxattr`. The three screenshots were subsequently supplied inline and reviewed directly. They show the desired entry-by-setting matrices, the coded cowpea eye-colour and seed-shape tables, and the redundant cowpea seed-colour table and figure. The HTML path supplied with the screenshots points to the verified local original.

## Section-by-section disposition

| Word destination | Original HTML evidence | Presentation decision and protection |
| --- | --- | --- |
| 2.1 and 3.1, field design and identification | C01 design diagram, roster and dates. C02 assessment coverage, traits, repeat support and applicability. | Restore the study-design diagram where it explains the hierarchy of nursery batches, beds and subsamples. Keep the report’s exact sowing exceptions, full roster and applicable stage counts. Compare the HTML trait-level coverage registers with the body and the searchable companion before promoting any additional tables. |
| 3.2, nursery | C03 crop summaries, paired site comparisons, daily curves with support, threshold timing and fitted comparisons. | Keep the paired endpoint design and batch-specific tables. The Livokoi cumulative curve has a distinct time-course purpose and belongs with its detailed profile or a clearly scoped nursery explanation. Retain exact counts, observation windows, half-of-sown and half-of-recorded denominators, the Day 2 versus Day 3 clarification and model intervals. The daily detail remains searchable in the companion. |
| 3.3, vegetative traits and leaf geometry | C04 bed-level descriptor matrices, illustrated plant type and colour legends. C05 paired dimensions, kale inset and within-entry variance partition. | Restore useful categorical matrices from the existing HTML with the legend above each display. Remove a count table only if all states and denominators can be read from the figure. Restore the kale paired-sample inset where it explains the narrow breadth readings. Keep Tables 29, 33, 35, 39, 43, 46, 50, 54 and 58 in the main text pending complete figure coverage. The scatterplots display length and breadth, while these tables also carry paired ratios and within-bed spread. |
| 3.4, flowering and inflorescence | C06 event definitions, six-setting calendars, site contrasts, flower and stalk matrices and repeat-based stalk distributions. | Restore applicable bed-level categorical matrices, with changed choice availability explained alongside the affected display. Keep direct Season 1 stalk records separate from later repeats. Tables 61, 63, 65, 67, 69, 71, 73, 75 and 77 preserve same-bed intervals that a figure of event-date medians cannot reproduce. |
| 3.5, fruit and reproductive development | C06 later development dates and intervals. C07 pumpkin vine structure and later-season changes. C08 organ size, mass, counts and descriptor plots. | Restore useful paired dimensions, fruit length and mass, counts by sampling unit and the pumpkin Season 3 minus Season 2 comparison. Retain Season 1 direct values and the later repeated-plant basis separately. Preserve Wakamba Day 455, distinct spider plant blocks and the difference between calendar dates and same-bed intervals. Keep tables with additional measures or levels until complete representation is demonstrated. |
| 3.6, seed and seed-bearing organs | C07 plant architecture. C09 sampled organ counts, fruit and seed dimensions, nested spread and descriptor matrices. | Restore original height/canopy site contrasts and scatter, nightshade primary branches, and seeds per organ where they explain unique patterns. Apply the cowpea eye-colour and seed-shape matrix treatment only after verifying every bed response and the eye-colour choice change. Keep Tables 151 to 153 until among-fruit and within-fruit spread and their distinct denominators are fully represented. |
| 3.7, post-harvest | C09 seed-colour matrices, nightshade scored seed size and mass of 1,000 seeds. | Use the proven cowpea comparison below as the initial categorical check. Combine split amaranth panels and tables. Add estimated seeds-per-gram panels with exact setting medians and bed spans before moving the corresponding intact statistical tables. Preserve the distinction between scored nightshade seed size, seed dimensions and seed mass. |
| 3.8, consistency | C10 full 39-entry flowering trajectories and sensitivity ranges, signed contrasts, agreement and distinguishing responses. | Word Figure 57 selects one entry per crop. Tables 188 to 190 cover all 39 entries and name the omitted settings, including ties. Restore the all-entry range view where useful and keep the tables while the omitted-setting information remains unique. Preserve the signed site differences and the separation of comparable seasonal choice periods. |
| 4, crop and entry catalogue | C11 searchable entry profiles and comparison index, with stage links, bed dates and setting summaries. | Preserve all 39 main-body profiles, local comparisons, field calendars, within-bed spread and protocols. Consolidate only tables with compatible row keys and statistical levels in the same stage. Keep profile detail that the HTML does not supply. The searchable HTML remains a companion for detailed exploration. |
| 5 to 7 and references | C12 use, limits and future evaluation. | Preserve the full report’s literature-based Discussion, Conclusion, comments and source links. Keep the distinction between observed findings and future work requiring new data. |

## Exact checks and first changes

- Cowpea Figure 50 and Table 170 cover the same categorical distributions. The original HTML matrix at `#cowpea-seed-colour` has 72 labelled bed marks. All 24 entry-by-setting count vectors exactly match Table 170 after decoding its four response codes. Wakamba at Emmaloba in Season 2 has Cream + Grey black in Block 1 and Black + Cream + Grey in Blocks 2 and 3. Brown and tan is one questionnaire choice. A true multiple selection uses a split swatch. Use a descriptive legend above the display. Remove the duplicate table from the body after checking the replacement figure, and omit it from the supplement.
- Word Figures 47 and 48 cover two sets of amaranth entries and display mass of 1,000 seeds only. Tables 166 and 167 have matching columns and alternating mass and estimated seeds-per-gram rows. Together they cover 13 entries, six settings and two measures, or 156 setting-by-measure cells. Present all entries as one numbered panel set with separate measure scales. Move the complete merged table to the supplement only after its medians, ranges and units match the in-text panels. A single multi-page table may repeat its header.
- Show changed choice availability near the affected matrix. Retain exact states, block order, unanswered values and eligibility. Remove repeated colour codes where named swatches suffice. Preserve semantic letters where they distinguish non-colour classes.
- Keep report-only content. Treat the HTML’s 71 full categorical matrices and its detail tables as evidence candidates, with separate checks for display overlap and data overlap. Keep statistically richer tables in the body where a figure covers only some measures or uses a different observation level.
- Cowpea Tables 155 and 156 match the original eye-colour and seed-shape matrices exactly. Each comparison matched 72 individual bed records against the frozen seed evidence and all 24 setting count vectors against Word. The 24 Season 1 eye responses were Eye absent. The 48 later responses were Cream-white, an option first offered in Season 2. For seed shape, the 45 Ovoid and 27 Rhomboid responses preserve Wakamba’s site-specific pattern. Keep the availability note beside the eye-colour display.
- The 156 descriptor tables in the 39 entry profiles contain 1,854 setting cells. All match the corresponding entry slices of the HTML bed matrices after reconciling descriptor wording and the two Red stem crop qualifiers. This establishes response equivalence. A replacement within a profile still needs to keep the responses, denominators and stage context readable on their own.
- In the main Results, all 444 count cells in the seven grouped vegetative tables (30, 31, 37, 41, 48, 52 and 56) and all 816 count cells in the 29 single-descriptor tables match their corresponding HTML matrices. This check includes the post-harvest tables. Preserve the distinct seasonal choice availability tables and shared-response summaries until their information has a clear replacement in the relevant section.
- Word Table 2 matches the 39 entries and eight crop totals in the HTML `#entries` roster. The two Red stem form identifiers are crop-specific qualifiers. Word Table 1 also retains individual sowing-date exceptions, while the HTML `#calendar` gives the first and last dates in each setting.
- Word Tables 7 to 24 match the HTML entry nursery tables for all 234 batch counts, percentages and first and last new-germination days, and all 234 sets of the three published threshold intervals. The HTML adds 10% of seeds sown and the daily series. Two mean-day values are displayed differently at one decimal because both exact means are halfway between the possible display values. The daily counts give 3.85 days (231 divided by 60) for Corchorus olitorius GBK 054103M1 at Emmaloba in Season 1, displayed as 3.9 in Word and 3.8 in HTML. They give 5.45 days (436 divided by 80) for Mtere 011002 at Essunza in Season 2, displayed as 5.5 in Word and 5.4 in HTML. Use the underlying batch means and a common display precision in any revised exhibit.
- Chapter 4 preservation covers 1,609 body rows in 522 tables. The rows comprise 1,012 field estimates, 15 additional pumpkin spread rows, 309 descriptor rows, 234 nursery records and 39 crop-opening rows. The profile within-fruit value uses the median of bed means of three fruit IQRs. Main Seed Tables 152 and 153 use the median of all nine fruit IQRs in a setting. Preserve these distinct summaries and the separate among-fruit estimator. The 52 part-numbered tables represent 21 logical tables whose compatible pieces can continue naturally with repeated headers.

## Verified post-harvest exhibit map

The numbering below is local to the post-harvest proof and its supplement. Each numerical figure shows two measures, six settings and every entry in that crop. For each entry and setting, a point marks the median of three beds and the capped line spans their observed minimum and maximum. Estimated seeds per gram is calculated for each bed as 1,000 divided by its measured 1,000-seed mass in grams. The supplement preserves the exact values and all 78 rows across eight tables. The nine categorical figures show 738 individual bed observations in questionnaire block order. The original tables and figures refer to the current integrated Word.

| Crop or scope | Current integrated Word | Post-harvest proof |
| --- | --- | --- |
| All eight crops | Table 162 | Table 1, retained in the main section |
| African nightshade | Figure 46, Tables 163 to 165 | Figure 1 and Supplementary Table S1 for both mass measures, Figure 2 for colour, Figure 3 for scored seed size |
| Amaranth | Figures 47 and 48, Tables 166 to 168 | Figure 4 and Supplementary Table S2 for both mass measures, Figure 5 for colour |
| Cowpea | Figures 49 and 50, Tables 169 and 170 | Figure 6 and Supplementary Table S3 for both mass measures, Figure 7 for colour |
| Crotalaria | Figure 51, Tables 171 and 172 | Figure 8 and Supplementary Table S4 for both mass measures, Figure 9 for colour |
| Ethiopian kales | Figure 52, Tables 173 and 174 | Figure 10 and Supplementary Table S5 for both mass measures, Figure 11 for colour |
| Jute mallow | Figure 53, Tables 175 and 176 | Figure 12 and Supplementary Table S6 for both mass measures, Figure 13 for colour |
| Pumpkin | Figure 54, Tables 177 and 178 | Figure 14 and Supplementary Table S7 for both mass measures, Figure 15 for colour |
| Spider plant | Figure 55, Tables 179 and 180 | Figure 16 and Supplementary Table S8 for both mass measures, Figure 17 for colour |
| Seasonal choice changes | Table 181 | Captions of Figures 9 and 13 retain the two choice changes |

The nine categorical count tables are represented by the bed matrices and are omitted from the supplement. The main proof and the supplement are separate review files. Supplementary callouts are plain text at this checkpoint. Add native cross-references and refresh the figure and table lists when integrating the approved changes.

## Seed and flesh descriptor exhibit map

The three-page section proof uses local numbering. It preserves the original bed-by-setting matrix structure and verifies 216 setting vectors and 648 bed records against the current Word, frozen evidence and original HTML.

| Current integrated Word | Proof destination |
| --- | --- |
| Table 154, amaranth seed shattering | Figure 1 |
| Table 155, cowpea seed eye colour | Figure 2, with a cream swatch and a distinct Eye absent mark |
| Table 156, cowpea seed shape | Figure 3 |
| Table 157, shared pumpkin traits | Table 1, retained |
| Tables 158 to 160, pumpkin flesh colour, flavour and moisture | Figures 4 to 6 |
| Table 161, offered choices | Cream-white availability is stated with Figure 2. Review the remaining unchanged choice information during section integration. |

## Revision-folder inventory at C54

| Class | Material | Disposition |
| --- | --- | --- |
| Delivery and verification | Current Word, accepted PDF, chapter proof and manifest, exhibit crosswalk and the future revised report, supplement and print proof | Preserve current hashes and keep one clearly identified reviewed version per deliverable after the new version is accepted. |
| Build inputs and evidence | Stage and synthesis evidence JSONs and accepted stage Word proofs, Chapter 4 inputs, scripts under `scripts/04-analysis/` | Keep where the builders expect them. These are dependencies and verification evidence. |
| Baseline and provenance | `revision/baseline/`, 101 files and about 32 MiB, including the archive manifest | Protected. Leave intact. |
| Print and QA | `revision/print-proof/`, 978 files and about 204 MiB at inventory, including accepted PDFs, intermediate PDFs and review images | Preserve accepted proofs, final comparison pages and required index inputs. Classify duplicate rasters and trial layouts by exact path and dependency before a recoverable move. |
| Ambiguous helpers and diagnostics | Local choice probes, headings checks and reference-raster helpers | Preserve until their origin, unique content and dependencies are established. |

This table records the C54 inventory. See the [revision guide](../outputs/catalogue/revision/README.md) for the current file layout and recovery instructions.

## Integrated refinement checks

| Review item | Implementation and evidence |
| --- | --- |
| Section order and entry coverage | The chapter order and all 39 profile headings are retained. Profiles remain in the body under their crop headings. The old 1,609 rows are represented by 1,300 table rows and 309 descriptor rows in 156 figures. |
| Source-to-output traceability | The exhibit crosswalk retains the original HTML inventory and records the revised Word destination of each original exhibit. The original and revised exhibit numbers differ. |
| Useful original visual evidence | Restored 11 original views covering study design, the Ethiopian kales inset, reproductive geometry and counts, maturity mass, plant architecture, counts per organ and the six Livokoi curves. The pumpkin change explanation identifies eight of ten comparisons and preserves the Emmaloba accession example and separate seasonal beds. |
| Bed response equivalence | Twenty-five field matrices represent 798 setting vectors and 2,394 bed responses. Six seed and flesh matrices represent 216 setting vectors and 648 bed responses. The post-harvest and profile matrices cover all their original count cells. Legends identify complete choice labels above the marks, using split swatches for multiple selections and letters for non-colour classes. |
| Numerical supplementation | S1 to S8 retain the paired mass measures. S9 preserves all 72 variance shares shown in the three plotted components. S10 to S16 retain 366 reproductive event summaries. S17 to S24 preserve flowering dates and 224 same-bed first-to-50% interval summaries. S25 to S31 preserve 554 same-bed reproductive interval summaries, including negative intervals, and keep structural non-applicability explicit. Wakamba's Day 455 event and the 380- and 404-day interval endpoints remain labelled. S32 to S36 hold all 468 named-entry site contrasts across four outcomes and three seasons. The duplicate first-flowering site-difference tables are consolidated there. |
| Numerical tables retained | The row-level crosswalk records why tables remain. The leaf setting tables retain paired ratios, ranges and within-bed IQRs in a compact display. Replacing them would require six separate metric and spread views for every crop, in addition to the existing paired-dimension panels. The nested pumpkin seed tables retain their distinct sampling levels. Other retained tables carry protocol differences, sample support, missingness or exact omission ties. |
| Compatible layout consolidation | The split amaranth nursery, leaf and flowering figures are consolidated to one numbered figure per comparison. In Chapter 4, 52 parts become 21 naturally continuing tables. Six amaranth table pairs and nine further Results groups are joined within their own topics. Repeated headers retain the setting keys. |
| Seasonal choices | Captions retain the six changes that affect interpretation. Unchanged choice menus remain in the questionnaires and data dictionary. Main comparisons retain separate choice periods where they apply. |
| Companion evidence | The nursery companion retains all 124 pairwise comparisons under `#nursery-entry-contrasts-2`, `-3`, `-4`, `-6`, `-7` and `-8`. C55 adds the full contrasts to S38–S43 and the full-model and sensitivity p-values to S37. Routine daily counts and 10% crossing details stay searchable with the accompanying support and timing definitions. |
| Consistency synthesis | The all-entry range figure presents all 39 entries. The corresponding combined table keeps omitted settings and ties. The crop response-pattern table adds all 65 comparable questions and six questions with changes in available choices. It complements the selected pairwise agreement statistics. |
| Safe recovery | The [revision guide](../outputs/catalogue/revision/README.md) identifies the retained files and links the history of archived and recycled outputs. The governed source fingerprints and the accepted C49 report remain protected. |
| Final page flow and legends | The C54 Word retains all C53 table cells and plot data. It places the keys above 39 retained numerical figures, lets subsections flow, keeps short entry groups intact in continued tables and includes References and Supplementary tables in Contents. |

## Screenshot checks for the crop-first candidate

The three supplied screenshots were checked against the local companion and the accepted C55 exhibits. The four descriptor matrices sit beside the relevant crop results in the crop-first report as Figures 20, 90, 91 and 93. The companion retains the counts, offered choices and individual bed records. The [crop-first content map](../outputs/catalogue/revision/crop-first-content-map.csv) records the final destinations.

| Screenshot evidence | Verification | C55 exhibit |
| --- | --- | --- |
| Amaranth branching pattern | Each tile is one bed, with Blocks 1 to 3 ordered left to right within each setting. The matrix covers 13 entries and 234 beds. The companion also lists the offered but unobserved `No branches` choice. | Figure 14 |
| Cowpea seed eye colour and seed shape | Each descriptor covers four entries and 72 beds. All 24 Season 1 beds recorded Eye absent. Cream-white entered the choice list in Season 2 and was recorded on all 48 later beds. For seed shape, Wakamba recorded Rhomboid on all nine Emmaloba beds and Ovoid on all nine Essunza beds. | Figures 82 and 83 |
| Cowpea seed colour tiles and setting counts | The count table summarises the same 72 beds shown in the figure. The bed matrix retains block identity and the complete response for each bed. Brown and tan and Grey black are each single choices. Wakamba recorded Brown and tan on three beds, Cream with Grey black on seven, and Black with Cream and Grey on eight. In Season 2 at Emmaloba the latter two combinations occurred on one and two beds respectively. | Figure 93 |
