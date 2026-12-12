"""Build Fawzar Turtle Smooth Regular (Google Fonts ready) from the traced BoldItalic TTF.

usage: python build.py SRC.ttf OUT.ttf
All drawing happens in *upright* design space (slant removed), then gets skewed back.
"""
import sys, math, unicodedata, datetime
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from geom import glyph_to_geom, T
from fontTools.ttLib import TTFont, newTable
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphComponent
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools import agl
from shapely.geometry import Polygon, MultiPolygon, LineString, box
from shapely.ops import unary_union
from shapely import affinity
import glyphsets

SRC, OUT = sys.argv[1], sys.argv[2]
FAMILY = "Fawzar Turtle Smooth"
PSFAM = "FawzarTurtleSmooth"
VERSION = "1.000"
COPYRIGHT = "Copyright 2026 The Fawzar Turtle Smooth Project Authors (https://github.com/fawzar/fawzar-turtle-smooth)"
DESIGNER = "Fawzar"

S, B = 173, 154          # vertical stem, horizontal bar
CAP, XH, DSC = 748, 616, -264
OY = 308                 # skew origin (half x-height)
RAD = 18                 # corner rounding
LCMARK_Y, UCMARK_Y = 664, 800

src = TTFont(SRC)
sgs = src.getGlyphSet()
DIGITS = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']

# ---------------------------------------------------------------- geometry kit
def clean(g):
    g = g.buffer(0)
    if g.geom_type == 'GeometryCollection':
        g = unary_union([p for p in g.geoms if p.geom_type in ('Polygon', 'MultiPolygon')])
    return g

def polys(g):
    if g.is_empty: return []
    return [g] if g.geom_type == 'Polygon' else [p for p in g.geoms if p.geom_type == 'Polygon']

def U(*gs): return clean(unary_union([g for g in gs if g is not None and not g.is_empty]))
def D(a, *bs): return clean(a.difference(U(*bs)))
def R(x0, y0, x1, y1): return box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
def mv(g, dx=0, dy=0): return affinity.translate(g, dx, dy)
def sc(g, sx, sy=None, origin=(0, 0)): return affinity.scale(g, sx, sy if sy is not None else sx, origin=origin)
def flipx(g):
    x0, _, x1, _ = g.bounds
    return affinity.scale(g, -1, 1, origin=((x0 + x1) / 2, 0))
def rot180(g):
    x0, y0, x1, y1 = g.bounds
    return affinity.rotate(g, 180, origin=((x0 + x1) / 2, (y0 + y1) / 2))

def oct_(x0, y0, x1, y1, bl=0, br=0, tr=0, tl=0):
    """rectangle with chamfered corners; chamfer value c or (cx, cy)"""
    def c2(c): return c if isinstance(c, tuple) else (c, c)
    pts = []
    cx, cy = c2(bl); pts += [(x0, y0 + cy), (x0 + cx, y0)] if cx else [(x0, y0)]
    cx, cy = c2(br); pts += [(x1 - cx, y0), (x1, y0 + cy)] if cx else [(x1, y0)]
    cx, cy = c2(tr); pts += [(x1, y1 - cy), (x1 - cx, y1)] if cx else [(x1, y1)]
    cx, cy = c2(tl); pts += [(x0 + cx, y1), (x0, y1 - cy)] if cx else [(x0, y1)]
    return Polygon(pts)

def ring(x0, y0, x1, y1, t, c, tb=None):
    tb = tb if tb is not None else t
    o = oct_(x0, y0, x1, y1, c, c, c, c)
    ci = max(c - t * 0.45, 8)
    i = oct_(x0 + t, y0 + tb, x1 - t, y1 - tb, ci, ci, ci, ci)
    return D(o, i)

def stroke(pts, w, join=2):
    return clean(LineString(pts).buffer(w / 2, cap_style=2, join_style=join, mitre_limit=4))

def clipy(g, y0, y1): return clean(g.intersection(R(-5000, y0, 5000, y1)))
def clipx(g, x0, x1): return clean(g.intersection(R(x0, -5000, x1, 5000)))

ORIG = {}
def orig(name):
    """original glyph as upright shapely geometry"""
    if name not in ORIG:
        sname = name
        if name in DIGITS: sname = str(DIGITS.index(name))
        g = glyph_to_geom(sgs, sname)
        ORIG[name] = clean(g.simplify(0.6))
    return ORIG[name]

def hext(g, y):
    """x-extent of ink at height y"""
    i = g.intersection(LineString([(-5000, y), (5000, y)]))
    if i.is_empty: return None
    return i.bounds[0], i.bounds[2]

def zone_ext(g, y0, y1, step=8):
    xs = []
    y = y0
    while y <= y1:
        e = hext(g, y)
        if e: xs.append(e)
        y += step
    return xs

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

# ---------------------------------------------------------------- glyph table
G = {}        # name -> dict(kind='geom'|'comp'|'empty', geom=..., comps=[(name,dx,dy)], uni=, zone=)
def add(name, geom, uni=None, zone=None):
    G[name] = dict(kind='geom', geom=geom, uni=uni, zone=zone)
def addcomp(name, comps, uni=None, metrics_from=None, zone=None):
    G[name] = dict(kind='comp', comps=comps, uni=uni, mfrom=metrics_from, zone=zone)

def uname(cp):
    n = agl.UV2AGL.get(cp)
    return n if n else ('uni%04X' % cp)

# ---- originals
for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz":
    add(ch, orig(ch), ord(ch))
for i, n in enumerate(DIGITS):
    add(n, orig(n), 0x30 + i)

# ---- helpers bound to originals
def stemx(name, y):
    return hext(orig(name), y)

# ---- dotless i / j
pi = sorted(polys(orig('i')), key=lambda p: p.bounds[1])
add('dotlessi', pi[0], 0x131)
DOT = pi[1]                      # i-dot shape is the house "dot"
pj = sorted(polys(orig('j')), key=lambda p: p.bounds[1])
add('uni0237', pj[0], 0x237)

dx0, dy0, dx1, dy1 = DOT.bounds
DW, DH = dx1 - dx0, dy1 - dy0
def dot(x, y): return mv(DOT, x - dx0, y - dy0)   # place dot with its lower-left at (x,y)

