"""Render text with real HarfBuzz shaping. usage: hbspec.py FONT OUT.png SIZE line1 line2 ..."""
import sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from geom import FlatPen
from PIL import Image, ImageDraw
fp, out, size = sys.argv[1], sys.argv[2], int(sys.argv[3]); lines = sys.argv[4:]
blob = hb.Blob.from_file_path(fp); face = hb.Face(blob); font = hb.Font(face)
tt = TTFont(fp); gs = tt.getGlyphSet(); order = tt.getGlyphOrder()
sc = size / 1000; lh = int(size * 1.5)
shaped = []; bad = []
for t in lines:
    buf = hb.Buffer(); buf.add_str(t); buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    shaped.append((buf.glyph_infos, buf.glyph_positions))
    names = [order[i.codepoint] for i in buf.glyph_infos]
    if any(n.startswith('uni25CC') for n in names) and '◌' not in t: bad.append(t)
    if any(n == '.notdef' for n in names): bad.append('NOTDEF:' + t)
W = int(max(sum(p.x_advance for p in pos) for _, pos in shaped) * sc) + 60
img = Image.new('L', (W, lh * len(lines) + 40), 255)
for li, (infos, pos) in enumerate(shaped):
    mask = Image.new('L', img.size, 0); md = ImageDraw.Draw(mask)
    x = 30; base = 30 + li * lh + size * 1.0
    for i, p in zip(infos, pos):
        pen = FlatPen(gs); gs[order[i.codepoint]].draw(pen)
        ox, oy = x + p.x_offset * sc, base - p.y_offset * sc
        for r in pen.rings:
            # xor fill for counters
            m2 = Image.new('L', img.size, 0); ImageDraw.Draw(m2).polygon([(ox + a * sc, oy - b * sc) for a, b in r], fill=255)
            from PIL import ImageChops
            mask = ImageChops.logical_xor(mask.convert('1'), m2.convert('1')).convert('L')
        x += p.x_advance * sc
    img.paste(0, mask=mask)
img.save(out)
print('dotted-circle/notdef problems:', bad)
