"""Sealed Mark II rear panel for the Amp V4. Dimensions in mm, outside face on bed."""
import argparse
import tray as B
import json
from pathlib import Path
from scipy.interpolate import CubicSpline
from scipy.spatial.distance import cdist
import numpy as np
import trimesh as tm
from shapely.geometry import box, LineString

HERE = Path(__file__).resolve().parent
# The tray mirrors the connector edge. Positive X is left from the rear.
DC=(10.-55,90.)
USB=(round(61.6-55,1),B.usb_y())
PLUG=11.54
WIRE_OD=2.0


def slot(x,y,w,h,r):
    return box(x-w/2+r,y-h/2+r,x+w/2-r,y+h/2-r).buffer(r,quad_segs=12)

def model():
    panel=B.bay_plate()
    # One straight DC plug, service opening and two banks of narrow vents.
    tools=[B.cyl(20.,-1,11,*DC,128), B.cone(22,20,0,1,*DC,128),
           B.prism(slot(*USB,17,11,1.9),-1,12)]
    for x in [-32,-21,-10,1,12,23,34,45]:
        tools.append(B.prism(LineString([(x-3.7,102),(x+3.7,102)]).buffer(1.1),-1,5))
    for x in [-45,-34,-23,-12,-1,10,21,32,43]:
        tools.append(B.prism(LineString([(x-3.7,73.25),(x+3.7,73.25)]).buffer(.9),-1,4))
    # Remove the shelf lip alongside the wire feed. Taper the shelf back at 45 degrees.
    notch=B.mf.Manifold.extrude(B.cs(B.Polygon([(-60,15),(-54,15),(-54,32),(-60,38)])),14)
    tools.append(notch.transform([[1,0,0,0],[0,0,-1,85],[0,1,0,0]]))
    return panel-B.union(tools)

def routes():
    # Four separate leads bend up in front of the plug, pass above the
    # power grip, then converge in a 2 by 2 pattern at the cabinet bore.
    lines=[]; controls=[]; radii=[]
    for i in range(4):
        a,b=i%2,i//2
        x=31.4-55+5.08*(i-1.5)
        y=100.4+3*a
        z=5.65+3.0*b
        fx=-57.9-2.2*a
        fz=24.9+2.2*b
        knots=np.array([[x,89,B.BOARD["edge_z"]-PLUG],[x-.1,90,10.62+0.65*b],[x-.5,94,z+.7-.45*b],
                        [x-2.4,y-2.1,z+.15],[x-5.6,y-.25,z],[-41+2*b,y,z+1.8],
                        [-46+2*b,y,z+9],[-53,y-.5,z+15.25-.25*b],
                        [fx,94,fz-2.25],[fx,86,fz],[fx,72,fz],[fx,68,fz]])
        t=np.r_[0,np.linalg.norm(np.diff(knots,axis=0),axis=1).cumsum()]
        s=CubicSpline(t,knots,bc_type=((1,[0,0,-1]),(1,[0,-1,0])))
        u=np.linspace(0,t[-1],1201)
        v=s(u,1)
        radius=np.linalg.norm(v,axis=1)**3/np.maximum(1e-9,np.linalg.norm(np.cross(v,s(u,2)),axis=1))
        pts=s(u)
        lines.append(pts)
        controls.append(knots.tolist())
        radii.append(round(float(radius.min()),2))
    return lines,controls,radii

def clearance(part,lines):
    # Limit triangle queries to the wire corridor. Keep the full mesh for containment.
    mesh=B.mesh(part)
    pts=np.vstack([line[::3] for line in lines])
    bounds=mesh.triangles
    keep=((bounds.max(axis=1)>pts.min(axis=0)-25)&(bounds.min(axis=1)<pts.max(axis=0)+25)).all(axis=1)
    surface=mesh.submesh([keep],append=True,repair=False)
    assert not mesh.contains(np.array([line[0] for line in lines])).any()
    assert all(np.linalg.norm(np.diff(line[::3],axis=0),axis=1).max()<.4 for line in lines)
    distance=tm.proximity.closest_point(surface,pts)[1]
    gap=float(distance.min()-WIRE_OD/2)
    print("gap",gap,pts[distance.argmin()],flush=True)
    return round(gap,3)

