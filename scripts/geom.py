import math
from fontTools.pens.basePen import BasePen
from shapely.geometry import Polygon
from shapely.ops import unary_union
ANG=20.3; T=math.tan(math.radians(ANG))
class FlatPen(BasePen):
    def __init__(s,gs=None,steps=12):super().__init__(gs);s.rings=[];s.cur=[];s.n=steps
    def _moveTo(s,p):s.cur=[p]
    def _lineTo(s,p):s.cur.append(p)
    def _qCurveToOne(s,c,p):
        p0=s.cur[-1]
        for i in range(1,s.n+1):
            t=i/s.n;s.cur.append(((1-t)**2*p0[0]+2*(1-t)*t*c[0]+t*t*p[0],(1-t)**2*p0[1]+2*(1-t)*t*c[1]+t*t*p[1]))
    def _curveToOne(s,a,b,p):
        p0=s.cur[-1]
        for i in range(1,s.n+1):
            t=i/s.n;mt=1-t
            s.cur.append((mt**3*p0[0]+3*mt*mt*t*a[0]+3*mt*t*t*b[0]+t**3*p[0],mt**3*p0[1]+3*mt*mt*t*a[1]+3*mt*t*t*b[1]+t**3*p[1]))
    def _closePath(s):
        if len(s.cur)>2:s.rings.append(s.cur)
        s.cur=[]
    _endPath=_closePath
def glyph_to_geom(glyphset,name,deslant=True):
    p=FlatPen(glyphset);glyphset[name].draw(p)
    polys=[]
    for r in p.rings:
        pts=[(x-y*T,y) if deslant else (x,y) for x,y in r]
        polys.append(Polygon(pts).buffer(0))
    # even-odd composition: symmetric difference handles counters
    g=None
    for q in polys:
        g=q if g is None else g.symmetric_difference(q)
    return g
