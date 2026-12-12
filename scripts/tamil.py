"""Add Tamil to Fawzar Turtle Smooth.

Tamil letter structure and OpenType shaping come from Noto Sans Tamil Bold (SIL OFL 1.1,
Copyright 2022 The Noto Project Authors). Every outline is rebuilt in the Fawzar Turtle Smooth
construction: scaled to the Latin x-height, horizontals thickened, converted to
horizontal/vertical/45-degree edges, corners softened and slanted 20.3 degrees.

usage: python tamil.py LATIN.ttf NotoSansTamil-Bold.ttf OUT.ttf
"""
import sys, math
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from fontTools.ttLib import TTFont, newTable
from fontTools import subset
from fontTools.merge import Merger, Options as MergeOptions
from fontTools.pens.ttGlyphPen import TTGlyphPen
from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely import affinity
from geom import FlatPen, T
from octo import octo
from outline import draw_geom, OY

LATIN, NOTO, OUT = sys.argv[1:4]
SCALE = 616 / 562          # Noto Tamil body height -> Latin x-height
THICK = 14                 # extra weight added to each side of horizontal strokes
TRACK = 40                 # looser spacing to match the Latin
COPYRIGHT = ("Copyright 2026 The Fawzar Turtle Smooth Project Authors (https://github.com/fawzar/fawzar-turtle-smooth), "
             "Copyright 2022 The Noto Project Authors (https://github.com/notofonts/tamil)")

# ---------------------------------------------------------------- 1. Tamil subset of Noto
UNI = list(range(0x0B82, 0x0BFB)) + [0x200B, 0x200C, 0x200D, 0x25CC, 0x20B9]
opts = subset.Options()
opts.layout_features = ['*']
opts.layout_scripts = ['*']
opts.glyph_names = True
opts.name_IDs = ['*']
opts.notdef_outline = True
opts.hinting = False
tam = TTFont(NOTO)
sub = subset.Subsetter(opts)
sub.populate(unicodes=UNI)
sub.subset(tam)

# ---------------------------------------------------------------- 2. rebuild outlines
SLITS = []
def open_slits(g):
    """counters squeezed into hairline slits by the extra weight get widened again"""
    polys = [g] if g.geom_type == 'Polygon' else list(g.geoms)
    cut = []
    for p in polys:
        for r in p.interiors:
            h = Polygon(r)
            mrr = h.minimum_rotated_rectangle.exterior.coords
            sides = sorted(math.dist(mrr[i], mrr[i + 1]) for i in range(4))
            if sides[0] < 46:
                cut.append(h.buffer((52 - sides[0]) / 2, join_style=2))
                SLITS.append(round(sides[0]))
    if cut:
        g = g.difference(unary_union(cut)).buffer(0)
    return g

gs = tam.getGlyphSet()
glyf, hmtx = tam['glyf'], tam['hmtx']
DX = {}
new = {}
for n in tam.getGlyphOrder():
    adv = hmtx[n][0]
    dx = TRACK / 2 if adv > 0 else 0
    DX[n] = dx
    pen = FlatPen(gs, steps=16)
    gs[n].draw(pen)
    g = None
    for r in pen.rings:
        q = Polygon(r).buffer(0)
        g = q if g is None else g.symmetric_difference(q)
    tp = TTGlyphPen(None)
    if g is not None and not g.is_empty:
        g = affinity.scale(g, SCALE, SCALE, origin=(0, 0))
        g = unary_union([affinity.translate(g, 0, d) for d in (-THICK, -THICK / 2, 0, THICK / 2, THICK)]).buffer(0)
        g = octo(g)
        g = open_slits(g)
        g = affinity.translate(g, dx, 0)
        draw_geom(g, tp)
    new[n] = (tp.glyph(), round(adv * SCALE) + (TRACK if adv > 0 else 0))
for n, (gl, adv) in new.items():
    glyf[n] = gl
for n, (gl, adv) in new.items():
    gl = glyf[n]
    gl.recalcBounds(glyf)
    hmtx[n] = (adv, gl.xMin if gl.numberOfContours else 0)

