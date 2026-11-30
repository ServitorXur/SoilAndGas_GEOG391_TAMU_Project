"""Minimal dark map style: shared helpers and house style (minimal-maps skill).

Style: an operational-workspace look built on the Blueprint design system
(colour tokens and font stack: Segoe UI for interface text, Consolas for data).
"""
import os
import re
import textwrap

try:  # arcpy (ArcGIS Pro Python) is only needed for read(), road_feats() and project()
    import arcpy
except ImportError:
    arcpy = None
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib import font_manager
from matplotlib.lines import Line2D
from matplotlib.path import Path
from matplotlib.patches import PathPatch, Rectangle, FancyBboxPatch, Ellipse, Polygon as MplPolygon
from matplotlib.transforms import ScaledTranslation
import numpy as np

# where PNGs go; override with the MAP_OUT environment variable
OUT_DIR = os.environ.get("MAP_OUT", os.getcwd())
os.makedirs(OUT_DIR, exist_ok=True)

# footer credit; override with MAP_AUTHOR / MAP_DATE
AUTHOR = os.environ.get("MAP_AUTHOR", "Nathan Mackintosh")
import datetime as _dt
DATE = os.environ.get("MAP_DATE", _dt.date.today().strftime("%B %Y"))

# ---- fonts (Blueprint's stack on Windows) -----------------------------------
for f in ("segoeui.ttf", "segoeuib.ttf", "segoeuisb.ttf", "segoeuil.ttf", "consola.ttf", "consolab.ttf"):
    p = os.path.join(r"C:\Windows\Fonts", f)
    if os.path.exists(p):
        font_manager.fontManager.addfont(p)

SANS = "Segoe UI"
MONO = "Consolas"

plt.rcParams.update({
    "font.family": SANS,
    "axes.unicode_minus": False,
    "savefig.dpi": 200,
})

# ---- Blueprint colour tokens ----------------------------------------------------
C = dict(
    dg1="#1C2127", dg2="#252A31", dg3="#2F343C", dg4="#383E47", dg5="#404854",
    gray1="#5F6B7C", gray2="#738091", gray3="#8F99A8", gray4="#ABB3BF", gray5="#C5CBD3",
    lg1="#D3D8DE", lg2="#DCE0E5", lg3="#E5E8EB", lg4="#EDEFF2", lg5="#F6F7F9",
    blue1="#184A90", blue2="#215DB0", blue3="#2D72D2", blue4="#4C90F0", blue5="#8ABBFF",
    green3="#238551", green4="#32A467", green5="#72CA9B",
    orange1="#77450D", orange2="#935610", orange3="#C87619", orange4="#EC9A3C", orange5="#FBB360",
    red1="#8E292C", red2="#AC2F33", red3="#CD4246", red4="#E76A6E", red5="#FA999C",
    vermilion3="#D1592F", vermilion4="#EB6847",
    rose3="#DB2C6F", rose4="#F5498B",
    violet3="#9D3F9D", violet4="#BD6BBD",
    indigo3="#634DBF", indigo4="#7961DB",
    cerulean3="#147EB3", cerulean4="#3FA6DA", cerulean5="#68C1EE",
    turquoise3="#00A396", turquoise4="#13C9BA",
    forest2="#1D7324", forest3="#29A634", forest4="#43BF4D",
    lime3="#8EB125", lime4="#B6D94C",
    gold3="#D1980B", gold4="#F0B726", gold5="#FBD065",
    sepia1="#5E4123", sepia2="#7A542E", sepia3="#946638", sepia4="#AF855A", sepia5="#D0B090",
)

# quiet, near-black canvas; Blueprint colours carry the data
T = dict(bg="#0B0B0C", map="#0B0B0C", text="#F5F5F7", muted="#86868B", faint="#3A3A3C",
         context="#26262A", ground="#151517")

# ---- page layout (figure fractions) ---------------------------------------------
FIG = (16, 10)
MAP_RECT = [0.33, 0.04, 0.65, 0.92]
LEFT = 0.055


