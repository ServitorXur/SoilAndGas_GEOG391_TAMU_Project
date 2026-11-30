# Soil & Gas: where oil and gas spills would soak in fastest

**Midland and Ector counties, Texas (Permian Basin).** This project scores every soil in the two counties for how quickly a surface spill would infiltrate. It then overlays oil and gas wells, pipelines and surface water to find the facilities that most need inspection.

> About one-third of operating wells (**8,637**) sit on soils where a spill would infiltrate quickly. **1,869** of those are within 300 m of a stream, lake or playa, which makes them the priority for inspection and spill prevention.

![Priority wells](maps/M5_priority_wells.png)

## Quick start

| | |
|---|---|
| **You need** | ArcGIS Pro 3.x with its bundled Python (`arcgispro-py3`), which provides `arcpy`. `arcpy` can't be installed with pip. Developed and checked with ArcGIS Pro 3.7.3 and Python 3.13. |
| **Run the analysis** | Add [scripts/SoilGasVulnerability.pyt](scripts/SoilGasVulnerability.pyt) to ArcGIS Pro and run the tool (see [below](#run-the-analysis-arcgis-pro-toolbox)). |
| **Make the maps** | `python scripts\make_maps.py <path\to\SoilGas_Master.gdb>` |
| **Outputs** | The tool writes feature classes and summary tables to the geodatabase you choose; the map script writes PNGs to `maps/`. |
| **Tests** | `python -m unittest discover tests` (plain Python, no ArcGIS needed) |

Run `python` from ArcGIS Pro's **Python Command Prompt** (Start menu → ArcGIS), where it already points to `arcgispro-py3`. Otherwise use the full path, usually `C:\Program Files\ArcGIS\Pro\bin\Python\envs\arcgispro-py3\python.exe`.

## Key findings

| | Result |
|---|---|
| Land on high-vulnerability soil | **34.9%** (Medium 24.0%, Low 41.1%) |
| Operating wells on high-vulnerability soil | **8,637 of 26,752** (about 1 in 3) |
| Midland vs. Ector | 40% vs. 25% of operating wells on high soil |
| Priority wells (high soil, ≤ 300 m from water) | **1,869** (Midland 1,153, Ector 716) |
| Sensitivity of the 300 m cutoff | 372 at 100 m · 3,669 at 500 m |
| Pipeline miles on high-vulnerability soil | **4,653 of 13,237** (35%) |
| Wells vs. land area | χ² = 78.1, df = 2, p < 0.001, Cramér's V = 0.04 ([details](#chi-square-wells-vs-land-area)) |

**What it means:**
- **Drilling neither sought out nor avoided vulnerable soil.** Wells sit on high-vulnerability soil in almost the same share as that soil covers the land (32% vs. 35%). The chi-square test is significant only because the sample is large; the effect size is negligible.
- **Midland's higher exposure comes from its soils.** 39% of Midland's land is high-vulnerability soil, against 30% in Ector. Midland's 40% of wells on high soil roughly matches its land. Ector's 25% is a little below its land share.
- **The priority count depends on the cutoff; the soil finding does not.** Priority wells number 372, 1,869 and 3,669 at 100, 300 and 500 m, so the exact count is a judgment call. The 1-in-3 share of wells on high-vulnerability soil does not use distance at all.

## Maps

| | |
|---|---|
| ![Study area](maps/M1_study_area.png) **1. Study area**: 2,796 lakes, playas and reservoirs | ![Soil vulnerability](maps/M2_soil_vulnerability.png) **2. Soil vulnerability**: 35% of land is High |
| ![Wells](maps/M3_wells.png) **3. Wells**: 8,637 operating wells on High soil | ![Pipelines](maps/M4_pipelines.png) **4. Pipelines**: 4,653 miles cross High soil |

Every number on the maps is computed from the geodatabase by [scripts/make_maps.py](scripts/make_maps.py), not typed in by hand.

## Method

1. **Prepare.** The study area is the two county polygons from Census TIGER/Line 2025, with no buffer. Each county's wells, pipelines and water layers are merged, clipped to the study area and projected to NAD 1983 Texas Centric Albers (WKID 3083).
2. **Score soils.** Each SSURGO map unit gets 1–3 points on six factors, which are combined as a weighted sum (1.0–3.0). The sum is classed **High** at 2.34 or above, **Medium** from 1.67 to 2.34, and **Low** below 1.67; a unit missing any factor is **No data**.

   | Factor | Weight | High (3) | Medium (2) | Low (1) |
   |---|---|---|---|---|
   | Saturated hydraulic conductivity (Ksat, 0–50 cm) | 0.30 | > 10 µm/s | 1–10 µm/s | < 1 µm/s |
   | Hydrologic soil group | 0.20 | A | B | C or D |
   | Texture | 0.15 | Sand ≥ 70% | Other | Clay ≥ 35% |
   | Depth to restrictive layer | 0.15 | > 150 cm or none | 50–150 cm | < 50 cm |
   | Water table depth | 0.10 | < 100 cm | 100–200 cm | > 200 cm or none |
   | Drainage class | 0.10 | Excessively drained | Well drained | Moderately well or wetter |

   Dual hydrologic groups (such as A/D) use the first letter.

3. **Overlay.** Wells are spatially joined to the soil they sit on, and pipelines are intersected with the soil layer so each segment carries its soil class.
4. **Distance to water.** For each well and pipeline segment, find the nearest NHDPlus HR stream, lake or playa (straight-line distance) and flag it if it is within 300 m. The result was also checked at 100 m and 500 m.
5. **Summarize.** Produce counts and miles by class, plus a chi-square test of wells against land area.

### Well status groups

Wells are grouped by the Railroad Commission of Texas `SYMNUM` code. **Operating** means Active or Injection.

| Group | SYMNUM codes |
|---|---|
| Active | 4, 5, 6, 19, 20, 86, 87 |
| Injection | 11, 21, 22, 23, 104–107, 124–127, 144–147 |
| Plugged | 3, 7, 8, 10, 116–119, 136–139, 152–155 |
| Not drilled | 2, 9 |
| Other | any other code |

### Chi-square: wells vs. land area

This is a goodness-of-fit test. It compares the observed operating wells in each soil class with the count expected if wells were spread in proportion to land area. The 43 wells on No-data soil are left out, so n = 26,709 and df = 2.

| Class | Share of land | Observed wells | Expected wells |
|---|---|---|---|
| High | 34.9% | 8,637 | 9,317 |
| Medium | 24.0% | 6,567 | 6,403 |
| Low | 41.1% | 11,505 | 10,989 |

χ² = 78.1, p ≈ 1 × 10⁻¹⁷, Cramér's V = √(χ² / (n·2)) = 0.04.

## Limitations

- SSURGO describes soil properties, not spills. The maps show **potential** impact, not observed contamination.
- Ksat measures how fast water moves through soil. Oil behaves differently, so the results are relative potential.
- Railroad Commission pipeline locations are approximate.
- Water-table data is sparse because groundwater here is deep: only 3 of 64 soil units report it.
- The weights and the 300 m cutoff are team judgments. The 100 / 300 / 500 m comparison shows the main result holds.
- "Water" includes 148 miles of NHD canals and water pipelines along with natural streams, because the distance-to-water step used the full NHD flowline layer.

## Run the analysis: ArcGIS Pro toolbox

[scripts/SoilGasVulnerability.pyt](scripts/SoilGasVulnerability.pyt) runs the whole workflow (steps 1–5 above) on any study area. It writes `soil_risk`, `wells_final`, `pipes_final` and summary tables to a geodatabase, and reports the headline numbers in the tool messages.

1. In ArcGIS Pro's **Catalog** pane, right-click **Toolboxes → Add Toolbox** and pick `SoilGasVulnerability.pyt`.
2. Open **Soil Spill Vulnerability of Oil and Gas Facilities** and give it:
   - well points (one layer per county is fine; they are merged)
   - pipelines
   - surface water (streams, lakes, playas)
   - a study-area polygon
   - SSURGO soil map-unit polygons that already carry the soil fields below
3. Pick an output geodatabase. The coordinate system (Texas Centric Albers) and the near-water distance (300 m) have defaults.

The tool uses one near-water distance per run; re-run it with 100 or 500 to repeat the sensitivity check.

**Soil fields the tool expects.** These are the defaults; other names can be picked in the tool.

| Input | Default field | Units | Where it comes from |
|---|---|---|---|
| Ksat | `Ksat_WA_0_50_cm` | µm/s | Soil Data Viewer: weighted average, 0–50 cm |
| Sand | `Sand_WA_0_50_cm` | % | Soil Data Viewer: weighted average, 0–50 cm |
| Clay | `Clay_WA_0_50_cm` | % | Soil Data Viewer: weighted average, 0–50 cm |
| Depth to restrictive layer | `Dep2AnyRes_DCD` | cm | Soil Data Viewer: dominant condition |
| Hydrologic soil group | `hydgrpdcd` | A–D | SSURGO `muaggatt` table |
| Water table depth | `wtdepannmin` | cm | SSURGO `muaggatt` table (annual minimum) |
| Drainage class | `drclassdcd` | text | SSURGO `muaggatt` table |

The Soil Data Viewer ratings were made in SSURGO Portal and joined to the map-unit polygons on `mukey`. Wells also need the RRC `SYMNUM` field to get a status group.

## Tests

| | Command | Needs |
|---|---|---|
| Scoring rules | `python -m unittest discover tests` | Any Python 3 |
| Rules vs. stored results | `python tests\check_against_gdb.py <SoilGas_Master.gdb>` | ArcGIS Pro and the project geodatabase |

The second check re-scores all 64 soil map units and re-groups all 44,671 wells from their raw fields, then compares them with the saved results: 0 mismatches.

## Repository layout

```
maps/      finished maps (PNG)
scripts/   SoilGasVulnerability.pyt  ArcGIS Pro toolbox: the analysis
           make_maps.py              builds all five maps
           maputil.py                shared map style
tests/     test_scoring.py           unit tests for the scoring rules
           check_against_gdb.py      rules vs. the project's stored results
```

The raw and working GIS data (about 14 GB) is not in the repository. Every dataset below is free to download.

## Data sources

| Data | Publisher | Version / downloaded |
|---|---|---|
| Soils (SSURGO) | USDA NRCS, via SSURGO Portal | Survey areas TX329 (Midland) and TX606 (Ector and Crane); downloaded November 2026 |
| Wells and pipelines | Railroad Commission of Texas | County files 135 (Ector) and 329 (Midland); downloaded November 2026 |
| Streams, lakes and playas | USGS, NHDPlus High Resolution | HU4 units 1208, 1209 and 1307; downloaded November 2026 |
| County boundaries | U.S. Census Bureau, TIGER/Line | 2025 |

Soil, well and pipeline records change over time, so a fresh download may give slightly different counts.

## How to cite

> Mackintosh, N. (2026). *Soil & Gas: soil spill vulnerability of oil and gas facilities in Midland and Ector counties, Texas* [Software and maps]. GitHub. https://github.com/ServitorXur/SoilAndGas_GEOG391_TAMU_Project

## Author and license

Nathan Mackintosh ([ServitorXur on GitHub](https://github.com/ServitorXur)). Please open an issue for questions.

Code is released under the [MIT License](LICENSE). The maps use public data from U.S. government agencies and the Railroad Commission of Texas.
