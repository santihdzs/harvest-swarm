# Domain numbers for wheat-harvest logistics simulation

Compiled 2026-11-17 (all access dates 2026-11-17). Confidence: H = read in primary document, M = primary but indirect/regional or single dealer source, L = secondary or derived, flagged. "Derived" = my arithmetic from cited numbers.

## 1. John Deere S7 700 combine
Source: `jd_s7_brochure_au` (JD Australia S7 brochure, Dec 2024, table "Specifications S7 Combines"; I extracted the PDF text) and `sloan_s7_700` (US dealer page, specs dated 14-Nov-2023, matches).

| Item | Value | Conf |
|---|---|---|
| Grain tank | 10,600 L (300 bu) | H |
| Peak unloading rate | 150 L/s (4.2 bu/s). Brochure lists 127 L/s (3.6 bu/s) for S7 600 only | H |
| Unloading auger length | 6.9, 7.9 or 8.7 m (22.5/26/28.5 ft) | H |
| Engine | PowerTech 9.0 L, rated 300 kW (402 hp) at 2,200 rpm; max 343 kW (460 hp); power boost +25 kW. AU/NZ Tier 3 variant: 278 kW rated / 316 kW max | H |
| Fuel tank | 950 L (250 gal); DEF 74.2 L | H |
| Base weight, less head | 19,842 kg total (front axle 10,366 kg, rear 9,476 kg). Header, full tank (8.2 t wheat) and fuel add more | H |
| Transport speed | "almost 40 km/h (25 mph)" with tracks (Sloan page) | M |
| Header options | Deere Canada lists drapers 30-50 ft for the S7 range (via search snippet, deere.ca page text was not retrievable); RD40F HydraFlex = 12.19 m (40 ft) cutterbar. HD/RD 35-45 ft is consistent. Pick **40 ft = 12.2 m** as typical | M/L |
| Field speed in wheat | **No manufacturer figure found.** Derived from HPJ early-harvest data (S770, wheat, 18.4 ac/h = 7.45 ha/h, header width not stated): at a 12.2 m header, 6.1 km/h theoretical, ~7.5 km/h if field efficiency is 80%. Use 5-8 km/h as working range | L |
| Fuel use, harvesting wheat | S770 in wheat: ~16 gal/h (60.6 L/h) at 18.4 ac/h = ~0.87 gal/ac (8.1 L/ha) (`hpj_s770`, preliminary, S770 not S7 700). S780: 20.6 gal/h, 19.1 ac/h. PAMI X9 1100 (not S7) in CWRS wheat: 2.00 L/t (1.44 gal/100 bu). At 6.3 t/ha that is ~12.6 L/ha. ISU A3-27 (snippet, not read): small grain 1.00 gal/ac = 9.35 L/ha. Use **~8-13 L/ha, ~60 L/h** | M/L |
| Price | See section 7 | |

Fill/unload arithmetic (derived): tank mass 300 bu x 27.2 kg = 8.2 t of wheat; at 150 L/s (~116 kg/s at 772 kg/m3) the tank empties in ~71 s, ~1.2 min. Harvest rate 7.45 ha/h x 6.3 t/ha = ~47 t/h, so the tank fills in about 10-11 min.

## 2. John Deere 8R tractor (370 / 410)
Nebraska report for the 8R 410 was not found. Nebraska/OECD Test 2223 (8R 370, Oct 1-13 2020) numbers come via TractorData's transcription (`tractordata_8r370_tests`); 8R 410 fuel map from the DLG PowerMix test report 7460 (`dlg_8r410`, read from the PDF).