# ---------------------------------------------------------------- 3. transform GPOS to match
def tx(anchor, gname, seen):
    if anchor is None or id(anchor) in seen:
        return
    seen.add(id(anchor))
    x, y = anchor.XCoordinate, anchor.YCoordinate
    xs, ys = x * SCALE + DX.get(gname, 0), y * SCALE
    anchor.XCoordinate = round(xs + (ys - OY) * T)
    anchor.YCoordinate = round(ys)
    anchor.Format = 1
    for a in ('AnchorPoint', 'XDeviceTable', 'YDeviceTable'):
        if hasattr(anchor, a): delattr(anchor, a)

def sv(v):
    if v is None: return
    for a in ('XPlacement', 'YPlacement', 'XAdvance', 'YAdvance'):
        if hasattr(v, a) and getattr(v, a):
            setattr(v, a, round(getattr(v, a) * SCALE))

seen = set()
gpos = tam['GPOS'].table
for lk in gpos.LookupList.Lookup:
    for st in lk.SubTable:
        ltype = lk.LookupType
        if ltype == 9:
            ltype = st.ExtensionLookupType; st = st.ExtSubTable
        if ltype == 1:
            if st.Format == 1: sv(st.Value)
            else:
                for v in st.Value: sv(v)
        elif ltype == 2:
            if st.Format == 1:
                for ps in st.PairSet:
                    for r in ps.PairValueRecord: sv(r.Value1); sv(r.Value2)
            else:
                for c1 in st.Class1Record:
                    for c2 in c1.Class2Record: sv(c2.Value1); sv(c2.Value2)
        elif ltype == 3:
            for g, r in zip(st.Coverage.glyphs, st.EntryExitRecord):
                tx(r.EntryAnchor, g, seen); tx(r.ExitAnchor, g, seen)
        elif ltype == 4:
            for g, r in zip(st.MarkCoverage.glyphs, st.MarkArray.MarkRecord): tx(r.MarkAnchor, g, seen)
            for g, r in zip(st.BaseCoverage.glyphs, st.BaseArray.BaseRecord):
                for a in r.BaseAnchor: tx(a, g, seen)
        elif ltype == 5:
            for g, r in zip(st.MarkCoverage.glyphs, st.MarkArray.MarkRecord): tx(r.MarkAnchor, g, seen)
            for g, la in zip(st.LigatureCoverage.glyphs, st.LigatureArray.LigatureAttach):
                for cr in la.ComponentRecord:
                    for a in cr.LigatureAnchor: tx(a, g, seen)
        elif ltype == 6:
            for g, r in zip(st.Mark1Coverage.glyphs, st.Mark1Array.MarkRecord): tx(r.MarkAnchor, g, seen)
            for g, r in zip(st.Mark2Coverage.glyphs, st.Mark2Array.Mark2Record):
                for a in r.Mark2Anchor: tx(a, g, seen)

TMP = OUT.replace('.ttf', '.tamil-part.ttf')
for t in ('name',):
    pass
tam.save(TMP)

# ---------------------------------------------------------------- 4. merge with the Latin font
lat = TTFont(LATIN)
keep = {t: lat[t] for t in ('meta', 'gasp', 'prep') if t in lat}
for t in keep: del lat[t]
LTMP = OUT.replace('.ttf', '.latin-part.ttf')
lat.save(LTMP)
tam2 = TTFont(TMP)
for t in [t for t in tam2.keys() if t not in ('GlyphOrder', 'head', 'hhea', 'maxp', 'OS/2', 'hmtx', 'cmap', 'glyf', 'loca', 'post', 'name', 'GDEF', 'GSUB', 'GPOS')]:
    del tam2[t]
tam2.save(TMP)
m = Merger(options=MergeOptions(drop_tables=['vmtx', 'vhea']))
font = m.merge([LTMP, TMP])

# ---------------------------------------------------------------- 5. finish metadata
for t, v in keep.items():
    font[t] = v
if 'prep' not in font:   # Google Fonts unhinted recipe: smart dropout control
    from fontTools.ttLib.tables import ttProgram
    prep = newTable('prep'); prep.program = ttProgram.Program()
    prep.program.fromAssembly(['PUSHW[]', '511', 'SCANCTRL[]', 'PUSHB[]', '4', 'SCANTYPE[]'])
    font['prep'] = prep
if 'gasp' not in font:
    gasp = newTable('gasp'); gasp.version = 1; gasp.gaspRange = {0xFFFF: 0x000F}; font['gasp'] = gasp
if 'meta' not in font:
    font['meta'] = newTable('meta')
