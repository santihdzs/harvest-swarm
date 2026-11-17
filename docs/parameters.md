# Physical and economic parameters

Every number in [configs/base.yaml](../configs/base.yaml) with its source and how it enters the model. Full source notes are in [research/domain-numbers.md](research/domain-numbers.md), and BibTeX in [paper/references.bib](../paper/references.bib). "Assumption" marks a modelling choice with no primary source, together with how sensitive the results are to it.

## Machines

| parameter | value | source | sim value |
|---|---|---|---|
| S7 700 grain tank | 10,600 L | John Deere S7 brochure (jd_s7_brochure_au) | 8,268 kg of wheat |
| S7 700 unloading rate | 150 L/s | jd_s7_brochure_au | 351 kg per tick |
| header width | 40 ft draper = 12.2 m | jd_s7_brochure_au (30 to 50 ft range) | 1 cell |
| harvest speed in wheat | 5 to 8 km/h, 6.5 used | High Plains Journal S770 field data (hpj_s770) | 2 ticks per cell = 7.3 km/h effective |
| combine on stubble | 12 km/h | assumption | 1 tick per cell = 14.6 km/h |
| combine fuel tank | 950 L | jd_s7_brochure_au | |
| combine fuel | 60 L/h cutting (8 to 13 L/ha) | hpj_s770 | move 35, idle 15 L/h (assumption) |
| combine price | US$515,900 | dealer listing 2025 (21st_s7_700) | ownership 3,350 MXN/h |
| Kinze 1121 capacity | 1,100 bu = 38,763 L | Kinze specifications (kinze_specs_my2026) | 30,235 kg |
| Kinze 1121 unloading | 550 bu/min = 323 L/s | kinze_specs_my2026 | 756 kg per tick at the silo |
| 8R 410 fuel | 51 L/h medium pull | DLG test (dlg_8r410) | idle 10, road 40 L/h (assumption) |
| 8R 410 + Kinze 1121 price | about US$500k + US$132.5k | tractordata_8r410, dealer listings | ownership 3,286 MXN/h |
| cart field and road speed | 15 and 25 km/h | assumption (tractor max 50 km/h, tractordata_8r410) | 1 tick per cell, 72 ticks per 1.5 km of road |
| wheat bulk density | 780 kg/m³ (60 lb/bu) | Canadian Grain Commission (cgc_testweight) | |

## Field and crop

| parameter | value | source |
|---|---|---|
| wheat yield, Sonora 2024 | 6.33 t/ha (94.2 kg per cell) | SIAP via secondary report (siap_escenario_sep2024) |
| within-field yield variability | CV 0.12 (0.25 in clustered fields) | assumption, spatially correlated |
| wheat price | 5,410 MXN/t | SIAP bread wheat, Aug 2024 (siap_escenario_sep2024) |
| silo distance | 500 to 4,000 m | proposal range |
| trampled crop loss | 15 % of a cell's yield, once | assumption (tyre tracks over a 12.2 m swath) |

## Costs and labour

| parameter | value | source |
|---|---|---|
| diesel | 26.99 MXN/L | Profeco national average, Oct 2026 (cronica_diesel_oct2026) |
| exchange rate | 18.5525 MXN/USD | Banxico FIX 2026-11-13 (banxico_fix) |
| combine rental (idle weight) | US$247.50/h = 4,592 MXN/h | Kansas custom rates 2026 (ks_custom_2026) |
| ownership share per year | 14 % of price over 400 h (combine) and 500 h (cart) | assumption following the ISU A3-29 method (isu_a3_29) |
| repairs | 25 % of list price over 3,000 h | isu_a3_29 |
| shifts | 8 h day, 7 h night, 7.5 h mixed; overtime ≤ 3 h at 200 % | Ley Federal del Trabajo art. 60, 61, 66, 67 (lft_mx) |
| night premium | none in the LFT | lft_mx (night costs 8/7 per hour through the shorter jornada) |
| operator wage | 358 MXN/day (9,310 MXN/month over 26 days) | DataMexico (datamexico_operadores); minimum wage 315.04 (cce_salario2026) |
| 40 h week reform | phased in 2027 to 2030 | hogan_reform_2026, outside a one-day horizon |
| compaction loss | 10 % next-season yield on compacted soil; 60 to 80 % of compaction from the first pass | Iowa State extension (isu_compaction_2018) |
| tyre track share | 20 % of a cell | assumption |

## Sensitivity of the assumptions

The assumptions mostly change absolute J, not the ranking of methods, because all methods share them. We vary silo distance (500 to 4,000 m), fleet size and yield variability across the scenario families. The decisive assumption for logistics is cart road speed (25 km/h): it sets the cart cycle, and so how tight the fleet is.