| Item | Value | Conf |
|---|---|---|
| 8R 370 engine | 9.0 L 6-cyl, 370 hp rated, 407 hp max; tested PTO max 371.2 hp | M |
| 8R 410 engine | 8,984 cm3, rated 302 kW (Boost 327 kW), max 326 kW (Boost 337 kW) at 2,100 rpm rated (DLG, UNECE R120) | H |
| 8R 370 fuel, PTO max power | 371.2 hp: 18.7 gal/h (70.8 L/h); at rated engine speed 325 hp: 17.1 gal/h (64.7 L/h) | M |
| 8R 370 fuel, drawbar max power | 284.9 hp: 17.1 gal/h (64.7 L/h) | M |
| 8R 410 fuel, PTO rated power (281 kW) | 74.0 L/h; at max torque 76.0 L/h; 80% of rated power at reduced rpm 58.0 L/h | H |
| 8R 410 field work (DLG PowerMix, net kW, g/kWh; L/h derived at 0.835 kg/L) | Heavy pulling 237 kW, 252 g/kWh = ~72 L/h. Medium pulling 176 kW, 240 g/kWh = ~51 L/h. Light PTO work 113 kW, 249 g/kWh = ~34 L/h | H/derived |
| 8R 410 transport (derived) | Heavy transport 160 kW, 398 g/kWh = ~76 L/h. Light transport at 40 km/h 26 kW, 751 g/kWh = ~23 L/h | H/derived |
| Idle fuel | **Not measured in either report.** No sourced number. Rule of thumb ISU A3-29: average diesel tractor use 0.044 gal/h per PTO hp (410 hp = 18 gal/h = 68 L/h year-round average, loaded-biased) | L |
| Fuel tank | 8R 410 EU: 651 L diesel + 37 L AdBlue (DLG). US spec 192 gal (726.7 L) (TractorData) | H/M |
| Max transport speed | 50 km/h design speed (DLG, 18 t permissible total at 50 km/h) | H |
| Weight | 14,361 kg unladen (EU, DLG: 7,303 front / 7,058 rear). US 27,800-30,050 lb (12.6-13.6 t) (TractorData). Permissible 20 t | H/M |
| Price | See section 7 | |

Grain-cart sizing implication: Kinze 1121 requires min. 250 hp and 3 SCVs; an 8R 370/410 satisfies this.

## 3. Kinze grain carts
Source: `kinze_specs_my2024` (Kinze MY2024 spec sheets PDF) and `kinze_specs_my2026` (MY2026 1421/1321 spec). Ratings on #2 corn, 15% moisture, 56 lb/bu; unload rates approximate. 1 bu = 35.239 L.

| Model | Capacity | Unload max | Empty weight | Hitch wt empty/loaded |
|---|---|---|---|---|
| **1121** (dual auger), tracks | 1,125 bu (39,640 L) | 550 bu/min (323 L/s) | 26,620 lb (12.1 t) | 3,820 / 6,260 lb |
| 1121 flotation tires (1245/50R32) | 1,100 bu (38,760 L) | 550 bu/min | 20,880 lb (9.5 t) | same |
| 1121 row-crop tires (480/80R42) | 1,100 bu | 550 bu/min | 21,440 lb (9.7 t) | same |
| **1051** (single auger), tracks / tires | 1,050 bu (37,000 L) | 475 bu/min (279 L/s) | 23,000 / 15,100 lb | 2,500 / 5,000 lb |
| **1321** (successor to the old "1300"), tracks / tires | 1,300 / 1,250 bu | 750 bu/min (440 L/s) | 31,000 / 24,900 lb | 3,950 / 6,280 lb |
| 1421 tracks / tires | 1,400 / 1,350 bu | 750 bu/min | 31,470 / 25,190 lb | 4,000 / 6,540 lb |

Derived for wheat (60 lb/bu, ~10% denser than corn): 1121 holds ~30 t (1,100 bu x 27.2 kg) if volume-limited; a full wheat cart on tracks weighs ~42 t, the load on the cart axle ~38 t (hitch 6,260 lb = 2.8 t carried by the tractor). Unload at 550 bu/min is ~250 kg/s of wheat, so a full cart empties in ~2 min (Progressive Farmer also reports about two minutes). Cart-size confidence on unload rate for wheat: M (rated with corn; rate varies with moisture and PTO rpm).

