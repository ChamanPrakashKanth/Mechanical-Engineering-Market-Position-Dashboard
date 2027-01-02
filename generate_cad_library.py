"""Generate the four original MechIntel educational CAD parts (millimetres)."""
from pathlib import Path
from html import escape
import json
import math
import struct
import zipfile
import argparse
parser=argparse.ArgumentParser(description="Generate CAD catalog; optionally write only selected model artifacts and pages.")
parser.add_argument("--only", nargs="+", default=[])
selected=set(parser.parse_args().only)

ROOT = Path(__file__).absolute().parent
OUT = ROOT / 'assets' / 'cad'
OUT.mkdir(parents=True, exist_ok=True)

def ring(ro, ri, height, n=96):
    faces = []
    def p(r, i, z):
        a = 2 * math.pi * i / n
        return (r * math.cos(a), r * math.sin(a), z)
    for i in range(n):
        j = (i + 1) % n
        a,b,c,d = p(ro,i,0),p(ro,j,0),p(ro,j,height),p(ro,i,height)
        faces.extend([(a,b,c),(a,c,d)])
        if ri:
            e,f,g,h = p(ri,i,0),p(ri,j,0),p(ri,j,height),p(ri,i,height)
            faces.extend([(e,g,f),(e,h,g),(d,c,g),(d,g,h),(a,f,b),(a,e,f)])
        else:
            faces.extend([((0,0,height),d,c),((0,0,0),b,a)])
    return faces

def box(x,y,z):
    v=[(0,0,0),(x,0,0),(x,y,0),(0,y,0),(0,0,z),(x,0,z),(x,y,z),(0,y,z)]
    quads=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    return [(v[a],v[b],v[c]) for a,b,c,d in quads]+[(v[a],v[c],v[d]) for a,b,c,d in quads]

def revolve(profile, n=96):
    """Revolve a CCW radius/height section, omitting collapsed axis triangles."""
    def point(rz,i):
        r,z=rz;a=2*math.pi*i/n
        return (r*math.cos(a),r*math.sin(a),z)
    faces=[]
    for k,a in enumerate(profile):
        b=profile[(k+1)%len(profile)]
        for i in range(n):
            j=(i+1)%n
            for tri in [(point(a,i),point(a,j),point(b,j)),(point(a,i),point(b,j),point(b,i))]:
                if len(set(tri))==3: faces.append(tri)
    return faces

def mesh_preview(faces):
    def project(p):
        x,y,z=p
        return (.866*(x-y),.35*(x+y)-z)
    points=[project(p) for tri in faces for p in tri]
    xs,ys=zip(*points);scale=min(230/(max(xs)-min(xs)),145/(max(ys)-min(ys)))
    cx=(max(xs)+min(xs))/2;cy=(max(ys)+min(ys))/2
    shapes=[]
    for tri in sorted(faces,key=lambda t:sum(p[0]+p[1]+p[2]*.2 for p in t)):
        coords=' '.join(f'{150+(project(p)[0]-cx)*scale:.2f},{90+(project(p)[1]-cy)*scale:.2f}' for p in tri)
        a,b,c=tri;u=[b[k]-a[k] for k in range(3)];v=[c[k]-a[k] for k in range(3)]
        normal=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
        length=math.sqrt(sum(x*x for x in normal));shade=int(110+70*abs(normal[2])/length)
        shapes.append(f'<polygon points="{coords}" fill="rgb({shade//2},{shade},{int(shade*.88)})" stroke="none"/>')
    return ''.join(shapes)

def stl(path, faces):
    with path.open('wb') as f:
        f.write(b'MechIntel educational part; dimensions in mm'.ljust(80,b'\0'))
        f.write(struct.pack('<I',len(faces)))
        for a,b,c in faces:
            u=[b[k]-a[k] for k in range(3)];v=[c[k]-a[k] for k in range(3)]
            n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
            length=math.sqrt(sum(t*t for t in n))
            n=[t/length for t in n]
            f.write(struct.pack('<12fH',*(n+list(a)+list(b)+list(c)),0))

parts=[
 ('plain-washer','Plain washer','OD 24 · ID 10 · thickness 2 mm',ring(12,5,2),
  'outer_diameter=24;\ninner_diameter=10;\nheight=2;', 'difference(){ cylinder(d=outer_diameter,h=height); translate([0,0,-1]) cylinder(d=inner_diameter,h=height+2); }',24,10,2),
 ('tubular-spacer','Tubular spacer','OD 16 · ID 8 · length 20 mm',ring(8,4,20),
  'outer_diameter=16;\ninner_diameter=8;\nheight=20;', 'difference(){ cylinder(d=outer_diameter,h=height); translate([0,0,-1]) cylinder(d=inner_diameter,h=height+2); }',16,8,20),
 ('solid-shaft','Solid shaft','Diameter 12 · length 60 mm',ring(6,0,60),
  'diameter=12;\nheight=60;', 'cylinder(d=diameter,h=height);',12,0,60),
 ('rectangular-plate','Rectangular plate','Length 60 · width 40 · thickness 5 mm',box(60,40,5),
  'length=60;\nwidth=40;\nheight=5;', 'cube([length,width,height]);',60,40,5)
]
# Reuse the same primitives for a compact collection of useful stock shapes.
for slug,title,od,inner,h in [
 ('thin-shim','Thin shim',30,12,0.5),
 ('heavy-washer','Heavy washer',36,14,5),
 ('short-bushing','Short bushing',22,12,15),
 ('long-sleeve','Long sleeve',20,12,50),
 ('round-disk','Round disk',40,0,6),
 ('dowel-pin','Plain dowel pin',6,0,30),
 ('tube-section','Tube section',30,24,60),
 ('annular-flange-blank','Annular flange blank',60,24,8),
]:
    params=f'outer_diameter={od};\ninner_diameter={inner};\nheight={h};'
    model='difference(){ cylinder(d=outer_diameter,h=height); if(inner_diameter>0) translate([0,0,-1]) cylinder(d=inner_diameter,h=height+2); }'
    dims=f'OD {od} · '+(f'ID {inner} · ' if inner else '')+f'height {h} mm'
    parts.append((slug,title,dims,ring(od/2,inner/2,h),params,model,od,inner,h))
for slug,title,x,y,z in [
 ('square-plate','Square plate',50,50,6),
 ('rectangular-bar','Rectangular bar',100,20,10),
 ('stock-block','Stock block',40,30,25),
]:
    parts.append((slug,title,f'{x} × {y} × {z} mm',box(x,y,z),f'length={x};\nwidth={y};\nheight={z};','cube([length,width,height]);',x,y,z))
