"""Build the five Soil & Gas maps (minimal-maps style) from the project geodatabase.

Usage (ArcGIS Pro Python):
    "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\envs\\arcgispro-py3\\python.exe" scripts/make_maps.py [path\\to\\SoilGas_Master.gdb]

Every number on the maps is computed here from the data.
"""
import collections
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("MAP_OUT", os.path.join(HERE, "..", "maps"))

import arcpy
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import to_rgb, to_hex
import maputil as mu
from maputil import C, T

GDB = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("SOILGAS_GDB")
if not GDB:
    sys.exit("usage: make_maps.py <path to SoilGas_Master.gdb>  (or set SOILGAS_GDB)")
fc = lambda n: os.path.join(GDB, n)
SR = arcpy.Describe(fc("soil_risk")).spatialReference
MI = 1609.344


def mix(c, a):
    """Colour c at opacity a over the page background, as a solid hex."""
    f, b = np.array(to_rgb(c)), np.array(to_rgb(T["bg"]))
    return to_hex(a * f + (1 - a) * b)


# team's class order and hue (red > orange > yellow > grey), tuned for a dark page:
# the riskiest class is the brightest, Low is a dim yellow so it does not shout
CLASSES = ["High", "Medium", "Low", "No data"]
RISK = {"High": C["red4"], "Medium": C["orange4"], "Low": mix(C["gold3"], 0.55), "No data": C["gray1"]}
WATER = C["cerulean4"]
OPERATING = ("Active", "Injection")

# ---- data ----------------------------------------------------------------------------
counties = mu.read(fc("Study_Area_Counties"), ["NAME"], sr=SR)
soils = mu.read(fc("soil_risk"), ["risk_class", "muname"])
lakes = mu.read(fc("lakes_final"), [])
streams = mu.read(fc("streams_final"), ["FType"])
pipes = mu.read(fc("pipelines_Final"), ["risk_class"])
wells = []  # (x, y, risk, status, near_dist_m, county)
with arcpy.da.SearchCursor(fc("wells_Final"), ["SHAPE@XY", "risk_class", "status_group", "NEAR_DIST", "NAME"],
                           spatial_reference=SR) as cur:
    for (x, y), r, s, d, n in cur:
        wells.append((x, y, r or "No data", s, d, n))

EXTENT = mu.extent_of(counties, 0.03)
county_km2 = sum(g.area for _, g in counties) / 1e6


MANMADE = (428, 336)  # NHD feature types: water pipeline, canal/ditch


def draw_water(ax, color, lw=0.7):
    mu.draw_polys(ax, lakes, fc=color, z=4)
    nat = [f for f in streams if f[0]["FType"] not in MANMADE]
    man = [f for f in streams if f[0]["FType"] in MANMADE]
    ax.add_collection(LineCollection(segments(nat)[0], colors=color, linewidths=lw, zorder=3))
    ax.add_collection(LineCollection(segments(man)[0], colors=color, linewidths=lw * 0.8, zorder=3,
                                     linestyles=(0, (3, 2)), alpha=0.7))
    return sum(g.length for _, g in nat) / MI, sum(g.length for _, g in man) / MI


def risk(a):
    return a["risk_class"] or "No data"


def segments(feats):
    segs, cols = [], []
    for a, g in feats:
        for part in g:
            pts = [(p.X, p.Y) for p in part if p is not None]
            if len(pts) > 1:
                segs.append(pts)
                cols.append(a)
    return segs, cols


def base(place_extra=None):
    """Page + map axes + county ground and outlines (the shared back layers)."""
    fig = mu.page(PLACE)
    ax = mu.map_axes(fig, EXTENT)
    mu.draw_polys(ax, counties, fc=T["ground"], z=0)
    return fig, ax


def outlines(ax, z=15):
    mu.draw_polys(ax, counties, ec=C["gray3"], lw=1.1, z=z)
    for a, g in counties:
        c = g.centroid
        ax.text(c.X, g.extent.YMax - (g.extent.YMax - g.extent.YMin) * 0.06, a["NAME"].upper() + " COUNTY",
                fontsize=10, color=T["muted"], ha="center", va="top", zorder=z + 1,
                path_effects=mu.halo(T["bg"], 3), fontweight="semibold")


def towns(ax):
    mu.TOWNS.update({"Midland": (31.9973, -102.0779), "Odessa": (31.8457, -102.3676)})
    mu.town_dots(ax, ["Midland", "Odessa"], sr=SR, big=("Midland", "Odessa"))


def furniture(ax):
    x0, x1 = ax.get_xlim()
    length = mu.nice((x1 - x0) / 7 / MI)
    length = length if length * MI <= (x1 - x0) / 5 else length / 2
    mu.scale(ax, length * MI, "%g miles" % length)