## 4. Wheat bulk density
- U.S. standard: 60 lb/bu (27.22 kg per Winchester bushel). U.S. No. 1 minimum test weight 60.0 lb/bu for classes other than HRS/White Club (`purdue_ay243`, USDA grading standards). H
- Volume basis: Winchester bushel 35.239 L, so 27.22 kg / 35.239 L = **772 kg/m3** (derived). Canadian Grain Commission conversion chart: 60 lb/Winchester bu = ~79.2 kg/hL = **~792 kg/m3** (`cgc_testweight`). Use **780 kg/m3 (range 770-790)**. H for 60 lb/bu, M for the metric conversion.
- Tank mass: 10,600 L x 0.78 = ~8.3 t; Kinze 1121 38,760 L = ~30 t.

## 5. Sonora wheat: yield and price (SIAP)
SIAP is part of SADER. I could not open the SIAP "cierre agricola" tables directly (the open-data CSV URLs did not resolve). Numbers below come from SIAP data as reproduced by a secondary site; confirm at nube.agricultura.gob.mx / SIAP before citing in the paper.

| Item | Value | Conf |
|---|---|---|
| Sonora 2024 production (trigo grano) | 1,582,946 t on 250,069 ha harvested (59.8% of national) (`blogagricultura_trigo`, cites SADER-DGSIAP) | L |
| **Sonora 2024 yield (derived)** | 1,582,946 / 250,069 = **6.33 t/ha** | L |
| National yield 2024 | 5.7 t/ha (same source). SIAP Escenario mensual (bread wheat, OI 2023-24 cycle): 5.8 t/ha (`siap_escenario_sep2024`, H for that figure) | M |
| Sonora 5-year average | ~7.0 t/ha (UNISON paper citing SIAP 2023; search snippet, not read) | L |
| Sinaloa 2023/24 | 6.91 t/ha (journal article citing SIAP; snippet) | L |
| Price, precio medio rural | Bread wheat national, Aug 2024: **5,410 MXN/t** (H, `siap_escenario_sep2024`/Oct 2024 issue). Search results quote national grain-wheat 2024 average 5,579 or 6,379 MXN/t (conflicting) and Sonora 6,916 MXN/t (L). Use **5,400-6,900 MXN/t, base 5,500** | M/L |
| Precio de garantia / Sonora situation | Not verified in this pass. Sonora growers reported prices below cost in 2024 (Expansion, July 2024, not read in full) | L |

Gap: official SIAP Sonora yield and 2025/2026 cycle numbers not retrieved.

## 6. Diesel price in Mexico, 2026
- Profeco monitoring, national average **26.99 MXN/L** (data through 2026-10-09; published 2026-10-12, Mananera presentation by Profeco head; 87.7% of stations at or below 27 MXN/L under the voluntary price agreement; range 26.89-28.29 MXN/L in the week 29 Sep-5 Oct) (`cronica_diesel_oct2026`). M-H (news report of Profeco data).
- 27.01 MXN/L on 2026-08-27; 28.50 MXN/L on 2026-04-20 (search snippets, Crónica/Profeco). Use **27 MXN/L** (range 26.9-28.5). Agricultural diesel may be cheaper or more expensive depending on the supply contract; not verified.

## 7. Equipment prices and exchange rate
Official MSRPs are not published; dealers quote on request. These are dealer listings.

| Machine | Value | Conf |
|---|---|---|
| S7 700 | 2025 unit, 345 h, no header: **US$515,900** cash price (`21st_s7_700`, read). Other 2025 listings US$471,870-595,000 (fastline, search results). No-header list ~US$500k plus header (40 ft draper adds roughly US$100k, not verified) | M |
| 8R 410 | Original price 2020 US$462,726 (`tractordata_8r410`); 2025 dealer listings US$479,900-546,000 (fastline, mostly used 300-700 h). Original 8R 370 price US$432,652 (2020) | M |
| Kinze 1121 | Dealer listings 2023-2024 US$129,850-135,420 (fastline: Parallel Ag, Colby Ag Center, Hoxie Implement; my fetch of Colby page failed, figures from search results); US$149,000 for a 2025 listing | L-M |
| USD/MXN (Banxico FIX) | **18.5525 on 2026-11-13** (`banxico_fix`, read); 18.4930 on 2026-10-16; roughly 17.4 in July 2026 (search snippet). Use 18.5 | H |
| MXN equivalents (derived at 18.55) | S7 700 ~9.6 M MXN; 8R 410 ~9.3 M MXN (US$500k); Kinze 1121 ~2.5 M MXN (US$135k). Excludes import duty, freight, IVA | derived |

