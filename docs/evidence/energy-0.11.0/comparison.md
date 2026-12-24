# Energy 0.11.0 regeneration comparison

Old ref: `5733514`; new: working tree. Dates compared: 179 (2026-06-14 .. 2026-12-23).

All ratios are new mid / old mid. CO2 values are shown in tonnes (t), water in litres (L), energy in kWh.

## Operational CO2 (`co2_kg`)

- First date 2026-06-14: ratio 0.1337 (old mid 5225.9 t, new mid 698.6 t)
- Last date 2026-12-23: ratio 0.1924 (old mid 28915.7 t, new mid 5562.9 t)
- Min ratio: 0.1222 on 2026-09-12
- Max ratio: 0.2656 on 2026-11-20
- Low-endpoint ratio (new/old), min/median/max: 0.0510/0.0677/0.1350
- High-endpoint ratio (new/old), min/median/max: 1.2543/1.3343/2.1375
- Sum of daily mids: old 3040800.5 t; new 497918.8 t.

| Month | Median ratio |
| --- | --- |
| 2026-06 | 0.1295 |
| 2026-07 | 0.1268 |
| 2026-08 | 0.1297 |
| 2026-09 | 0.1435 |
| 2026-10 | 0.1587 |
| 2026-11 | 0.1753 |
| 2026-12 | 0.1817 |

## Embodied CO2 (`co2_kg_embodied`)

- First date 2026-06-14: ratio 0.1337 (old mid 2038.1 t, new mid 272.4 t)
- Last date 2026-12-23: ratio 0.1924 (old mid 11277.1 t, new mid 2169.5 t)
- Min ratio: 0.1222 on 2026-09-12
- Max ratio: 0.2656 on 2026-11-20
- Low-endpoint ratio (new/old), min/median/max: 0.0510/0.0677/0.1350
- High-endpoint ratio (new/old), min/median/max: 1.2543/1.3343/2.1375
- Sum of daily mids: old 1185912.2 t; new 194188.3 t.

| Month | Median ratio |
| --- | --- |
| 2026-06 | 0.1295 |
| 2026-07 | 0.1268 |
| 2026-08 | 0.1297 |
| 2026-09 | 0.1435 |
| 2026-10 | 0.1587 |
| 2026-11 | 0.1753 |
| 2026-12 | 0.1817 |

## Lifecycle total CO2 (`co2_kg_total`)

- First date 2026-06-14: ratio 0.1337 (old mid 7264.1 t, new mid 971.0 t)
- Last date 2026-12-23: ratio 0.1924 (old mid 40192.9 t, new mid 7732.4 t)
- Min ratio: 0.1222 on 2026-09-12
- Max ratio: 0.2656 on 2026-11-20
- Low-endpoint ratio (new/old), min/median/max: 0.0510/0.0677/0.1350
- High-endpoint ratio (new/old), min/median/max: 1.2543/1.3343/2.1375
- Sum of daily mids: old 4226712.7 t; new 692107.2 t.

| Month | Median ratio |
| --- | --- |
| 2026-06 | 0.1295 |
| 2026-07 | 0.1268 |
| 2026-08 | 0.1297 |
| 2026-09 | 0.1435 |
| 2026-10 | 0.1587 |
| 2026-11 | 0.1753 |
| 2026-12 | 0.1817 |

## Water (`water_liters`)

- First date 2026-06-14: ratio 0.1304 (old mid 39237234.3 L, new mid 5116802.8 L)
- Last date 2026-12-23: ratio 0.1758 (old mid 218691773.2 L, new mid 38451988.1 L)
- Min ratio: 0.1193 on 2026-09-12
- Max ratio: 0.2380 on 2026-11-20
- Low-endpoint ratio (new/old), min/median/max: 0.0493/0.0603/0.1137
- High-endpoint ratio (new/old), min/median/max: 1.2493/1.3264/2.0547
- Sum of daily mids: old 23773515284.3 L; new 3614114624.0 L.

| Month | Median ratio |
| --- | --- |
| 2026-06 | 0.1262 |
| 2026-07 | 0.1238 |
| 2026-08 | 0.1253 |
| 2026-09 | 0.1348 |
| 2026-10 | 0.1484 |
| 2026-11 | 0.1638 |
| 2026-12 | 0.1659 |

## Energy (`energy_kwh`)