def footer(fig, note, sources):
    mu.credit(fig, note, sources=sources, proj="NAD 1983 Texas Centric Albers")


def pct(a, b):
    return 100.0 * a / b


SRC_COUNTY = "Counties: U.S. Census Bureau TIGER/Line"
SRC_SOIL = "Soils: USDA NRCS SSURGO"
SRC_WATER = "Streams, lakes and playas: USGS NHDPlus HR"
SRC_WELLS = "Wells: Railroad Commission of Texas"
SRC_PIPES = "Pipelines: Railroad Commission of Texas"


def haversine_km(a, b):
    (la1, lo1), (la2, lo2) = [(math.radians(p[0]), math.radians(p[1])) for p in (a, b)]
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


DALLAS_KM = haversine_km((31.9973, -102.0779), (32.7767, -96.7970))
PLACE = "Midland and Ector counties, Texas  ·  Permian Basin, %d km west of Dallas" % round(DALLAS_KM, -1)

# shared numbers -------------------------------------------------------------------------
soil_area = collections.Counter()
for a, g in soils:
    soil_area[risk(a)] += g.area
scored = sum(v for k, v in soil_area.items() if k != "No data")
high_share = pct(soil_area["High"], scored)
op = [w for w in wells if w[3] in OPERATING]
op_high = [w for w in op if w[2] == "High"]


# =========================================================================================
# M1  Study area: where the water is
# =========================================================================================
def m1():
    fig, ax = base()
    stream_mi, man_mi = draw_water(ax, WATER)
    outlines(ax)
    towns(ax)
    furniture(ax)
    y = mu.hero(fig, "Water here sits in thousands\nof small, scattered basins.", format(len(lakes), ","),
                "lakes, playas (shallow basins that fill after rain)\nand small reservoirs across %s km²" %
                format(round(county_km2, -1), ",.0f"), WATER)
    mu.swatches(fig, y, [("Lakes, playas and reservoirs   %s" % format(len(lakes), ","), WATER),
                         ("Streams (mostly dry washes)   %s mi" % format(round(stream_mi), ","), WATER, "line"),
                         ("Canals and water pipelines (dashed)   %s mi" % format(round(man_mi), ","),
                          mix(WATER, 0.7), "line"),
                         ("County boundary", C["gray3"], "outline"),
                         ("City", T["text"], "dot")],
                title="Study area")
    footer(fig, "Playas recharge the groundwater below, so a spill near one can reach the aquifer.",
           [SRC_COUNTY, SRC_WATER])
    mu.save(fig, "M1_study_area.png")


# =========================================================================================
# M2  Soil vulnerability
# =========================================================================================
def m2():
    fig, ax = base()
    mu.draw_polys(ax, soils, ec=T["bg"], lw=0.25, z=2, color_fn=lambda a: RISK[risk(a)])
    outlines(ax)
    towns(ax)
    furniture(ax)
    high_names = collections.Counter()
    for a, g in soils:
        if risk(a) == "High":
            high_names[a["muname"].split(",")[0].split(" ")[0]] += g.area
    biggest = ", ".join(n for n, _ in high_names.most_common(3))
    y = mu.hero(fig, "A third of the land would\nsoak up a spill fast.", "%.0f%%" % high_share,
                "of the scored land has highly vulnerable soil,\nmostly sandy. Biggest:\n%s" % biggest, RISK["High"])
    items = [("%s   %.1f%%" % (k, pct(soil_area[k], scored)), RISK[k]) for k in CLASSES[:3]]
    items.append(("No data (water, pits)   %d units" % sum(risk(a) == "No data" for a, _ in soils), RISK["No data"]))
    mu.swatches(fig, y, items, title="Soil vulnerability, share of land")
    footer(fig, "Each soil scored 1–3 on six properties (how fast water moves through it, texture, "
                "depth to rock, water table, drainage, runoff group); the weighted sum sets the class. "
                "This is potential, not observed contamination.",
           [SRC_COUNTY, SRC_SOIL])
    mu.save(fig, "M2_soil_vulnerability.png")


