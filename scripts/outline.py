"""Shared outline writer: upright shapely geometry -> rounded, slanted TrueType contours."""
import math
from geom import T
from shapely.ops import unary_union
OY = 308
RAD = 18
def clean(g):
    g = g.buffer(0)
    if g.geom_type == 'GeometryCollection':
        g = unary_union([p for p in g.geoms if p.geom_type in ('Polygon', 'MultiPolygon')])
    return g
def polys(g):
    if g.is_empty: return []
    return [g] if g.geom_type == 'Polygon' else [p for p in g.geoms if p.geom_type == 'Polygon']
# ---------------------------------------------------------------- outline output
def ring_cmds(coords, clockwise):
    pts = list(coords)[:-1]
    # make orientation
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    if (area < 0) != clockwise: pts.reverse()
    # drop collinear / duplicate
    def keep(pts):
        out = []
        n = len(pts)
        for i in range(n):
            a, p, b = pts[i - 1], pts[i], pts[(i + 1) % n]
            if math.dist(a, p) < 0.5: continue
            cr = (p[0] - a[0]) * (b[1] - p[1]) - (p[1] - a[1]) * (b[0] - p[0])
            if abs(cr) / (math.dist(a, p) * math.dist(p, b) + 1e-9) < 0.012: continue
            out.append(p)
        return out
    for _ in range(3): pts = keep(pts)
    for _ in range(4):
        pts = [list(p) for p in pts]
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            if abs(a[1] - b[1]) <= 4 and abs(a[0] - b[0]) > 25 and a[1] != b[1]:
                y = round((a[1] + b[1]) / 2); a[1] = b[1] = y
        pts = keep([tuple(p) for p in pts])
    n = len(pts)
    if n < 3: return None
    segs = []
    for i in range(n):
        a, p, b = pts[i - 1], pts[i], pts[(i + 1) % n]
        la, lb = math.dist(a, p), math.dist(p, b)
        r = min(RAD, la * 0.45, lb * 0.45)
        if r < 2.5:
            segs.append(('pt', p))
        else:
            p1 = (p[0] + (a[0] - p[0]) * r / la, p[1] + (a[1] - p[1]) * r / la)
            p2 = (p[0] + (b[0] - p[0]) * r / lb, p[1] + (b[1] - p[1]) * r / lb)
            segs.append(('rnd', p1, p, p2))
    return segs

def skew(p):
    return (round(p[0] + (p[1] - OY) * T), round(p[1]))

def draw_geom(g, pen):
    for poly in polys(g):
        rings = [(poly.exterior.coords, True)] + [(r.coords, False) for r in poly.interiors]
        for coords, cw in rings:
            segs = ring_cmds(coords, cw)
            if not segs: continue
            cmds = []
            for s in segs:
                if s[0] == 'pt': cmds.append(('L', skew(s[1])))
                else:
                    cmds.append(('L', skew(s[1])))
                    cmds.append(('Q', skew(s[2]), skew(s[3])))
            # start at last point of the sequence so the path closes cleanly
            start = cmds[-1][-1]
            pen.moveTo(start)
            cur = start
            for c in cmds[:-1] if cmds[-1][0] == 'L' else cmds:
                if c[0] == 'L':
                    if c[1] != cur: pen.lineTo(c[1]); cur = c[1]
                else:
                    if c[2] == cur: continue
                    pen.qCurveTo(c[1], c[2]); cur = c[2]
            pen.closePath()