# ---- punctuation
add('period', dot(0, 0), 0x2E)
COMMA = U(dot(0, 0), Polygon([(40, 40), (DW, 40), (DW - 40, 0), (70, -190), (-80, -190)]))
add('comma', COMMA, 0x2C)
add('colon', U(dot(0, 0), dot(0, XH - DH)), 0x3A)
add('semicolon', U(COMMA, dot(0, XH - DH)), 0x3B)
add('ellipsis', U(dot(0, 0), dot(DW + 110, 0), dot(2 * DW + 220, 0)), 0x2026)
EXCL = U(oct_(0, DH + 90, DW, CAP, 0, 0, 0, 0), dot(0, 0))
add('exclam', EXCL, 0x21)
add('exclamdown', mv(rot180(EXCL), 0, (XH - CAP) - 0), 0xA1)
QST = U(oct_(0, CAP - B, 720, CAP, tl=0, tr=(110, 100)),
        R(720 - S, 400, 720, CAP - 60),
        oct_(280, 330, 720, 330 + B, bl=0, br=(110, 100)),
        R(280, DH + 90, 280 + S, 400),
        dot(280 + (S - DW) / 2, 0))
add('question', QST, 0x3F)
add('questiondown', mv(rot180(QST), 0, XH - CAP), 0xBF)
add('periodcentered', dot(0, 309 - DH / 2), 0xB7)
add('bullet', oct_(0, 309 - 170, 340, 309 + 170, 40, 40, 40, 40), 0x2022)

MIDY = 309
add('hyphen', R(0, MIDY - B / 2, 440, MIDY + B / 2), 0x2D)
add('endash', R(0, MIDY - B / 2, 700, MIDY + B / 2), 0x2013)
add('emdash', R(0, MIDY - B / 2, 1360, MIDY + B / 2), 0x2014)
add('minus', R(0, MIDY - B / 2, 660, MIDY + B / 2), 0x2212)
add('plus', U(R(0, MIDY - B / 2, 660, MIDY + B / 2), R(330 - S / 2, MIDY - 330, 330 + S / 2, MIDY + 330)), 0x2B)
add('equal', U(R(0, MIDY + 50, 660, MIDY + 50 + B), R(0, MIDY - 50 - B, 660, MIDY - 50)), 0x3D)
add('multiply', clipy(U(stroke([(0, MIDY - 270), (540, MIDY + 270)], 165), stroke([(0, MIDY + 270), (540, MIDY - 270)], 165)), MIDY - 300, MIDY + 300), 0xD7)
dv = sc(DOT, 0.85)
dvx0, dvy0, dvx1, dvy1 = dv.bounds
add('divide', U(R(0, MIDY - 69, 660, MIDY + 69),
                mv(dv, 330 - (dvx0 + dvx1) / 2, MIDY + 69 + 60 - dvy0),
                mv(dv, 330 - (dvx0 + dvx1) / 2, MIDY - 69 - 60 - dvy1)), 0xF7)
LESS = clipx(stroke([(640, MIDY + 330), (40, MIDY), (640, MIDY - 330)], 165), 0, 640)
add('less', LESS, 0x3C)
add('greater', flipx(LESS), 0x3E)
add('asciicircum', clipy(stroke([(0, 300), (300, CAP - 40), (600, 300)], 160), 360, CAP), 0x5E)
add('asciitilde', stroke([(0, MIDY - 60), (190, MIDY + 90), (430, MIDY - 60), (620, MIDY + 90)], 140), 0x7E)

PAREN = D(oct_(0, -230, 380, 880, bl=(210, 230), tl=(210, 230)), oct_(S, -230 + B, 480, 880 - B, bl=(110, 120), tl=(110, 120)))
add('parenleft', PAREN, 0x28)
add('parenright', flipx(PAREN), 0x29)
BRK = U(R(0, -230, S, 880), R(0, -230, 400, -230 + B), R(0, 880 - B, 400, 880))
add('bracketleft', BRK, 0x5B)
add('bracketright', flipx(BRK), 0x5D)
BRC = U(stroke([(470, 880 - 75), (230, 880 - 75), (230, MIDY + 90), (60, MIDY), (230, MIDY - 90), (230, -230 + 75), (470, -230 + 75)], 150))
BRC = clipx(BRC, -100, 470)
add('braceleft', BRC, 0x7B)
add('braceright', flipx(BRC), 0x7D)
add('bar', R(0, -230, S, 880), 0x7C)
SL = clipy(stroke([(0, -260), (560, 1010)], 185), -110, 860)
add('slash', SL, 0x2F)
add('backslash', flipx(SL), 0x5C)
add('underscore', R(0, -230, 820, -230 + B), 0x5F)

QS = oct_(0, 470, 190, CAP, 0, 0, 0, 0)
add('quotesingle', QS, 0x27)
add('quotedbl', U(QS, mv(QS, 300)), 0x22)
QR = mv(sc(COMMA, 0.86), 0, 0)
qx0, qy0, qx1, qy1 = QR.bounds
QR = mv(QR, -qx0, CAP - qy1)
QL = rot180(QR)
QB = mv(QR, 0, -QR.bounds[1] + COMMA.bounds[1] * 0.86 - (QR.bounds[1] - QR.bounds[1]))
QB = mv(sc(COMMA, 0.86), 0, 0)
GAP = 60
add('quoteright', QR, 0x2019)
add('quoteleft', QL, 0x2018)
add('quotesinglbase', QB, 0x201A)
w = QR.bounds[2] - QR.bounds[0]
add('quotedblright', U(QR, mv(QR, w + GAP)), 0x201D)
add('quotedblleft', U(QL, mv(QL, w + GAP)), 0x201C)
add('quotedblbase', U(QB, mv(QB, w + GAP)), 0x201E)
GUI = clipx(stroke([(380, MIDY + 260), (60, MIDY), (380, MIDY - 260)], 150), 0, 380)
add('guilsinglleft', GUI, 0x2039)
add('guilsinglright', flipx(GUI), 0x203A)
add('guillemotleft', U(GUI, mv(GUI, 320)), 0xAB)
add('guillemotright', flipx(U(GUI, mv(GUI, 320))), 0xBB)