# ---- geometry ----------------------------------------------------------------
def geom_to_path(geom):
    """arcpy polygon/polyline -> matplotlib Path (handles multipart + holes)."""
    verts, codes = [], []
    for part in geom:
        ring = []
        for pt in part:
            if pt is None:  # ring separator (interior ring follows)
                if ring:
                    _add_ring(ring, verts, codes)
                ring = []
                continue
            ring.append((pt.X, pt.Y))
        if ring:
            _add_ring(ring, verts, codes)
    if not verts:
        return None
    return Path(np.array(verts), codes)


def _add_ring(ring, verts, codes):
    verts.extend(ring + [ring[0]])
    codes.extend([Path.MOVETO] + [Path.LINETO] * (len(ring) - 1) + [Path.CLOSEPOLY])


def read(fc, fields=(), where=None, sr=None):
    """Return a list of (attrs-dict, geometry) for a feature class."""
    flds = ["SHAPE@"] + list(fields)
    out = []
    with arcpy.da.SearchCursor(fc, flds, where_clause=where, spatial_reference=sr) as cur:
        for row in cur:
            if row[0] is None:
                continue
            g = row[0]
            if getattr(g, "hasCurves", False):  # true curves (e.g. buffers) -> vertices
                g = g.densify("ANGLE", 0, 0.02)
            out.append((dict(zip(fields, row[1:])), g))
    return out


def draw_polys(ax, feats, fc="none", ec="none", lw=0.0, alpha=1.0, z=1, color_fn=None, **kw):
    for attrs, geom in feats:
        path = geom_to_path(geom)
        if path is None:
            continue
        face = color_fn(attrs) if color_fn else fc
        ax.add_patch(PathPatch(path, facecolor=face, edgecolor=ec, lw=lw, alpha=alpha,
                               zorder=z, joinstyle="round", **kw))


def extent_of(feats, pad=0.0):
    xs0, ys0, xs1, ys1 = [], [], [], []
    for _, g in feats:
        e = g.extent
        xs0.append(e.XMin); ys0.append(e.YMin); xs1.append(e.XMax); ys1.append(e.YMax)
    x0, y0, x1, y1 = min(xs0), min(ys0), max(xs1), max(ys1)
    dx, dy = (x1 - x0) * pad, (y1 - y0) * pad
    return x0 - dx, y0 - dy, x1 + dx, y1 + dy


def fit_extent(extent, rect, fig, aspect=1.0):
    """Grow an extent so it fills an axes rect without distortion."""
    x0, y0, x1, y1 = extent
    W, H = fig.get_size_inches()
    target = (rect[3] * H) / (rect[2] * W) / aspect
    w, h = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if h / w < target:
        h = w * target
    else:
        w = h / target
    return cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2


def halo(color=None, w=3):
    return [pe.withStroke(linewidth=w, foreground=color or T["map"])]


def nice(x):
    e = 10 ** np.floor(np.log10(x))
    for m in (1, 2, 5, 10):
        if x <= m * e:
            return m * e
    return 10 * e


def jenks(values, k):
    """Natural breaks (Jenks) - the default classification of GraduatedColorsRenderer."""
    v = np.sort(np.asarray(values, float))
    n = len(v)
    cs = np.concatenate([[0], np.cumsum(v)])
    cs2 = np.concatenate([[0], np.cumsum(v * v)])
    D = np.full((k + 1, n + 1), np.inf)
    B = np.zeros((k + 1, n + 1), int)
    D[0, 0] = 0
    for c in range(1, k + 1):
        for j in range(c, n + 1):
            i = np.arange(c - 1, j)
            s = cs[j] - cs[i]
            d = D[c - 1, i] + (cs2[j] - cs2[i]) - s * s / (j - i)
            m = int(np.argmin(d))
            D[c, j], B[c, j] = d[m], i[m]
    ends, j = [], n
    for c in range(k, 0, -1):
        ends.append(j)
        j = B[c, j]
    return [v[0]] + [v[e - 1] for e in reversed(ends)]


# ---- minimal page furniture --------------------------------------------------------
def page(place=None):
    """Blank page; `place` is the title naming where the map is centred."""
    fig = plt.figure(figsize=FIG, facecolor=T["bg"])
    if place:
        fig.text(LEFT, 0.925, place, fontsize=14, fontweight="semibold", color=T["muted"], va="top")
    return fig


