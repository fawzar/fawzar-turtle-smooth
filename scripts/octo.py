"""Octilinear conversion: turn arbitrary outlines into shapes made of
horizontal, vertical and 45-degree edges (the Fawzar Turtle Smooth construction)."""
import math
from shapely.geometry import Polygon, MultiPolygon, LinearRing
from shapely.ops import unary_union

DIRS = [(math.cos(math.radians(a)), math.sin(math.radians(a))) for a in range(0, 360, 45)]


def resample(coords, step):
    pts = list(coords)[:-1]
    out = []
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        L = math.dist(a, b)
        k = max(1, int(L / step))
        for j in range(k):
            t = j / k
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def quant(dx, dy):
    a = math.degrees(math.atan2(dy, dx)) % 360
    return int(round(a / 45.0)) % 8


def line_intersect(p, d, q, e):
    # p + t d = q + u e
    den = d[0] * e[1] - d[1] * e[0]
    if abs(den) < 1e-9:
        return None
    t = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / den
    return (p[0] + t * d[0], p[1] + t * d[1])


def octo_ring(coords, step=4.0, smooth=3, min_run=26.0):
    pts = resample(coords, step)
    n = len(pts)
    if n < 8:
        return None
    # direction per sample (centred difference over +-smooth samples)
    dirs = []
    for i in range(n):
        a, b = pts[i - smooth], pts[(i + smooth) % n]
        dirs.append(quant(b[0] - a[0], b[1] - a[1]))
    def make_runs():
        st = None
        for i in range(n):
            if dirs[i] != dirs[i - 1]:
                st = i; break
        if st is None:
            return [list(range(n))]
        rs = [[st]]
        for k in range(1, n):
            i = (st + k) % n
            if dirs[i] == dirs[rs[-1][-1]]: rs[-1].append(i)
            else: rs.append([i])
        return rs
    def ad(a, b): return min((a - b) % 8, (b - a) % 8)
    while True:
        runs = make_runs()
        if len(runs) <= 3: break
        idx = min(range(len(runs)), key=lambda k: len(runs[k]))
        if len(runs[idx]) * step >= min_run: break
        prv, nxt = runs[idx - 1], runs[(idx + 1) % len(runs)]
        dc = dirs[runs[idx][0]]
        dp, dn = dirs[prv[0]], dirs[nxt[0]]
        tgt = dp if (ad(dp, dc), -len(prv)) <= (ad(dn, dc), -len(nxt)) else dn
        for i in runs[idx]: dirs[i] = tgt
    runs = make_runs()
    if len(runs) < 3:
        return None
    # fit a line per run
    lines = []
    for r in runs:
        d = DIRS[dirs[r[0]]]
        nrm = (-d[1], d[0])
        off = sum(pts[i][0] * nrm[0] + pts[i][1] * nrm[1] for i in r) / len(r)
        p0 = (nrm[0] * off, nrm[1] * off)
        first, last = pts[r[0]], pts[r[-1]]
        lines.append((p0, d, first, last, dirs[r[0]]))
    verts = []
    m = len(lines)
    for k in range(m):
        p, d, f1, l1, q1 = lines[k]
        q, e, f2, l2, q2 = lines[(k + 1) % m]
        diff = (q2 - q1) % 8
        X = None
        if diff not in (0, 4):
            X = line_intersect(p, d, q, e)
            if X is not None and (math.dist(X, l1) > 3 * min_run + 40 or math.dist(X, f2) > 3 * min_run + 40):
                X = None
        if X is not None:
            verts.append(X)
        else:
            # project the junction onto both lines
            def proj(pt, p, d):
                t = (pt[0] - p[0]) * d[0] + (pt[1] - p[1]) * d[1]
                return (p[0] + t * d[0], p[1] + t * d[1])
            mid = ((l1[0] + f2[0]) / 2, (l1[1] + f2[1]) / 2)
            verts.append(proj(mid, p, d))
            verts.append(proj(mid, q, e))
    if len(verts) < 3:
        return None
    return verts


def octo(geom, **kw):
    out = []
    polys = [geom] if geom.geom_type == 'Polygon' else list(getattr(geom, 'geoms', []))
    for p in polys:
        if p.geom_type != 'Polygon' or p.area < 400:
            continue
        ext = octo_ring(p.exterior.coords, **kw)
        if not ext:
            continue
        E = Polygon(ext).buffer(0)
        holes = []
        for r in p.interiors:
            if Polygon(r).area < 250:
                continue
            h = octo_ring(r.coords, **kw)
            if h:
                holes.append(Polygon(h).buffer(0))
        g = E.difference(unary_union(holes)) if holes else E
        out.append(g)
    g = unary_union(out).buffer(0)
    return g
