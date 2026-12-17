import math, json, sys
from shapely.geometry import LineString
from shapely.ops import unary_union
def arc(cx,cy,r,a0,a1,n=16):
    return [(cx+r*math.cos(math.radians(a0+(a1-a0)*i/n)), cy+r*math.sin(math.radians(a0+(a1-a0)*i/n))) for i in range(n+1)]
# coords in zoomed px, y down
W=48
def strokes(p):
    xl,xr,yb,yt = p['xl'],p['xr'],p['yb'],p['yt']
    R=p['R']; r=p['r']
    s1 = [(p['hx'],p['hy'])] + arc(xl+p['rh'],p['hy']+p['rh']*0+ (p['rh']), p['rh'], 270-25, 180, 8)[1:] if False else None
    # stroke1: hook top-left -> down -> bottom -> right side up -> inward bar
    hook = arc(xl+p['rh'], p['ht']+p['rh'], p['rh'], 250, 180, 10)
    s1 = hook + [(xl,yb-R)] + arc(xl+R,yb-R,R,180,90,16)[1:] + [(xr-R,yb)] + arc(xr-R,yb-R,R,90,0,16)[1:] \
         + [(xr,p['ym']+r)] + arc(xr-r,p['ym']+r,r,0,-90,8)[1:] + [(p['mx'],p['ym'])]
    # stroke2: top bar right -> left -> down -> bottom -> right
    xi=p['xi']; ri=p['ri']; y2b=p['y2b']
    s2 = [(p['x2r'],yt)] + [(xi+ri,yt)] + arc(xi+ri,yt+ri,ri,270,180,16)[1:] + [(xi,y2b-ri)] + arc(xi+ri,y2b-ri,ri,180,90,16)[1:] + [(p['x2e'],y2b)]
    return s1,s2
P=dict(xl=87,xr=545,yb=490,yt=62,R=110,r=30,ht=60,rh=75,ym=207,mx=392,xi=243,ri=95,y2b=355,x2r=535,x2e=405)
s1,s2=strokes(P)
poly=unary_union([LineString(s1).buffer(W/2,cap_style=1,quad_segs=12),LineString(s2).buffer(W/2,cap_style=1,quad_segs=12)])
if sys.argv[1:]==['png']:
    from PIL import Image, ImageDraw
    im=Image.open('../logo.png').convert('RGB'); d=ImageDraw.Draw(im,'RGBA')
    for g in poly.geoms: d.polygon(list(g.exterior.coords),fill=(255,0,0,90))
    im.save('overlay.png')
else:
    minx,miny,maxx,maxy=poly.bounds; s=1/(maxx-minx)  # normalize width=1, y up, centered
    cx,cy=(minx+maxx)/2,(miny+maxy)/2
    out=[[((x-cx)*s,-(y-cy)*s) for x,y in list(g.simplify(0.4).exterior.coords)[:-1]] for g in poly.geoms]
    json.dump({'polys':out,'aspect':(maxy-miny)/(maxx-minx)},open('logo.json','w')); print((maxy-miny)/(maxx-minx), W*s)