ac = (260, 545)
ast = U(*[stroke([(ac[0] + 230 * math.cos(math.radians(a)), ac[1] + 230 * math.sin(math.radians(a))),
                  (ac[0] - 230 * math.cos(math.radians(a)), ac[1] - 230 * math.sin(math.radians(a)))], 125)
          for a in (90, 30, 150)])
add('asterisk', ast, 0x2A)
add('numbersign', U(R(170, 0, 170 + 150, CAP), R(500, 0, 500 + 150, CAP),
                    R(0, 190, 820, 190 + 140), R(0, 430, 820, 430 + 140)), 0x23)

# ---- symbols built from letters
def cut_mid(name, y):
    e = hext(orig(name), y); return (e[0] + e[1]) / 2

S_ = orig('S'); sx = cut_mid('S', 374)
add('dollar', U(S_, R(sx - 80, -120, sx + 80, CAP + 120)) if False else U(S_, R(sx - 80, -120, sx + 80, 20), R(sx - 80, CAP - 20, sx + 80, CAP + 120)), 0x24)
c_ = orig('c'); cx_ = (c_.bounds[0] + c_.bounds[2]) / 2
add('cent', U(c_, R(cx_ - 80, -120, cx_ + 80, 20), R(cx_ - 80, XH - 20, cx_ + 80, XH + 120)), 0xA2)
C_ = orig('C'); Cl = hext(C_, 374)[0]
add('Euro', U(C_, R(Cl - 150, 430, Cl + 600, 430 + 120), R(Cl - 150, 200, Cl + 600, 200 + 120)), 0x20AC)
add('sterling', U(oct_(150, 0, 150 + S, CAP - B + 1, 0, 0, 0, 0),
                  oct_(150, CAP - B, 860, CAP, tl=(150, 120)),
                  R(0, 300, 620, 300 + 140),
                  R(0, 0, 900, B)), 0xA3)
Y_ = orig('Y'); ys = hext(Y_, 120)
ym = (ys[0] + ys[1]) / 2
add('yen', U(Y_, R(ym - 340, 120, ym + 340, 120 + 115), R(ym - 340, 300, ym + 340, 300 + 115)), 0xA5)
Ssm = sc(S_, 0.62, 0.62)
s0 = Ssm.bounds
sec = U(mv(Ssm, -s0[0], CAP - s0[3]), mv(Ssm, -s0[0], -120 - s0[1]))
add('section', sec, 0xA7)
add('paragraph', U(oct_(0, 360, 600, CAP, bl=(130, 110), tl=(130, 110)), R(480, -180, 480 + 150, CAP), R(740, -180, 740 + 150, CAP), R(480, CAP - B, 890, CAP)), 0xB6)
def inring(name, scale):
    rr = ring(0, -60, 1060, 808, 115, 230)
    g = sc(orig(name), scale)
    gb = g.bounds
    return U(rr, mv(g, 530 - (gb[0] + gb[2]) / 2, 374 - (gb[1] + gb[3]) / 2))
add('copyright', inring('C', 0.5), 0xA9)
add('registered', inring('R', 0.5), 0xAE)
Tm, Mm = sc(orig('T'), 0.42), sc(orig('M'), 0.42)
tb, mb = Tm.bounds, Mm.bounds
add('trademark', U(mv(Tm, -tb[0], CAP - tb[3]), mv(Mm, tb[2] - tb[0] + 70 - mb[0], CAP - mb[3])), 0x2122)
add('degree', ring(0, CAP - 330, 340, CAP, 105, 90), 0xB0)
for nm, base, cp in (('ordfeminine', 'a', 0xAA), ('ordmasculine', 'o', 0xBA)):
    g = sc(orig(base), 0.56); b = g.bounds
    add(nm, mv(g, -b[0], CAP - b[3]), cp)

# @
outer = D(ring(0, -170, 1180, 860, 130, 240), R(760, -300, 1400, 170))
inner = ring(280, 130, 880, 600, 125, 120)
add('at', U(outer, inner, R(760, 130, 1180, 130 + 125)), 0x40)

# &
amp = U(ring(150, 400, 700, CAP, 145, 110),
        D(ring(0, 0, 820, 470, 150, 130), R(640, 300, 1000, 600)),
        stroke([(230, 470), (900, -40)], 170))
add('ampersand', clipy(amp, 0, CAP), 0x26)

# % (small zeros + slash)
z0 = ring(0, 0, 330, 330, 100, 80)
add('percent', U(mv(z0, 0, CAP - 330), mv(z0, 640, 0), clipy(stroke([(90, -60), (880, 820)], 150), 0, CAP)), 0x25)

# germandbls / Germandbls
def sharp_s(w=1.0):
    return U(oct_(0, 0, S, CAP - 40, 0, 0, 0, 0),
             oct_(0, CAP - B, 720 * w, CAP, tl=(150, 130), tr=(120, 110)),
             R(720 * w - S, 400, 720 * w, CAP - 60),
             oct_(400, 330, 840 * w, 330 + B, tr=(90, 80)),
             R(840 * w - S, 60, 840 * w, 400),
             oct_(430, 0, 840 * w, B, br=(130, 110)))
add('germandbls', sharp_s(), 0xDF)
add('uni1E9E', sharp_s(1.1), 0x1E9E)

# ligated forms
def join(left, right, cut, overlap_at, yscale_right=1.0, right_shift_y=0):
    l = clipx(orig(left), -5000, cut)
    r = orig(right)
    if yscale_right != 1.0: r = sc(r, 1, yscale_right)
    rx0 = r.bounds[0]
    return U(l, mv(r, overlap_at - rx0, right_shift_y))
A_ = orig('A'); Ast = hext(A_, 150)
# right stem of A starts at ~ x 776 upright; place E so its stem sits there
add('AE', join('A', 'E', 900, 776 - 7 + 7), 0xC6)
add('OE', join('O', 'E', 720, 702 - 7), 0x152)
e_scale = XH / orig('e').bounds[3]
add('ae', join('a', 'e', 800, 728, e_scale), 0xE6)
add('oe', join('o', 'e', 700, 703 - 170, e_scale), 0x153)

def slashed(name, y0, y1):
    g = orig(name); b = g.bounds
    return U(g, clipy(stroke([(b[0] - 20, y0 - 40), (b[2] + 20, y1 + 40)], 140), y0 - 30, y1 + 30))
