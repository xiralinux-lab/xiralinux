import subprocess,os
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen
D='/usr/share/fonts/truetype/dejavu/DejaVuSansMono'
B,R=TTFont(D+'-Bold.ttf'),TTFont(D+'.ttf')
G,T,K='#64D4B8','#C4C9C7','#0D0D0A'
def lsb(c):
    p=BoundsPen(B.getGlyphSet());B.getGlyphSet()[B.getBestCmap()[ord(c)]].draw(p);return p.bounds[0]
size=51.383/(1493/2048)                       # original cap height
pitch=(512.211-470.1875)-(lsb('u')-lsb('n'))*size/2048   # original letter pitch
print('size',size,'pitch',pitch)
def text(f,s,size,pitch,x,y):
    gs=f.getGlyphSet();cm=f.getBestCmap();k=size/2048;out=[]
    for i,c in enumerate(s):
        p=SVGPathPen(gs,ntos=lambda v:f'{v:.3f}'.rstrip('0').rstrip('.'));gs[cm[ord(c)]].draw(TransformPen(p,(k,0,0,-k,x+i*pitch,y)));out.append(p.getCommands())
    return ''.join(out)
def art(tag):
    n='xiralinux';gs=B.getGlyphSet();k=size/2048
    p=BoundsPen(gs);gs['x'].draw(p);l,r=p.bounds[0]*k,p.bounds[2]*k
    x=380-(l+8*pitch+r)/2                     # optical centring on ink
    s=f'<path fill="{G}" d="{text(B,n,size,pitch,x,163.504)}"/><path fill="{G}" d="M287.3125 219.387H472.6915V240.531H287.3125Z"/>'
    if tag:
        q=21.00595;z=q/1233*2048;s+=f'<path fill="{T}" d="{text(R,"everything here is made on",z,q,43.504,306.305)}"/><path fill="{G}" d="{text(R,"Linux",z,q,610.664,306.305)}"/>'
    return s,(x+l,x+8*pitch+r)
def out(name,w,h,tag,dark,frac,unit=None,png=True):
    s,(a,b)=art(tag)
    y0,y1=106.2,(314 if tag else 240.531)
    wd=(672 if tag else b-a)
    sc=1 if unit else w*frac/wd
    tx,ty=w/2-380*sc,h/2-(y0+y1)/2*sc
    bg=f'<rect width="{w}" height="{h}" fill="{K}"/>' if dark else ''
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">{bg}<g transform="translate({tx:.3f} {ty:.3f}) scale({sc:.5f})">{s}</g></svg>'
    p=os.path.abspath(name+'.svg');open(p,'w').write(svg)
    H=p[:-4]+'.html';open(H,'w').write('<style>*{margin:0}svg{display:block}body{overflow:hidden}</style>'+svg)
    subprocess.run(['chromium','--headless','--no-sandbox','--disable-gpu','--hide-scrollbars','--force-device-scale-factor=1','--default-background-color=00000000',f'--window-size={w},{h+200}','--screenshot='+p[:-4]+'.png','file://'+H],stderr=subprocess.DEVNULL,check=True)
    subprocess.run(['convert',p[:-4]+'.png','-crop',f'{w}x{h}+0+0','+repage',p[:-4]+'.png'],check=True);os.remove(H)
    if not unit: os.remove(p)
for d in (1,0):
    m='dark' if d else 'transparent'
    out(f'xiralinux_logo_{m}',760,420,0,d,0,1)
    out(f'xiralinux_logo_tagline_{m}',760,420,1,d,0,1)
out('large_3000x1500_transparent',3000,1500,0,0,.75)
out('square_800_dark',800,800,0,1,.75)
out('square_1024_transparent',1024,1024,0,0,.75)
out('wallpaper_1920x1080_dark',1920,1080,0,1,.35)
out('youtube_banner_2560x1440_dark',2560,1440,0,1,.32)
