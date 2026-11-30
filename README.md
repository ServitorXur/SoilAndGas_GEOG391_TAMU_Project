# Soil & Gas: where oil and gas spills would soak in fastest

**Midland and Ector counties, Texas (Permian Basin).** This project scores every soil in the two counties for how quickly a surface spill would infiltrate. It then overlays oil and gas wells, pipelines and surface water to find the facilities that most need inspection.

> About one-third of operating wells (**8,637**) sit on soils where a spill would infiltrate quickly. **1,869** of those are within 300 m of a stream, lake or playa, which makes them the priority for inspection and spill prevention.

![Priority wells](maps/M5_priority_wells.png)

## Key findings

| | Result |
|---|---|
| Land on high-vulnerability soil | **34.9%** (Medium 24.0%, Low 41.1%) |
| Operating wells on high-vulnerability soil | **8,637 of 26,752** (about 1 in 3) |
| Midland vs. Ector | 40% vs. 25% of operating wells on high soil |
| Priority wells (high soil, ≤ 300 m from water) | **1,869** (Midland 1,153, Ector 716) |
| Sensitivity of the 300 m cutoff | 372 at 100 m · 3,669 at 500 m |
| Pipeline miles on high-vulnerability soil | **4,653 of 13,237** (35%) |
| Wells vs. land area | χ² = 79.2, p < 0.001, Cramér's V = 0.04: wells sit on high soil in about the same share as high soil covers the land |

## Maps

| | |
|---|---|
| ![Study area](maps/M1_study_area.png) **1. Study area**: 2,796 lakes, playas and reservoirs | ![Soil vulnerability](maps/M2_soil_vulnerability.png) **2. Soil vulnerability**: 35% of land is High |
| ![Wells](maps/M3_wells.png) **3. Wells**: 8,637 operating wells on High soil | ![Pipelines](maps/M4_pipelines.png) **4. Pipelines**: 4,653 miles cross High soil |

Every number on the maps is computed from the geodatabase by [scripts/make_maps.py](scripts/make_maps.py), not typed in by hand.

## Method

1. **Prepare.** Merge both counties' data, clip it to the study area and project it to NAD 1983 Texas Centric Albers (WKID 3083).
2. **Score soils.** Each SSURGO map unit gets 1–3 points on six factors, which are combined as a weighted sum (1.0–3.0). The sum is classed **High** at 2.34 or above, **Medium** from 1.67 to 2.34, and **Low** below 1.67; a unit missing any factor is **No data**.

   | Factor | Weight | High (3) | Medium (2) | Low (1) |
   |---|---|---|---|---|
   | Saturated hydraulic conductivity (Ksat, 0–50 cm) | 0.30 | > 10 µm/s | 1–10 µm/s | < 1 µm/s |
   | Hydrologic soil group | 0.20 | A | B | C or D |
   | Texture | 0.15 | Sand ≥ 70% | Other | Clay ≥ 35% |
   | Depth to restrictive layer | 0.15 | > 150 cm or none | 50–150 cm | < 50 cm |
   | Water table depth | 0.10 | < 100 cm | 100–200 cm | > 200 cm or none |
   | Drainage class | 0.10 | Excessively drained | Well drained | Moderately well or wetter |

3. **Overlay.** Wells are spatially joined to the soil they sit on, and pipelines are intersected with the soil layer so each segment carries its soil class.
4. **Distance to water.** For each well and pipeline segment, find the nearest NHDPlus HR stream, lake or playa and flag it if it is within 300 m. The result was also checked at 100 m and 500 m.
5. **Summarize.** Produce counts and miles by class, plus a chi-square test of wells against land area.

"Operating" wells are Railroad Commission status codes grouped as *Active* or *Injection*.

## Limitations

- SSURGO describes soil properties, not spills. The maps show **potential** impact, not observed contamination.
- Ksat measures how fast water moves through soil. Oil behaves differently, so the results are relative potential.
- Railroad Commission pipeline locations are approximate.
- Water-table data is sparse because groundwater here is deep: only 3 of 64 soil units report it.
- The weights and the 300 m cutoff are team judgments. The 100 / 300 / 500 m comparison shows the main result holds.

## Run the analysis: ArcGIS Pro toolbox

[scripts/SoilGasVulnerability.pyt](scripts/SoilGasVulnerability.pyt) runs the whole workflow (steps 1–5 above) on any study area. It writes `soil_risk`, `wells_final`, `pipes_final` and summary tables to a geodatabase, and reports the headline numbers in the tool messages.

1. In ArcGIS Pro's **Catalog** pane, right-click **Toolboxes → Add Toolbox** and pick `SoilGasVulnerability.pyt`.
2. Open **Soil Spill Vulnerability of Oil and Gas Facilities** and give it:
   - well points
   - pipelines
   - surface water
   - a study-area polygon
   - SSURGO soil polygons that already carry the soil properties. The field defaults are the project's names: Soil Data Viewer ratings for Ksat, sand, clay and depth to restrictive layer, and `muaggatt` fields for hydrologic group, water table and drainage. Other field names can be picked in the tool.
3. Pick an output geodatabase. The coordinate system (Texas Centric Albers) and the near-water distance (300 m) have defaults.

The tool uses one near-water distance per run; re-run it with 100 or 500 to repeat the sensitivity check.

Checked against the project geodatabase, the toolbox's rules reproduce the original analysis exactly: all 64 soil map units get the same six scores and class, and all 44,671 wells get the same status group.

## Reproduce the maps

You need ArcGIS Pro (for `arcpy`) and the project package `SoilGas_Master.gdb`.

```powershell
& "C:\Program Files\ArcGIS\Pro\bin\Python\envs\arcgispro-py3\python.exe" scripts\make_maps.py "path\to\SoilGas_Master.gdb"
```

The PNGs are written to `maps/` at 3200 × 2000 px. The style helpers are in [scripts/maputil.py](scripts/maputil.py).

## Repository layout

```
maps/      finished maps (PNG)
scripts/   SoilGasVulnerability.pyt (ArcGIS Pro toolbox: the analysis)
           make_maps.py (builds all five maps) + maputil.py (shared map style)
```

The raw and working GIS data (about 14 GB, in `SoilGas_Master/`) is not in the repository.

## Data sources

- Soils: USDA NRCS, SSURGO
- Wells and pipelines: Railroad Commission of Texas
- Streams, lakes and playas: USGS, NHDPlus High Resolution
- County boundaries: U.S. Census Bureau, TIGER/Line