add('Oslash', slashed('O', 0, CAP), 0xD8)
add('oslash', slashed('o', 0, XH), 0xF8)
D_ = orig('D'); dl = hext(D_, 374)
add('Eth', U(D_, R(dl[0] - 130, 300, dl[0] + S + 170, 300 + 140)), 0xD0)
d_ = orig('d'); dst = hext(d_, 700)
add('dcroat', U(d_, R(dst[0] - 140, 650, dst[1] + 120, 650 + 110)), 0x111)
H_ = orig('H'); hl = hext(H_, 600)
add('Hbar', U(H_, R(hl[0] - 90, 560, hl[1] + 90, 560 + 110)), 0x126)
h_ = orig('h'); hs = hext(h_, 700)
add('hbar', U(h_, R(hs[0] - 120, 640, hs[1] + 160, 640 + 100)), 0x127)
L_ = orig('L'); ls = hext(L_, 400)
add('Lslash', U(L_, clipy(stroke([(ls[0] - 120, 250), (ls[1] + 170, 560)], 140), 180, 640)), 0x141)
l_ = orig('l'); lls = hext(l_, 450)
add('lslash', U(l_, clipy(stroke([(lls[0] - 130, 290), (lls[1] + 130, 560)], 130), 230, 620)), 0x142)
P_ = orig('P'); pst = hext(P_, 60)
add('Thorn', U(R(pst[0], 0, pst[1], CAP), mv(clipy(P_, 240, CAP), 0, -140)), 0xDE)
p_ = orig('p'); pps = hext(p_, -150)
add('thorn', U(p_, R(pps[0], 300, pps[1], CAP)), 0xFE)
# eth: o with stroke rising to the upper-left
o_ = orig('o')
orr = o_.bounds[2]
add('eth', U(o_, R(orr - S, 300, orr, CAP), oct_(orr - 560, CAP - 130, orr, CAP, tl=(110, 130)),
             clipy(stroke([(orr - 470, 560), (orr + 90, 760)], 110), 540, 790)), 0xF0)

# ---- extra letters requested by Google's language checker
N_ = orig('N'); nr = hext(N_, 60)
add('Eng', U(N_, R(nr[1] - S, -264 + B, nr[1], 10), oct_(nr[1] - 520, -264, nr[1], -264 + B, br=(120, 110))), 0x14A)
n_ = orig('n'); nnr = hext(n_, 60)
add('eng', U(n_, R(nnr[1] - S, -264 + B, nnr[1], 10), oct_(nnr[1] - 480, -264, nnr[1], -264 + B, br=(120, 110))), 0x14B)
T_ = orig('T'); tst = hext(T_, 100)
add('Tbar', U(T_, R(tst[0] - 200, 300, tst[1] + 200, 300 + 120)), 0x166)
t_ = orig('t'); tts = hext(t_, 100)
add('tbar', U(t_, R(tts[0] - 120, 170, tts[1] + 160, 170 + 100)), 0x167)
f_ = orig('f'); fst = hext(f_, 150)
add('longs', D(f_, R(fst[1], 300, 3000, 600), R(-3000, 300, fst[0], 600)), 0x17F)
G_ = orig('G'); gr = hext(G_, 300)
add('Gstroke', U(G_, R(gr[1] - 100, 250, gr[1] + 150, 250 + 110)), 0x1E4)
g_ = orig('g'); ggr = hext(g_, -60)
add('gstroke', U(g_, R(ggr[1] - 100, -150, ggr[1] + 140, -150 + 100)), 0x1E5)
th = orig('three'); tb3 = th.bounds
EZH = U(clipy(th, -10, 400), oct_(tb3[0] + 40, CAP - B, tb3[2], CAP, 0, 0, 0, 0),
        Polygon([(tb3[2] - S - 40, CAP - B + 2), (tb3[2], CAP - B + 2), (tb3[2] - 80, 420), (tb3[0] + 120 + 200, 330), (tb3[0] + 140, 330)]))
add('Ezh', EZH, 0x1B7)
add('ezh', mv(sc(EZH, 1.0, (XH - DSC) / CAP, origin=(0, 0)), 0, DSC), 0x292)
# ---- marks (combining, drawn at lowercase height, centred on x=0)
def mk_top(g, y=LCMARK_Y):
    b = g.bounds
    return mv(g, -(b[0] + b[2]) / 2, y - b[1])
MH = 165
MARK = {
    'grave': Polygon([(150, 0), (20, 0), (-160, MH), (-30, MH)]),
    'acute': Polygon([(-150, 0), (-20, 0), (160, MH), (30, MH)]),
    'circumflex': clipy(stroke([(-250, -30), (0, MH - 40), (250, -30)], 115), 0, MH),
    'caron': clipy(stroke([(-250, MH + 30), (0, 40), (250, MH + 30)], 115), 0, MH),
    'tilde': stroke([(-240, 35), (-85, MH - 35), (85, 35), (240, MH - 35)], 95),
    'macron': R(-250, 25, 250, 25 + 110),
    'breve': U(R(-240, 0, 240, 90), R(-240, 0, -130, MH), R(130, 0, 240, MH)),
    'dotaccent': sc(DOT, 0.8, 0.9),
    'dieresis': U(mv(sc(DOT, 0.8, 0.9), -125), mv(sc(DOT, 0.8, 0.9), 125)),
    'ring': ring(-150, 0, 150, 210, 75, 60),
    'hungarumlaut': U(mv(Polygon([(-150, 0), (-30, 0), (150, MH), (30, MH)]), -125), mv(Polygon([(-150, 0), (-30, 0), (150, MH), (30, MH)]), 125)),
}
for k in MARK: MARK[k] = mk_top(MARK[k])
d2 = MARK['dieresis'].bounds
# below marks: top edge sits at y=0 (touches baseline of the base, no overlap)
MARKB = {
    'cedilla': U(R(-40, -120, 70, 0), oct_(-180, -250, 70, -120, 0, 0, 0, 0)),
    'ogonek': U(R(-55, -150, 55, 0), oct_(-55, -250, 200, -150, 0, 0, 0, 0)),
    'commaaccent': Polygon([(-50, -60), (70, -60), (10, -250), (-110, -250)]),
}
COMB = {'grave': 0x300, 'acute': 0x301, 'circumflex': 0x302, 'tilde': 0x303, 'macron': 0x304, 'breve': 0x306,
        'dotaccent': 0x307, 'dieresis': 0x308, 'ring': 0x30A, 'hungarumlaut': 0x30B, 'caron': 0x30C,
        'commaaccent': 0x326, 'cedilla': 0x327, 'ogonek': 0x328}