parts.append(('hexagonal-blank','Hexagonal blank','Across corners 24 · length 15 mm',ring(12,0,15,6),'across_corners=24;\nheight=15;','cylinder(d=across_corners,h=height,$fn=6);',24,0,15))
profiles={
 'flanged-bushing':('Flanged bushing',[(6,0),(16,0),(16,4),(10,4),(10,25),(6,25)]),
 'stepped-shaft':('Stepped shaft',[(0,0),(10,0),(10,8),(7,8),(7,30),(4,30),(4,45),(0,45)]),
 'tapered-sleeve':('Tapered thin sleeve',[(9,0),(11,0),(6,30),(4,30)]),
 'reducer-tube':('Thin-wall reducer tube',[(13,0),(15,0),(15,6),(8,25),(8,32),(6,32),(6,25),(13,6)]),
 'spool':('Cable spool blank',[(4,0),(22,0),(22,3),(10,3),(10,27),(22,27),(22,30),(4,30)]),
 'grooved-roller':('Grooved roller blank',[(5,0),(16,0),(16,6),(11,10),(11,16),(16,20),(16,26),(5,26)]),
 'thin-cup':('Thin-walled cup',[(0,0),(18,0),(18,25),(16.5,25),(16.5,1.5),(0,1.5)]),
 'tapered-washer':('Tapered washer',[(5,0),(18,0),(12,5),(5,5)]),
 'nozzle-blank':('Tapered nozzle blank',[(2,0),(8,0),(8,6),(4,20),(2,20)]),
 'ribbed-sleeve':('Ribbed sleeve',[(5,0),(10,0),(10,3),(8,3),(8,7),(10,7),(10,10),(8,10),(8,14),(10,14),(10,17),(8,17),(8,21),(10,21),(10,24),(5,24)]),
 'rounded-ring':('Rounded torus ring',[(12+2*math.cos(2*math.pi*i/24),2+2*math.sin(2*math.pi*i/24)) for i in range(24)]),
 'bellows-sleeve':('Thin bellows study',[(8,0),(9,0),(12,5),(9,10),(12,15),(9,20),(12,25),(9,30),(8,30),(11,25),(8,20),(11,15),(8,10),(11,5)]),
 'rounded-knob':('Rounded knob blank',[(0,0),(8,0),(8,5),(12,7),(14,11),(14,16),(12,20),(8,22),(0,22)]),
 'collared-spacer':('Collared spacer',[(4,0),(8,0),(8,12),(13,12),(13,16),(8,16),(8,28),(4,28)]),
 'conical-seat':('Conical seat ring',[(5,0),(16,0),(16,8),(12,8),(5,3)]),
 'thin-lip-bushing':('Thin-lip bushing',[(6,0),(14,0),(14,1),(8,1),(8,20),(6,20)]),
 'shoulder-washer':('Shoulder washer',[(3.2,0),(8,0),(8,1.5),(4.5,1.5),(4.5,6),(3.2,6)]),
 'panel-grommet':('Panel cable grommet study',[(4,0),(9,0),(9,2),(7,2),(7,4),(9,4),(9,6),(4,6)]),
 'countersunk-washer':('Countersunk washer',[(3.2,0),(9,0),(9,4),(6.2,4),(3.2,1)]),
 'guide-bushing':('Chamfered guide bushing',[(4.5,0),(7.5,0),(8,0.5),(8,18),(10,18),(10,21),(5.5,21),(4.5,20)]),
 'tapered-locating-pin':('Tapered lead-in locating pin',[(0,0),(8,0),(8,4),(5,4),(5,24),(3,27),(0,27)]),
 'ferrule-sleeve':('Thin ferrule sleeve',[(5,0),(6,0),(6,16),(7,18),(7,20),(5,20)]),
 'blind-end-cap':('Blind tube end cap study',[(0,0),(12,0),(12,14),(10.5,14),(10.5,2),(0,2)]),
 'tube-adapter':('Stepped tube adapter',[(4,0),(7,0),(7,12),(10,12),(10,25),(8,25),(8,15),(4,15)]),
 'vee-pulley-blank':('V-groove pulley blank',[(4,0),(20,0),(20,3),(14,7),(20,11),(20,14),(4,14)]),
 'retaining-groove-pin':('Retaining-groove pin blank',[(0,0),(5,0),(5,4),(4,4),(4,5.5),(5,5.5),(5,26),(4,26),(4,27.5),(5,27.5),(5,30),(0,30)]),
 'thrust-collar':('Thrust collar blank',[(6,0),(14,0),(14,3),(10,3),(10,9),(6,9)]),
 'cup-seal-profile':('Thin cup seal profile study',[(5,0),(12,0),(12,1),(11,1),(11,7),(10,8),(9,8),(10,6),(10,2),(5,2)]),
 'counterbored-spacer':('Counterbored spacer',[(3,0),(10,0),(10,18),(6,18),(6,13),(3,13)]),
 'double-flanged-bushing':('Double-flanged bushing',[(5,0),(14,0),(14,3),(9,3),(9,17),(14,17),(14,20),(5,20)]),
 'compression-sleeve':('Compression sleeve blank',[(4,0),(6,0),(8,4),(8,10),(6,14),(4,14)]),
 'face-groove-ring':('Face-groove ring',[(6,0),(18,0),(18,5),(14,5),(14,3),(11,3),(11,5),(6,5)]),
 'chamfered-pivot-pin':('Chamfered pivot pin',[(0,0),(5,0),(6,1),(6,29),(5,30),(0,30)]),
 'shoulder-pin':('Shoulder pin blank',[(0,0),(8,0),(8,5),(5,5),(5,25),(3,25),(3,31),(0,31)]),
 'blind-bore-boss':('Blind-bore mounting boss',[(0,0),(10,0),(10,16),(4,16),(4,4),(0,4)]),
 'sensor-sleeve':('Sensor sleeve study',[(4,0),(6,0),(6,20),(9,20),(9,23),(4,23)]),
 'dished-washer':('Dished washer study',[(4,0),(14,2),(14,3),(4,1)]),
 'double-groove-roller':('Double-groove roller',[(4,0),(18,0),(18,3),(13,6),(18,9),(18,12),(13,15),(18,18),(18,21),(4,21)]),
 'labyrinth-ring':('Labyrinth ring geometry study',[(6,0),(18,0),(18,3),(15,3),(15,8),(12,8),(12,3),(9,3),(9,8),(6,8)]),
 'rounded-nose-pin':('Rounded-nose pin',[(0,0),(5,0),(5,20)]+[(5*math.cos(i*math.pi/16),20+5*math.sin(i*math.pi/16)) for i in range(1,8)]+[(0,25)]),
 'hose-tail-blank':('Hose tail geometry blank',[(3,0),(8,0),(8,4),(5,4),(6.5,8),(5,8),(6.5,12),(5,12),(6.5,16),(5,16),(5,20),(3,20)]),
 'tapered-plug':('Tapered plug blank',[(0,0),(10,0),(7,20),(0,20)]),
 'pulley-hub-blank':('Pulley hub blank',[(5,0),(12,0),(12,8),(22,8),(22,12),(12,12),(12,20),(5,20)]),
 'flared-tube-mouth':('Flared tube mouth study',[(5,0),(6.5,0),(6.5,15),(11,23),(9.5,23),(5,15)]),
 'top-hat-spacer':('Top-hat spacer',[(3,0),(12,0),(12,2),(6,2),(6,15),(3,15)]),
 'stepped-bore-bushing':('Stepped-bore bushing',[(4,0),(10,0),(10,22),(7,22),(7,12),(4,12)]),
 'double-taper-sleeve':('Double-taper sleeve',[(4,0),(6,0),(10,12),(6,24),(4,24),(8,12)]),
 'flanged-guide-roller':('Flanged guide roller',[(4,0),(18,0),(18,3),(12,3),(12,22),(18,22),(18,25),(4,25)]),
 'wire-guide-eyelet':('Wire guide eyelet study',[(3,0),(7,0),(9,2),(9,5),(7,7),(3,7),(2,6),(2,1)]),
 'chamfered-thrust-ring':('Chamfered thrust ring',[(6,0),(15,0),(16,1),(16,5),(15,6),(6,6),(5,5),(5,1)]),
 'stepped-piston-blank':('Stepped piston blank',[(0,0),(14,0),(14,5),(12,5),(12,8),(14,8),(14,16),(8,16),(8,22),(0,22)]),
 'turned-handle-blank':('Turned handle blank',[(0,0),(5,0),(5,8),(8,12),(10,24),(8,36),(5,40),(0,40)]),
 'venturi-tube-study':('Venturi tube geometry study',[(10,0),(12,0),(12,40),(10,40),(5,24),(5,16)]),
 'double-lip-ring':('Double-lip ring study',[(5,0),(12,0),(12,2),(10,2),(10,8),(9,8),(9,2),(7,2),(7,8),(6,8),(6,2),(5,2)]),
 'grooved-mandrel-blank':('Grooved mandrel blank',[(0,0),(8,0),(8,8),(6,8),(6,10),(8,10),(8,24),(6,24),(6,26),(8,26),(8,34),(0,34)]),
 'tapered-ferrule':('Tapered ferrule',[(4,0),(6,0),(8,16),(7,18),(6,18)]),
 'recessed-mounting-foot':('Recessed mounting foot blank',[(0,0),(18,0),(18,4),(10,4),(10,16),(4,16),(4,5),(0,5)]),
 'axial-stop-ring':('Axial stop ring blank',[(6,0),(12,0),(12,8),(10,8),(10,5),(6,5)]),
 'conical-roller':('Conical roller blank',[(4,0),(10,0),(18,25),(4,25)]),
 'thin-flared-cup':('Thin flared cup study',[(0,0),(12,0),(18,20),(16.5,20),(10.8,1.5),(0,1.5)]),
 'bearing-seat-sleeve':('Bearing-seat sleeve blank',[(5,0),(11,0),(11,5),(9,5),(9,25),(7,25),(7,12),(5,12)]),
 'flanged-ferrule':('Flanged ferrule',[(4,0),(11,0),(11,2),(6,2),(6,18),(4,18)]),
 'recessed-disc':('Recessed disc blank',[(0,0),(20,0),(20,6),(16,6),(16,3),(0,3)]),
 'crowned-roller':('Crowned roller study',[(4,0),(12,0),(14,6),(15,12),(14,18),(12,24),(4,24)]),
 'triple-groove-pulley':('Triple-groove pulley blank',[(4,0),(20,0),(20,2),(15,5),(20,8),(20,10),(15,13),(20,16),(20,18),(15,21),(20,24),(20,26),(4,26)]),
 'two-step-shaft':('Two-step shaft blank',[(0,0),(12,0),(12,10),(8,10),(8,35),(5,35),(5,50),(0,50)]),
 'cable-pass-sleeve':('Cable pass-through sleeve study',[(5,0),(9,0),(9,3),(7,3),(7,25),(9,25),(9,28),(5,28)]),
 'thin-conical-shroud':('Thin conical shroud',[(18,0),(19,0),(9,30),(8,30)]),
 'dished-roller':('Dished roller blank',[(4,0),(18,0),(18,12),(15,12),(9,6),(4,6)]),
 'tapered-mandrel':('Tapered mandrel blank',[(0,0),(8,0),(8,5),(5,5),(3,40),(0,40)]),
 'cup-with-bore':('Bored cup blank',[(3,0),(16,0),(16,20),(14,20),(14,3),(3,3)]),
 'annular-recess-spacer':('Annular recess spacer',[(5,0),(13,0),(13,10),(11,10),(11,7),(8,7),(8,10),(5,10)]),
 'shouldered-guide-sleeve':('Shouldered guide sleeve',[(4,0),(8,0),(8,16),(12,16),(12,20),(7,20),(7,25),(4,25)]),
 'double-cone-roller':('Double-cone roller blank',[(4,0),(9,0),(17,15),(9,30),(4,30)]),
 'tapered-end-cap':('Tapered end cap study',[(0,0),(12,0),(9,18),(7.5,18),(10.2,2),(0,2)]),
 'small-reel':('Small winding reel blank',[(3,0),(16,0),(16,2),(7,2),(7,18),(16,18),(16,20),(3,20)]),
 'stepped-flange-adapter':('Stepped flange adapter',[(4,0),(18,0),(18,4),(11,4),(11,12),(7,12),(7,24),(4,24)]),
 'long-guide-bushing':('Long guide bushing blank',[(3,0),(7,0),(7,35),(10,35),(10,38),(3,38)]),
 'chamfered-spool':('Chamfered spool blank',[(3,0),(17,0),(18,1),(18,3),(9,3),(9,21),(18,21),(18,23),(17,24),(3,24)]),
 'stepped-thrust-washer':('Stepped thrust washer',[(5,0),(18,0),(18,2),(12,2),(12,5),(5,5)]),
 'tapered-bearing-seat':('Tapered bearing-seat blank',[(5,0),(16,0),(16,4),(11,20),(8,20),(5,12)]),
 'double-recess-disc':('Double-recess disc blank',[(0,2),(12,2),(12,0),(20,0),(20,8),(12,8),(12,6),(0,6)]),
 'bell-mouth-sleeve':('Bell-mouth sleeve study',[(4,0),(6,0),(6,15),(7,19),(10,23),(14,25),(13,26),(9,24),(5,20),(4,16)]),
 'nose-cone-blank':('Nose cone blank',[(0,0),(12,0),(11,6),(8,14),(4,21),(0,25)]),
 'rounded-flange-pin':('Rounded flange pin blank',[(0,0),(10,0),(12,2),(12,4),(10,6),(5,6),(5,25),(0,25)]),
 'cable-drum-blank':('Cable drum blank',[(5,0),(25,0),(25,4),(16,4),(16,36),(25,36),(25,40),(5,40)]),
 'thin-stepped-sleeve':('Thin stepped sleeve study',[(5,0),(6,0),(6,12),(9,12),(9,24),(8,24),(8,13),(5,13)]),
 'double-collar-shaft':('Double-collar shaft blank',[(0,0),(6,0),(6,8),(11,8),(11,12),(6,12),(6,28),(11,28),(11,32),(6,32),(6,40),(0,40)]),
 'chamfered-insert-blank':('Chamfered insert blank',[(3,0),(6,0),(7,1),(7,11),(6,12),(3,12)]),
 'seal-carrier-ring':('Seal carrier ring study',[(6,0),(15,0),(15,10),(12,10),(12,6),(9,6),(9,10),(6,10)]),
 'hollow-tapered-roller':('Hollow tapered roller blank',[(4,0),(10,0),(16,25),(13,25),(7,3),(4,3)]),
 'stepped-end-plug':('Stepped end plug blank',[(0,0),(15,0),(15,3),(10,3),(10,12),(7,12),(7,20),(0,20)]),
 'rimmed-wheel-blank':('Rimmed wheel blank',[(4,0),(18,0),(18,3),(24,3),(24,10),(18,10),(18,13),(4,13)]),
 'recessed-hub':('Recessed hub blank',[(4,0),(14,0),(14,18),(10,18),(10,13),(6,13),(6,6),(4,6)]),
 'flanged-nozzle':('Flanged nozzle blank',[(2,0),(16,0),(16,3),(8,3),(4,22),(2,22)]),
 'ribbed-cable-sleeve':('Ribbed cable sleeve study',[(4,0),(7,0),(7,3),(6,3),(6,6),(7,6),(7,9),(6,9),(6,12),(7,12),(7,15),(6,15),(6,18),(7,18),(7,21),(4,21)]),
 'stepped-cup':('Stepped cup blank',[(0,0),(15,0),(15,8),(12,8),(12,22),(10,22),(10,6),(13,6),(13,2),(0,2)]),
 'countersunk-spacer':('Countersunk spacer',[(3,0),(9,0),(9,16),(6,16),(3,13)]),
 'twin-flange-adapter':('Twin-flange adapter blank',[(4,0),(16,0),(16,4),(8,4),(8,18),(16,18),(16,22),(6,22),(6,12),(4,12)]),
 'tapered-guide-pin':('Tapered guide pin blank',[(0,0),(7,0),(7,5),(5,5),(5,20),(2,28),(0,28)]),
 'deep-flanged-cup':('Deep flanged cup study',[(0,0),(12,0),(12,30),(18,30),(18,33),(10,33),(10,2),(0,2)]),
 'thin-conical-ring':('Thin conical ring study',[(8,0),(9,0),(15,12),(14,12)]),
 'three-step-spacer':('Three-step spacer',[(3,0),(12,0),(12,5),(9,5),(9,12),(6,12),(6,20),(3,20)]),
 'rounded-rim-ring':('Rounded rim ring study',[(5,0),(12,0),(15,2),(16,4),(15,6),(12,8),(5,8)]),
 'short-bearing-boss':('Short bearing boss blank',[(5,0),(18,0),(18,3),(11,3),(11,14),(8,14),(8,8),(5,8)]),
 'stepped-hollow-axle':('Stepped hollow axle blank',[(3,0),(8,0),(8,8),(6,8),(6,32),(8,32),(8,40),(3,40)]),
 'tapered-seat-washer':('Tapered seat washer',[(4,0),(14,0),(14,3),(10,7),(7,7),(4,4)]),
 'flared-reel':('Flared reel blank',[(3,0),(20,0),(20,2),(9,6),(9,18),(20,22),(20,24),(3,24)]),
 'stepped-idler-roller':('Stepped idler roller blank',[(4,0),(12,0),(12,4),(18,4),(18,18),(12,18),(12,22),(4,22)]),
 'flanged-counterbore-sleeve':('Flanged counterbore sleeve',[(3,0),(14,0),(14,3),(8,3),(8,22),(5,22),(5,16),(3,16)]),
 'thin-dust-shield':('Thin dust shield study',[(6,0),(20,0),(20,1),(8,1),(8,8),(6,8)]),
 'conical-hub':('Conical hub blank',[(4,0),(18,0),(18,4),(10,20),(4,20)]),
 'rimmed-bush':('Rimmed bush blank',[(5,0),(12,0),(14,2),(14,5),(12,7),(9,7),(9,20),(5,20)]),
 'recessed-pulley-blank':('Recessed pulley blank',[(4,0),(20,0),(20,3),(15,7),(20,11),(20,14),(11,14),(11,10),(4,10)]),
 'shouldered-taper-plug':('Shouldered taper plug blank',[(0,0),(14,0),(14,3),(10,3),(6,23),(0,23)]),
 'twin-bore-adapter':('Twin-bore adapter blank',[(3,0),(10,0),(10,24),(6,24),(6,12),(3,12)]),
 'grooved-guide-bush':('Grooved guide bush blank',[(4,0),(10,0),(10,5),(8,5),(8,7),(10,7),(10,17),(8,17),(8,19),(10,19),(10,24),(4,24)]),
 'thin-tapered-eyelet':('Thin tapered eyelet study',[(3,0),(5,0),(8,8),(8,10),(6.5,10),(3,2)]),
 'stepped-drum':('Stepped drum blank',[(5,0),(22,0),(22,4),(15,4),(15,14),(12,14),(12,26),(22,26),(22,30),(5,30)]),
 'annular-support-foot':('Annular support foot blank',[(4,0),(20,0),(20,3),(14,8),(9,8),(9,15),(4,15)]),
 'flanged-bearing-spacer':('Flanged bearing spacer',[(6,0),(16,0),(16,3),(10,3),(10,18),(6,18)]),
 'stepped-hollow-pin':('Stepped hollow pin blank',[(2,0),(8,0),(8,5),(5,5),(5,30),(2,30)]),
 'recessed-end-button':('Recessed end button blank',[(0,0),(12,0),(14,2),(14,6),(12,8),(7,8),(7,5),(0,5)]),
 'flared-collar-ring':('Flared collar ring',[(5,0),(9,0),(9,10),(16,15),(16,17),(7,12),(5,12)]),
 'flanged-drill-guide':('Flanged drill guide blank',[(3,0),(8,0),(8,18),(13,18),(13,22),(4,22),(3,21)]),
 'double-counterbore-spacer':('Double-counterbore spacer',[(6,0),(11,0),(11,24),(6,24),(6,19),(3,19),(3,5),(6,5)]),
 'chamfered-hub-sleeve':('Chamfered hub sleeve',[(5,0),(11,0),(12,1),(12,23),(11,24),(5,24),(4,23),(4,1)]),
 'thin-rim-cap':('Thin rim cap study',[(0,0),(14,0),(14,15),(17,15),(17,17),(12.5,17),(12.5,1.5),(0,1.5)]),
 'recessed-guide-roller':('Recessed guide roller blank',[(4,0),(18,0),(18,3),(13,3),(13,19),(18,19),(18,22),(10,22),(10,17),(4,17)]),
 'tapered-shoulder-sleeve':('Tapered shoulder sleeve',[(4,0),(14,0),(14,3),(9,3),(6,24),(4,24)]),
 'stepped-seat-ring':('Stepped seat ring blank',[(6,0),(17,0),(17,4),(13,4),(13,9),(9,9),(9,5),(6,5)]),
 'long-hollow-mandrel':('Long hollow mandrel blank',[(3,0),(10,0),(10,6),(7,6),(5,50),(3,50)]),
 'twin-rib-sleeve':('Twin-rib sleeve',[(4,0),(7,0),(7,5),(10,5),(10,8),(7,8),(7,22),(10,22),(10,25),(7,25),(7,30),(4,30)]),
 'rounded-seat-washer':('Rounded seat washer study',[(4,0),(14,0),(15,1),(15,3),(14,4),(11,5),(7,5),(4,2)]),
 'stepped-cable-eyelet':('Stepped cable eyelet study',[(3,0),(9,0),(9,2),(6,2),(6,8),(8,8),(8,10),(3,10)]),
 'flared-nozzle-sleeve':('Flared nozzle sleeve study',[(3,0),(5,0),(5,16),(10,24),(9,25),(3,17)]),
 'recessed-support-ring':('Recessed support ring blank',[(5,0),(19,0),(19,4),(16,4),(16,2),(9,2),(9,10),(5,10)]),
 'thin-bell-cap':('Thin bell cap study',[(0,0),(10,0),(11,5),(14,10),(18,14),(17,15),(13,11),(10,6),(9,1.5),(0,1.5)]),
 'stepped-flange-pin':('Stepped flange pin blank',[(0,0),(12,0),(12,4),(8,4),(8,12),(5,12),(5,30),(0,30)]),
 'wide-groove-drum':('Wide-groove drum blank',[(5,0),(22,0),(22,5),(14,9),(14,21),(22,25),(22,30),(5,30)]),
 'stepped-guide-boss':('Stepped guide boss blank',[(3,0),(15,0),(15,4),(10,4),(10,12),(7,12),(7,24),(3,24)]),
 'thin-flange-eyelet':('Thin-flange eyelet study',[(3,0),(10,0),(10,1),(5,1),(5,10),(3,10)]),
 'tapered-roller-hub':('Tapered roller hub blank',[(4,0),(12,0),(18,18),(10,18),(10,24),(4,24)]),
 'recessed-flange-spacer':('Recessed flange spacer',[(4,0),(16,0),(16,5),(12,5),(12,2),(8,2),(8,20),(4,20)]),
 'shouldered-bore-plug':('Shouldered bore plug blank',[(0,0),(14,0),(14,4),(9,4),(9,20),(4,20),(4,8),(0,8)]),
 'triple-collar-shaft':('Triple-collar shaft blank',[(0,0),(5,0),(5,5),(10,5),(10,8),(5,8),(5,18),(10,18),(10,21),(5,21),(5,31),(10,31),(10,34),(5,34),(5,39),(0,39)]),
 'conical-recess-disc':('Conical recess disc blank',[(0,0),(20,0),(20,8),(16,8),(8,3),(0,3)]),
 'long-tapered-ferrule':('Long tapered ferrule',[(4,0),(6,0),(9,30),(7,30)]),
 'flanged-thin-shroud':('Flanged thin shroud study',[(10,0),(18,0),(18,2),(12,2),(8,30),(6.5,30)]),
 'rounded-guide-bush':('Rounded guide bush blank',[(4,0),(9,0),(11,2),(11,4),(9,6),(7,6),(7,22),(4,22)]),
 'counterbored-hub':('Counterbored hub blank',[(4,0),(12,0),(12,20),(7,20),(7,14),(4,14)]),
 'stepped-dust-ring':('Stepped dust ring study',[(6,0),(18,0),(18,1.5),(12,1.5),(12,6),(9,6),(9,1.5),(6,1.5)]),
 'recessed-reel':('Recessed reel blank',[(4,0),(20,0),(20,3),(9,3),(9,23),(20,23),(20,26),(12,26),(12,24),(4,24)]),
 'tapered-pivot-bush':('Tapered pivot bush blank',[(4,0),(9,0),(13,20),(4,20)]),
 'flared-support-foot':('Flared support foot blank',[(3,0),(22,0),(22,3),(10,12),(7,12),(7,18),(3,18)]),
 'thin-domed-cap':('Thin domed cap study',[(0,0),(14,0),(14,12),(12,17),(7,21),(0,23),(0,21.5),(6.5,19.5),(10.5,16),(12.5,11.5),(12.5,1.5),(0,1.5)]),
 'stepped-collet-blank':('Stepped collet blank without slots',[(3,0),(8,0),(8,6),(10,6),(6,30),(3,30)]),
 'deep-counterbore-hub':('Deep counterbore hub blank',[(4,0),(15,0),(15,28),(10,28),(10,8),(4,8)]),
 'double-shoulder-sleeve':('Double-shoulder sleeve',[(4,0),(8,0),(8,6),(12,6),(12,10),(9,10),(9,22),(14,22),(14,26),(4,26)]),
 'thin-rimmed-cone':('Thin rimmed cone study',[(12,0),(20,0),(20,1.5),(14,1.5),(6,26),(4.5,26)]),
 'recessed-thrust-collar':('Recessed thrust collar blank',[(6,0),(18,0),(18,6),(14,6),(14,3),(10,3),(10,12),(6,12)]),
 'tapered-drum-hub':('Tapered drum hub blank',[(5,0),(24,0),(24,4),(14,10),(10,28),(5,28)]),
 'rounded-eyelet-ring':('Rounded eyelet ring study',[(3,0),(7,0),(10,2),(11,5),(10,8),(7,10),(3,10),(2,8),(2,2)]),
 'flanged-step-roller':('Flanged step roller blank',[(4,0),(20,0),(20,3),(13,3),(13,12),(10,12),(10,22),(20,22),(20,25),(4,25)]),
 'thin-reducer-cap':('Thin reducer cap study',[(0,0),(16,0),(16,6),(10,18),(8,18),(14,5),(14,2),(0,2)]),
 'long-neck-boss':('Long-neck boss blank',[(3,0),(17,0),(17,4),(7,4),(7,35),(3,35)]),
 'annular-groove-hub':('Annular groove hub blank',[(5,0),(15,0),(15,12),(13,12),(13,8),(10,8),(10,12),(8,12),(8,20),(5,20)]),
 'stepped-ferrule-eyelet':('Stepped ferrule eyelet study',[(3,0),(9,0),(9,2),(5,2),(5,14),(7,16),(7,18),(3,18)]),
 'conical-thrust-ring':('Conical thrust ring study',[(5,0),(17,0),(17,4),(10,10),(7,10),(5,8)]),
 'twin-recess-roller':('Twin-recess roller blank',[(4,4),(10,4),(10,0),(18,0),(18,24),(10,24),(10,20),(4,20)]),
 'thin-profiled-cover':('Thin profiled cover study',[(0,0),(13,0),(13,8),(16,12),(16,16),(14.5,16),(14.5,12.5),(11.5,8.5),(11.5,1.5),(0,1.5)]),
 'short-tapered-arbor':('Short tapered arbor blank',[(0,0),(12,0),(12,4),(7,4),(4,24),(0,24)]),
 'stepped-pulley-sleeve':('Stepped pulley sleeve',[(4,0),(10,0),(10,8),(14,8),(14,12),(8,12),(8,26),(4,26)]),
 'thin-hat-cover':('Thin hat cover study',[(0,0),(12,0),(12,18),(20,18),(20,20),(10,20),(10,2),(0,2)]),
 'recessed-bearing-ring':('Recessed bearing ring blank',[(6,0),(18,0),(18,8),(14,8),(14,5),(10,5),(10,12),(6,12)]),
 'rounded-shoulder-pin':('Rounded shoulder pin blank',[(0,0),(9,0),(11,2),(11,4),(9,6),(5,6),(5,26),(4,28),(0,28)]),
 'long-counterbore-bush':('Long counterbore bush',[(4,0),(10,0),(10,36),(7,36),(7,26),(4,26)]),
 'tapered-lip-ring':('Tapered lip ring study',[(5,0),(15,0),(15,3),(10,9),(9,9),(13,3),(5,3)]),
 'flanged-crowned-roller':('Flanged crowned roller blank',[(4,0),(19,0),(19,3),(12,3),(14,9),(15,15),(14,21),(12,27),(19,27),(19,30),(4,30)]),
 'hollow-stepped-arbor':('Hollow stepped arbor blank',[(3,0),(12,0),(12,6),(8,6),(8,24),(5,24),(5,40),(3,40)]),
 'thin-cable-funnel':('Thin cable funnel study',[(5,0),(7,0),(7,8),(18,24),(16.5,25),(5,9)]),
 'double-face-groove-ring':('Double-face groove ring',[(5,0),(9,0),(9,2),(12,2),(12,0),(17,0),(17,8),(12,8),(12,6),(9,6),(9,8),(5,8)]),
 'shouldered-reducer':('Shouldered reducer sleeve',[(4,0),(10,0),(10,4),(8,4),(8,14),(13,24),(11,24),(6,14),(4,14)]),
 'deep-lip-cap':('Deep lip cap study',[(0,0),(15,0),(15,22),(18,22),(18,25),(13,25),(13,2),(0,2)]),
 'twin-step-idler':('Twin-step idler blank',[(4,0),(10,0),(10,5),(14,5),(14,10),(18,10),(18,20),(14,20),(14,25),(10,25),(10,30),(4,30)]),
 'annular-mounting-boss':('Annular mounting boss blank',[(5,0),(20,0),(20,4),(11,4),(11,18),(8,18),(8,10),(5,10)]),
 'thin-conical-sleeve-flange':('Thin conical sleeve with flange',[(6,0),(15,0),(15,2),(8,2),(12,28),(10.5,28)]),
 'rounded-drum-blank':('Rounded drum blank',[(5,0),(16,0),(20,3),(22,7),(22,19),(20,23),(16,26),(5,26)]),
 'stepped-flange-roller':('Stepped flange roller blank',[(4,0),(21,0),(21,3),(14,3),(14,10),(11,10),(11,24),(21,24),(21,27),(4,27)]),
 'thin-shoulder-cap':('Thin shoulder cap study',[(0,0),(13,0),(13,10),(16,10),(16,19),(14.5,19),(14.5,11.5),(11.5,11.5),(11.5,1.5),(0,1.5)]),
 'long-flanged-eyelet':('Long flanged eyelet study',[(3,0),(11,0),(11,2),(5,2),(5,24),(3,24)]),
 'recessed-conical-hub':('Recessed conical hub blank',[(4,0),(18,0),(18,4),(11,22),(7,22),(7,15),(4,15)]),
 'rounded-thrust-collar':('Rounded thrust collar blank',[(5,0),(13,0),(16,2),(17,5),(16,8),(13,10),(9,10),(9,16),(5,16)]),
 'double-flare-sleeve':('Double-flare sleeve study',[(8,0),(10,0),(6,8),(6,22),(10,30),(8,30),(4,22),(4,8)]),
 'grooved-shoulder-pin':('Grooved shoulder pin blank',[(0,0),(10,0),(10,5),(6,5),(6,12),(4.5,12),(4.5,14),(6,14),(6,30),(0,30)]),
 'thin-annular-cover':('Thin annular cover study',[(5,0),(20,0),(20,10),(18.5,10),(18.5,1.5),(5,1.5)]),
 'tapered-bore-bush':('Tapered-bore bush blank',[(3,0),(10,0),(10,25),(7,25)]),
 'deep-recess-button':('Deep recess button blank',[(0,0),(14,0),(16,2),(16,12),(14,14),(8,14),(8,4),(0,4)]),
 'triple-step-hub':('Triple-step hub blank',[(4,0),(18,0),(18,6),(14,6),(14,14),(10,14),(10,24),(4,24)]),
 'rimmed-conical-wheel':('Rimmed conical wheel blank',[(4,0),(16,0),(16,3),(24,3),(24,8),(14,24),(4,24)]),
 'thin-necked-cover':('Thin necked cover study',[(0,0),(16,0),(16,12),(10,18),(10,25),(8.5,25),(8.5,17.5),(14.5,11.5),(14.5,1.5),(0,1.5)]),
 'counterbore-seat-ring':('Counterbore seat ring',[(4,0),(15,0),(15,12),(9,12),(9,7),(6,7),(6,3),(4,3)]),
 'hollow-flanged-arbor':('Hollow flanged arbor blank',[(3,0),(16,0),(16,4),(8,4),(6,35),(3,35)]),
 'recessed-double-collar':('Recessed double collar blank',[(5,0),(16,0),(16,4),(10,4),(10,18),(16,18),(16,22),(9,22),(9,16),(5,16)]),
}
for slug,(title,profile) in profiles.items():
    radius=max(p[0] for p in profile);height=max(p[1] for p in profile)
    dims=f'Max OD {radius*2:g} · height {height:g} mm · section dimensions in source'
    parts.append((slug,title,dims,revolve(profile),'// Section points: [radius, height], mm. Edit to change the profile.\nsection='+str([list(point) for point in profile])+';','rotate_extrude($fn=96) polygon(points=section);',radius*2,min(p[0] for p in profile)*2,height))