def north(ax, loc=(0.97, 0.10), color=None):
    """Small north arrow (left half filled), anchored at `loc` in axes fractions."""
    color = color or T["muted"]
    tr = ax.figure.dpi_scale_trans + ScaledTranslation(*loc, ax.transAxes)
    h, w = 0.30, 0.10  # inches
    x = -w  # right-align the arrow with the scale bar end
    ax.add_patch(MplPolygon([(x, 0), (x, h), (x - w, -0.03)], closed=True, fc=color, ec=color, lw=0.8,
                         transform=tr, zorder=50, clip_on=False))
    ax.add_patch(MplPolygon([(x, 0), (x, h), (x + w, -0.03)], closed=True, fc="none", ec=color, lw=0.8,
                         transform=tr, zorder=50, clip_on=False))
    ax.text(x, h + 0.05, "N", transform=tr, fontsize=10, fontweight="semibold", color=color,
            ha="center", va="bottom", zorder=50)


def map_axes(fig, extent, aspect=1.0, rect=None):
    rect = rect or MAP_RECT
    ext = fit_extent(extent, rect, fig, aspect)
    ax = fig.add_axes(rect)
    ax.set_facecolor(T["bg"])
    ax.set_xlim(ext[0], ext[2]); ax.set_ylim(ext[1], ext[3])
    ax.set_aspect(aspect, adjustable="box")
    ax.set_axis_off()
    return ax


def hero(fig, headline, number, caption, color, top=0.84):
    """Headline, one big number, one short caption. Returns the y below it."""
    n = headline.count("\n") + 1
    fig.text(LEFT, top, headline, fontsize=30, fontweight="semibold", color=T["text"], va="top",
             linespacing=1.12)
    y = top - n * 0.056 - 0.075
    fig.text(LEFT, y, number, fontsize=80, fontweight="semibold", color=color, va="top")
    y -= 0.118
    fig.text(LEFT, y, caption, fontsize=12.5, color=T["muted"], va="top", linespacing=1.4)
    return y - (caption.count("\n") + 1) * 0.03 - 0.05


def swatches(fig, y, items, title=None):
    """items: (label, colour) or (label, colour, kind); kind is "box" (default), "ring" or "dot"."""
    if title:
        fig.text(LEFT, y + 0.012, title, fontsize=10.5, color=T["text"], va="bottom")
        y -= 0.022
    for i, item in enumerate(items):
        label, col = item[0], item[1]
        kind = item[2] if len(item) > 2 else "box"
        yy = y - i * 0.036
        if kind == "ring":
            fig.add_artist(Ellipse((LEFT + 0.0047, yy), 0.0094, 0.015, transform=fig.transFigure,
                                   fc="none", ec=col, lw=1.0))
        elif kind == "outline":
            fig.add_artist(FancyBboxPatch((LEFT, yy - 0.0075), 0.0094, 0.015,
                                          boxstyle="round,pad=0,rounding_size=0.003",
                                          transform=fig.transFigure, fc="none", ec=col, lw=1.2))
        elif kind == "line":
            fig.add_artist(Line2D([LEFT - 0.001, LEFT + 0.0104], [yy, yy], transform=fig.transFigure,
                                  color=col, lw=1.4, alpha=0.8))
        elif kind == "dot":
            fig.add_artist(Ellipse((LEFT + 0.0047, yy), 0.0056, 0.009, transform=fig.transFigure,
                                   fc=col, ec=T["bg"], lw=1.0))
        else:
            fig.add_artist(FancyBboxPatch((LEFT, yy - 0.0075), 0.0094, 0.015,
                                          boxstyle="round,pad=0,rounding_size=0.003",
                                          transform=fig.transFigure, fc=col, ec="none"))
        fig.text(LEFT + 0.018, yy, label, fontsize=11, color=T["text"], va="center")
    return y - len(items) * 0.036


def ramp(fig, y, colors, ticks, w=0.22, title=None):
    """Colour bar with real values. ticks: (fraction along the bar, label)."""
    if title:
        fig.text(LEFT, y + 0.03, title, fontsize=10.5, color=T["text"], va="bottom")
    cols = [colors(i / 89) for i in range(90)] if callable(colors) else colors
    n = len(cols)
    for i, c in enumerate(cols):
        fig.add_artist(Rectangle((LEFT + i * w / n, y), w / n + 0.0003, 0.01,
                                 transform=fig.transFigure, fc=c, ec="none"))
    for frac, label in ticks:
        x = LEFT + frac * w
        fig.add_artist(Rectangle((x - 0.0004, y - 0.004), 0.0008, 0.004, transform=fig.transFigure,
                                 fc=T["muted"], ec="none"))
        ha = "left" if frac <= 0 else "right" if frac >= 1 else "center"
        fig.text(x, y - 0.01, label, fontsize=9.5, color=T["muted"], va="top", ha=ha)
    return y - 0.06