CASE_SY = 0.78
for k, g in MARK.items():
    add(k + 'comb', g, COMB[k], zone='mark')
    gc = sc(mv(g, 0, -LCMARK_Y), 1.0, CASE_SY, origin=(0, 0))
    add(k + 'comb.case', mv(gc, 0, UCMARK_Y), None, zone='mark')
for k, g in MARKB.items():
    add(k + 'comb', g, COMB[k], zone='mark')
# turned comma above (for gcommaaccent) and vertical caron (for d l t)
add('commaturnedabovecomb', mk_top(rot180(MARKB['commaaccent'])), None, zone='mark')
add('caronvert', Polygon([(0, 0), (120, 0), (200, 230), (80, 230)]), None, zone='mark')

# spacing accents
SPACING = {'grave': 0x60, 'acute': 0xB4, 'dieresis': 0xA8, 'macron': 0xAF, 'cedilla': 0xB8, 'circumflex': 0x2C6,
           'caron': 0x2C7, 'breve': 0x2D8, 'dotaccent': 0x2D9, 'ring': 0x2DA, 'ogonek': 0x2DB, 'tilde': 0x2DC,
           'hungarumlaut': 0x2DD}

# dotted circle (U+25CC) for showing combining marks alone
dc = []
for k in range(10):
    a = math.radians(k * 36 + 18)
    dc.append(mv(sc(DOT, 0.42), 330 + 290 * math.cos(a) - 45, 309 + 290 * math.sin(a) - 34))
add('uni25CC', U(*dc), 0x25CC)
# .notdef
add('.notdef', D(R(0, 0, 560, CAP), R(70, 70, 490, CAP - 70)), None)

# ---------------------------------------------------------------- spacing
SB_STRAIGHT = 95     # side bearing of a flat vertical side
MAXD_FRAC = 0.20

def spacing_zone(name, g):
    info = G[name]
    if info.get('zone') == 'mark':
        b = g.bounds; return b[1], b[3]
    if name in DIGITS or name[:1].isupper() or name in ('germandbls',):
        return 0, CAP
    if len(name) == 1 or name in ('dotlessi', 'uni0237', 'ae', 'oe', 'oslash', 'eth', 'thorn', 'dcroat', 'hbar', 'lslash'):
        return 0, XH
    b = g.bounds
    return max(b[1], -100), min(b[3], CAP)

def side_bearings(name, g):
    y0, y1 = spacing_zone(name, g)
    xs = zone_ext(g, y0, y1)
    if not xs:
        b = g.bounds; return b[0], b[2], SB_STRAIGHT * 0.6, SB_STRAIGHT * 0.6
    minl = min(e[0] for e in xs); maxr = max(e[1] for e in xs)
    maxd = MAXD_FRAC * max(y1 - y0, 300)
    # rows without ink inside zone count as max depth
    n_rows = int((y1 - y0) / 8) + 1
    dl = [min(e[0] - minl, maxd) for e in xs] + [maxd] * (n_rows - len(xs))
    dr = [min(maxr - e[1], maxd) for e in xs] + [maxd] * (n_rows - len(xs))
    sl = SB_STRAIGHT - sum(dl) / len(dl) * 0.9
    sr = SB_STRAIGHT - sum(dr) / len(dr) * 0.9
    return minl, maxr, sl, sr

METRICS = {}   # name -> (shift_x_upright, advance)
OVERRIDE = {'space': 340}

def geom_of(name):
    info = G[name]
    if info['kind'] == 'geom': return info['geom']
    gs = []
    for c, dx, dy in info['comps']:
        sh, _ = METRICS[c]
        # dx,dy are in slanted space relative to component's own final placement
        gs.append(mv(geom_of_final(c), dx - dy * T, dy))
    return U(*gs)

FINAL = {}
def geom_of_final(name):
    return FINAL[name]

# ---------------------------------------------------------------- composites
def top_center(base_geom, top):
    e = hext(base_geom, top - 70)
    return (e[0] + e[1]) / 2

def bottom_center(base_geom):
    e = hext(base_geom, 40)
    return (e[0] + e[1]) / 2

core = sorted(glyphsets.unicodes_per_glyphset('GF_Latin_Core'))
have = {v['uni'] for v in G.values() if v.get('uni')}
for k, cp in SPACING.items():
    pass

COMPS = {}    # name -> (uni, base, mark, position)
SPECIAL_COMMA = {0x122, 0x123, 0x136, 0x137, 0x13B, 0x13C, 0x145, 0x146, 0x156, 0x157}
CARON_VERT = {0x10F, 0x13E, 0x165, 0x13D}
EXTRA = [0x1EE, 0x1EF] + [ord(c) for c in 'ĔĕĬĭŎŏŌōŬŭǾǿǦǧȞȟǨǩŜŝŢţǓǔẼẽĨĩŨũŖŗǍǎ']
for cp in core + EXTRA:
    if cp in have or cp < 0x80: continue
    dec = unicodedata.normalize('NFD', chr(cp))
    if len(dec) != 2: continue
    base, m = ord(dec[0]), ord(dec[1])
    mk = {v: k for k, v in COMB.items()}.get(m)
    if mk is None: continue
    bname = uname(base)
    if bname == 'i' and mk not in ('ogonek', 'cedilla', 'commaaccent'): bname = 'dotlessi'
    if bname == 'j': bname = 'uni0237'
    if cp in SPECIAL_COMMA: mk = 'commaaccent' if cp != 0x123 else 'commaturnedabove'
    if cp in CARON_VERT: mk = 'caronvert'
    if cp in (0x1EE, 0x1EF): bname = 'Ezh' if cp == 0x1EE else 'ezh'
    if cp in (0x1FE, 0x1FF): bname = 'Oslash' if cp == 0x1FE else 'oslash'
    COMPS[uname(cp)] = (cp, bname, mk)
# S/T comma below (decomposition uses 0326 already) handled above