font['meta'].data = {'dlng': 'Latn, Taml', 'slng': 'Latn, Taml'}
nm = font['name']
nm.setName(COPYRIGHT, 0, 3, 1, 0x409)
gl = font['glyf']
ymax = max(gl[n].yMax for n in font.getGlyphOrder() if gl[n].numberOfContours)
ymin = min(gl[n].yMin for n in font.getGlyphOrder() if gl[n].numberOfContours)
ASC, DESC = 1000, -380
font['hhea'].ascent, font['hhea'].descent, font['hhea'].lineGap = ASC, DESC, 0
o = font['OS/2']
o.sTypoAscender, o.sTypoDescender, o.sTypoLineGap = ASC, DESC, 0
o.usWinAscent, o.usWinDescent = max(ASC, ymax), max(-DESC, -ymin)
o.recalcUnicodeRanges(font)
o.recalcCodePageRanges(font)
o.usMaxContext = max(o.usMaxContext, 4)
font['head'].yMax, font['head'].yMin = ymax, ymin
font['head'].fontRevision = TTFont(LATIN)['head'].fontRevision

# one dotted circle: give the Latin one the Tamil anchors too, then drop the duplicate
order = {g: i for i, g in enumerate(font.getGlyphOrder())}
dup = [g for g in font.getGlyphOrder() if g.startswith('uni25CC') and g != 'uni25CC']
for lk in font['GPOS'].table.LookupList.Lookup:
    for st in lk.SubTable:
        t = lk.LookupType
        if t == 9: t = st.ExtensionLookupType; st = st.ExtSubTable
        if t == 4 and dup and dup[0] in st.BaseCoverage.glyphs and 'uni25CC' not in st.BaseCoverage.glyphs:
            import copy
            pairs = list(zip(st.BaseCoverage.glyphs, st.BaseArray.BaseRecord))
            rec = copy.deepcopy(dict(pairs)[dup[0]])
            pairs.append(('uni25CC', rec))
            pairs.sort(key=lambda p: order[p[0]])
            st.BaseCoverage.glyphs = [p[0] for p in pairs]
            st.BaseArray.BaseRecord = [p[1] for p in pairs]
            st.BaseArray.BaseCount = len(pairs)

# feature records in alphabetical order (OTS expects it)
for tag in ('GSUB', 'GPOS'):
    tbl = font[tag].table
    recs = tbl.FeatureList.FeatureRecord
    idx = sorted(range(len(recs)), key=lambda i: recs[i].FeatureTag)
    remap = {old: new for new, old in enumerate(idx)}
    tbl.FeatureList.FeatureRecord = [recs[i] for i in idx]
    for sr in tbl.ScriptList.ScriptRecord:
        lss = [sr.Script.DefaultLangSys] + [l.LangSys for l in sr.Script.LangSysRecord]
        for ls in lss:
            if ls is None: continue
            ls.FeatureIndex = sorted(remap[i] for i in ls.FeatureIndex)
            if ls.ReqFeatureIndex != 0xFFFF: ls.ReqFeatureIndex = remap[ls.ReqFeatureIndex]
font.save(OUT)

# drop the unreachable duplicates (.notdef copy, second dotted circle)
f2 = TTFont(OUT)
keepg = [g for g in f2.getGlyphOrder() if not (g.startswith('.notdef.') or g in dup)]
o2 = subset.Options(); o2.layout_features = ['*']; o2.layout_scripts = ['*']; o2.glyph_names = True
o2.name_IDs = ['*']; o2.name_languages = ['*']; o2.notdef_outline = True; o2.hinting = True
o2.legacy_kern = True; o2.drop_tables = []; o2.passthrough_tables = True; o2.prune_unicode_ranges = False
o2.recalc_bounds = False; o2.canonical_order = False; o2.retain_gids = False; o2.layout_closure = True
o2.ignore_missing_glyphs = True
ss = subset.Subsetter(o2)
ss.populate(glyphs=keepg, unicodes=f2.getBestCmap().keys())
ss.subset(f2)
f2.save(OUT)
font = f2
import os
for tmp in (TMP, LTMP):
    if os.path.exists(tmp): os.remove(tmp)
print('widened slits:', len(SLITS)); print('saved', OUT, len(font.getGlyphOrder()), 'glyphs; yMax', ymax, 'yMin', ymin)