from industrial_parts import PARTS as INDUSTRIAL_PARTS, SOURCE_REFERENCES as INDUSTRIAL_SOURCES
from drone_parts import PARTS as DRONE_PARTS, SOURCE_REFERENCES as DRONE_SOURCES, generate_meshes as generate_drone_meshes
from routing_parts import PARTS as ROUTING_PARTS, SOURCE_REFERENCES as ROUTING_SOURCES, generate_meshes as generate_routing_meshes
from fixture_parts import PARTS as FIXTURE_PARTS, SOURCE_REFERENCES as FIXTURE_SOURCES, generate_meshes as generate_fixture_meshes
from sensor_setup_parts import PARTS as SENSOR_PARTS, SOURCE_REFERENCES as SENSOR_SOURCES, generate_meshes as generate_sensor_meshes
from gripper_parts import PARTS as GRIPPER_PARTS, SOURCE_REFERENCES as GRIPPER_SOURCES, generate_meshes as generate_gripper_meshes
generate_gripper_meshes()
if not selected:
    generate_sensor_meshes()
    generate_fixture_meshes()
    generate_routing_meshes()
    generate_drone_meshes()
INDUSTRIAL_PARTS = GRIPPER_PARTS + SENSOR_PARTS + FIXTURE_PARTS + ROUTING_PARTS + INDUSTRIAL_PARTS + DRONE_PARTS
INDUSTRIAL_SOURCES = dict(INDUSTRIAL_SOURCES, **DRONE_SOURCES, **ROUTING_SOURCES, **FIXTURE_SOURCES, **SENSOR_SOURCES, **GRIPPER_SOURCES)
industrial_by_slug={part['slug']:part for part in INDUSTRIAL_PARTS}
for part in INDUSTRIAL_PARTS:
    mesh_path=OUT/(part['slug']+'.stl')
    triangles=None
    if mesh_path.exists():
        data=mesh_path.read_bytes()
        count=struct.unpack_from('<I',data,80)[0]
        triangles=[]
        for i in range(count):
            values=struct.unpack_from('<12fH',data,84+i*50)
            a,b,c=tuple(values[3:6]),tuple(values[6:9]),tuple(values[9:12])
            u=[b[k]-a[k] for k in range(3)];v=[c[k]-a[k] for k in range(3)]
            cross=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
            if sum(t*t for t in cross)>1e-18: triangles.append((a,b,c))
    parts.append((part['slug'],part['title'],part['dims'],triangles,part['params']+'\n$fn=64;',part['code'],0,0,0))
