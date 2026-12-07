# MMN Data Dictionary — `Data.csv` (original, 1,552 rows × 15 columns)

Units are **inferred** from typical handbook values (the file carries no unit row). Please confirm them against your source.

| Column | Meaning (as understood) | Type | Unit (inferred) | Non-null | Notes |
|---|---|---|---|---|---|
| Std | Standard family of the grade | text | – | 1552 | 8 values: ANSI 622, GOST 323, CSN 172, DIN 114, ISO 91, NF 91, BS 72, JIS 67 |
| ID | Row GUID | text | – | 1552 | Unique per row; carries no engineering meaning |
| Material | Grade designation | text | – | 1552 | 1,225 unique names; **not unique per row** (e.g. 20 rows "Grey cast iron") |
| Heat treatment | Condition / process | text | – | 802 | 48.3% missing; 44 free-text values (normalized, annealed, "tempered at 400 F", Wrought, Cast (T6) ...) |
| Su | Ultimate tensile strength | number | MPa | 1552 | 69 – 2220 |
| Sy | Yield strength | number | MPa | 1552 | 28 – 2048; **8 rows are text like "280 max"** |
| A5 | Elongation at fracture (5d gauge) | number | % | 1346 | 0.5 – 70 |
| Bhn | Brinell hardness | number | HB | 463 | steel 278, aluminium 159, cast iron 26 |
| E | Young's modulus | number | MPa | 1552 | 73,000 – 219,000; only 43 distinct values |
| G | Shear modulus | number | MPa | 1552 | 26,000 – 769,000; **51 rows corrupt** |
| mu | Poisson's ratio | number | – | 1552 | 0.20 – 0.35; 11 distinct values |
| Ro | Density | number | kg/m³ | 1552 | 1,750 – 8,930; 35 distinct values |
| pH | **Unknown — undocumented** | number | ? | 193 | 190 – 1360; no confirmed meaning, **excluded from use** until you confirm |
| Desc | Free-text description (e.g. "stainless", "Structural steel") | text | – | 981 | 83 distinct values |
| HV | Vickers hardness | number | HV | 165 | never co-occurs with Bhn on the same row |

## Derived file `material.csv` (8 columns)
Produced from `Data.csv` by `Decision Tree.py`: `Material` = `Std + Material + Heat treatment` joined by spaces (750 rows end with a trailing space), keeps Su, Sy (with " max" stripped), E, G, mu, Ro, and adds `Use`.
`Use` = True when **all six** properties fall inside hard-coded windows (Su 336–505, Sy 251–376, E 165–248 GPa, G 63–94 GPa, mu 0.24–0.36, Ro 6200–9400). I recomputed it: it matches the file on all 1,552 rows (135 True / 1,417 False). It is a **rule, not measured data**, so it is not a prediction target.
