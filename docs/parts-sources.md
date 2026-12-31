# Parts sources and coverage

Each code has a bilingual dossier linked from the search result. The index lists model and category matches; the dossier preserves each source row, machine types, known details, source title and exact PDF page. The offline copy includes all the dossiers and their native permalinks. Opening external sources still requires a connection.

Optional `replacements` rows are directed source citations. At least one of `from` (original) and `to` (substitute) is independently indexed; an endpoint without a dossier is shown as a code, not as a fabricated fiche. The kinds `replacement`, `kit`, and `equivalent` are not interchangeable. `types` is the documented scope (empty when unspecified); any separate evidence for that scope is listed under `scope_urls`. The reverse view identifies the original reference in the same documented relationship and does not assert the reverse operation. Codes listed for the same model, near matches, and different variants do not establish substitution. A missing replacement means none is documented in the sources used here, not that none exists.

[`data/parts.json`](../data/parts.json) is a historical service-part index. A row means the cited source lists that code in the stated scope. It does **not** establish current availability, serial-level fit, interchangeability, or suitability as an upgrade. `sources[].types` describes the publication as a whole; it does not mean every part fits every listed type. PDF sources (default `kind`) require `pages`, and every associated `parts[].page` is the one-based PDF viewer page, not necessarily the printed page number. Exact public service articles (`kind: html`) and inspectable archived lookup records (`kind: snapshot`) use their source URL, not a fictional page number; the latter are visibly historical and not current OEM fit results. Model-specific firmware documentation (`kind: firmware`) likewise has no page number and is labelled as firmware support only. External options (`kind: accessory`), such as pens, AC adapters and removable battery options, require a separate exact compatibility citation and are not internal service rows. `parts[].scope_urls` links the exact model/type crosswalk or supplemental FRU evidence without asserting a replacement. Optional English and Spanish details are normalized facts, not manufacturer descriptions.

A `specimen` citation records a manufacturer-marked part on one identified computer, not every configuration of the named model. An `option` citation requires a separate exact association between that model or variant and the manufacturer offering before the offering-to-FRU crosswalk is used. Neither source kind is a service BOM or a substitution claim. Photos are linked, not embedded.

## Current coverage: 653 of 666 model entries

The index contains **32,847 distinct codes**, of which **24,150** have a non-recovery citation, and **66,885 evidence rows**, including 11,775 recovery references. Coverage means at least one cited reference, not a complete bill of materials. Each model is counted once: **346** PDF, **215** service web, **43** initial battery certification, **23** historical lookup, **2** firmware-only, **3** photographed specimens, **7** documented options, **6** accessories only apart from AC-only, and **8** external AC adapters only. Without those eight adapter-only models, coverage is **645 of 666**.

### Latest source expansion (653-model edition)