parts.sort(key=lambda part: 0 if part[0] in industrial_by_slug else 1)
cards=[]
for slug,title,dims,faces,params,model,od,inside,height in parts:
    mesh_path=OUT/(slug+'.stl')
    write_model=not selected or slug in selected
    if write_model and faces is not None and slug not in industrial_by_slug:
        stl(mesh_path,faces)
    if write_model: (OUT/(slug+'.scad')).write_text('// Original MechIntel educational model. CC0-1.0. Units: mm.\n// Not a standardized or load-rated component.\n$fn=96;\n'+params+'\n'+model+'\n',encoding='utf-8')
    if slug in industrial_by_slug and faces and mesh_path.exists():
        drawing=mesh_preview(faces)
    elif slug in industrial_by_slug:
        drawing={
          'industrial-conveyor-photoeye-mount':'<path d="M35 145H245V164H35Z M100 145V38H120V145Z M78 143L101 111V143Z M119 145L152 111V145Z M120 55H170V72H120Z" fill="#a3ecd5"/><circle cx="160" cy="63" r="9" fill="#0b161b" stroke="#a3ecd5" stroke-width="4"/><path d="M55 152H78 M200 152H224 M106 62V85 M106 104V126" stroke="#0b161b" stroke-width="5" stroke-linecap="round"/>',
          'industrial-conveyor-takeup-slide-carriage':'<path d="M55 58H245V144H55Z" fill="#76b9a5"/><path d="M72 137H91V158H72ZM209 137H228V158H209Z" fill="#a3ecd5"/><circle cx="150" cy="101" r="29" fill="#0b161b" stroke="#a3ecd5" stroke-width="7"/><circle cx="150" cy="101" r="13" fill="#a3ecd5"/><path d="M56 101H103 M197 101H244" stroke="#a3ecd5" stroke-width="6"/><path d="M59 76V126 M241 76V126" stroke="#0b161b" stroke-width="5"/>',
          'industrial-pivot-idler-tensioner-bracket':'<path d="M55 145V52H78V129H222V52H245V145Z" fill="#76b9a5"/><circle cx="66" cy="119" r="9" fill="#0b161b" stroke="#a3ecd5" stroke-width="4"/><circle cx="234" cy="119" r="9" fill="#0b161b" stroke="#a3ecd5" stroke-width="4"/><path d="M79 121L180 65L195 84L93 139Z" fill="#a3ecd5"/><circle cx="88" cy="132" r="10" fill="#0b161b" stroke="#a3ecd5" stroke-width="4"/><circle cx="187" cy="74" r="12" fill="#0b161b" stroke="#a3ecd5" stroke-width="4"/><path d="M71 151H229" stroke="#a3ecd5" stroke-width="8"/>',
          'industrial-conveyor-scraper-blade-holder':'<path d="M48 62H252V84H48Z M70 82H91V134H70ZM209 82H230V134H209Z" fill="#76b9a5"/><path d="M108 82H192V104H108Z" fill="#a3ecd5"/><path d="M130 104H170V153H130Z" fill="#a3ecd5"/><path d="M60 150H240" stroke="#a3ecd5" stroke-width="8"/><circle cx="82" cy="150" r="7" fill="#0b161b"/><circle cx="218" cy="150" r="7" fill="#0b161b"/>',
          'industrial-cable-tray-cantilever-shelf-support':'<path d="M58 33H82V157H58Z M82 122H239V148H82Z" fill="#76b9a5"/><path d="M82 122L143 61V122Z M82 148L143 148L82 172Z" fill="#a3ecd5"/><path d="M61 53H79 M61 77H79 M61 111H79 M61 136H79" stroke="#0b161b" stroke-width="6" stroke-linecap="round"/><path d="M226 119V149" stroke="#0b161b" stroke-width="5"/>',
          'industrial-cable-tray-hold-down-clamp':'<path d="M72 128V70H90V115H210V70H228V128Z" fill="#76b9a5"/><path d="M62 127H102V144H62Z M198 127H238V144H198Z" fill="#a3ecd5"/><path d="M71 133H93 M207 133H229" stroke="#0b161b" stroke-width="5" stroke-linecap="round"/>',
          'industrial-wire-basket-splice-plate':'<rect x="45" y="70" width="210" height="66" rx="9" fill="#76b9a5"/><rect x="65" y="95" width="42" height="16" rx="8" fill="#0b161b" stroke="#a3ecd5" stroke-width="3"/><rect x="129" y="95" width="42" height="16" rx="8" fill="#0b161b" stroke="#a3ecd5" stroke-width="3"/><rect x="193" y="95" width="42" height="16" rx="8" fill="#0b161b" stroke="#a3ecd5" stroke-width="3"/>',
          'industrial-cable-tray-trapeze-saddle':'<path d="M65 60H88V142H65Z M212 60H235V142H212Z M88 122H212V145H88Z" fill="#76b9a5"/><path d="M88 120L130 77V120Z M170 120L212 77V120Z" fill="#a3ecd5"/><circle cx="130" cy="133" r="8" fill="#0b161b" stroke="#a3ecd5" stroke-width="3"/><circle cx="170" cy="133" r="8" fill="#0b161b" stroke="#a3ecd5" stroke-width="3"/>',
          'industrial-adjustable-leveling-foot':'<ellipse cx="150" cy="157" rx="69" ry="18" fill="#76b9a5"/><path d="M92 145Q150 119 208 145V158Q150 177 92 158Z" fill="#a3ecd5"/><rect x="140" y="55" width="20" height="81" rx="4" fill="#76b9a5"/><path d="M128 74H172V94H128Z M128 103H172V123H128Z" fill="#a3ecd5"/><path d="M126 70L174 66 M126 80L174 76 M126 90L174 86 M126 100L174 96 M126 110L174 106 M126 120L174 116" stroke="#0b161b" stroke-width="3"/>',
          'industrial-anti-vibration-mount-layout':'<ellipse cx="150" cy="158" rx="68" ry="16" fill="#76b9a5"/><path d="M91 148V126Q150 112 209 126V148Q150 164 91 148Z" fill="#a3ecd5"/><path d="M104 123V84Q150 71 196 84V123Q150 137 104 123Z" fill="#426f65"/><ellipse cx="150" cy="84" rx="46" ry="13" fill="#a3ecd5"/><rect x="117" y="61" width="66" height="12" rx="3" fill="#76b9a5"/><path d="M150 61V42" stroke="#a3ecd5" stroke-width="8"/><circle cx="104" cy="151" r="6" fill="#0b161b"/><circle cx="196" cy="151" r="6" fill="#0b161b"/>',
          'industrial-leveling-foot-anchor-plate':'<rect x="55" y="65" width="190" height="104" rx="10" fill="#76b9a5"/><circle cx="150" cy="117" r="31" fill="#0b161b" stroke="#a3ecd5" stroke-width="4"/><rect x="72" y="79" width="38" height="15" rx="7" fill="#0b161b" stroke="#a3ecd5" stroke-width="3"/><rect x="190" y="79" width="38" height="15" rx="7" fill="#0b161b" stroke="#a3ecd5" stroke-width="3"/><rect x="72" y="141" width="38" height="15" rx="7" fill="#0b161b" stroke="#a3ecd5" stroke-width="3"/><rect x="190" y="141" width="38" height="15" rx="7" fill="#0b161b" stroke="#a3ecd5" stroke-width="3"/>',
          'industrial-machine-isolator-retainer-cup':'<path d="M82 76H218V145Q150 169 82 145Z" fill="#76b9a5"/><path d="M106 78V125Q150 143 194 125V78Z" fill="#0b161b"/><circle cx="150" cy="100" r="17" fill="#a3ecd5"/><circle cx="150" cy="100" r="7" fill="#0b161b"/><circle cx="150" cy="154" r="7" fill="#0b161b" stroke="#a3ecd5" stroke-width="3"/><circle cx="97" cy="100" r="6" fill="#0b161b" stroke="#a3ecd5" stroke-width="3"/><circle cx="203" cy="100" r="6" fill="#0b161b" stroke="#a3ecd5" stroke-width="3"/>'
        }[slug]
    elif slug in profiles:
        drawing=mesh_preview(revolve(profiles[slug][1],24))
    elif model.startswith('cube'):
        drawing='<path d="M65 65L190 45L245 90L120 115Z" fill="#a3ecd5"/><path d="M65 65V85L120 135V115Z" fill="#548e80"/><path d="M120 115V135L245 110V90Z" fill="#76b9a5"/>'
    elif slug=='hexagonal-blank':
        drawing='<polygon points="145,90 117.5,137.63 62.5,137.63 35,90 62.5,42.37 117.5,42.37" fill="#a3ecd5"/><rect x="180" y="70" width="65" height="75" fill="#76b9a5"/><text x="90" y="170">TOP</text><text x="210" y="170">SIDE</text>'
    else:
        # Orthographic top and side views derived from model dimensions.
        scale=55/(od/2); outer=55; inner=inside/2*scale
        drawing=f'<circle cx="90" cy="90" r="{outer}" fill="#a3ecd5"/><circle cx="90" cy="90" r="{inner}" fill="#0b161b"/><rect x="180" y="{145-min(100,height*2)}" width="65" height="{min(100,height*2)}" fill="#76b9a5"/><text x="90" y="170">TOP</text><text x="210" y="170">SIDE</text>'
    svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 190"><rect width="300" height="190" rx="15" fill="#0b161b"/><g stroke="#466459" stroke-width="1">'+drawing+'</g><style>text{font:10px sans-serif;fill:#bad4c8;text-anchor:middle;stroke:none}</style></svg>'
    if write_model: (OUT/(slug+'.svg')).write_text(svg,encoding='utf-8')
    card=f'<article class="card" id="{slug}" data-part="{title.lower()}"><img loading="lazy" src="../assets/cad/{slug}.svg" alt="{title}: illustrative geometry preview" width="300" height="190"><h2>{title}</h2><p>{dims}</p><small>Original educational geometry · no threads, fit tolerances or material specification</small><div class="actions"><a class="cta" download href="../assets/cad/{slug}.stl">Download STL</a><a class="cta secondary" download href="../assets/cad/{slug}.scad">OpenSCAD source</a></div><p><a href="cad-{slug}.html">Dimensions &amp; modeling notes →</a></p></article>'
    if not mesh_path.exists():
        card=card.replace(f'<a class="cta" download href="../assets/cad/{slug}.stl">Download STL</a>','')
        card=card.replace('Original educational geometry · no threads, fit tolerances or material specification','Original educational geometry · OpenSCAD source only; STL mesh not included')
    cards.append(card)

