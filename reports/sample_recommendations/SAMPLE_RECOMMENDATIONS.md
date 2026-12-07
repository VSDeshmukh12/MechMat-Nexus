# Sample recommendations (generated from the real dataset by scripts/07_sample_recommendations.py)

These are engine outputs for illustrative requests, not engineering advice. Su/Sy are handbook values of unknown type (minimum vs typical).

## hardness_required
*Hardness-critical part: Bhn>=150 and Su>=500 mandatory; rank on hardness, strength, ductility. Only records with Brinell data can qualify (dataset has Bhn for 463 of 1552 records).*

Funnel: 1552 records -> 1299 unique alternatives -> 229 pass constraints (614 fail; 456 excluded because a required property is missing) -> 225 ranked (4 lack a ranking criterion).

Criteria: **Bhn** (benefit (higher is better), weight 0.50, 229 candidates with data); **Su** (benefit (higher is better), weight 0.33, 229 candidates with data); **A5** (benefit (higher is better), weight 0.17, 225 candidates with data)

| Rank | Material (dataset name) | TOPSIS | Su MPa | Sy MPa | Density kg/m³ | A5 % | HB | Also listed as |
|---|---|---|---|---|---|---|---|---|
| 1 | ANSI Steel SAE 5160 tempered at 400 F | 0.696 | 2220 | 1793 | 7860 | 4 | 627 | – |
| 2 | ANSI Steel SAE 8740 tempered at 400 F | 0.688 | 1999 | 1655 | 7860 | 10 | 578 | – |
| 3 | ANSI Steel SAE 9255 tempered at 400 F | 0.670 | 2103 | 2048 | 7860 | 1 | 601 | – |
| 4 | ANSI Steel SAE 51440C tempered at 600 F | 0.655 | 1965 | 1896 | 8030 | 2 | 580 | – |
| 5 | ANSI Steel SAE 4150 tempered at 400 F | 0.651 | 1931 | 1724 | 7860 | 10 | 530 | – |

**Why #1:** Ranked #1 of 225 qualifying alternatives with TOPSIS closeness 0.696 (1 = best possible, 0 = worst possible among these candidates). It meets all 2 mandatory requirement(s): Bhn 627 HB >= 150 HB; Su 2,220 MPa >= 500 MPa. Strong on: Bhn (627 HB), Su (2,220 MPa). Trade-off (weak among candidates): A5 (4 %).

**Sensitivity:** Across 1000 random weight sets close to yours, 'ANSI Steel SAE 5160 tempered at 400 F' (rank 1 with your weights) ranked first in 92% and in the top 3 in 95% of them.

| Alternative | Base rank | Rank-1 share | Top-3 share | Rank range (5th–95th pct) |
|---|---|---|---|---|
| ANSI Steel SAE 5160 tempered at 400 F | 1 | 92% | 95% | 1–6 |
| ANSI Steel SAE 8740 tempered at 400 F | 2 | 2% | 95% | 2–6 |
| ANSI Steel SAE 9255 tempered at 400 F | 3 | 0% | 89% | 2–14 |
| ANSI Steel SAE 51440C tempered at 600 F | 4 | 0% | 0% | 4–21 |
| ANSI Steel SAE 4150 tempered at 400 F | 5 | 0% | 2% | 4–12 |

Not ranked for missing data (examples): GOST Steel 35ChM GOST 4543-71 Quenching and cooling in the oil [Su=1000, Sy=850] (missing A5); GOST Steel 35G2 GOST 4543-71 Quenching and cooling in the water (missing A5); GOST Steel 40G2 GOST 4543-71 Quenching and cooling in the oil (missing A5)

## high_strength_steel_shaft
*High-strength ductile steel: Su>=800, Sy>=600, A5>=10 mandatory; steel family only; rank on specific strength, strength and ductility*

Funnel: 1552 records -> 1299 unique alternatives -> 120 pass constraints (663 fail; 46 excluded because a required property is missing) -> 120 ranked (0 lack a ranking criterion).

Criteria: **Su** (benefit (higher is better), weight 0.33, 120 candidates with data); **Sy** (benefit (higher is better), weight 0.33, 120 candidates with data); **A5** (benefit (higher is better), weight 0.22, 120 candidates with data); **E** (benefit (higher is better), weight 0.11, 120 candidates with data)

| Rank | Material (dataset name) | TOPSIS | Su MPa | Sy MPa | Density kg/m³ | A5 % | HB | Also listed as |
|---|---|---|---|---|---|---|---|---|
| 1 | ANSI Steel SAE 4042 tempered at 400 F | 0.733 | 1800 | 1662 | 7860 | 12 | 516 | – |
| 2 | ANSI Steel SAE 4150 tempered at 400 F | 0.724 | 1931 | 1724 | 7860 | 10 | 530 | – |
| 3 | ANSI Steel SAE 8740 tempered at 400 F | 0.721 | 1999 | 1655 | 7860 | 10 | 578 | – |
| 4 | ANSI Steel SAE 8650 tempered at 400 F | 0.719 | 1937 | 1675 | 7860 | 10 | 525 | – |
| 5 | ANSI Steel SAE 4340 tempered at 400 F | 0.712 | 1875 | 1675 | 7860 | 10 | 520 | – |