## 8. Machinery ownership and custom rates
Iowa State, Ag Decision Maker File A3-29 "Estimating Farm Machinery Costs" (PM 710, **revised March 2026**; `isu_a3_29`, read):
- Salvage value, combine, annual use 300 h: year 1 69%, 5 39%, 10 23%, 15 13%; at 100 h/yr: 79/47/28/17%. 150+ hp tractor at 400 h/yr: 67/45/32/23%. (Table 1a)
- Accumulated repair cost as % of new list price (Table 3): self-propelled combine 0/1/2/4/6/9/12/16/20/25 % at 300 h steps from 300 to 3,000 h (1,500 h = 6%, 3,000 h = 25%). 4WD tractor: 1,000 h 0%, 3,000 h 3%, 5,000 h 8%, 10,000 h 30%. Combine heads: 1,000 h 14%, 2,000 h 69%.
- Fuel: 0.044 gal/h x PTO hp (diesel average). Lubrication = 15% of fuel cost. Insurance/housing and taxes: the publication uses 1% of average value for taxes, insurance and housing combined (TIH formula in text).
- Ownership: depreciation from salvage tables plus interest (example uses 6% interest, 2% inflation).

Kansas Custom Rates 2026 (KDA / K-State Land Use Survey Office; rates include machine, fuel and operator; `ks_custom_2026`, read):
- Custom wheat harvest: base **$30.91/acre** (2024: $29.17), plus $0.303/bu above 26 bu/ac; flat-rate $34.37/acre (138 reports, range $20-42). Historical 2022 $24.92.
- Machinery rental (no fuel, no labor): combine **$247.50/h** (range $100-875, 8 reports); tractor 151-250 hp $162.50/h; tractor >250 hp $203.43/h.
- Wheat hauling field to storage: 28.0 cents/bu plus 5.1 cents/bu/mile beyond 17 miles.
- **No separate grain cart with operator $/h rate was found** in the Kansas 2026 report (not an item). Gap: Iowa custom rate survey not retrieved.
- Conversion: $30.91/ac = $76/ha = ~1,410 MXN/ha at 18.55.

## 9. Mexican labor law (LFT) and wages
Official text: LFT, Camara de Diputados, last reform DOF 14-05-2026 (`lft_mx`, PDF read in full for arts. 59-68).
- Art. 60: diurna 06:00-20:00; nocturna 20:00-06:00; mixta contains both, with nocturnal period under 3.5 h (3.5 h or more = nocturna). Art. 61: daily length **8 h diurna, 7 h nocturna, 7.5 h mixta** (reformed DOF 01-05-2026, same hours). H
- Art. 59 (reformed DOF 01-05-2026): max ordinary week **40 h**, reached gradually (transitory 2): **48 h in 2026, 46 (2027), 44 (2028), 42 (2029), 40 (2030)**, each step from 1 January. Transitory 7: no reduction of wages. Constitutional art. 123 reform published DOF 2026-03-03 (`hogan_reform_2026`, secondary). H
- Art. 66: overtime paid **100% more** (double pay); max overtime 12 h/week, up to 4 h/day on up to 4 days. Transitory 4 phases the weekly overtime cap: 9 h (2026), 9 (2027), 10 (2028), 11 (2029), 12 (2030). Art. 68: overtime beyond the art. 66 limit (up to 4 h/week) paid **200% more** (triple); ordinary + overtime never above 12 h/day. Workers are not obliged to exceed limits. H
- Night premium: **none.** A grep of the full LFT finds no mandatory pay surcharge for jornada nocturna (the nocturnal shift is just shorter, 7 h, for the same pay). Other premia exist (Sunday 25%, art. 71/80). H
- Minimum wage 2026 (CONASAMI, in force 2026-01-01): general zone **315.04 MXN/day** (up 13% from 278.80); Zona Libre de la Frontera Norte 440.87 MXN/day (`cce_salario2026`, read; DOF 2025-12-09 via secondary sources). H
- Operator wage: DataMexico/Secretaria de Economia (Observatorio Laboral/ENOE) "Operadores de maquinaria agropecuaria y forestal", 2026-Q1: **9,310 MXN/month** average, 28.1 k employed, 42.4 h/week; 2025-Q4 6,930 MXN/month (volatile, group-level, not specific to combine operators) (`datamexico_operadores`). M. Derived: 9,310/30.4 = ~306 MXN/day, close to the minimum wage; skilled combine operators in Sonora are likely paid above this. No job-listing check done. Gap.
- Simulation hint: with 8 h diurna shift, hours 9-11 at 2x, beyond limit 3x; a night shift of 7 h has no extra pay by law.