(OUT/'README.txt').write_text('MechIntel original educational CAD library\nOriginal educational geometry, released under CC0 1.0 Universal.\nhttps://creativecommons.org/publicdomain/zero/1.0/\n\nAll dimensions are millimetres. STL does not encode units: select mm when importing.\nSTL is a faceted mesh, not editable STEP or a native feature tree.\nOpen the .scad sources in OpenSCAD to change dimensions and render an STL.\nSome recently added industrial studies are source-only and have no STL export in this build.\nThe models have no tolerances, threads, fits, material specifications, or load ratings.\nThey are not representations of standardized catalog hardware. Check dimensions and suitability before fabrication.\nSVG previews are illustrative and are not dimensioned manufacturing drawings.\n',encoding='utf-8')
with zipfile.ZipFile(OUT/'mechintel-cad-library.zip','w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(OUT.iterdir()):
        if p.suffix in ('.stl','.scad','.svg','.txt'): z.write(p,p.name)

base=(ROOT/'engineering-careers/mechanical-engineering-resume-checker.html').read_text(encoding='utf-8')
css=base.split('<style>')[1].split('</style>')[0]
url='https://chamanprakashkanth.github.io/Mechanical-Engineering-Market-Position-Dashboard/engineering-careers/cad-library.html'
site='https://chamanprakashkanth.github.io/Mechanical-Engineering-Market-Position-Dashboard/'
social_image=site+'assets/mechintel-social-cover.png'
html='''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Free Mechanical CAD Library: STEP, STL & OpenSCAD | MechIntel</title><meta name="description" content="Download free mechanical CAD models and editable OpenSCAD sources for industrial brackets, fixtures and machine parts. Browse dimensions and export formats."><meta name="robots" content="index,follow,max-image-preview:large"><link rel="canonical" href="'''+url+'''"><meta name="theme-color" content="#0b1216"><style>'''+css+''' .card img{width:100%;height:190px;object-fit:contain}input{background:#132127;color:#edf5f1;border:1px solid #49685d;border-radius:10px;padding:14px;font:inherit;width:100%;max-width:480px}.grid .card{margin-top:0}#parts{margin-top:25px}</style></head><body><header><a class="brand" href="../">MechIntel.ai</a><nav aria-label="Main"><a href="../#resume-builder">Resume Builder</a><a href="shaft-spacer-generator.html">CAD Generator</a><a href="mechanical-engineering-portfolio-planner.html">Project Planner</a><a href="./">Career Guides</a></nav></header><main><p class="eyebrow">Original engineering geometry · editable source</p><h1>Mechanical CAD Library</h1><p class="intro">Explore original, dimensioned mechanical CAD studies. Download available STL meshes or edit the parametric OpenSCAD source. New robot-gripper bench studies include a stepped finger, a matching contact pad and a storage rack, with mesh previews and editable dimensions.</p><div class="pills"><span>Free · CC0</span><span>Millimetres</span><span>No signup, tokens or GPU</span></div><div class="actions"><a class="cta" download href="../assets/cad/mechintel-cad-library.zip">Download CAD library (.zip)</a><a class="cta secondary" href="#quick-step-downloads">Browse free STEP downloads</a><a href="../assets/cad/README.txt">Read file notes</a></div><section class="card"><h2>What is included?</h2><p>Each part includes an editable .scad source. Most also include an STL mesh; four new industrial studies are source-only in this build and can be rendered in OpenSCAD to export STL. STL is faceted and does not encode units: select <strong>millimetres</strong> when importing. The simulation collection below includes STEP downloads.</p><p>These are simplified educational models, not standardized catalog hardware. No tolerances, material properties, threads, fits or load ratings are specified. Confirm suitability before fabrication.</p></section><p><label for="search">Find a part</label></p><input id="search" type="search" placeholder="Bearing, conveyor, bracket, sensor, spacer…"><p id="count" role="status">CAD models</p><div id="parts" class="grid">'''+''.join(cards)+'''</div><section class="card"><h2>How do I change the dimensions?</h2><ol><li>Download a part’s OpenSCAD source.</li><li>Open it in OpenSCAD and edit the named dimensions at the top. Keep dimensions positive; for hollow parts, keep the inside diameter smaller than the outside diameter.</li><li>Render the model and export a new mesh. Check dimensions in your CAD or slicing application.</li></ol><h2>Can I use these models commercially?</h2><p>MechIntel releases these original geometries under <a href="https://creativecommons.org/publicdomain/zero/1.0/">CC0 1.0 Universal</a>. Attribution is appreciated but not required. There is no warranty or certification. File dimensions, not preview scaling, define the geometry.</p><p>Created October 15, 2026. Application references and model limitations are included on each new industrial study page. <a href="mechanical-engineering-portfolio-planner.html">Turn a part study into a portfolio project →</a></p></section></main><footer><p>MechIntel · Original educational CAD geometry</p></footer><script>const search=document.getElementById('search');search.addEventListener('input',()=>{let visible=0;document.querySelectorAll('[data-part]').forEach(card=>{card.hidden=!card.dataset.part.includes(search.value.trim().toLowerCase());if(!card.hidden)visible++;});document.getElementById('count').textContent=visible+' CAD models'+(visible?'':' — try conveyor, sensor, bracket, spacer, or shaft');});</script></body></html>'''
mesh_count=sum(1 for part in parts if (OUT/(part[0]+'.stl')).exists())
source_only_count=len(parts)-mesh_count
html=html.replace('four new industrial studies',str(source_only_count)+' new industrial studies')
html=html.replace('<p class="eyebrow">Original engineering geometry', '<section class="card"><h2>New: drone parts for 3D printing</h2><p>Six original GPS and receiver trays, capacitor and antenna cable guides, an arm wire cover and a strap routing bridge. Every part includes STL, editable source, dimensions and print orientation.</p><a class="cta" href="drone-cad-library.html">Browse drone STL files →</a></section><p class="eyebrow">Original engineering geometry',1)
html=html.replace('Circular sweeps use 96 segments; the rounded ring section uses 24 points.','Circular profile sweeps use 96 segments; the rounded ring section uses 24 points. Industrial boolean models use 64 segments for round features.')
html=html.replace('<p><label for="search">','<section class="card"><p class="eyebrow">NEW · INDUSTRIAL DESIGN STUDIES</p><h2>Brackets, housings, couplings and manifolds</h2><p>The first 8 models include subtractive features: mounting holes, counterbores, relief slots, intersecting passages, and reinforcing ribs. They are original educational designs, not supplier replacements. Hole fits, thread forms, load ratings, sealing and pressure performance are not specified.</p><p>Search “industrial” to show only these parts. Open each dimension page for hole coordinates and feature notes.</p></section><p><label for="search">')
for slug in industrial_by_slug:
    title=industrial_by_slug[slug]['title'].lower()
    html=html.replace('data-part="'+title+'"','data-part="industrial '+title+'"')
html=html.replace('The first 8 models','The first '+str(len(INDUSTRIAL_PARTS))+' models')
html=html.replace('<p><label for="search">','<section class="card"><p class="eyebrow">CAD · FEA · CFD</p><h2>Simulation geometry in STEP</h2><p>Download a serpentine cold plate with its matching coolant volume, a contraction-expansion flow domain, and a double-ear clevis bracket. Each model includes STEP and STL.</p><a class="cta" href="simulation-cad-library.html">Browse simulation geometry →</a></section><p><label for="search">',1)
STANDARD_PARTS_STEP = """<section class="card" id="standard-parts-step"><p class="eyebrow">STANDARD PARTS · STEP</p><h2>Free Standard Parts STEP Downloads</h2>
<h3>M8 × 25 Bolted-Joint Starter Assembly</h3>
<p><strong>Will an M8 × 25 screw fit two 6 mm plates, one washer and a nut?</strong> In this simplified example, yes: the assembly uses 12.0 mm of plate grip, a 1.6 mm washer and a 6.5 mm nut, leaving 25 − (12 + 1.6 + 6.5) = <strong>4.9 mm</strong> beyond the nut. Measure screw length from the underside of this hex head, not from the top.</p>
<img src="../assets/cad/standard-parts/m8-joint.svg" width="500" height="280" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Section of an M8 joint with two 6 mm plates, washer and nut, showing 4.9 mm of screw protrusion.">
<p><a class="cta" download href="../assets/cad/standard-parts/m8-joint.step">Download M8 assembly STEP</a> <a download href="../assets/cad/standard-parts/m8-screw.step">Screw STEP</a> · <a download href="../assets/cad/standard-parts/m8-nut.step">Nut STEP</a> · <a download href="../assets/cad/standard-parts/m8-washer.step">Washer STEP</a> · <a download href="../assets/cad/standard-parts/m8-joint.py">Editable Python source</a></p>
<p>All dimensions are in millimetres. The assembly keeps the five solids separate; the individual files use the same origin and placement so they line up when imported together. The screw uses a smooth Ø8 mm envelope and the nut has a Ø8.1 mm clearance bore solely for this model. No helical threads, fitting tolerances, head chamfers or fillets are modeled. This is for CAD layout and metrology practice, not a procurement drawing, proof of thread engagement, or a load rating.</p>
<p>For real hardware, check the current <a href="https://www.iso.org/standard/72585.html">hex-head screw specification</a>, <a href="https://www.iso.org/standard/75016.html">hex-nut specification</a> and <a href="https://www.bossard.com/in-en/eshop/washers-flat-without-chamfer/flat-washers-without-chamfer-for-screws-up-to-property-class-10-9/p/20368/">supplier washer dimensions</a>. For more worked geometry, browse the <a href="simulation-cad-library.html">simulation and metrology STEP library</a>.</p>
<h3 id="locating-pin-fixture">Round and Diamond Locating Pin Fixture</h3>
<p><strong>Why pair a round pin with a diamond pin?</strong> The primary round pin locates the coupon in both in-plane directions. The second pin still limits rotation but is relieved along the line between the pins, where hole-spacing variation would make two round pins bind. This example uses a simplified diamond-style profile, machined virtually as two flats on a round pin.</p>
<img src="../assets/cad/standard-parts/locating-pin-fixture.svg" width="620" height="250" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Two fixture layouts: a second round pin overlaps the coupon, but a diamond-style pin relieved along the pitch axis clears it.">
<p><a class="cta" download href="../assets/cad/standard-parts/locating-pin-fixture.step">Download both fixture setups (STEP)</a> · <a download href="../assets/cad/standard-parts/locating-pin-fixture.py">Editable Python source</a></p>
<p><strong>Worked fit:</strong> Pin spacing is 40.00 mm and hole spacing is 40.35 mm. A Ø10.00 mm round pin in a Ø10.20 mm hole allows 0.10 mm radial offset. Two holes can absorb at most 0.20 mm combined, so even shifting the coupon cannot seat both round pins at 0.35 mm mismatch. With the primary hole centered, the relieved second pin clears by about 0.018 mm at its closest point. Its 2.00 mm web lies along the pitch axis and retains the nominal 10.00 mm span across it.</p>
<p>The STEP contains two side-by-side comparisons and six separate solids, in millimetres. In the two-round-pin comparison, the second pin intentionally intersects the coupon to show the failed fit; in the relieved comparison, no solid overlap was found. This is an ideal, rigid geometry demo; it omits tolerances, chamfers, clamp forces, seating depth design and safety factors. It is not a manufacturing drawing. See <a href="https://www.carrlane.com/product/locating-pins/fixture-keys/fixture-locating-pins">Carr Lane’s fixture-pin application notes</a> for commercial context.</p><h3 id="machine-foot-shim-stack">Machine-Foot Shim Stack</h3>
<p><strong>Do 0.20 mm and 0.10 mm shims fill a 0.40 mm parallel gap?</strong> No. Their combined thickness is 0.30 mm, so the rigid model leaves a <strong>0.10 mm residual gap</strong>. Measure from the top of the stack to the underside of the foot after opening the STEP assembly.</p>
<img src="../assets/cad/standard-parts/machine-foot-shim-stack.svg" width="620" height="230" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Machine-foot cross-section: a 0.30 mm shim stack leaves 0.10 mm of a 0.40 mm gap open.">
<p><a class="cta" download href="../assets/cad/standard-parts/machine-foot-shim-stack.step">Download machine-foot assembly STEP</a> · <a download href="../assets/cad/standard-parts/machine-foot-shim-stack.py">Editable Python source</a></p>
<p>The STEP contains four separate solids in millimetres: a rigid base and foot, and two 30 × 30 mm shims with 10 × 20 mm side slots. This is a parallel-gap measurement exercise, not a real alignment procedure. It excludes bolts, angular soft foot, flatness errors, compressibility, clamp load and operating temperature. For real machinery see the <a href="https://cdn.skfmediahub.skf.com/api/public/0901d1968013be94/pdf_preview_medium/SKF_Maintenance_handbook__-_10001_1_EN_pdf_preview_medium.pdf#page=167">SKF bearing maintenance handbook</a>.</p>
<h3 id="shaft-retaining-ring">Shaft Retaining Ring and Spacer STEP Assembly</h3>
<p><strong>How much axial play can a spacer have between a shaft shoulder and a retaining ring?</strong> In this rigid example, the spacer can move <strong>1.00 mm</strong>. The saved STEP shows 0.50 mm between the spacer and ring. The ring can slide another 0.50 mm before it reaches the far wall of its groove.</p>
<img src="../assets/cad/standard-parts/shaft-retaining-ring.svg" width="620" height="280" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Shaft section with the spacer at the shoulder, 0.50 mm to the ring, and another 0.50 mm between the ring and the far groove wall.">
<p><a class="cta" download href="../assets/cad/standard-parts/shaft-retaining-ring.step">Download shaft and retaining ring assembly (STEP)</a> · <a download href="../assets/cad/standard-parts/shaft-retaining-ring.py">Editable Python source</a></p>
<p><strong>Worked check:</strong> Measure from the shaft shoulder to the far groove wall (22.00 mm), then subtract the spacer length (19.50 mm) and ring thickness (1.50 mm). The STEP contains three separate solids in millimetres: a shaft with a Ø20 mm journal and Ø18 mm groove root, a spacer, and a simplified split ring. The groove is 2.00 mm wide. The dimensions are illustrative; the ring has no plier holes and is not a supplier model or a load rating. The exercise excludes elastic installation, tolerances, wear and axial loads.</p>
<p>See <a href="https://www.skf.com/binaries/pub12/Images/0901d19680154a05-06116_1-EN_tcm_12-122020.pdf#page=78">SKF’s bearing arrangement guide</a> for examples of axial location. For a different stack-up, try the <a href="bearing-spacer-clearance-calculator.html">bearing spacer clearance calculator</a>.</p>
<h3 id="fixed-floating-bearing">Fixed and Floating Bearing Arrangement STEP Assembly</h3>
<p><strong>Why does one bearing support float?</strong> It still supports the shaft radially but lets it grow axially without forcing both supports to locate it. In this example, <strong>0.1152 mm</strong> of shaft growth uses part of the <strong>0.50 mm</strong> one-way travel, leaving <strong>0.3848 mm</strong>.</p>
<img src="../assets/cad/standard-parts/fixed-floating-bearing.svg" width="640" height="260" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Schematic shaft section with a captured sleeve on the left and axial space around the floating sleeve on the right.">
<p><a class="cta" download href="../assets/cad/standard-parts/fixed-floating-bearing.step">Download fixed and floating bearing assembly (STEP)</a> · <a download href="../assets/cad/standard-parts/fixed-floating-bearing.py">Editable Python source</a></p>
<p><strong>Worked check:</strong> Treat the housing span as constant and model uniform shaft heating. For a support spacing of 120 mm, a rise of 80 K and an illustrative steel expansion coefficient of 12 × 10<sup>−6</sup>/K, ΔL = αLΔT = 0.1152 mm. The centered 12 mm sleeve sits in a 13 mm pocket, so only (13 − 12)/2 = 0.50 mm is available in the direction of growth. Subtract the growth from that travel, not from the total width difference.</p>
<p>The STEP contains five solids in millimetres: a Ø20 mm shaft, two proxy sleeves and two schematic housings with axial stops. This is a geometry exercise, not a manufacturable housing or a bearing selection model. It excludes rolling elements, real fits, tolerances, housing growth, friction and load ratings. See <a href="https://www.skf.com/group/products/mounted-bearings/roller-bearing-units/pillow-block-units/locating-nonlocating">SKF’s locating/non-locating support guide</a> and the <a href="bearing-spacer-clearance-calculator.html">bearing spacer clearance calculator</a> for a different axial stack-up.</p>
<h3 id="keyed-shaft-hub">Keyed Shaft and Hub STEP Assembly</h3>
<p><strong>Why can a parallel key have clearance above it while still transmitting rotation?</strong> The key flanks locate the shaft and hub circumferentially; a top gap is a separate radial dimension. In this intentionally loose educational example, the 6 × 6 mm key has <strong>0.30 mm</strong> nominal top clearance and <strong>0.10 mm</strong> nominal clearance at each side when centered.</p>
<img src="../assets/cad/standard-parts/keyed-shaft-hub.svg" width="640" height="300" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Keyed shaft and hub cross section with a 6 by 6 mm key, 0.30 mm gap above the key, and 0.10 mm at each side.">
<p><a class="cta" download href="../assets/cad/standard-parts/keyed-shaft-hub.step">Download keyed shaft and hub assembly (STEP)</a> · <a download href="../assets/cad/standard-parts/keyed-shaft-hub.py">Editable Python source</a></p>
<p><strong>Worked check:</strong> The shaft slot floor is 6.50 mm from the axis and the hub slot roof is 12.80 mm from the axis, measured along the same radial direction. Subtract the floor and key height from the roof: 12.80 − 6.50 − 6.00 = 0.30 mm. The centered key is 6.00 mm wide in each 6.20 mm wide slot, so the nominal clearance on each side is (6.20 − 6.00)/2 = 0.10 mm. That is not the rotational backlash of the entire joint.</p>
<p>The STEP contains three separate solids in millimetres: a Ø20 × 60 mm shaft, a Ø44 × 30 mm hub with Ø20.10 mm bore and a 6 × 6 × 24 mm rectangular key. It is a geometric demonstration for a civilian machine-layout exercise, not a standardized key fit, supplier part or load rating. It omits fillets, stress concentration, contact mechanics, tolerances and axial retention. See <a href="https://uk.misumi-ec.com/en/techblog/product-info/parallel-keys-and-tapered-keys-standards-and-norms/">MISUMI’s overview of parallel and tapered keys</a>; use the <a href="mechanical-tolerance-stack-calculator.html">mechanical tolerance stack calculator</a> to explore a different dimensional chain.</p>
<h3 id="two-piece-shaft-collar">Two-Piece Shaft Collar STEP Assembly</h3>
<p><strong>Can a two-piece shaft collar be fitted without sliding it over the end of a shaft?</strong> Yes: the two separable halves can approach from opposite radial directions once the fasteners are removed. This example demonstrates that installation geometry for a Ø20 mm shaft, not the holding force of a real clamp.</p>
<img src="../assets/cad/standard-parts/two-piece-shaft-collar.svg" width="640" height="320" loading="lazy" style="display:block;max-width:100%;height:auto" alt="End view of two collar halves around a 20 mm shaft, with a 1 mm split, and a second view showing radial removal in opposite directions.">
<p><a class="cta" download href="../assets/cad/standard-parts/two-piece-shaft-collar.step">Download two-piece shaft collar assembly (STEP)</a> · <a download href="../assets/cad/standard-parts/two-piece-shaft-collar.py">Editable Python source</a></p>
<p><strong>Worked check:</strong> The free bore is Ø20.20 mm and the shaft is Ø20.00 mm, giving (20.20 − 20.00)/2 = <strong>0.10 mm</strong> nominal radial clearance. The split faces are at −0.50 and +0.50 mm from the center plane, leaving a 1.00 mm gap. Neither number specifies clamp deformation or torque.</p>
<p>The STEP contains three separate solids in millimetres: a 60 mm shaft and two Ø44 × 12 mm collar halves with Ø5.50 mm smooth bolt-hole envelopes at ±15 mm from the shaft axis. The halves can be separated radially in the rigid model; disassembly does not require removing the shaft. Fasteners, threaded holes, preload, elasticity, fits, fillets and load ratings are deliberately omitted. See <a href="https://www.ruland.com/technical-article-what-are-shaft-collars">Ruland's shaft collar overview</a> for real hardware applications. Compare the <a href="#shaft-retaining-ring">retaining ring assembly</a> for a different approach to axial location.</p>
<h3 id="piloted-flange-pair">Piloted Flange Pair STEP Assembly</h3>
<p><strong>Can the flange faces meet while a locating pilot has clearance at its end?</strong> Yes. A raised pilot enters a slightly larger recess to constrain lateral offset. In this rigid machine-layout example the centered flanges have <strong>0.10 mm</strong> nominal radial clearance and <strong>0.50 mm</strong> clearance between the pilot end and pocket bottom; the two flat faces meet.</p>
<img src="../assets/cad/standard-parts/piloted-flange-pair.svg" width="640" height="280" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Axial section of two piloted flanges with 0.10 mm radial clearance, 0.50 mm pocket-bottom gap and meeting flange faces.">
<p><a class="cta" download href="../assets/cad/standard-parts/piloted-flange-pair.step">Download piloted flange pair assembly (STEP)</a> · <a download href="../assets/cad/standard-parts/piloted-flange-pair.py">Editable Python source</a></p>
<p><strong>Worked check:</strong> The male pilot outside diameter is 20.00 mm, the female recess diameter 20.20 mm, and radial clearance is (20.20 − 20.00)/2 = 0.10 mm. Pocket depth is 3.50 mm and pilot height is 3.00 mm, so the end gap is 3.50 − 3.00 = 0.50 mm. The re-imported STEP shows no intersection with a 0.09 mm lateral offset, but overlap at 0.11 mm. This is a rigid nominal geometry check, not an installation tolerance.</p>
<p>The two separate solids represent Ø60 × 8 mm flange plates, Ø12 through-bores and four Ø6.60 mm plain hole envelopes on a Ø40 mm bolt circle. No fasteners, gaskets, threads, fillets, pressure, torque, wear or load capacity are modeled. This is not a supplier or pressure-rated flange. See <a href="https://es.misumi-ec.com/en/techblog/product-info/rigid-couplings/">MISUMI’s rigid coupling overview</a> for real shaft-alignment context and the <a href="mechanical-tolerance-stack-calculator.html">mechanical tolerance stack calculator</a> for dimensional chains.</p>
<h3 id="slotted-mount-travel">Slotted Mounting Plate and Pin STEP Assembly</h3>
<p><strong>Does a 28.60 mm long slot give an 8 mm shank 28.60 mm of adjustment?</strong> No. Along the centerline, nominal rigid center travel is the overall slot length minus the shank diameter: 28.60 − 8.00 = <strong>20.60 mm</strong>. The centered pin can move 10.30 mm in either axial direction. The separate transverse center allowance at the middle is (8.60 − 8.00)/2 = <strong>0.30 mm</strong> on either side.</p>
<img src="../assets/cad/standard-parts/slotted-mount-travel.svg" width="640" height="320" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Top view of a 28.60 by 8.60 mm obround slot with an 8 mm shank, showing 20.60 mm centered axial travel and ±0.30 mm transverse allowance.">
<p><a class="cta" download href="../assets/cad/standard-parts/slotted-mount-travel.step">Download slotted mounting assembly (STEP)</a> · <a download href="../assets/cad/standard-parts/slotted-mount-travel.py">Editable Python source</a></p>
<p><strong>Worked check:</strong> The straight center-to-center slot length is 20.00 mm and the semicircular ends have radius 4.30 mm; overall length is 20 + 2(4.30) = 28.60 mm. The STEP re-import finds no interference at ±10.29 mm along the slot centerline and overlap at ±10.31 mm. At the middle, ±0.29 mm transverse offset clears; ±0.31 mm overlaps. These independent limits are not simultaneously available at the rounded ends.</p>
<p>The model contains three independent solids in millimetres: a 60 × 30 × 6 plate, a smooth Ø8 headed pin envelope and a Ø16 washer with Ø8.20 bore. It illustrates adjustment clearance for a civilian machine mounting layout, not a standardized fit, manufacturing drawing or load-rated clamp. Threads, tolerances, preload, surface friction, edge strength and actual holding force are omitted. See <a href="https://vn.misumi-ec.com/asia/incadlibrary/detail/000151.html">MISUMI’s fine-position adjustment fixture example</a> for a real industrial context. Try the <a href="mechanical-tolerance-stack-calculator.html">mechanical tolerance stack calculator</a> for a different dimensional chain.</p>
<h3 id="flanged-bushing-clearance">Flanged Bushing, Housing and Shaft STEP Assembly</h3>
<p><strong>Can two radial clearances add to a larger shaft centre offset?</strong> Yes, if both interfaces can translate independently in the same direction. In this deliberately loose, rigid educational assembly the Ø20.00 sleeve in a Ø20.10 housing bore allows <strong>0.05 mm</strong> of radial movement, and the Ø12.00 shaft in a Ø12.20 sleeve bore allows <strong>0.10 mm</strong>. With parallel axes and no deformation the maximum aligned shaft centre offset relative to the housing is <strong>0.15 mm</strong>.</p>
<img src="../assets/cad/standard-parts/flanged-bushing-clearance.svg" width="640" height="320" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Axial section schematic of housing, flanged bushing and shaft: 0.05 mm outer radial clearance and 0.10 mm inner radial clearance, giving 0.15 mm aligned centre offset; gaps exaggerated.">
<p><a class="cta" download href="../assets/cad/standard-parts/flanged-bushing-clearance.step">Download flanged bushing assembly (STEP)</a> · <a download href="../assets/cad/standard-parts/flanged-bushing-clearance.py">Editable Python source</a></p>
<p><strong>Worked check:</strong> Divide each diametral difference by two: (20.10 − 20.00)/2 = 0.05 mm and (12.20 − 12.00)/2 = 0.10 mm. Re-importing the STEP verifies that a 0.049 mm sleeve offset plus 0.099 mm relative shaft offset (0.148 mm total) clears both interfaces. At a 0.051 mm sleeve offset, or a 0.101 mm shaft offset relative to the sleeve, the corresponding interface overlaps. The radial bounds assume no tilt.</p>
<p>The three solids are a Ø36 × 16 mm housing, a Ø20 × 16 mm sleeve with Ø28 × 3 mm flange, and a Ø12 × 27 mm shaft, in millimetres. The flange rests against the housing face. This is a clearance-stack demonstrator, not a supplier bearing, standardized fit, pressure rating or load-rated design. Real plain bushings may require a press fit into the housing: see <a href="https://www.igus.com/plastic-bearings/resources/plain-bearings-faq">igus's plain bearing installation guidance</a>. Elastic deformation, retention, lubrication, wear, material tolerances and operating conditions are not modeled. Use the <a href="mechanical-tolerance-stack-calculator.html">mechanical tolerance stack calculator</a> for dimensional variation and compare the <a href="#fixed-floating-bearing">fixed/floating bearing arrangement</a> for a different concept.</p>
<h3 id="shoulder-spacer-clearance">Shaft Shoulder and Chamfered Spacer STEP Assembly</h3>
<p><strong>Why can a spacer with a larger bore still fail to seat against a shaft shoulder?</strong> A shoulder transition can locally be wider than the straight journal. This nominal rigid educational assembly uses a Ø12.00 mm journal, Ø12.20 mm spacer bore and a 1.00 mm long conical shaft transition. A 1.20 × 1.20 mm internal chamfer clears the transition while the spacer face meets the shoulder; minimum centered radial gap is <strong>0.10 mm</strong> along the journal.</p>
<img src="../assets/cad/standard-parts/shoulder-spacer-clearance.svg" width="640" height="320" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Axial section of a stepped shaft with a conical shoulder transition and internally chamfered spacer; detail compares the relief with a straight bore that would overlap the transition.">
<p><a class="cta" download href="../assets/cad/standard-parts/shoulder-spacer-clearance.step">Download shaft shoulder and spacer assembly (STEP)</a> · <a download href="../assets/cad/standard-parts/shoulder-spacer-clearance.py">Editable Python source</a></p>
<p><strong>Worked check:</strong> At the shoulder plane the transition radius is 7.00 mm and the relieved bore radius is 7.30 mm, giving 0.30 mm radial gap. Beyond the chamfer the bore radius is 6.10 mm versus shaft radius 6.00 mm, giving 0.10 mm. A straight bore with radius 6.10 mm intersects the transition over the first 0.90 mm; the STEP-based comparison finds 16.286 mm³ of overlap. The relieved STEP solids have zero volumetric intersection and touch at the flat shoulder face. A 0.099 mm parallel lateral offset clears; 0.101 mm overlaps. Assumes no tilt or deformation.</p>
<p>The two solids in millimetres represent a Ø20 shoulder with Ø12 journal and a Ø18 × 10 spacer. The transition is conical, not a stress-relieving radius; these are schematic dimensions, not a standard fit, manufacturing drawing or load-rated design. No material, stress, tolerances, preload or retaining fasteners are specified. Real bearings and their abutments have product-specific corner limits; see <a href="https://www.skf.com/africa/en/products/thin-section-bearings/introduction-thin-section/mounting/general-recommendations-for-mounting">SKF's mounting guidance</a> for context, not sizing this example. Compare the <a href="#flanged-bushing-clearance">flanged bushing clearance assembly</a> and use the <a href="mechanical-tolerance-stack-calculator.html">mechanical tolerance stack calculator</a> for dimensional variation.</p>
<h3 id="v-block-centre-height">90-Degree V-Block and Cylindrical Workpiece STEP Assembly</h3>
<p><strong>Why does changing a cylindrical workpiece diameter change its centre height in a V-block?</strong> In an ideal symmetric 90° V, each contact radius is perpendicular to its inclined face. From the right triangle, centre height above the apex is h = (D/2) / sin(45°) = D/√2. For a Ø20.00 mm cylinder the height is <strong>14.142 mm</strong>; increasing diameter to 20.20 mm raises the centre by <strong>0.141 mm</strong>.</p>
<img src="../assets/cad/standard-parts/v-block-centre-height.svg" width="640" height="320" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Front section of a 90-degree V-block supporting a 20 mm diameter workpiece at two tangent contacts, with centre 14.142 mm above the apex and an example diameter change.">
<p><a class="cta" download href="../assets/cad/standard-parts/v-block-centre-height.step">Download V-block and workpiece assembly (STEP)</a> · <a download href="../assets/cad/standard-parts/v-block-centre-height.py">Editable Python source</a></p>
<p><strong>Worked check:</strong> The apex is 10.00 mm above the block base, so the centre is 24.142 mm above the base and the cylinder top is 34.142 mm. For diameter variation ΔD = +0.20 mm, Δh = ΔD/√2 = +0.141 mm (centre), while the top rises by Δh + ΔD/2 = 0.241 mm. These are different quantities when inspecting a workpiece from above. The actual re-imported STEP contains two valid solids with both nominal tangent contacts and zero volumetric overlap. A 0.01 mm upward shift separates the surfaces; a 0.01 mm downward shift creates interference.</p>
<p>The nominal block is 50 × 30 × 40 mm with a 90° groove; the Ø20 × 50 mm rod extends 5 mm past each end. Ideal rigid geometry only, not a metrology calibration, supplier standard, manufacturing drawing or load-rated fixture. Actual results depend on groove angle, straightness, cleanliness, out-of-roundness, surface finish, positioning and measuring uncertainty. No clamps, material, holding force or machining parameters are specified. See <a href="https://www.mitutoyo.com/webfoo/wp-content/uploads/PRE1403_Mitutoyo_Fixture.pdf">Mitutoyo's fixture catalog</a> for real metrology fixtures; compare the existing <a href="cad-industrial-v-block.html">standalone V-block STL and OpenSCAD model</a> and use the <a href="mechanical-tolerance-stack-calculator.html">mechanical tolerance stack calculator</a> for other dimensional chains.</p>
<h3 id="gauge-block-stack">Gauge Block (Slip Gauge) Stack STEP Assembly</h3>
<p><strong>How can three slip gauges represent a nominal 26.300 mm reference length?</strong> Arrange nominal lengths of 20.00, 5.00 and 1.30 mm with their measuring faces aligned. In ideal rigid geometry the lengths sum to <strong>26.300 mm</strong>. This free STEP model makes the dimensional chain visible, rather than treating a stack as a single solid.</p>
<img src="../assets/cad/standard-parts/gauge-block-stack.svg" width="640" height="320" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Three rectangular gauge blocks with nominal heights 20 mm, 5 mm and 1.3 mm, touching at two aligned interfaces for a total of 26.300 mm.">
<p><a class="cta" download href="../assets/cad/standard-parts/gauge-block-stack.step">Download gauge block stack assembly (STEP)</a> · <a download href="../assets/cad/standard-parts/gauge-block-stack.py">Editable Python source</a></p>
<p><strong>Worked check:</strong> 20 + 5 + 1.3 = 26.3 mm. If hypothetical calibrated length deviations at the same reference conditions are +0.2, −0.1 and +0.3 µm, their arithmetic sum is +0.4 µm = +0.0004 mm, giving 26.3004 mm before any additional stack-specific corrections. This is illustrative arithmetic, not a measurement uncertainty or a calibration result. The actual re-imported STEP contains three separate valid solids with 30 × 9 mm common faces, two nominal contacts and zero volumetric overlap. Moving an upper block 0.01 mm upward creates separation; moving it 0.01 mm downward produces 2.7 mm³ overlap.</p>
<p>Nominal metric geometry only: no gauge grade, certified deviations, surface finish, wringing film, thermal expansion, elastic deformation or uncertainty budget is represented. Real gauge-block length is defined with respect to a wringing plane, and real stack measurements require attention to reference temperature and interface effects. See the <a href="https://nvlpubs.nist.gov/nistpubs/Legacy/MONO/nistmonograph180.pdf">NIST Gauge Block Handbook</a> for definitions and calibration practice. Compare the <a href="#machine-foot-shim-stack">machine-foot shim stack</a> for a non-metrology dimensional chain, or use the <a href="mechanical-tolerance-stack-calculator.html">mechanical tolerance stack calculator</a> for component variation. Not a calibration artifact or manufacturing specification.</p>
<h3 id="eccentric-cam-follower">Eccentric Circular Cam and Flat Follower STEP Assembly</h3>
<p><strong>How much does a flat follower move when a circular cam rotates about an off-centre bore?</strong> For a disk of radius R with centre offset e, a horizontal flat face constrained to vertical translation and maintained in contact has height y = R + e sin θ above the bore axis (θ measured from the positive horizontal axis). The ideal stroke is 2e. For R = 20 mm and e = 4 mm, it is <strong>8 mm</strong>.</p>
<img src="../assets/cad/standard-parts/eccentric-cam-follower.svg" width="640" height="320" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Two front sections of an eccentric circular cam and flat follower, with 4 mm centre eccentricity: 24 mm follower height at 90 degrees and 16 mm at 270 degrees, an 8 mm stroke.">
<p><a class="cta" download href="../assets/cad/standard-parts/eccentric-cam-follower.step">Download eccentric cam and follower assembly (STEP)</a> · <a download href="../assets/cad/standard-parts/eccentric-cam-follower.py">Editable Python source</a></p>
<p><strong>Worked check:</strong> At angles 0°, 90°, 180° and 270° the face heights are 20, 24, 20 and 16 mm respectively; the maximum minus minimum is 8 mm. The exported STEP is a static 90° high pose with a Ø40 × 10 mm disk, Ø8 mm bore, 4 mm eccentricity and 20 × 6 × 10 mm flat follower. The actual re-import has two valid solids, nominal contact and zero volume overlap; raising the follower 0.01 mm separates it and lowering it 0.01 mm produces intersection. The editable source checks six angles independently; the contact point remains within the flat face.</p>
<p>Educational rigid-body geometry for ordinary civilian packaging or textile machinery lessons: the follower is assumed to stay horizontal, constrained to translation and in contact. No guide, spring, shaft, material, lubrication, driving motor, speed, force, stress, wear, contact-pressure or load capacity is specified. Not a supplier model or rated mechanism. See <a href="https://www.scs.cmu.edu/~rapidproto/mechanisms/chpt6.html">Carnegie Mellon University's cam mechanism lesson</a> for follower types. Compare the <a href="#slotted-mount-travel">slotted plate and pin</a> for another example of constrained motion.</p>
<h3 id="counterbore-head-clearance">Counterbore and Recessed Fastener Head STEP Assembly</h3>
<p><strong>How deep must a counterbore be to recess a cylindrical head?</strong> For a seated head in ideal rigid geometry, the recess below the plate surface is counterbore depth minus head height. Here a 5.5 mm deep recess and 5.0 mm tall head give <strong>0.50 mm below the surface</strong>. Counterboring forms a cylindrical recess with a flat shoulder, unlike a conical countersink.</p>
<img src="../assets/cad/standard-parts/counterbore-head-clearance.svg" width="640" height="320" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Section and top view of an 8 mm plate with a cylindrical head seated 0.50 mm below the top; radial shank clearance 0.30 mm and head clearance 0.40 mm.">
<p><a class="cta" download href="../assets/cad/standard-parts/counterbore-head-clearance.step">Download counterbore and recessed head assembly (STEP)</a> · <a download href="../assets/cad/standard-parts/counterbore-head-clearance.py">Editable Python source</a></p>
<p><strong>Worked check:</strong> The 36 × 24 × 8 mm plate has a Ø6.6 mm through hole and Ø12.8 mm counterbore, depth 5.5 mm. The unthreaded proxy has Ø6 × 10 mm shank and Ø12 × 5 mm head. Centred radial clearances are (6.6 − 6)/2 = 0.30 mm and (12.8 − 12)/2 = 0.40 mm; the smaller shank clearance governs simple lateral motion with axes parallel. If illustrative depth and head height each vary by ±0.10 mm, the minimum geometric recess is 5.4 − 5.1 = 0.30 mm. The re-imported STEP contains two valid solids, nominal seating contact and zero overlap; 0.01 mm upward motion separates the head, downward motion intersects the shoulder. A lateral offset of 0.299 mm has zero overlap and 0.301 mm interferes.</p>
<p>Educational example for ordinary civilian equipment covers and classroom assemblies only. Dimensions are illustrative, not an ISO, DIN or supplier screw specification. Not a supplier model or load-rated joint; no thread, socket, fillets, preload, material, fatigue, tool access or machining tolerances are specified. Actual usable recess depends on tolerances, head profile, surface conditions and assembly requirements. See the <a href="https://web.mae.ufl.edu/designlab/Online%20Resources_files/fastener_handout.pdf">University of Florida engineering design representation handout</a> for counterbore and countersink drawing conventions. Compare the <a href="#standard-parts-step">M8 nominal bolted joint above</a> and the standalone <a href="cad-counterbore-seat-ring.html">counterbore seat ring STL</a>, or use the <a href="mechanical-tolerance-stack-calculator.html">mechanical tolerance stack calculator</a> to explore dimensional variation.</p>
<h3 id="three-point-support-plane">Three-Point Support Plane and Fourth Pad Gap STEP Assembly</h3>
<p><strong>Why can a fourth supporting pad leave a rigid plate unsupported at one point?</strong> Three noncollinear equal-height contacts establish a plane. In this nominal example the base is 5 mm thick, three supports are 8 mm tall and a fourth is 7.70 mm tall. The plate underside is at z = 13.00 mm; the fourth top is 12.70 mm. Its geometric gap is <strong>0.30 mm</strong>, even though the other three touch.</p>
<img src="../assets/cad/standard-parts/three-point-support-plane.svg" width="640" height="320" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Plan of three equal-height cylindrical pads forming a triangle and a fourth shorter pad; schematic elevation shows a 0.30 mm gap beneath the plate.">
<p><a class="cta" download href="../assets/cad/standard-parts/three-point-support-plane.step">Download three-point support plane assembly (STEP)</a> · <a download href="../assets/cad/standard-parts/three-point-support-plane.py">Editable Python source</a></p>
<p><strong>Worked check:</strong> A 60 × 40 × 5 mm base and 52 × 32 × 4 mm plate surround four separate Ø6 mm pads at (−20, −12), (20, −12), (0, 12) and (16, 12) mm. The first three pad centres form a triangle of area 40 × 24 / 2 = 480 mm², so they are not collinear. The re-imported STEP contains six valid solids and zero volume overlap, with three nominal plate contacts. Moving the short pad upward by 0.29 mm leaves 0.01 mm clearance; 0.30 mm just touches and 0.31 mm intersects the fixed plate. These are independent nominal geometric checks, not real measured tolerances.</p>
<p>Educational rigid-body geometry for civilian classroom fixture and inspection demonstrations only. Not a complete 3-2-1 locator, supplier model or rated fixture; no clamping, fasteners, contact forces, deformation, stability under applied loads, material or manufacturing specifications are defined. See the <a href="https://coe.ou.edu/manufacturing/Fixture%20Design/reports/Final%20Report%202003.pdf">University of Oklahoma fixture design report</a> for the primary-plane locating principle. Compare the <a href="#machine-foot-shim-stack">shim stack gap</a> and <a href="#v-block-centre-height">V-block centre height</a>, or use the <a href="mechanical-tolerance-stack-calculator.html">tolerance stack calculator</a>.</p>
<h3 id="go-no-go-plug-gauge">GO/NO-GO Plug Gauge and Hole Inspection STEP Example</h3>
<p><strong>How does a GO/NO-GO plug gauge classify a hole?</strong> In this illustrative rigid-cylinder model, the smaller plug represents the lower hole limit and the larger plug the upper limit. An in-range example admits the smaller plug but blocks the larger one. This is a pass/block comparison, not a numerical measurement of the hole.</p>
<img src="../assets/cad/standard-parts/go-no-go-plug-gauge.svg" width="640" height="320" loading="lazy" style="display:block;max-width:100%;height:auto" alt="Three ring bore diameters 9.80, 10.10 and 10.40 mm; GO plug 10.00 mm and NO-GO plug 10.30 mm; middle hole admits only the smaller plug.">
<p><a class="cta" download href="../assets/cad/standard-parts/go-no-go-plug-gauge.step">Download GO/NO-GO plug gauge example (STEP)</a> · <a download href="../assets/cad/standard-parts/go-no-go-plug-gauge.py">Editable Python source</a></p>
<p><strong>Worked check:</strong> Three Ø20 × 6 mm ring specimens have nominal bores Ø9.80, Ø10.10 and Ø10.40 mm. Two separate 12 mm long cylinders have diameters Ø10.00 and Ø10.30 mm. For the middle bore the smaller plug has radial clearance (10.10 − 10.00)/2 = 0.05 mm; the larger plug has radial interference (10.30 − 10.10)/2 = 0.10 mm. In the re-imported STEP, all five solids are valid, separated in the saved layout, and all six coaxial full-engagement trials agree with independent annular-volume calculations: blocked/blocked, passes/blocked, passes/passes. No equality-at-limit case is asserted. The SVG exaggerates clearance differences for legibility.</p>
<p>Educational nominal geometry for civilian metrology only. No calibrated gauge, standardized tolerance class, manufacturing specification, acceptance decision, contact force, surface finish, wear allowance, roundness, thermal variation or measurement uncertainty is represented. In real inspection, a qualified procedure and appropriate calibrated instruments are required. See <a href="https://www.starrett.com/products/precision-measuring-tools/precision-hand-tools/fixed-gage-standards/pin-gages">Starrett's pin gage overview</a> for the industrial principle and <a href="https://www.mitutoyo.com/webfoo/wp-content/uploads/Product-Fundamentals.pdf">Mitutoyo's fundamentals of attribute and variable measurement</a> for why a yes/no result is not a measured diameter. Compare the <a href="#gauge-block-stack">gauge block stack</a> and <a href="mechanical-tolerance-stack-calculator.html">tolerance stack calculator</a>.</p>
</section>"""
html=html.replace('<p><label for="search">',STANDARD_PARTS_STEP+'<p><label for="search">',1)
html=html.replace('<section class="card"><h2>New: drone parts for 3D printing</h2>','<section class="card"><h2>Print a custom hole-fit test coupon</h2><p>Choose your measured shaft diameter and clearance ladder. Preview the coupon, download editable OpenSCAD, and record printed fit results.</p><a class="cta" href="3d-print-hole-fit-coupon-generator.html">Generate a hole-fit coupon →</a></section>'+'<section class="card"><h2>New: drone parts for 3D printing</h2>',1)
from scripts.cad_step_index import make_step_quick_index
html=html.replace('<section class="card"><h2>What is included?</h2>',make_step_quick_index(STANDARD_PARTS_STEP)+'<section class="card"><h2>What is included?</h2>',1)
# The visible static catalog is also described as a CollectionPage with its
# downloadable entries. This helps crawlers interpret the page without scripts.
import re
from html import escape
description=f'Free mechanical CAD parts: {mesh_count} STL meshes, editable OpenSCAD and STEP assemblies for shaft collars, bearings, fixtures and piloted flanges.'
html=re.sub(r'<meta name="description" content="[^"]*">','<meta name="description" content="'+escape(description,quote=True)+'">',html,count=1)
library_graph={'@context':'https://schema.org','@type':'CollectionPage','name':'Free Mechanical CAD Library: STEP, STL and OpenSCAD','url':url,'description':description,'isPartOf':{'@type':'WebSite','name':'MechIntel.ai','url':site},'mainEntity':{'@type':'ItemList','name':'Mechanical CAD models','numberOfItems':len(parts),'itemListElement':[{'@type':'ListItem','position':i+1,'item':{'@type':'CreativeWork','name':part[1],'url':url.replace('cad-library.html','cad-'+part[0]+'.html')}} for i,part in enumerate(parts)]}}
library_breadcrumb={'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':1,'name':'MechIntel','item':site},{'@type':'ListItem','position':2,'name':'Mechanical CAD Library','item':url}]}
library_social=''.join(['<meta property="og:type" content="website"><meta property="og:site_name" content="MechIntel.ai"><meta property="og:title" content="Free Mechanical CAD Library: STEP, STL &amp; OpenSCAD | MechIntel"><meta property="og:description" content="'+escape(description,quote=True)+'"><meta property="og:url" content="'+url+'"><meta property="og:image" content="'+social_image+'"><meta property="og:image:alt" content="MechIntel mechanical engineering tools"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="Free Mechanical CAD Library: STEP, STL &amp; OpenSCAD | MechIntel"><meta name="twitter:description" content="'+escape(description,quote=True)+'"><meta name="twitter:image" content="'+social_image+'">'])
html=html.replace('<meta name="theme-color"',library_social+'<meta name="theme-color"',1)
html=html.replace('</head>','<script type="application/ld+json">'+json.dumps(library_graph,ensure_ascii=False,separators=(',',':'))+'</script><script type="application/ld+json">'+json.dumps(library_breadcrumb,ensure_ascii=False,separators=(',',':'))+'</script></head>',1)
(ROOT/'engineering-careers/cad-library.html').write_text(html,encoding='utf-8')