# ---------------------------------------------------------------- finalize simple glyphs (spacing)
def finalize(name):
    info = G[name]
    g = info['geom']
    if name in OVERRIDE:
        FINAL[name] = g; METRICS[name] = (0, OVERRIDE[name]); return
    if info.get('zone') == 'mark' and name.endswith(('comb', 'comb.case')) or name in ('commaturnedabovecomb', 'caronvert', 'dotaccent.lgt'):
        FINAL[name] = g; METRICS[name] = (0, 0); return
    minl, maxr, sl, sr = side_bearings(name, g)
    gg = mv(g, sl - minl, 0)
    adv = round(maxr - minl + sl + sr)
    FINAL[name] = gg; METRICS[name] = (sl - minl, adv)

for n in list(G):
    finalize(n)
G['space'] = dict(kind='empty', uni=0x20); METRICS['space'] = (0, 340)
G['uni00A0'] = dict(kind='empty', uni=0xA0); METRICS['uni00A0'] = (0, 340)

# spacing accents: shapes copied from the comb marks, spaced as standalone glyphs
for k, cp in SPACING.items():
    src_g = FINAL[k + 'comb']
    nm = uname(cp)
    if nm in G: nm = nm  # e.g. 'grave' exists? names differ from comb names
    G[nm] = dict(kind='geom', geom=src_g, uni=cp, zone='spacingmark')
    b = src_g.bounds
    sb = 60
    FINAL[nm] = mv(src_g, sb - b[0], 0)
    METRICS[nm] = (0, round(b[2] - b[0] + 2 * sb))

# accented composites
COMPOSITE = {}
def place_mark(base, mk, cp):
    bg = FINAL[base]
    is_upper = unicodedata.category(chr(cp)) == 'Lu'
    btop = bg.bounds[3]
    if mk in ('cedilla', 'ogonek', 'commaaccent'):
        mname = mk + 'comb'
        mg = FINAL[mname]
        if mk == 'ogonek':
            e = hext(bg, 40); target = e[1] - 95
        elif base in ('k', 'K') and mk == 'commaaccent':
            e = hext(bg, 40); target = e[0] + S / 2 + 30
        elif base in ('l', 'r', 'n', 'L', 'N', 'R') and mk == 'commaaccent':
            e = hext(bg, 40); target = (e[0] + e[0] + S) / 2 + 20
        else:
            target = bottom_center(bg)
        mc = (mg.bounds[0] + mg.bounds[2]) / 2 if mk != 'ogonek' else 0
        return [(mname, target - mc, 0)]
    if mk == 'caronvert':
        mg = FINAL['caronvert']
        e = hext(bg, CAP - 40) if base in ('d', 'l', 't') and base != 't' else hext(bg, 600)
        if base == 'L':
            e = hext(bg, CAP - 40); x = e[1] + 60; y = CAP - 230
        elif base == 't':
            x = bg.bounds[2] - 40; y = bg.bounds[3] - 200
            e = hext(bg, 560); x = e[1] + 30
        else:
            x = e[1] + 50; y = CAP - 230
        return [('caronvert', x, y)]
    if mk == 'commaturnedabove':
        mg = FINAL['commaturnedabovecomb']
        tc = top_center(bg, XH)
        return [('commaturnedabovecomb', tc - (mg.bounds[0] + mg.bounds[2]) / 2, 0)]
    # top marks
    use_case = is_upper or base in ('l', 'h', 'k', 'b', 'd')
    mname = mk + ('comb.case' if use_case else 'comb')
    mg = FINAL[mname]
    if use_case:
        top = CAP
        dy = 0
    else:
        top = min(btop, XH)
        dy = 0 if btop >= XH - 40 else -(XH - btop) * 0  # keep marks on the x-height line
    if base in ('l',):
        e = hext(bg, CAP - 60); tc = (e[0] + e[1]) / 2
    else:
        tc = top_center(bg, top)
    return [(mname, tc - (mg.bounds[0] + mg.bounds[2]) / 2, dy)]

for nm, (cp, base, mk) in COMPS.items():
    comps = [(base, 0, 0)] + place_mark(base, mk, cp)
    G[nm] = dict(kind='comp', uni=cp)
    COMPOSITE[nm] = comps
    METRICS[nm] = (0, METRICS[base][1])
# math symbols share one width (centred)
MATH = ['plus', 'minus', 'equal', 'multiply', 'divide', 'less', 'greater']
mw = max(METRICS[m][1] for m in MATH)
for m in MATH:
    g = FINAL[m]; b = g.bounds
    FINAL[m] = mv(g, (mw - (b[2] - b[0])) / 2 - b[0], 0)
    METRICS[m] = (0, mw)
# below marks that touch the base become merged outlines (no seams, no overlaps)
for nm in list(COMPOSITE):
    comps = COMPOSITE[nm]
    if len(comps) == 2 and comps[1][0] in ('cedillacomb', 'ogonekcomb'):
        base = comps[0][0]; mname, ux, uy = comps[1]
        FINAL[nm] = U(FINAL[base], mv(FINAL[mname], ux, uy + 18))
        G[nm] = dict(kind='geom', uni=G[nm]['uni'], geom=FINAL[nm])
        del COMPOSITE[nm]
# a few special cases
COMPOSITE['Idotaccent'] = [('I', 0, 0)] + [(m, x, y) for m, x, y in place_mark('I', 'dotaccent', 0x130)]
G['Idotaccent'] = dict(kind='comp', uni=0x130); METRICS['Idotaccent'] = (0, METRICS['I'][1])
COMPOSITE['IJ'] = [('I', 0, 0), ('J', METRICS['I'][1], 0)]
G['IJ'] = dict(kind='comp', uni=0x132); METRICS['IJ'] = (0, METRICS['I'][1] + METRICS['J'][1])
COMPOSITE['ij'] = [('i', 0, 0), ('j', METRICS['i'][1], 0)]
G['ij'] = dict(kind='comp', uni=0x133); METRICS['ij'] = (0, METRICS['i'][1] + METRICS['j'][1])
for base, cp, yy in (('L', 0x13F, 309), ('l', 0x140, 360)):
    bg = FINAL[base]; e = hext(bg, yy + 100)
    pc = FINAL['periodcentered']; pb = pc.bounds
    nm = 'Ldot' if base == 'L' else 'ldot'
    COMPOSITE[nm] = [(base, 0, 0), ('periodcentered', e[1] + 70 - pb[0], yy - 309)]
    G[nm] = dict(kind='comp', uni=cp); METRICS[nm] = (0, round(e[1] + 70 + (pb[2] - pb[0]) + SB_STRAIGHT))