# =========================================================================================
# M3  Operating wells by soil vulnerability
# =========================================================================================
def m3():
    fig, ax = base()
    mu.draw_polys(ax, soils, z=1, color_fn=lambda a: mix(RISK[risk(a)], 0.22))
    for k in ["Low", "Medium", "No data", "High"]:  # High last so it sits on top
        pts = np.array([(w[0], w[1]) for w in op if w[2] == k]).reshape(-1, 2)
        ax.scatter(pts[:, 0], pts[:, 1], s=1.6, c=RISK[k], lw=0, zorder=5, alpha=0.85)
    outlines(ax)
    towns(ax)
    furniture(ax)
    n = collections.Counter(w[2] for w in op)
    by_cty = {c: (sum(w[5] == c and w[2] == "High" for w in op), sum(w[5] == c for w in op))
              for c in ("Midland", "Ector")}
    y = mu.hero(fig, "About 1 in 3 operating wells\nsits on vulnerable soil.", format(len(op_high), ","),
                "of %s operating wells are on high-vulnerability soil\nMidland %.0f%%, Ector %.0f%%" %
                (format(len(op), ","), *(pct(*by_cty[c]) for c in ("Midland", "Ector"))), RISK["High"])
    mu.swatches(fig, y, [("%s   %s" % (k, format(n[k], ",")), RISK[k], "dot") for k in CLASSES],
                title="Operating wells, by soil they sit on")
    footer(fig, "Operating = active or injection wells; plugged and never-drilled wells are left out. "
                "High soil holds %.0f%% of wells and %.0f%% of land: drilling neither sought nor avoided it." %
           (pct(len(op_high), len(op) - n["No data"]), high_share),
           [SRC_COUNTY, SRC_SOIL, SRC_WELLS])
    mu.save(fig, "M3_wells.png")


# =========================================================================================
# M4  Pipelines by soil vulnerability
# =========================================================================================
def m4():
    fig, ax = base()
    segs, attrs = segments(pipes)
    order = {"Low": 0, "No data": 1, "Medium": 2, "High": 3}
    idx = sorted(range(len(segs)), key=lambda i: order[risk(attrs[i])])
    ax.add_collection(LineCollection([segs[i] for i in idx], colors=[RISK[risk(attrs[i])] for i in idx],
                                     linewidths=0.55, zorder=4, capstyle="round"))
    outlines(ax)
    towns(ax)
    furniture(ax)
    miles = collections.Counter()
    for a, g in pipes:
        miles[risk(a)] += g.length / MI
    total = sum(miles.values())
    y = mu.hero(fig, "A third of the pipeline\ncrosses vulnerable soil.", format(round(miles["High"]), ","),
                "of %s pipeline miles cross high-vulnerability soil\n(%.0f%%)" %
                (format(round(total), ","), pct(miles["High"], total)), RISK["High"])
    mu.swatches(fig, y, [("%s   %s mi" % (k, format(round(miles[k]), ",")), RISK[k], "line") for k in CLASSES],
                title="Pipeline miles, by soil crossed")
    footer(fig, "Each pipeline piece takes the class of the soil under it. Pipeline locations are approximate.",
           [SRC_COUNTY, SRC_SOIL, SRC_PIPES])
    mu.save(fig, "M4_pipelines.png")


# =========================================================================================
# M5  Priority wells: high soil within 300 m of water
# =========================================================================================
def m5():
    def prio(d):
        return [w for w in op_high if w[4] is not None and 0 <= w[4] <= d]

    p = prio(300)
    fig, ax = base()
    draw_water(ax, mix(WATER, 0.6), lw=0.6)
    rest = np.array([(w[0], w[1]) for w in op])  # priority wells are drawn on top of these
    ax.scatter(rest[:, 0], rest[:, 1], s=1.0, c=C["dg5"], lw=0, zorder=4)
    pts = np.array([(w[0], w[1]) for w in p])
    ax.scatter(pts[:, 0], pts[:, 1], s=7, c=RISK["High"], lw=0, zorder=6)
    outlines(ax)
    towns(ax)
    furniture(ax)
    cty = collections.Counter(w[5] for w in p)
    y = mu.hero(fig, "These wells are the ones\nto inspect first.", format(len(p), ","),
                "operating wells on high-vulnerability soil within\n300 m of a stream, lake or playa",
                RISK["High"])
    mu.swatches(fig, y, [("Priority well   Midland %s · Ector %s" % (format(cty["Midland"], ","),
                                                                    format(cty["Ector"], ",")), RISK["High"], "dot"),
                         ("Other operating well   %s" % format(len(op) - len(p), ","), C["dg5"], "dot"),
                         ("Lake or playa", mix(WATER, 0.6)),
                         ("Stream, canal or water pipeline", mix(WATER, 0.6), "line")],
                title="Priority wells")
    footer(fig, "Distance is straight-line to the nearest mapped water, including canals. The 300 m cutoff is a judgment: "
                "at 100 m there are %s priority wells, at 500 m %s." %
           (format(len(prio(100)), ","), format(len(prio(500)), ",")),
           [SRC_COUNTY, SRC_SOIL, SRC_WATER, SRC_WELLS])
    mu.save(fig, "M5_priority_wells.png")


if __name__ == "__main__":
    print("High share of scored land: %.1f%%  operating wells: %d  on High: %d" % (high_share, len(op), len(op_high)))
    for f in (m1, m2, m3, m4, m5):
        f()