- **Rare IBM models:** 26 associations for ten previously unindexed models. A [photographed 530CS](https://ret.rocks/index.php/thinkpad-2-3-5-6-7-8xx/500-series/530cs) shows IBM FRU `85G9158` in a `2605-1FP` specimen: it is the internal NiMH bridge battery, not the main battery. The 230Cs keyboard `84G8490` and 330C internal adapter `66G8170` are likewise specimen observations, not service lists; their exact specimen suffixes were unreadable. The 235, 315D, 535 series and i Series 1512/1552 use joins between an exact IBM product offering and the separate [IBM part-number crosswalk](https://eprm.ardent-tool.com/eprmx/12545.htm) or [IBM option service table](https://eprm.ardent-tool.com/epr2e/6490.htm). They describe offered components, not factory fit. No partner-only corroborating links, photos or scans are redistributed.
- **Power Series 820 and 850:** Reinspection of the [820 (6040)](https://bitsavers.org/pdf/ibm/pc/thinkpad/ThinkPad_820/30H2388_820_HMM_199507.pdf#page=21) and [850 (6042)](https://bitsavers.org/pdf/ibm/pc/thinkpad/ThinkPad_850/30H2383_850_HMM_199507.pdf#page=21) manuals adds 49 records, plus five image-confirmed transcription corrections for the 850. The corrected FRUs are not replacements for the erroneous strings. No parts were projected to 821/822/823/851 from the earlier editions.
- **Lenovo E570 and E575:** The [E570](https://download.lenovo.com/parts/ThinkPad/e570_fru_bom_20170605.pdf) (`20H5`/`20H6`/`20H7`) and [E575](https://download.lenovo.com/parts/ThinkPad/e575_fru_bom_20170605.pdf) (`20H8`) June 2017 lists supply 693 scoped citations after removing nine verifiably identical printed repeats; 92 are recovery rows. Intel and AMD boards and thermal assemblies remain separate. Earlier historical citations are retained.
- **Lenovo depth:** 1,457 further model/code pairs from 16 sources, including the [T570](https://download.lenovo.com/parts/ThinkPad/t570_20h9_20ha_frubom_20170428.pdf) (`20H9`/`20HA`), [X1 Carbon Gen 5](https://download.lenovo.com/parts/ThinkPad/x1_carbon_5th_gen_frubom_20170509.pdf) (`20K3`/`20K4`), [E470](https://download.lenovo.com/parts/ThinkPad/e470_fru_bom_20170605.pdf) (`20H1`/`20H2`) and [E475](https://download.lenovo.com/parts/ThinkPad/e475_fru_bom_20170605.pdf) (`20H4`). Eight ambiguous E470 planar IDs were withheld, and P51s-labelled rows were not projected onto T570. Lenovo's service article supplies the identity of the misleadingly titled X1 Carbon Gen 4 PDF. Fifty rows identify exact external options rather than internal parts.
- **Combined change:** 1,218 distinct codes added (1,126 non-recovery), five erroneous codes removed, and 2,228 new model/code pairs. No substitution claims were added. Two existing equivalence citations can now link to the independently indexed panel `01ER058`.

### Previous expansion (643-model baseline)

- **IBM 345C and 345CS (2610):** The [IBM EPRM parts table, mirrored by Ardent Tool](https://eprm.ardent-tool.com/epr2a/3898.htm), names the TFT `39H1865` for the 345C and DSTN `39H1864` for the 345CS. Each has its own top cover; three further codes explicitly name both models. The ambiguous base-cover and speaker labels and parenthetical board identifier were not used.
- **IBM 730TE (2524):** The [730TE service chapter](https://eprm.ardent-tool.com/epr2b/4549.htm) links a [29-row service list](https://eprm.ardent-tool.com/epr2b/4550.htm), with regional notes and separate external rows. This adds a citation for the existing pen door and 28 other references for the 730TE. It does not expand the 730T from the earlier pen-door notice.
- **Lenovo display components:** The [service matrix](https://seservice.lenovo.com/static_file/tape/tape.html) ties four bezel kits to A485 types `20MU`/`20MV` and two bezel codes to Intel T14s Gen 1 types `20T0`/`20T1`. Conflicting labels for `5CB0S95443` are not merged. The matched external batteries for A485 do not establish its internal battery FRU.
- **Lenovo external options:** The [official archived 2019–2020 Options Compatibility Matrix](https://download.lenovo.com/pccbbs/options_iso/ocm_2019_2020.xlsx), announced in [UM006391](https://support.lenovo.com/us/en/accessories/um006391), supplies exact machine-type/option joins. Separate Lenovo service sheets identify the option's service part. This adds external pen references for the L390 Yoga, 11e Yoga Gen 6 and X1 Yoga Gens 4 and 5, plus external AC options for 14 models. Compatibility does not establish a factory-installed configuration or a substitute for an integrated component.

### Previous expansion (627-model baseline)

- **X1 Tablet (2nd Gen):** 391 rows for `20JB`/`20JC`, from Lenovo’s [nine-page service BOM](https://download.lenovo.com/parts/ThinkPad/x1tablet_mt20jb_20jc_frubom_20170601.pdf). Includes 55 recovery references; two complete external docks were excluded. No FRUs were copied from the first generation.
- **IBM 730T and 730TE:** [H132971](https://download.lenovo.com/pccbbs/ta_ibm_tips/h132971.txt) directly identifies the standalone pen door `39H6021` for both models of type `2524`. It is not a despiece for the tablets, and the change to the contents of the old cover kit does not establish a general replacement relation.
- **Lenovo battery certification:** 138 evidence rows across 44 models, using the [Battery Information Finder](https://www.lenovo.com/content/dam/lenovo/site-design/esg-document-library/global/battery-msds/BatteryInformationFinder.xlsx), edition dated 2026-12-16. The exact machine type and battery assembly are matched before assigning a service FRU. This establishes provision in the initial certification, not a complete service list, current availability or serial-level fit. The X13s `5B10W51879` and T1g Gen 9 `5B11M90165` rows explicitly cite the separate safety sheet that supplies the FRU; their workbook entries alone do not provide the exact FRU. Retail and ambiguous assembly IDs are excluded.
- **External styluses:** 36 rows cite Lenovo’s [Digital Pen 2 service sheet](https://support.lenovo.com/us/en/accessories/acc500266-lenovo-digital-pen-2-overview-and-service-parts) and the separate option-specific PSREF compatibility guide. X1 Titanium Yoga Gen 1 and X13 Yoga Gen 2 Intel gain accessory evidence only. A compatible pen is not the replacement for an integrated or rechargeable stylus.

### Models with no verified parts evidence

- **13 models:** `220`, `320`, `330cs`, `550bj`, `555bj`, `700t`, `821`, `822`, `823`, `851`, `i-series-1780`, `i-series-1781`, `x201si`. The relevant table from the IBM Japan 550BJ service manual `SY88-3016-00` has not been located. Power Series announcements identify later machines but do not assign individual FRUs to them. Family names, firmware scope and neighboring models' manuals are not evidence of fit. A model-specific service manual or public bulletin with named FRUs can fill these gaps.

The eight models with **only external AC adapter evidence** are `e485`, `e490`, `e585`, `e590`, `l390`, `l590`, `p72` and `x1-nano-gen-1`. A Lenovo-authorized machine-type/model service export with reuse permission could fill in internal parts here and improve depth for other sparsely documented models.

### Previous expansion (579-model baseline)

- **Battery firmware only:** Four exact FRUs are cited for the A285 ([N20FU03W](https://download.lenovo.com/pccbbs/mobiles/n20fu03w.txt)), X13 Yoga Gen 1 ([N2UBR01W](https://download.lenovo.com/pccbbs/mobiles/n2ubr01w.txt)) and X9-15 Gen 1 Aura Edition ([N4CBR01W](https://download.lenovo.com/pccbbs/mobiles/n4cbr01w.html)). The separate `firmware` source kind does not claim fit, as-built configuration or substitution. Lenovo's [multi-model N2TBR09W release](https://download.lenovo.com/pccbbs/mobiles/n2tbr09w.html) lists systems and FRUs separately, so none of those FRUs were assigned to models from that release.

- **Classic and early ThinkPads:** 9,861 additional rows across 103 models from exact tables and notices. G40/G41 base-cover variants are indexed from the separately labelled rows in the [IBM maintenance manual](https://ps-2.kev009.com/pccbbs/mobiles_pdf/39t6188.pdf#page=146), and the R60i battery [advisory](https://download.lenovo.com/lenovo/content/batt/082009/LandingPage.html) is cited as an advisory, not a replacement recommendation. The 315D is not included on the strength of a mirror filename: the ThinkPad 310 manual's FRU sections do not document 315D type `2600-70J`.
- **2017 Lenovo service BOMs:** 3,232 rows across T470 (`20HD`, `20HE`), T470p, T470s (`20HF`, `20HG`), P51 (`20HH`, `20HJ`), ThinkPad 13 Gen 2 and ThinkPad 25. Later service resources for other types do not extend the PDF's scope.
- **Public Lenovo web evidence:** 648 rows across 208 additional models, mostly selected bezels, adhesives and thermal service materials from the [service matrix](https://seservice.lenovo.com/static_file/tape/tape.html), plus two bottom covers from [HT509835](https://support.lenovo.com/tt/en/solutions/ht509835-thinkpad-l480l490-may-be-difficult-to-dock-using-the-thinkpad-pro-docking-station-40ah). For example, `5CB1S55656` is a bezel for the T14 Gen 7 AMD's documented RGB-camera/FHD configuration. These citations are not full parts lists for recent machines.
- **Historical lookup evidence:** 71 selected hardware observations for 29 otherwise uncovered models, with the exact queried type and a link to the [pinned 2018 archive](https://github.com/libthinkpad/libthinkpad.github.io/tree/0e243413aa8734ce0fc8b0c670c20e90efc4ae43/fru/raw). e.g. the 11e 4th Gen rows refer only to type `20HT`. These are a small curated selection, not a live check or a redistribution of the raw lookup database. No original vendor text, photos, schematics, or binaries are included.
- **Directed relationships:** 132 replacement citations, 16 conditional kit citations and 140 equivalent citations. Lenovo [HT508472](https://support.lenovo.com/gb/en/solutions/ht508472-when-power-button-related-parts-are-un-purchasable-order-the-corresponding-matched-substitution-part-thinkpadt470s) lists matched T470s power-button kits for cases where the original is not orderable, not general interchangeability among the components. Part numbers in separate product/FRU lists are not cross-joined; vendor documents which only direct readers to Parts Lookup do not add coverage. A current, broad MT/MTM export would require Lenovo-authorized access and permitted reuse.

### Previous expansion (230-model baseline)

- **Lenovo expansion:** 14,380 rows across 39 new model IDs, from 40 official PDFs and 41 exact source/model scopes. This includes the E431 touch and non-touch scopes, E435, S431, the original X1, and multiple ThinkPad 11e, X, T and P series models. The [Lenovo system service parts index](https://support.lenovo.com/kr/ko/solutions/pd100192) lists many of these editions. Printed type headings and physical rows take precedence over download filenames and catalogue family names.
- **IBM and early Lenovo expansion:** 5,918 rows across 130 newly covered model IDs, from 52 hardware maintenance manuals. Model variants were tied to identified sections, machine types or configuration rows. Covers, for example, the ThinkPad 760/765/770 models and IBM/Lenovo A, R, T and X series; a shared HMM was not treated as blanket fit. OEM PDFs are primary; [ThinkPads.com](https://thinkpads.com/support/hmm/thinkpad-hmm.html) and kev009 are historical mirrors for editions whose manufacturer URL was not usable. PDF page citations link to the edition actually checked.
- **Substitution evidence:** 126 directed replacements and 138 separately classified equivalents touch at least one indexed code. There are 155 rows with documented machine types. For example, [Lenovo Z60m PD002051](https://support.lenovo.com/us/en/documents/pd002051) records `26R9575` → `41V9756`, and [Lenovo X60 Tablet PD002515](https://support.lenovo.com/us/en/documents/pd002515) records `41V9756` → `42W2900` in a different scope. The catalogue does not chain them. Part-level [Lenovo Parts Lookup](https://support.lenovo.com/us/en/parts-lookup?partid=00hm661) equivalents are not supersessions. Replacements unrelated to indexed codes, including conditional T470s kits whose endpoints are not indexed, were not imported as unsupported model associations.

## Earlier batch: 18 Lenovo service lists

These editions contribute 7,247 indexed rows from 7,387 candidates.

| Model and source | Machine types in that publication | Indexed |
| --- | --- | ---: |
| [E430 Intel](https://download.lenovo.com/parts/ThinkPad/e430_intel_fru_bom_20140313.pdf) | `3254` | 440 |
| [E440](https://download.lenovo.com/parts/ThinkPad/e440_fru_list.pdf) | `20C5` | 457 |
| [E530 Intel](https://download.lenovo.com/parts/ThinkPad/e530_intel_fru_bom_20140311.pdf) | `3259` | 509 |
| [E535](https://download.lenovo.com/parts/ThinkPad/e535_fru_list_20130425.pdf) | `3260` | 498 |
| [E540](https://download.lenovo.com/parts/ThinkPad/e540_fru_bom_20140728.pdf) | `20C6` | 469 |
| [E545](https://download.lenovo.com/parts/ThinkPad/e545_fru_bom_20150224.pdf) | `20B2` | 368 |
| [E550](https://download.lenovo.com/parts/ThinkPad/e550_frubom_20160114.pdf) | `20DF`, `20DG` | 559 |
| [E555](https://download.lenovo.com/parts/ThinkPad/e555_fru_bom_20150331.pdf) | `20DH` | 399 |
| [L530](https://download.lenovo.com/parts/ThinkPad/l530_fru_list_20130819b.xlsx.pdf) | `2478`, `2479`, `2481` | 384 |
| [Helix (1st Gen)](https://download.lenovo.com/parts/ThinkPad/thinkpad_helix_fru_bom_20150409.pdf) | `3697`, `3698`, `3700`, `3701`, `3702` | 319 |
| [Helix (2nd Gen)](https://download.lenovo.com/parts/ThinkPad/tp_helix_frubom_20160114.pdf) | `20CG`, `20CH` | 585 |
| [ThinkPad 10 (1st Gen)](https://download.lenovo.com/parts/ThinkPad/tp10_frubom_20150126.pdf) | `20C1`, `20C3` | 195 |
| [ThinkPad 10 (2nd Gen)](https://download.lenovo.com/parts/ThinkPad/tp10-2_frubom_20151123.pdf) | `20E3`, `20E4` | 229 |
| [ThinkPad 8](https://download.lenovo.com/parts/ThinkPad/tp8_frubom_20150520.pdf) | `20BN`, `20BQ` | 103 |
| [Tablet 2](https://download.lenovo.com/parts/ThinkPad/tp_tablet2_fru_bom_20140702.pdf) | `3679`, `3682` | 431 |
| [S1 Yoga](https://download.lenovo.com/parts/ThinkPad/tp_yoga_fru_bom_20150216.pdf) | `20CD`, `20C0` | 415 |
| [Yoga 14 (1st Gen)](https://download.lenovo.com/parts/ThinkPad/tp_yoga14_frubom_20151130.pdf) | `20DM`, `20DN` | 512 |
| [X1 Yoga (1st Gen)](https://download.lenovo.com/parts/ThinkPad/x1yoga_frubom_20160720.pdf) | `20FQ`, `20FR` | 375 |

- The E430 and E530 Intel editions are indexed only for the types they print. Both list four AMD CPU references; those eight source rows were withheld rather than treating them as evidence of Intel-model fit. Compatible AMD-model associations remain separately sourced. The E550 support page groups E550 and E550c, but the parts PDF lists `20DF` and `20DG`, not `20E0`, the E550c type in the [hardware maintenance manual](https://download.lenovo.com/pccbbs/mobiles_pdf/e550_hmm_en_sp40a27128_02.pdf).
- The 2015 Yoga 14 list covers `20DM`/`20DN`, as corroborated by [Lenovo's Yoga 14 first-generation support page](https://support.lenovo.com/us/en/solutions/ht516145). The later `20FY` list remains grouped under Yoga 460. Lenovo [identifies `20FQ`/`20FR` as X1 Yoga (1st Gen)](https://support.lenovo.com/th/th/solutions/HT510691) despite the older PDF's “X1 Carbon Yoga” wording.
- The tablet and second-generation Helix lists also print rows marked for NEC variants. Sixty-six such rows are not presented as ThinkPad fit. Five visually centered display codes in the first ThinkPad 10 PDF were matched to their grid cells before applying that exclusion; published display notes distinguish digitizer and NFC. Across the batch, 51 identical repeated rows were collapsed, and nine applications and six complete external docks were excluded. The Helix docking cable and dock I/O board remain searchable as separately documented service components.
- Lenovo [X131e Intel](https://download.lenovo.com/parts/ThinkPad/x131e_intel_fru_list_20130311.pdf) and [X140e](https://download.lenovo.com/parts/ThinkPad/x140e_fru_bom_20150210.pdf) parts PDFs were located. Those two model entries are not in the catalogue, so their references were not attached to any other model.

## Previous batch: thirteen additional service lists

These editions contribute 5,958 indexed rows from 5,966 candidates.

| Model and source | Machine types in that publication | Indexed |
| --- | --- | ---: |
| [E460](https://download.lenovo.com/parts/ThinkPad/e460_intel_frubom_20151030.pdf) | `20ET`, `20EU` | 393 |
| [E560/E560c](https://download.lenovo.com/parts/ThinkPad/e560_intel_frubom_20160512.pdf) | `20EV`, `20EW`, `20FO` | 393 |
| [L560](https://download.lenovo.com/parts/ThinkPad/l560_frubom_20160119.pdf) | `20F1`, `20F2` | 320 |
| [P40 Yoga](https://download.lenovo.com/parts/ThinkPad/p40_yoga_frubom_20170424.pdf) | `20GR`, `20GQ` | 363 |
| [T460p](https://download.lenovo.com/parts/ThinkPad/t460p_frubom_20160119.pdf) | `20FW`, `20FX` | 345 |
| [T550](https://download.lenovo.com/parts/ThinkPad/t550_frubom_20160115.pdf) | `20CK`, `20CJ` | 637 |
| [Twist S230u](https://download.lenovo.com/parts/ThinkPad/s230u_fru_list_20140110.pdf) | `3347`, `20C4` | 251 |
| [W530](https://download.lenovo.com/parts/ThinkPad/w530_fru_list_20131007.pdf) | `2436`, `2441`, `2447` | 1,127 |
| [W550s](https://download.lenovo.com/parts/ThinkPad/w550s_frubom_20160114.pdf) | `20E1`, `20E2` | 599 |
| [X1 Carbon (3rd Gen)](https://download.lenovo.com/parts/ThinkPad/x1carbon_3_frubom_20150106.pdf) | `20BS`, `20BT` | 348 |
| [X230 Tablet / X230i Tablet](https://download.lenovo.com/parts/ThinkPad/x230t_fru_bom_20140421.pdf) | `3434`–`3438`, `3441`, `3442` | 379 |
| [Yoga 12](https://download.lenovo.com/parts/ThinkPad/tp_yoga12_frubom_20150202.pdf) | `20DL`, `20DK` | 406 |
| [Yoga 460 / Yoga 14 (20FY)](https://download.lenovo.com/parts/ThinkPad/460_yoga_frubom_20170424.pdf) | `20EL`, `20EM`, `20FY` | 397 |

- The X1 Carbon PDF heading says “Gen 2”, but its printed `20BS` and `20BT` are the [third generation in Lenovo's support catalogue](https://pcsupport.lenovo.com/us/en/products/laptops-and-netbooks/thinkpad-x-series-laptops/thinkpad-x1-carbon-20bs-20bt/20bt). The [X230 Tablet maintenance manual](https://download.lenovo.com/pccbbs/mobiles_pdf/x230tablet_x230itablet_hmm_en_0b48730_02.pdf) spells out the type numbers abbreviated in the parts list; it is not the standard X230 list.
- E560/E560c and X230 Tablet/X230i Tablet retain the scope of each grouped edition. The Yoga 460 list also names Yoga 14 type `20FY`, not every Yoga 14; the [Lenovo parts index](https://support.lenovo.com/us/en/solutions/pd100829-system-service-parts-thinkpad-p40-yoga-yoga-14-type-20fy-yoga-460) confirms the distinction. These editions are indexed under E560, X230 Tablet and Yoga 460 respectively without cloning unqualified rows onto other entries.
- The eight excluded rows are six bundled application rows and both Twist rows for `04Y1420`, which label the same code differently under separate sections on PDF pages 1 and 5. The raw P40 Yoga and Yoga 460 text layers repeat some selectable tokens that appear once visually; those are not additional parts. W530 codes appearing again inside cross-references on page 24 were counted as one row per code.

## Previous batch: nine additional service lists

These editions contribute 4,344 indexed rows from 4,404 candidates.

| Model and source | Machine types in that publication | Indexed |
| --- | --- | ---: |
| [L430](https://download.lenovo.com/parts/ThinkPad/l430_fru_list_20130819b.xlsx.pdf) | `2465`, `2466`, `2468` | 470 |
| [L440](https://download.lenovo.com/parts/ThinkPad/l440_fru_list_20140825.pdf) | `20AS`, `20AT` | 382 |
| [L540](https://download.lenovo.com/parts/ThinkPad/l540_fru_bom_20140807.pdf) | `20AV`, `20AU` | 403 |
| [T430/T430i grouped list](https://download.lenovo.com/parts/ThinkPad/t430_t430i_fru_bom_20140722.pdf) | `2342`, `2344`, `2345`, `2347`, `2349`, `2350`, `2351` | 588 |
| [T430u](https://download.lenovo.com/parts/ThinkPad/t430u_fru_bom_20130822.pdf) | `3351`, `3352`, `3353` | 534 |
| [T431s](https://download.lenovo.com/parts/ThinkPad/t431s_fru_bom_20130321.xlsx.pdf) | `20AA` | 415 |
| [X240](https://download.lenovo.com/parts/ThinkPad/x240_fru_bom_20140808.pdf) | `20AL`, `20AM` | 521 |
| [X240s](https://download.lenovo.com/parts/ThinkPad/x240s_fru_bom_20140530.pdf) | `20AJ`, `20AK` | 381 |
| [X250](https://download.lenovo.com/parts/ThinkPad/x250_frubom_20160106.pdf) | `20CM`, `20CL` | 650 |

- The T430 and T430i share a manufacturer publication. It is discoverable in the archive's T430 entry, not split into a fabricated per-row T430i list. The T431s list names only `20AA`; the [hardware maintenance manual](https://download.lenovo.com/pccbbs/mobiles_pdf/t431s_hmm_en_0c10894_04.pdf) covers both `20AA` and `20AC`, which does not extend the older parts list to the latter.
- There are 53 repeated rows and seven excluded rows (six applications and one external docking adapter). Two of the repeated codes have non-identical descriptions: the T430/T430i panel `04X1764` has the same underlying panel model with or without a secondary label, and the X240s `04W3800` descriptions both mean an NFC module without antenna. The public annotation preserves common facts and does not infer a variant or substitute. The L440 battery `02K7078` is printed with no description; the index leaves it blank. The L440's uncorroborated `11.1Wh` text for two nine-cell batteries is not shown as a capacity or silently corrected.

## Previous batch: eleven additional service lists

These editions contribute 6,829 indexed rows from 6,855 candidates.

| Model and source | Machine types in that publication | Indexed |
| --- | --- | ---: |
| [E450](https://download.lenovo.com/parts/ThinkPad/e450_frubom_20160114.pdf) | `20DC`, `20DD` | 562 |
| [E531, non-touch](https://download.lenovo.com/parts/ThinkPad/e531_fru_list_20140113.pdf) | `6885` | 342 |
| [L450](https://download.lenovo.com/parts/ThinkPad/l450_frubom_20160115.pdf) | `20DT`, `20DS` | 593 |
| [T430s](https://download.lenovo.com/parts/ThinkPad/t430s_fru_bom_20150409.pdf) | `2352`, `2353`, `2355`, `2356` | 859 |
| [T440](https://download.lenovo.com/parts/ThinkPad/t440_fru_list_20140213.pdf) | `20B6`, `20B7` | 538 |
| [T440p](https://download.lenovo.com/parts/ThinkPad/t440p_frubom_20160614.pdf) | `20AW`, `20AN` | 795 |
| [T440s](https://download.lenovo.com/parts/ThinkPad/t440s_frulist_20150520.pdf) | `20AQ`, `20AR` | 526 |
| [T530](https://download.lenovo.com/parts/ThinkPad/t530_fru_bom_20131007.pdf) | `2359`, `2392`, `2393`, `2394`, `2429` | 1,024 |
| [T540p](https://download.lenovo.com/parts/ThinkPad/t540_fru_bom_20140108.pdf) | `20BE`, `20BF` | 502 |
| [W540](https://download.lenovo.com/parts/ThinkPad/w540_fru_bom_20140108.pdf) | `20BG`, `20BH` | 496 |
| [W541](https://download.lenovo.com/parts/ThinkPad/w541_frubom_20160115.pdf) | `20EG`, `20EF` | 592 |

- The E450 publication does not list the E450c type `20EH` or the E455 type `20DE`; the [official service manual](https://download.lenovo.com/pccbbs/mobiles_pdf/e450_e455_e450c_hmm_en_sp40a27160_03.pdf) distinguishes them. The E531 publication explicitly says non-touch and omits type `6887`. No rows were inherited by the T430si or T530i.
- Lenovo [identifies `20BE` and `20BF` as T540p](https://support.lenovo.com/ch/de/product_security/ps500143-wpa2-protocol-vulnerabilities), even though the PDF heading says `T540`. Twenty-three repeated recovery rows on PDF pages 9 and 10 had identical codes, descriptions and page contexts; they were counted once each. Three bundled application rows in the E531 and T530 lists were excluded. Source rows were reconciled page by page against layout and raw PDF extraction; codes mentioned only in a description were not promoted to extra parts.
- For newer models without public lists, the [Lenovo eSupport API documentation](https://supportapi.lenovo.com/documentation/Index.html) requires an assigned ClientID. Prefer authorized model/machine-type exports for batch work, not serial numbers, and keep source scopes separate from the parts as shipped in any one unit.

## Previous batch: seven additional service lists

These editions contribute 3,971 indexed rows in addition to the original 1,563.

| Model | Machine types in the source | Candidate rows | Indexed | Recovery within indexed |
| --- | --- | ---: | ---: | ---: |
| [T450](https://download.lenovo.com/parts/ThinkPad/t450_frubom_20160106.pdf) | `20BU`, `20BV` | 759 | 759 | 200 |
| [T450s](https://download.lenovo.com/parts/ThinkPad/t450s_frubom_20160115.pdf) | `20BW`, `20BX` | 727 | 727 | 200 |
| [T460](https://download.lenovo.com/parts/ThinkPad/t460_frubom_20160119.pdf) | `20FM`, `20FN` | 528 | 526 | 61 |
| [X270](https://download.lenovo.com/parts/ThinkPad/x270_frubom_20170426.pdf) | `20HM`, `20HN` | 581 | 579 | 90 |
| [Yoga 260](https://download.lenovo.com/parts/ThinkPad/x260_yoga_frubom_20151221.pdf) | `20FD`, `20FE` | 476 | 475 | 144 |
| [X1 Carbon Gen 1](https://download.lenovo.com/parts/ThinkPad/x1_carbon_gen1_fru_bom_20141210.pdf) | `3443`, `3444`, `3446`, `3448`, `3460`, `3462`, `3463` | 433 | 431 | 194 |
| [X1 Carbon Gen 2](https://download.lenovo.com/parts/ThinkPad/x1_carbon_gen2_fru_bom_20150616.pdf) | `20A7`, `20A8` | 474 | 474 | 91 |

- The T450 list does not cover `20DJ`, even though [Lenovo's service video](https://support.lenovo.com/ca/en/videos/nvid500058) names that type. No per-code extension is inferred. Lenovo's [PSREF platform index](https://psref.lenovo.com/product/ThinkPad/ThinkPad_Yoga_260) and [regional specifications](https://psref.lenovo.com/syspool/TempFile/i_pdf/Think%20Tablets%20_%20Convertibles/Think_Tablets%26Convertibles_EMEA.pdf) identify the Yoga 260 types. The BOM title `X260 Yoga` is not evidence for the separate X260.
- Five out-of-scope external dock rows (`03X6298` and `03X6299` in the relevant editions) and two bundled applications (`03T2887`, `03T6427`, X1 Carbon Gen 1) were not indexed. Recovery codes remain in their own category, with no files bundled.
- The additions were reconciled page by page against `pdftotext -layout` and `-raw`. The X270 raw text repeats one token on eleven pages; each visibly listed table row was counted only once. The Carbon Gen 1 wrapped kit/keyboard rows were checked on the actual PDF pages; two codes repeated as exclusions in a heading do not generate extra rows. The T450s `04X3862` retains its category despite the lowercase `n` in the CRU column.

## Original pilot: source reconciliation

| Source ID | Archive model | Machine types documented by the source | PDF pages / pages with code rows | Candidate code rows | Excluded | Indexed | Recovery within indexed |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `lenovo-t480s-bom` [1] | `t480s` | `20L7`, `20L8` | 38 / 1–19 | 830 | 0 | 830 | 55 |
| `lenovo-x230-bom` [2] | `x230` | `2306`, `2320`, `2322`, `2324`, `2325`, `2330`, `2333` | 13 / 1–13 | 596 | 4 | 592 | 135 |
| `ibm-600x-hmm` [3] | `600x` | `2645`, `2646` | 82 / 74–81 (printed 70–77) | 155 | 14 | 141 | 0 |
| **Total** | | | | **1,581** | **18** | **1,563** | **190** |

There are 1,560 distinct codes across the 1,563 source rows. Three power cords (`42T5008`, `42T5020`, `42T5180`) appear in both Lenovo lists; each keeps its own citation.[1][2]

- **T480s:** PDF pages 20–38 are blank. The board and cooling entries keep the printed `UMA` and `SWG` configuration labels without assigning a specific GPU or machine type to a row. The three internal batteries are all listed as 57 Wh; the RTC cell is separate. The two LCD codes `01LW092` and `01LW093` are retained as display references marked `Dummy`, not verified replacement panels.[1]
- **X230:** The BOM groups all seven machine types on page 1 and does not provide a row-to-type or row-to-variant crosswalk. No rows were assigned to the separate `x230i` model. The six fan entries keep their `SV`/`ULV` split; battery `Primary`/`Secondary` labels are source labels, not chemistry or mounting-position claims. Bare battery figures `2.0` and `2.9` and the unqualified `3yr` label were not interpreted. `04W3920` is not labeled IPS or TN; `04W3462` is labeled IPS without an explicit resolution.[2]
- **IBM 600X:** The manual is IBM's first edition (January 2000), hosted by Lenovo. The base-cover entries explicitly distinguish `2645` from `2646`, including the China and Korea entries under each heading. `08K5768` carries the separate `AAP` qualifier without a machine type. The LCD unit table explicitly specifies 13.3-inch XGA TFT; the following page lists assembly components. Option and power-cord entries are retained where they are directly service-related. Inclusion of an option is not a claim that it shipped with both types.[3]

## Exclusions

- **X230 (4):** `04W6846`, `04W6847` (PDF page 10) are external Ultrabase docks. `03T2887`, `03T6427` (page 13) are bundled applications, not hardware or system recovery. The three optical drive codes are retained as listed; the BOM does not identify their mounting context.[2]
- **600X (3 scope conflicts):** The CPU card `10L1356` and board `08K3110` on PDF page 74, and fan `08K6290` on page 75, carry a printed `2465-5Fx` / `-9Fx` qualifier. This conflicts with the cover's `2645` / `2646` scope. The printed page images confirm `2465`; no correction or suffix assignment is inferred.[3]
- **600X (11 out of scope):** One carrying case (`05K4843`, PDF page 79), one dock (`12J2480`) and one mouse (`07G0033`, both page 80), plus eight workshop/test tools on PDF page 80. The maintenance diskette on page 80 has no part number; it is not counted as a candidate. Numberless references elsewhere in the parts list do not generate rows.[3]

## Verification

On 2026-12-29, all three manufacturer-hosted URLs returned PDFs byte-identical to the research copies used for this seed. Each document's page count was checked against its physical page breaks. For every service-list page, the code multiset from `pdftotext -layout` was compared with an independent `pdftotext -raw` token pass; `5400RPM`, `7200RPM`, and `RTS5229` in X230 prose are specifications, not part codes. Rendered pages were checked for wrapped rows, the LCD/variant qualifiers, and the 600X type discrepancy. The reconciliation is by source and page; each included code appears once per source. For each pinned PDF the SHA-256 is:

| Source | SHA-256 |
| --- | --- |
| T480s [1] | `13b6e5ecd9be1cd267fb65d3e83fbda5e8fd712022e939e4b3cc5e7e34aed4f2` |
| X230 [2] | `3cb83c81e49ebd42e476f2d3a23b2999e49dd97aed1b01c0138d1c7ac5fbcc5d` |
| 600X [3] | `702d5371502fab9480c43b6718092add67bf54a676472c37a35a23bf3f57196f` |

## Rights and terminology

“Service part” is used broadly: the sources mix parts for technician service (FRUs), customer-replaceable items (CRUs), option part numbers, and recovery references. The index does not assign an FRU/CRU class or reproduce Lenovo's CRU column. `recovery` is separate from hardware; the index provides identifiers only, not media images, installers, or any software license. Official PDFs, table wording and arrangement, diagrams, photos, and marks are not relicensed by this project. A source link is attribution, not permission to redistribute its contents. The index uses factual identifiers, page references, normalized categories, and short original labels; neither the PDFs nor raw research captures are part of the dataset.

## Sources

[1] https://download.lenovo.com/parts/ThinkPad/t480s_frubom_mt_20l7_20l8_20180226.pdf — Lenovo ThinkPad T480s FRU BOM (2018-02-26)
[2] https://download.lenovo.com/parts/ThinkPad/x230_fru_bom_20150303.pdf — Lenovo ThinkPad X230 BOM (2015-03-03 file)
[3] https://download.lenovo.com/ibmdl/pub/pc/pccbbs/mobiles/09n8608.pdf — IBM ThinkPad 600X Hardware Maintenance Manual (first edition, January 2000)