def check(out):
    if not __debug__:
        raise RuntimeError("Run with assertions enabled.")
    out.mkdir()
    shift=[127.9894, 127.9899, -0.0]
    stl=HERE.parent/'body.stl'
    assert B.sha(stl)==json.loads((HERE/'fit.json').read_text())['body_hash'], "Use the matching body.stl"
    body=B.solid(tm.load_mesh(stl).apply_translation(-np.asarray(shift)))
    assert body.volume()>100000
    plate=model()
    board=B.board_env()
    # The board model ends at the PCB edge. Check the seated green block and
    # front cable bend separately from the full board and driver leads.
    edge=B.BOARD['edge_z']
    green=B.cube(-35.6,83,edge-PLUG,-11.6,100,edge)
    dc=B.cyl(16,-10,edge-1,*DC,128)
    usb=B.cube(USB[0]-7,USB[1]-4,-10,USB[0]+7,USB[1]+4,edge-1)
    lines,route,radii=routes()
    print('bend radii',radii)
    spacing=min(cdist(a,b).min() for i,a in enumerate(lines) for b in lines[:i])
    print('spacing',spacing)
    assert spacing>WIRE_OD+.04 and min(radii)>4.2
    gaps={key:clearance(part,lines) for key,part in
          [('plate',plate),('body',body),('board',board),('DC',dc),('USB',usb)]}
    assert min(gaps.values())>.5,gaps
    # Each wire starts inside its own terminal, then stays in front of the block.
    assert all(max(line[30:,2][line[30:,0]>-36.6])<edge-PLUG-1 for line in lines)
    assert DC[0]==-45 and USB[0]==6.6 and B.board_xyz(B.BOARD['usb_x'],0)[0]>0
    clear={}
    for name,a,b in [('plate_body',plate,body),('board_plate',board,plate),('board_body',board,body),
                     ('DC',dc,body+plate+green),('USB',usb,body+plate+green),
                     ('green',green,body+plate)]:
        overlap=round((a^b).volume(),4)
        clear[name]=overlap
        print(name,overlap,flush=True)
        assert abs(overlap)<.5,name
    mesh=B.mesh(plate)
    assert mesh.is_volume and len(plate.decompose())==1
    def unsupported(m):
        z=m.face_normals[:,2]
        up=m.triangles_center[:,2]>.05
        return m.area_faces[(z<-.719)&(z>-.999)&up].sum(), m.area_faces[(z<=-.999)&up].sum()
    steep,flat=unsupported(mesh)
    # The four original screw counterbores and tab seats have small flat ceilings.
    assert flat<=unsupported(B.mesh(B.bay_plate()))[1]+.01,flat
    print('steep area',steep)
    assert steep<30
    posts=[B.board_xyz(x,y) for x,y in B.BOARD['holes']]
    for x,z in posts:
        pilot=B.cyl(3.95,0,6.8).rotate((90,0,0)).translate((x,82.5,z))
        assert (pilot^plate).volume()<.01
        floor=B.cube(x-.5,75,z-.5,x+.5,75.4,z+.5)
        assert (floor^plate).volume()>.39
    part,layout=B.lay([('panel',plate,57,100,0)])
    path=out/'Pria_Mark_II_Amp_V4.stl'
    B.mesh(part).export(path)
    m=tm.load_mesh(path)
    assert m.is_volume and m.is_watertight and abs(m.bounds[0,2])<.001
    report=dict(overlap_mm3=clear,DC=DC,usb=USB,posts=posts,route=route,layout=layout,
                plug_mm=PLUG,wire_diameter_mm=WIRE_OD,wire_gap_mm=gaps,bend_radius_mm=radii,
                wire_spacing_mm=round(float(spacing),3),plug_to_panel_mm=edge-PLUG-B.PLATE_T,
                body_hash=B.sha(stl),panel_hash=B.sha(path),steep_mm2=round(float(steep),2),flat_mm2=round(float(flat),2),physical_fit=False)
    (out/'fit.json').write_text(json.dumps(report,indent=2)+'\n')

if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="New output folder for the STL and fit report")
    check(parser.parse_args().folder)