- First date 2026-06-14: ratio 0.1300 (old mid 7967534.8 kWh, new mid 1035832.3 kWh)
- Last date 2026-12-23: ratio 0.1749 (old mid 43989577.3 kWh, new mid 7692457.9 kWh)
- Min ratio: 0.1193 on 2026-09-12
- Max ratio: 0.2360 on 2026-11-20
- Low-endpoint ratio (new/old), min/median/max: 0.0493/0.0601/0.1124
- High-endpoint ratio (new/old), min/median/max: 1.2493/1.3258/2.0440
- Sum of daily mids: old 4786291247.2 kWh; new 724656479.7 kWh.

| Month | Median ratio |
| --- | --- |
| 2026-06 | 0.1259 |
| 2026-07 | 0.1237 |
| 2026-08 | 0.1251 |
| 2026-09 | 0.1343 |
| 2026-10 | 0.1476 |
| 2026-11 | 0.1630 |
| 2026-12 | 0.1648 |

## Ratio cliffs (> 25% change vs previous date)

| Metric | Date | Previous date | Previous ratio | Ratio | Change | Old mid | New mid |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Operational CO2 | 2026-11-17 | 2026-11-16 | 0.1802 | 0.2447 | +35.7% | 31842.3 t | 7790.5 t |
| Embodied CO2 | 2026-11-17 | 2026-11-16 | 0.1802 | 0.2447 | +35.7% | 12418.5 t | 3038.3 t |
| Lifecycle total CO2 | 2026-11-17 | 2026-11-16 | 0.1802 | 0.2447 | +35.7% | 44260.7 t | 10828.8 t |
| Water | 2026-11-17 | 2026-11-16 | 0.1650 | 0.2191 | +32.8% | 235604627.3 L | 51627426.0 L |
| Energy | 2026-11-17 | 2026-11-16 | 0.1640 | 0.2174 | +32.6% | 47448324.5 kWh | 10313988.9 kWh |

Models with largest new operational-mid changes on 2026-11-17:

| Slug | Old mid before (t CO2) | Old mid after (t CO2) | New mid before (t CO2) | New mid after (t CO2) | Old energy source before/after | New energy source before/after |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| tencent/hy4-flash-20261116 | 688.3 | 7664.4 | 327.8 | 3649.7 | E-CLASS-SMALL / E-CLASS-SMALL | E-CLASS-T-LARGE / E-CLASS-T-LARGE |
| deepseek/deepseek-v4.1-flash-20260910 | 1676.5 | 2039.5 | 391.0 | 475.7 | E-CLASS-GAP / E-CLASS-GAP | E-CLASS-T-LARGE / E-CLASS-T-LARGE |
| z-ai/glm-5.3-flash-20260826 | 1053.1 | 1378.3 | 245.6 | 321.5 | E-CLASS-GAP / E-CLASS-GAP | E-CLASS-T-LARGE / E-CLASS-T-LARGE |

## Historical model-specific estimates vs benchmark measurements

- Dates with at least one model-specific estimate in the old column or benchmark-measured model in the new column (`precision.models_measured >= 1`): old 179/179, new 134/179.
- Highest historical model-specific estimate share (`precision.energy_measured_fraction`): old 0.310707 (31.07%) on 2026-08-03; new benchmark-measured share 0.018322 (1.83%) on 2026-07-08.

## What is not necessarily reasonable

- Embodied CO2 is a fixed ratio of operational CO2 in this method, so its fall is an artefact of the method, not evidence that hardware became cleaner. `lifecycle_mid_embodied_held_old` in the CSV holds the old embodied mid fixed while taking the new operational mid, to separate that artefact.
- Water scales with energy at an unchanged litres/kWh, so it is only as good as the energy estimate; its movement mirrors the energy movement by construction.
- Operational CO2: new high exceeds old high on 179 dates; new low is below old low on 179 dates; new mid is below old mid on 179 dates.
- Embodied CO2: new high exceeds old high on 179 dates; new low is below old low on 179 dates; new mid is below old mid on 179 dates.
- Lifecycle total CO2: new high exceeds old high on 179 dates; new low is below old low on 179 dates; new mid is below old mid on 179 dates.
- Water: new high exceeds old high on 179 dates; new low is below old low on 179 dates; new mid is below old mid on 179 dates.
- Energy: new high exceeds old high on 179 dates; new low is below old low on 179 dates; new mid is below old mid on 179 dates.

## How to rerun

From the repository root:

```bash
python -m pipeline.regenerate
python docs/evidence/energy-0.11.0/compare.py --old-ref 5733514
```