## 10. Soil compaction and CTF
- Raper (2005), "Agricultural traffic impacts on soil", J. Terramechanics 42(3-4):259-280, doi:10.1016/j.jterra.2004.10.010 (abstract only via AGRIS): traffic compaction harms infiltration, rooting, production; recommends lower axle loads, radials/duals/tracks, trafficking dry soil, controlled traffic, subsoiling. M (I read the abstract, not the full text; the ARS PDF I opened was a different Raper 2005 ASAE paper).
- Hamza and Anderson (2005), Soil & Tillage Research 82(2):121-145, doi:10.1016/j.still.2004.08.009 (abstract): lowering axle loads, fewer passes, **confining traffic to fixed lanes**, and rooting rotations avoid compaction. The abstract has no yield percent. M.
- Iowa State Extension Crop News, Al-Kaisi, Licht and Tekeste, 2018-10-11 (`isu_compaction_2018`, read): "60-80% of soil compaction occurs from the first wheel passes"; loaded single-axle grain cart ~22 t/axle; 12-row combine with full tank ~26 t/axle; wheel-traffic yield loss 10-20% depending on severity; use fixed lanes for the cart; wait until soil is below field capacity. H
- Ohio State (Hoytville silty clay loam, 20-ton axle, 16 years): ~18% loss in corn and soybeans; Minnesota clay loam: one 20 t pass 5-6%/yr; Waseca corn -9 to -30%; dry Lamberton soil -6% (Farm Progress 2009 secondary summary of extension work, from search snippet). L. These are corn/soybean, no wheat-specific number found.
- Chamen (2006), AHDB/HGCA Research Review 59 on controlled traffic farming (page read): wheel loads above 5 Mg cause ~2.5% permanent yield loss from subsoil damage; CTF yield responses are "invariably positive" (the page also quotes 82-190% yield responses; the basis is unclear, do not use as a typical effect). M. No typical-CTF-gain figure verified here.
- Simulation use: first pass dominates compaction (60-80% of it), so penalty per m2 should be strongly concave in pass count; use 10-20% yield penalty upper bound for traffic lanes outside designated lanes; grain-cart axle load ~22 t (corn-carts) up to ~35-40 t for 1,200 bu in an Ontario table (not read).