# Each part page exposes its actual dimensions and source, not a keyword-only stub.
from html import escape
import json
for slug,title,dims,faces,params,model,od,inside,height in parts:
    part_url=url.replace('cad-library.html','cad-'+slug+'.html')
    if slug in profiles:
        profile=profiles[slug][1]
        rows=''.join(f'<tr><td>{i+1}</td><td>{r:g}</td><td>{z:g}</td></tr>' for i,(r,z) in enumerate(profile))
        dimensions='<h2>Cross-section coordinates</h2><p>Closed polygon in the radius/height plane, revolved through 360°. Values are millimetres; point order defines the section. The first point is automatically joined to the last.</p><div class="table-wrap"><table><thead><tr><th>Point</th><th>Radius (mm)</th><th>Height (mm)</th></tr></thead><tbody>'+rows+'</tbody></table></div>'
        notes='Edit the radius/height section points in the source. Keep the polygon simple, with no crossed edges, and do not use negative radii. The mesh approximates the sweep with 96 angular segments.'
    else:
        dimensions='<h2>Named dimensions</h2><pre style="white-space:pre-wrap">'+escape(params)+'</pre>'
        notes='Edit the named dimensions in the source. Keep dimensions positive and, for hollow models, keep the inside diameter smaller than the outside diameter.'
        if slug in industrial_by_slug:
            dimensions+='<h3>Feature layout and design notes</h3><p>'+escape(industrial_by_slug[slug]['notes'])+'</p>'
            notes='Edit the named dimensions, render the boolean geometry in OpenSCAD, and export a fresh STL. Fixed hole locations and offsets in the source may also need adjustment when changing overall sizes. Manufacturing feasibility, fit and performance must be evaluated separately.'
    published=industrial_by_slug.get(slug,{}).get('published','2026-10-14')
    mesh_available=(OUT/(slug+'.stl')).exists()
    file_formats='STL and OpenSCAD' if mesh_available else 'OpenSCAD'
    description='Download an original '+title.lower()+' CAD study. '+dims+'. View exact source dimensions and editable '+file_formats+'.'
    metadata={'@context':'https://schema.org','@type':'TechArticle','headline':title+' CAD: dimensions and '+file_formats,'url':part_url,'mainEntityOfPage':{'@type':'WebPage','@id':part_url},'image':social_image,'isPartOf':{'@type':'CollectionPage','name':'Mechanical CAD Library','url':url},'description':dims+'; original educational geometry with downloadable source.','datePublished':published,'author':{'@type':'Organization','name':'MechIntel'}}
    breadcrumb={'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':1,'name':'MechIntel','item':site},{'@type':'ListItem','position':2,'name':'Mechanical CAD Library','item':url},{'@type':'ListItem','position':3,'name':title,'item':part_url}]}
    detail='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+escape(title)+' CAD Dimensions, STL & OpenSCAD | MechIntel</title><meta name="description" content="'+escape(description,quote=True)+'"><link rel="canonical" href="'+part_url+'"><meta name="robots" content="index,follow"><meta property="og:type" content="article"><meta property="og:site_name" content="MechIntel.ai"><meta property="og:title" content="'+escape(title+' CAD Dimensions, STL & OpenSCAD | MechIntel',quote=True)+'"><meta property="og:description" content="'+escape(description,quote=True)+'"><meta property="og:url" content="'+part_url+'"><meta property="og:image" content="'+social_image+'"><meta property="og:image:alt" content="MechIntel mechanical engineering tools"><meta property="article:published_time" content="'+published+'"><meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="'+escape(title+' CAD Dimensions, STL & OpenSCAD | MechIntel',quote=True)+'"><meta name="twitter:description" content="'+escape(description,quote=True)+'"><meta name="twitter:image" content="'+social_image+'"><script type="application/ld+json">'+json.dumps(metadata,ensure_ascii=False,separators=(',',':'))+'</script><script type="application/ld+json">'+json.dumps(breadcrumb,ensure_ascii=False,separators=(',',':'))+'</script><style>'+css+'pre{overflow-x:auto;background:#0b161b;padding:18px;border-radius:12px}img{max-width:100%;height:auto}</style></head><body><header><a class="brand" href="../">MechIntel.ai</a><nav><a href="cad-library.html">All CAD parts</a><a href="shaft-spacer-generator.html">CAD Generator</a><a href="mechanical-engineering-portfolio-planner.html">Project Planner</a></nav></header><main><p class="eyebrow">Original CAD geometry · millimetres</p><h1>'+escape(title)+'</h1><p class="intro">'+escape(dims)+'. Download the STL mesh for a geometry reference or edit the OpenSCAD source for your own dimensions.</p><img src="../assets/cad/'+slug+'.svg" alt="'+escape(title)+' illustrative geometry preview" width="600" height="380"><div class="actions"><a class="cta" download href="../assets/cad/'+slug+'.stl">Download STL</a><a class="cta secondary" download href="../assets/cad/'+slug+'.scad">Download editable source</a></div><section class="card">'+dimensions+'</section><section class="card"><h2>How to modify this model</h2><p>'+notes+'</p><h3>Included OpenSCAD source</h3><pre>'+escape('$fn=96;\n'+params+'\n'+model)+'</pre><h2>Use and limitations</h2><p>This is an original educational starting shape, not a manufacturer replacement or standards-compliant component. No fit, material, load, sealing, electrical insulation, fatigue, or wear performance is established. Thin sections and grooves need process-specific review before manufacture. STL contains no units: import as millimetres.</p><p>Use this model to practice changing dimensions, comparing sections, and documenting your design choices. Supplier-specific fits and certified performance require the actual supplier drawing and specifications.</p><h2>License and provenance</h2><p>Created by MechIntel on October 14, 2026 using procedural geometry. Released under <a href="https://creativecommons.org/publicdomain/zero/1.0/">CC0 1.0</a>. No supplier CAD was copied. Geometry and source are supplied without warranty.</p><p><a href="cad-library.html#'+slug+'">Return to the CAD library →</a></p></section></main></body></html>'
    if slug in INDUSTRIAL_SOURCES:
        reference_links=''.join('<li><a href="'+escape(link,quote=True)+'" rel="noopener">'+escape(label)+'</a></li>' for label,link in INDUSTRIAL_SOURCES[slug])
        detail=detail.replace('<section class="card"><h2>How to modify this model</h2>','<section class="card"><h2>Application references</h2><p>These sources describe the engineering use case and available commercial product families. They were not used as geometry or dimensional templates for this original educational model.</p><ul>'+reference_links+'</ul></section><section class="card"><h2>How to modify this model</h2>')
    if not mesh_available:
        detail=detail.replace('Download the STL mesh for a geometry reference or edit the OpenSCAD source for your own dimensions.','Download the editable OpenSCAD source and render it locally to export an STL mesh.')
        detail=detail.replace('<a class="cta" download href="../assets/cad/'+slug+'.stl">Download STL</a>','')
        detail=detail.replace(title+' CAD Dimensions, STL & OpenSCAD | MechIntel',title+' CAD Dimensions & OpenSCAD | MechIntel')
        detail=detail.replace(title+' CAD: dimensions, STL and OpenSCAD',title+' CAD: dimensions and OpenSCAD')
        detail=detail.replace('STL files.','an OpenSCAD source file.')
    if published=='2026-10-15': detail=detail.replace('October 14, 2026','October 15, 2026')
    if published=='2026-10-17': detail=detail.replace('October 14, 2026','October 17, 2026')
    if slug in {p['slug'] for p in DRONE_PARTS}:
        detail=detail.replace('October 14, 2026','October 16, 2026')
        detail=detail.replace('<h2>Named dimensions</h2>','<p><a href="drone-cad-library.html">Browse drone parts for 3D printing →</a></p><h2>Named dimensions</h2>',1)
    companion={'industrial-stepped-gripper-finger-study':'industrial-replaceable-gripper-contact-pad','industrial-replaceable-gripper-contact-pad':'industrial-stepped-gripper-finger-study','industrial-slotted-assembly-fixture-base':'industrial-adjustable-assembly-stop-block','industrial-adjustable-assembly-stop-block':'industrial-slotted-assembly-fixture-base'}.get(slug)
    if companion:
        detail=detail.replace('<h2>Named dimensions</h2>','<p><a href="cad-'+companion+'.html">View the matching companion model →</a></p><h2>Named dimensions</h2>',1)
    if not selected or slug in selected: (ROOT/'engineering-careers'/('cad-'+slug+'.html')).write_text(detail,encoding='utf-8')