def credit(fig, text, sources=(), proj=None):
    """Bottom-left footer, stacked upward: author + date + projection, data sources, method note."""
    text = re.sub(r"^Lab \d+\s*·\s*", "", text)  # no lab or course labels on the images
    y = 0.03
    foot = "Map by %s  ·  %s" % (AUTHOR, DATE) + ("  ·  %s" % proj if proj else "")
    fig.text(LEFT, y, foot, fontsize=8, color=T["muted"], alpha=0.65, va="bottom")
    if sources:
        lines = textwrap.wrap("Sources: " + ";  ".join(sources), 78)
        y += 0.022
        fig.text(LEFT, y, "\n".join(lines), fontsize=8, color=T["muted"], alpha=0.8, va="bottom",
                 linespacing=1.35)
        y += 0.0175 * len(lines)
    if not text:
        return
    lines = textwrap.wrap(text, 64)
    fig.text(LEFT, y + 0.004, "\n".join(lines), fontsize=9.5, color=T["muted"], va="bottom",
             linespacing=1.35)


def proj_label(sr):
    """Short, readable name for a spatial reference (shown in the footer)."""
    n = sr.name
    if "StatePlane_Texas_Central" in n:
        return "NAD83 Texas State Plane, Central zone"
    m = re.search(r"UTM_Zone_(\d+[NS])", n)
    if m:
        return "%s UTM zone %s" % ("NAD83" if "NAD" in n else "WGS84", m.group(1))
    if sr.type == "Geographic":
        return "Geographic coordinates (%s)" % ("WGS84" if "WGS" in n else n.replace("GCS_", ""))
    return n.replace("_", " ")


def scale(ax, length, label, loc=(0.97, 0.03), color=None):
    color = color or T["muted"]
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    bx1 = x0 + (x1 - x0) * loc[0]
    by = y0 + (y1 - y0) * loc[1]
    ax.plot([bx1 - length, bx1], [by, by], color=color, lw=1.2, solid_capstyle="butt", zorder=50)
    ax.text(bx1, by + (y1 - y0) * 0.012, label, fontsize=9.5, color=color, ha="right", va="bottom",
            zorder=50)
    north(ax, (loc[0], loc[1] + 0.07), color)  # every map gets a north arrow above its scale bar


# ---- context: roads (US Census TIGER/Line 2023) and towns ---------------------------
# optional geodatabase of context layers (roads etc.); override with MAP_CONTEXT
CONTEXT = os.environ.get("MAP_CONTEXT", os.path.join(OUT_DIR, "data", "context.gdb"))
WGS84 = arcpy.SpatialReference(4326) if arcpy else None

# town centres, lat / lon
TOWNS = {
    "Bryan": (30.6744, -96.3698), "College Station": (30.6280, -96.3344), "Navasota": (30.3880, -96.0878),
    "Caldwell": (30.5316, -96.6930), "Hearne": (30.8785, -96.5928), "Somerville": (30.3466, -96.5280),
    "Snook": (30.4910, -96.4691), "Millican": (30.4677, -96.2025), "Kurten": (30.7871, -96.2635),
    "Iola": (30.7716, -96.0758), "Wellborn": (30.5352, -96.3014), "Huntsville": (30.7235, -95.5508),
    "Brenham": (30.1669, -96.3977), "Conroe": (30.3119, -95.4561), "Madisonville": (30.9496, -95.9116),
    "Giddings": (30.1827, -96.9364), "Hempstead": (30.0974, -96.0783), "Cameron": (30.8532, -96.9769),
    "Bryan–College Station": (30.6510, -96.3520),
}


def project(lat, lon, sr=None):
    if sr is None or sr.type == "Geographic":
        return lon, lat
    p = arcpy.PointGeometry(arcpy.Point(lon, lat), WGS84).projectAs(sr)
    return p.firstPoint.X, p.firstPoint.Y