**Why #1:** Ranked #1 of 120 qualifying alternatives with TOPSIS closeness 0.733 (1 = best possible, 0 = worst possible among these candidates). It meets all 3 mandatory requirement(s): Su 1,800 MPa >= 800 MPa; Sy 1,662 MPa >= 600 MPa; A5 12 % >= 10 %. Strong on: Su (1,800 MPa), Sy (1,662 MPa). Trade-off (weak among candidates): A5 (12 %).

**Sensitivity:** Across 1000 random weight sets close to yours, 'ANSI Steel SAE 4042 tempered at 400 F' (rank 1 with your weights) ranked first in 61% and in the top 3 in 74% of them.

| Alternative | Base rank | Rank-1 share | Top-3 share | Rank range (5th–95th pct) |
|---|---|---|---|---|
| ANSI Steel SAE 4042 tempered at 400 F | 1 | 61% | 74% | 1–6 |
| ANSI Steel SAE 4150 tempered at 400 F | 2 | 17% | 96% | 1–3 |
| ANSI Steel SAE 8740 tempered at 400 F | 3 | 20% | 65% | 1–6 |
| ANSI Steel SAE 8650 tempered at 400 F | 4 | 0% | 44% | 2–5 |
| ANSI Steel SAE 4340 tempered at 400 F | 5 | 0% | 0% | 4–7 |

## lightweight_structural
*Lightweight structural part: Su>=400 MPa, Sy>=250 MPa, density<=3000 kg/m3 (mandatory); rank on strength, density and ductility*

Funnel: 1552 records -> 1299 unique alternatives -> 34 pass constraints (1265 fail; 0 excluded because a required property is missing) -> 34 ranked (0 lack a ranking criterion).

Criteria: **Su** (benefit (higher is better), weight 0.38, 34 candidates with data); **Sy** (benefit (higher is better), weight 0.25, 34 candidates with data); **Ro** (cost (lower is better), weight 0.25, 34 candidates with data); **A5** (benefit (higher is better), weight 0.12, 34 candidates with data)

| Rank | Material (dataset name) | TOPSIS | Su MPa | Sy MPa | Density kg/m³ | A5 % | HB | Also listed as |
|---|---|---|---|---|---|---|---|---|
| 1 | ANSI Aluminum Alloy 7178-T6 Wrought | 0.697 | 607 | 538 | 2700 | 10 | – | ANSI Aluminum Alloy 7178-T651 Wrought |
| 2 | ANSI Aluminum Alloy 7075-T6 Wrought | 0.675 | 572 | 503 | 2700 | 11 | 150 | ANSI Aluminum Alloy 7075-T651 Wrought |
| 3 | ANSI Aluminum Alloy 7178-T76 Wrought | 0.655 | 572 | 503 | 2700 | 10 | – | ANSI Aluminum Alloy 7178-T7651 Wrought |
| 4 | ANSI Aluminum Alloy 7050-T7651 Wrought | 0.644 | 552 | 490 | 2700 | 11 | – | – |
| 5 | ANSI Aluminum Alloy Alclad 7178-T6 Wrought | 0.631 | 558 | 490 | 2700 | 10 | – | ANSI Aluminum Alloy Alclad 7178-T651 Wrought |

**Why #1:** Ranked #1 of 34 qualifying alternatives with TOPSIS closeness 0.697 (1 = best possible, 0 = worst possible among these candidates). It meets all 3 mandatory requirement(s): Su 607 MPa >= 400 MPa; Sy 538 MPa >= 250 MPa; Ro 2,700 kg/m³ <= 3000 kg/m³. Strong on: Su (607 MPa), Sy (538 MPa).

**Sensitivity:** Across 1000 random weight sets close to yours, 'ANSI Aluminum Alloy 7178-T6 Wrought' (rank 1 with your weights) ranked first in 82% and in the top 3 in 86% of them.

| Alternative | Base rank | Rank-1 share | Top-3 share | Rank range (5th–95th pct) |
|---|---|---|---|---|
| ANSI Aluminum Alloy 7178-T6 Wrought | 1 | 82% | 86% | 1–13 |
| ANSI Aluminum Alloy 7075-T6 Wrought | 2 | 0% | 82% | 2–12 |
| ANSI Aluminum Alloy 7178-T76 Wrought | 3 | 0% | 74% | 3–18 |
| ANSI Aluminum Alloy 7050-T7651 Wrought | 4 | 0% | 6% | 3–16 |
| ANSI Aluminum Alloy Alclad 7178-T6 Wrought | 5 | 0% | 0% | 4–21 |