COMPOSITE['uni02BB'] = [('quoteleft', 0, 0)]
G['uni02BB'] = dict(kind='comp', uni=0x2BB); METRICS['uni02BB'] = METRICS['quoteleft']
og = [(m, x, y) for m, x, y in place_mark('i', 'ogonek', 0x12F)][0]
FINAL['iogonek.dotless'] = U(FINAL['dotlessi'], mv(FINAL['ogonekcomb'], og[1], og[2] + 18))
G['iogonek.dotless'] = dict(kind='geom', uni=None, geom=FINAL['iogonek.dotless']); METRICS['iogonek.dotless'] = METRICS['i']
COMPOSITE['Dcroat'] = [('Eth', 0, 0)]
G['Dcroat'] = dict(kind='comp', uni=0x110); METRICS['Dcroat'] = (0, METRICS['Eth'][1])

# ---------------------------------------------------------------- check coverage
cmap = {v['uni']: n for n, v in G.items() if v.get('uni')}
missing = [c for c in core if c not in cmap]
print('missing from GF_Latin_Core:', ''.join(chr(c) for c in missing), [hex(c) for c in missing])

# ---------------------------------------------------------------- build font
order = ['.notdef', 'space', 'uni00A0'] + [ch for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"] + DIGITS
rest = sorted([n for n in G if n not in order], key=lambda n: (G[n].get('uni') is None, G[n].get('uni') or 0, n))
order += rest

glyf = {}
hmtx = {}
for n in order:
    info = G[n]
    if info['kind'] == 'empty':
        glyf[n] = TTGlyphPen(None).glyph(); hmtx[n] = (METRICS[n][1], 0); continue
    if info['kind'] == 'comp':
        pen = TTGlyphPen({k: None for k in order})
        for c, dx, dy in COMPOSITE[n]:
            pen.addComponent(c, (1, 0, 0, 1, round(dx + dy * T), round(dy)))
        glyf[n] = pen.glyph()
        hmtx[n] = (METRICS[n][1], 0)
        continue
    pen = TTGlyphPen(None)
    draw_geom(FINAL[n], pen)
    glyf[n] = pen.glyph()
    hmtx[n] = (METRICS[n][1], 0)

fb = FontBuilder(1000, isTTF=True)
fb.setupGlyphOrder(order)
fb.setupCharacterMap(cmap)
fb.setupGlyf(glyf)
gl = fb.font['glyf']
for n in order:
    g = gl[n]; g.recalcBounds(gl)
    hmtx[n] = (hmtx[n][0], g.xMin if g.numberOfContours != 0 else 0)
fb.setupHorizontalMetrics(hmtx)

yMax = max(gl[n].yMax for n in order if gl[n].numberOfContours)
yMin = min(gl[n].yMin for n in order if gl[n].numberOfContours)
ASC, DESC = 980, -300
fb.setupHorizontalHeader(ascent=ASC, descent=DESC, lineGap=0,
                         caretSlopeRise=1, caretSlopeRun=0, caretOffset=0)
nameStrings = dict(
    copyright=COPYRIGHT,
    familyName=FAMILY,
    styleName="Regular",
    uniqueFontIdentifier=f"{VERSION};UKWN;{PSFAM}-Regular",
    fullName=f"{FAMILY} Regular",
    version=f"Version {VERSION}",
    psName=f"{PSFAM}-Regular",
    designer=DESIGNER,
    licenseDescription="This Font Software is licensed under the SIL Open Font License, Version 1.1. This license is available with a FAQ at: https://openfontlicense.org",
    licenseInfoURL="https://openfontlicense.org",
    vendorURL="https://github.com/fawzar/fawzar-turtle-smooth",
)
fb.setupNameTable(nameStrings, mac=False)
fb.setupOS2(version=4, usWeightClass=400, usWidthClass=5, fsType=0, achVendID="UKWN",
            fsSelection=(1 << 6) | (1 << 7),
            sTypoAscender=ASC, sTypoDescender=DESC, sTypoLineGap=0,
            usWinAscent=max(ASC, yMax), usWinDescent=max(-DESC, -yMin),
            sxHeight=XH, sCapHeight=CAP, usDefaultChar=0, usBreakChar=32, usMaxContext=2,
            ulUnicodeRange1=0, ulCodePageRange1=0)
fb.setupPost(italicAngle=0, underlinePosition=-150, underlineThickness=80, isFixedPitch=0)
fb.setupHead(unitsPerEm=1000, fontRevision=float(VERSION), macStyle=0, lowestRecPPEM=8)
from fontTools.misc.timeTools import timestampNow
fb.font['head'].created = fb.font['head'].modified = timestampNow()
fb.font['head'].flags = 0b1011  # baseline at y=0, lsb at x=0, integer ppem
fb.font['OS/2'].recalcUnicodeRanges(fb.font)
fb.font['OS/2'].recalcCodePageRanges(fb.font)
fb.setupMaxp()

# gasp + smart dropout prep (Google Fonts unhinted recipe)
gasp = newTable('gasp'); gasp.version = 1; gasp.gaspRange = {0xFFFF: 0x000F}
fb.font['gasp'] = gasp
from fontTools.ttLib.tables import ttProgram
prep = newTable('prep'); prep.program = ttProgram.Program()
prep.program.fromAssembly(['PUSHW[]', '511', 'SCANCTRL[]', 'PUSHB[]', '4', 'SCANTYPE[]'])
fb.font['prep'] = prep

# ---------------------------------------------------------------- kerning (geometric, class based)
KSET = list("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz") + ['period', 'comma', 'hyphen', 'quoteright', 'quoteleft', 'quotedblright', 'quotedblleft', 'quotesingle', 'quotedbl', 'colon', 'semicolon', 'parenleft', 'parenright', 'slash', 'ellipsis', 'endash', 'emdash', 'guillemotleft', 'guillemotright']
ROWS = list(range(-260, 1000, 12))
def profile(n):
    g = FINAL[n]; L = {}; Rr = {}
    for y in ROWS:
        e = hext(g, y)
        if e: L[y] = e[0]; Rr[y] = e[1]
    return L, Rr
PROF = {n: profile(n) for n in KSET}
TARGET = 2 * SB_STRAIGHT
pairs = {}
for a in KSET:
    adv = METRICS[a][1]; ra = PROF[a][1]
    for b in KSET:
        lb = PROF[b][0]
        common = [y for y in ra if y in lb]
        if not common: 
            continue
        gap = min(adv - ra[y] + lb[y] for y in common)
        k = 0
        if gap > TARGET * 1.45:
            k = -(gap - TARGET) * 0.55
        elif gap < 70:
            k = 70 - gap
        k = int(round(max(k, -260) / 5.0) * 5)
        if abs(k) >= 20: pairs[(a, b)] = k
# classes: base glyph + its accented forms
groups = {n: [n] for n in KSET}
for nm in list(COMPOSITE) + [n for n in G if G[n]['kind'] == 'geom']:
    pass
for nm, (cp, base, mk) in COMPS.items():
    if base in groups: groups[base].append(nm)
    elif base == 'dotlessi': groups['i'].append(nm)
kl = ["feature kern {"]
for n, members in groups.items():
    kl.append("  @K_%s = [%s];" % (n.replace('.', '_'), ' '.join(sorted(set(members)))))
for (a, b), k in sorted(pairs.items()):
    kl.append("  pos @K_%s @K_%s %d;" % (a.replace('.', '_'), b.replace('.', '_'), k))
kl.append("} kern;")
KERNFEA = '\n'.join(kl)
print('kern pairs', len(pairs))

# ---------------------------------------------------------------- OpenType: GDEF + mark positioning + kern-lite
font = fb.font
def slanted_x(xu, y): return round(xu + (y - OY) * T)
marks_top = [k for k in COMB if k not in ('cedilla', 'ogonek', 'commaaccent')]
fea = []
fea.append("languagesystem DFLT dflt;\nlanguagesystem latn dflt;\n")
fea.append("markClass [%s] <anchor %d %d> @TOP;" % (' '.join(k + 'comb' for k in marks_top), 0, LCMARK_Y))
fea_lines = []
# each top mark: anchor at its deslanted centre, measured at LCMARK_Y
mc = []
for k in marks_top:
    g = FINAL[k + 'comb']; c = (g.bounds[0] + g.bounds[2]) / 2
    mc.append(f"markClass {k}comb <anchor {slanted_x(c, LCMARK_Y)} {LCMARK_Y}> @TOPM;")
for k in ('cedilla', 'ogonek', 'commaaccent'):
    g = FINAL[k + 'comb']; c = (g.bounds[0] + g.bounds[2]) / 2 if k != 'ogonek' else 0
    mc.append(f"markClass {k}comb <anchor {slanted_x(c, 0)} 0> @BOTM;")
fea = ["languagesystem DFLT dflt;", "languagesystem latn dflt;"] + mc
def anchor_src(n):
    if G[n]['kind'] == 'comp': return COMPOSITE[n][0][0]
    return n
bases = ['iogonek.dotless'] + [n for n in order if G[n].get('uni') and G[n]['kind'] in ('geom', 'comp') and unicodedata.category(chr(G[n]['uni'])).startswith('L') and anchor_src(n) in FINAL]
fea.append("feature mark {")
for n in bases:
    g = FINAL[anchor_src(n)]
    up = G[n].get('uni') and unicodedata.category(chr(G[n]['uni'])) == 'Lu' or n in ('b', 'd', 'h', 'k', 'l')
    top = CAP if up else XH
    ay = UCMARK_Y if up else LCMARK_Y
    try:
        tc = top_center(g, min(top, g.bounds[3]))
    except Exception:
        continue
    bc = bottom_center(g) if hext(g, 40) else (g.bounds[0] + g.bounds[2]) / 2
    fea.append(f"  pos base {n} <anchor {slanted_x(tc, ay)} {ay}> mark @TOPM <anchor {slanted_x(bc, 0)} 0> mark @BOTM;")
fea.append("} mark;")
fea.append("feature mkmk {")
for k in marks_top:
    g = FINAL[k + 'comb']; c = (g.bounds[0] + g.bounds[2]) / 2; ty = round(g.bounds[3] + 40)
    fea.append(f"  pos mark {k}comb <anchor {slanted_x(c, ty)} {ty}> mark @TOPM;")
fea.append("} mkmk;")
markglyphs = [n for n in order if n.endswith(('comb', 'comb.case')) or n in ('caronvert',)]
fea.append("table GDEF {")
fea.append("  GlyphClassDef [%s], , [%s], ;" % (' '.join(bases), ' '.join(markglyphs)))
fea.append("} GDEF;")
# soft-dotted i/j lose their dot under top marks
topm = ' '.join(k + 'comb' for k in marks_top)
fea.insert(len(mc) + 2, "@TOPMARKS = [%s];\n@BOTMARKS = [cedillacomb ogonekcomb commaaccentcomb];\nlookup softdot { sub i' @TOPMARKS by dotlessi; sub j' @TOPMARKS by uni0237; sub iogonek' @TOPMARKS by iogonek.dotless; sub i' @BOTMARKS @TOPMARKS by dotlessi; sub j' @BOTMARKS @TOPMARKS by uni0237; } softdot;\nfeature ccmp { lookup softdot; } ccmp;" % topm)
# dotted circle base anchor
g = FINAL['uni25CC']; cxd = (g.bounds[0] + g.bounds[2]) / 2
fea.insert(fea.index("} mark;"), f"  pos base uni25CC <anchor {slanted_x(cxd, LCMARK_Y)} {LCMARK_Y}> mark @TOPM <anchor {slanted_x(cxd, 0)} 0> mark @BOTM;")
fea.append(KERNFEA)
FEA = '\n'.join(fea)
open(OUT.replace('.ttf', '.fea'), 'w').write(FEA)
addOpenTypeFeaturesFromString(font, FEA)

from fontTools.ttLib.tables._m_e_t_a import table__m_e_t_a
meta = newTable('meta'); meta.data = {'dlng': 'Latn', 'slng': 'Latn'}
font['meta'] = meta
font.save(OUT)
print('saved', OUT, len(order), 'glyphs; yMax', yMax, 'yMin', yMin)