def road_feats(name, sr=None, where=None, fields=("FULLNAME", "RTTYP", "MTFCC")):
    return read(os.path.join(CONTEXT, name), list(fields), where=where, sr=sr)


def draw_lines(ax, feats, color, lw, alpha=1.0, z=5, clip=None):
    """clip: optional matplotlib patch (in data coords) the lines are cut to."""
    for _, g in feats:
        for part in g:
            pts = [(p.X, p.Y) for p in part if p is not None]
            if len(pts) > 1:
                xs, ys = zip(*pts)
                line, = ax.plot(xs, ys, color=color, lw=lw, alpha=alpha, zorder=z, solid_capstyle="round",
                                solid_joinstyle="round")
                if clip is not None:
                    line.set_clip_path(clip)


def route_number(fullname):
    m = re.match(r"^(?:[NSEW] )?(State Hwy|US Hwy|I-) ?(\d+)$", fullname or "")
    return m.group(2) if m else None


def route_tags(ax, feats, routes, frac=None, color=None, size=8.5):
    """One small rounded number tag per route, on the route, inside the view."""
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    mx, my = (x1 - x0) * 0.06, (y1 - y0) * 0.06
    for r in routes:
        pts = [(p.X, p.Y) for a, g in feats if route_number(a["FULLNAME"]) == r
               for part in g for p in part if p is not None
               and x0 + mx < p.X < x1 - mx and y0 + my < p.Y < y1 - my]
        if not pts:
            continue
        pts = np.array(pts)
        # spread along the route: order by the main axis, then take a fraction along it
        axis = np.argmax(pts.max(0) - pts.min(0))
        pts = pts[np.argsort(pts[:, axis])]
        x, y = pts[int(len(pts) * (frac or {}).get(r, 0.5))]
        ax.text(x, y, r, fontsize=size, fontweight="semibold", color=T["bg"], ha="center", va="center",
                zorder=20, bbox=dict(boxstyle="round,pad=0.28,rounding_size=0.5", fc=color or T["text"],
                                     ec="none"))


def town_dots(ax, names, sr=None, big=(), offsets=None, size=10.5, color=None):
    offsets = offsets or {}
    for n in names:
        x, y = project(*TOWNS[n], sr)
        s = 46 if n in big else 18
        ax.scatter([x], [y], s=s, color=color or T["text"], edgecolor=T["bg"], lw=1.1, zorder=21)
        dx, dy, ha = offsets.get(n, (7, 0, "left"))
        ax.annotate(n, (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=size if n in big else size - 1,
                    fontweight="semibold" if n in big else "normal", color=T["text"], ha=ha, va="center",
                    zorder=21, path_effects=halo(T["bg"], 2.5))


def street_labels(ax, feats, names, size=9):
    """Label a few streets once each, rotated to follow the street, inside the view."""
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for n in names:
        best = None
        for a, g in feats:
            if a["FULLNAME"] != n:
                continue
            for part in g:
                pts = [(p.X, p.Y) for p in part if p is not None]
                for (ax_, ay), (bx, by) in zip(pts, pts[1:]):
                    L = np.hypot(bx - ax_, by - ay)
                    mx, my = (ax_ + bx) / 2, (ay + by) / 2
                    if not (x0 + (x1 - x0) * 0.08 < mx < x1 - (x1 - x0) * 0.08 and y0 + (y1 - y0) * 0.08 < my < y1 - (y1 - y0) * 0.08) or L < (x1 - x0) * 0.03:
                        continue
                    score = L - 0.25 * np.hypot(mx - cx, my - cy)
                    if best is None or score > best[0]:
                        best = (score, mx, my, np.degrees(np.arctan2(by - ay, bx - ax_)))
        if best:
            _, mx, my, ang = best
            ang = ang - 180 if ang > 90 else ang + 180 if ang < -90 else ang
            ax.text(mx, my, n, fontsize=size, color=T["muted"], rotation=ang, rotation_mode="anchor",
                    ha="center", va="center", zorder=22, path_effects=halo(T["bg"], 3))


def save(fig, name):
    path = os.path.join(OUT_DIR, name)
    fig.savefig(path, facecolor=fig.get_facecolor())
    plt.close(fig)
    print("saved", path)
    return path