## 11. Grain cart logistics and Machine Sync
- John Deere Machine Sync: wireless link between combine and cart tractor (Machine Communication Radio; G5 Advanced displays/licences on both machines). The combine is the leader: it guides the approaching cart tractor to a stored home position, then the combine operator controls the tractor speed and direction (with speed/direction "nudges") while unloading on the go; the tractor operator regains control by touching the wheel or changing speed. Cart operator sees combine location and bin fill. (`koenig_machine_sync`, read; `oem_machine_sync` search snippet; official deere.com page not retrievable by my tool.) M
- Productivity claims: Koenig dealer page says up to 8.3% during unloading; Purdue/JD (2025) cite up to 23% for unloading on the go in general, with alignment needed "sometimes up to ten times per hour over a twelve-hour workday" (`purdue_autounload`, read). Neither has a stated baseline. M
- Auto Unload (camera-based add-on built on Machine Sync) fills the cart evenly (`purdue_autounload`).
- Cart dispatch practice (when to dispatch): no primary source found; reasonable rule from the numbers above: combine tank fills in ~10 min at 47 t/h, cart round trip decides if combine stops. A cart (30 t) holds ~3.6 combine tanks. Gap, flagged as model assumption.

---

## BibTeX
```bibtex
@misc{jd_s7_brochure_au,
  title = {S7 Combines: S7 600, 700, 800 and 900 (brochure, Specifications S7 Combines)},
  author = {{John Deere}}, year = {2024}, month = dec,
  howpublished = {JD Australia/NZ, PDF 106526\_122024},
  url = {https://admin.i-motor.com.au/ssl/CMS/files_cms/106526_122024-s7-combines.pdf},
  urldate = {2026-11-17}}
@misc{sloan_s7_700,
  title = {New John Deere S7 700 (specifications dated 14-Nov-2023)},
  author = {{Sloan Implement}}, year = {2023},
  url = {https://www.sloans.com/catalog/new-john-deere-ag/harvest-equipment/combines/s7-700-combine},
  urldate = {2026-11-17}}
@misc{hpj_s770,
  title = {Early harvest data compares John Deere S770 and S780 performance},
  author = {{High Plains Journal}}, year = {2024},
  url = {https://hpj.com/?p=179632}, urldate = {2026-11-17}}
@techreport{pami_x9_wheat,
  title = {Benchmark Testing in Wheat using a John Deere X9 1100 with HD50R and a CLAAS Lexion 8800 with MacDon FD145, Project A19108W},
  author = {{Prairie Agricultural Machinery Institute}}, institution = {PAMI for John Deere Harvester Works},
  year = {2021}, month = feb,
  url = {https://www.deere.com/assets/pdfs/region-4/products/harvesting/x-series-combines/A19108W_Wheat_Final_PAMI_Apr%2015-21.pdf},
  urldate = {2026-11-17}}
@misc{tractordata_8r370_tests,
  title = {John Deere 8R 370 Tests (OECD/Nebraska Tractor Test 2223, Oct 1-13 2020)},
  author = {{TractorData.com}}, year = {2020},
  url = {https://www.tractordata.com/farm-tractors/010/6/3/10639-john-deere-8r-370-tests.html},
  urldate = {2026-11-17}}
@misc{tractordata_8r410,
  title = {John Deere 8R 410},
  author = {{TractorData.com}},
  url = {https://www.tractordata.com/farm-tractors/010/6/4/10640-john-deere-8r-410.html},
  urldate = {2026-11-17}}
@techreport{dlg_8r410,
  title = {DLG-Test 7460: John Deere 8R 410 eAutoPowr (EVT), PowerMix datasheet},
  author = {{DLG TestService}}, year = {2021},
  url = {https://pruefberichte.dlg.org/filestorage/PowerMix_Datasheet_JohnDeere_8R410.pdf},
  urldate = {2026-11-17}}
@misc{kinze_specs_my2024,
  title = {MY2024 Grain Cart Literature: Specification sheets (1121, 1051, 1521, 1721, 1321, 1421)},
  author = {{Kinze Manufacturing}}, year = {2024},
  url = {https://kinzecom.s3.amazonaws.com/Literature/MY2024_GrainCart_Literature_Specs_REV_02.2024-web.pdf},
  urldate = {2026-11-17}}
@misc{kinze_specs_my2026,
  title = {MY2026 Grain Cart Literature: 1421 and 1321 specifications},
  author = {{Kinze Manufacturing}}, year = {2025},
  url = {https://kinzecom.s3.us-east-1.amazonaws.com/Literature/MY2026_GrainCart_Literature_REV11.2025_V2_Web_1421_1321_Specs.pdf},
  urldate = {2026-11-17}}
@misc{purdue_ay243,
  title = {USDA Grading Standards and Moisture Conversion Table for Wheat, AY-243},
  author = {Evans, M.G. and Christmas, E.P. and Southard, C.B.},
  institution = {Purdue University Cooperative Extension Service},
  url = {https://www.extension.purdue.edu/extmedia/AY/AY-243.pdf}, urldate = {2026-11-17}}
@misc{cgc_testweight,
  title = {Wheat test weight conversion chart},
  author = {{Canadian Grain Commission}},
  url = {https://www.canada.ca/en/grain-commission/services/grain-quality/grading-factors/test-weight-conversion-charts/wheat-conversion.html},
  urldate = {2026-11-17}}
@misc{blogagricultura_trigo,
  title = {Estadisticas de produccion de trigo grano en Mexico (datos SADER-DGSIAP 2024)},
  author = {{Blog Agricultura}}, year = {2025},
  url = {https://blogagricultura.com/estadisticas-trigo-grano-mexico/}, urldate = {2026-11-17},
  note = {Secondary site reproducing SIAP; verify against SIAP}}
@misc{siap_escenario_sep2024,
  title = {Escenario mensual de productos agroalimentarios: Trigo panificable (septiembre 2024)},
  author = {{SADER, Direccion de Analisis Estrategico (SIAP)}}, year = {2024},
  url = {https://www.gob.mx/cms/uploads/attachment/file/953039/Trigo_Panificable_Sep_2024.pdf},
  urldate = {2026-11-17}}
@misc{cronica_diesel_oct2026,
  title = {Profeco reporta precio promedio del diesel en 26.99 pesos por litro},
  author = {L{\'o}pez, Eidalid}, howpublished = {La Cr{\'o}nica de Hoy, citing Profeco}, year = {2026}, month = oct,
  url = {https://www.cronica.com.mx/negocios/2026/10/12/profeco-reporta-precio-promedio-del-diesel-en-2699-pesos-por-litro/},
  urldate = {2026-11-17}}
@misc{banxico_fix,
  title = {Tipo de Cambio FIX},
  author = {{Banco de M{\'e}xico}}, year = {2026},
  url = {https://www.banxico.org.mx/apps/dao-web/4/52/Fix48.html}, urldate = {2026-11-17}}
@misc{21st_s7_700,
  title = {2025 John Deere S7 700 combine, listing},
  author = {{21st Century Equipment}}, year = {2026},
  url = {https://21stcenturyequipment.com/shop/product-farm-ag-s7-700-combine-11224105}, urldate = {2026-11-17}}
@techreport{isu_a3_29,
  title = {Estimating Farm Machinery Costs, Ag Decision Maker File A3-29 (PM 710), rev. March 2026},
  author = {{Iowa State University Extension and Outreach}}, year = {2026},
  url = {https://www.extension.iastate.edu/agdm/crops/pdf/a3-29.pdf}, urldate = {2026-11-17}}
@techreport{ks_custom_2026,
  title = {Kansas Custom Rates 2026},
  author = {{Kansas Department of Agriculture and K-State Land Use Survey Office}}, year = {2026},
  url = {https://www.agmanager.info/sites/default/files/pdf/CustomRates_2026.pdf}, urldate = {2026-11-17}}
@misc{lft_mx,
  title = {Ley Federal del Trabajo (ultima reforma DOF 14-05-2026; decreto DOF 01-05-2026)},
  author = {{C{\'a}mara de Diputados del H. Congreso de la Uni{\'o}n}}, year = {2026},
  url = {https://www.diputados.gob.mx/LeyesBiblio/pdf/LFT.pdf}, urldate = {2026-11-17}}
@misc{hogan_reform_2026,
  title = {Mexico officially enacts constitutional reform (40-hour work week)},
  author = {{Holland \& Knight}}, year = {2026}, month = mar,
  url = {https://www.hklaw.com/es/insights/publications/2026/03/mexico-officially-enacts-constitutional-reform}, urldate = {2026-11-17}}
@misc{cce_salario2026,
  title = {Comunicado No. 49: Incremento al salario minimo 2026},
  author = {{Consejo Coordinador Empresarial}}, year = {2025}, month = dec,
  url = {https://saladeprensa.cce.org.mx/wp-content/uploads/2025/12/VF-Comunicado-No.-49-Incremento-al-salario-minimo-2026.pdf},
  urldate = {2026-11-17}}
@misc{datamexico_operadores,
  title = {Operadores de maquinaria agropecuaria y forestal (ocupacion), 2026-T1},
  author = {{Secretar{\'i}a de Econom{\'i}a, DataM{\'e}xico}}, year = {2026},
  url = {https://www.economia.gob.mx/datamexico/es/profile/occupation/operadores-de-maquinaria-agropecuaria-y-forestal},
  urldate = {2026-11-17}}
@article{raper2005,
  author = {Raper, R. L.}, title = {Agricultural traffic impacts on soil},
  journal = {Journal of Terramechanics}, volume = {42}, number = {3-4}, pages = {259--280}, year = {2005},
  doi = {10.1016/j.jterra.2004.10.010},
  url = {https://agris.fao.org/search/en/records/65df5e9d63b8185d9cac8554}, urldate = {2026-11-17}}
@article{hamza2005,
  author = {Hamza, M. A. and Anderson, W. K.},
  title = {Soil compaction in cropping systems: A review of the nature, causes and possible solutions},
  journal = {Soil \& Tillage Research}, volume = {82}, number = {2}, pages = {121--145}, year = {2005},
  doi = {10.1016/j.still.2004.08.009},
  url = {https://research-repository.uwa.edu.au/en/publications/soil-compaction-in-cropping-systems-a-review-of-the-nature-causes/},
  urldate = {2026-11-17}}
@techreport{chamen_ctf,
  title = {Controlled traffic farming: literature review and appraisal of potential use in the UK, Research Review 59},
  author = {Chamen, T.}, institution = {HGCA/AHDB}, year = {2006},
  url = {https://ahdb.org.uk/controlled-traffic-farming-literature-review-and-appraisal-of-potential-use-in-the-u-k},
  urldate = {2026-11-17}}
@misc{isu_compaction_2018,
  title = {How to Minimize Soil Compaction During Harvest},
  author = {Al-Kaisi, Mahdi and Licht, Mark and Tekeste, Mehari},
  howpublished = {Integrated Crop Management News, Iowa State University Extension and Outreach}, year = {2018}, month = oct,
  url = {https://crops.extension.iastate.edu/cropnews/2018/10/how-minimize-soil-compaction-during-harvest},
  urldate = {2026-11-17}}
@misc{koenig_machine_sync,
  title = {Machine Sync for Harvest: Smoother Grain Transfers},
  author = {{Koenig Equipment}}, howpublished = {Dealer support page on John Deere Machine Sync},
  url = {https://support.koenigequipment.com/machine-sync-for-harvest-smoother-grain-transfers}, urldate = {2026-11-17}}
@misc{purdue_autounload,
  title = {Harvesting in sync: Purdue and John Deere develop automated unloading technology},
  author = {{Purdue University College of Agriculture}}, year = {2025}, month = sep,
  url = {https://ag.purdue.edu/news/2025/09/harvesting-in-sync-purdue-and-john-deere-develop-automated-unloading-technology.html},
  urldate = {2026-11-17}}
@misc{oem_machine_sync,
  title = {John Deere Introduces New Machine Sync Technology to Optimize Harvesting in the Field},
  author = {{OEM Off-Highway}},
  url = {https://www.oemoffhighway.com/electronics/smart-systems/automated-systems/news/10449207/john-deere-introduces-new-machine-sync-technology-to-optimize-harvesting-in-the-field},
  urldate = {2026-11-17}, note = {Not opened (HTTP 403); cited from search snippet only}}
```
