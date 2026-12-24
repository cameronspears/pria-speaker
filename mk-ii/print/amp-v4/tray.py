"""The Mark II cabinet interface and four-post Amp V4 tray, in millimeters."""
import hashlib
import math
from pathlib import Path

import manifold3d as mf
import numpy as np
import shapely
from shapely.geometry import Point, Polygon, box
import trimesh as tm

PILOT_LEAD, PILOT_D, DEPTH = 4.8, 4.15, 7.0
BAY_Y0, BAY_Y1, BAY_X = 71.5, 107.0, 63.0
BOARD = dict(w=110.0, d=80.0, h=22.0, edge_z=26.0, bottom_y=82.5, holes=[(2.5, 15.0), (107.5, 15.0), (2.5, 77.0), (107.5, 77.0)],
             usb_x=110.0-61.6)
TRAY = dict(y0=74.5, y1=78.5, rail_y1=79.5, rail_hw=4.0, z1=109.0, foot_y0=BAY_Y0+.2)
CEIL_Z0 = 103.0
PLATE_T, LAND = 3.0, 2.2
PAD_D = 8.0
PLATE_Y0 = 61.5
OPEN = box(-BAY_X, BAY_Y0, BAY_X, BAY_Y1)
PLATE_CLR, TAB_T = 0.15, 5.0
TAB_HALF = 5.0
TAB_Z, TOP_Z = 8.0, 8.2
CBORE = (6.5, 3.2)
TAB_XY = lambda sx: (sx*55.0, PLATE_Y0+TAB_HALF)
TAB = lambda sx, c=0.0: box(sx*55.0-TAB_HALF+c, PLATE_Y0+c, sx*55.0+TAB_HALF-c, BAY_Y0+1.0)
JACK = (-45.0, 90.0, 12.0, 12.0)
BUTTON = (-45.0, 90.0, 8.0, 8.0)
USB_WIN = (12.0, 7.0)
PLATE_SCREWS = [TAB_XY(sx)+(TAB_Z,) for sx in (-1, 1)]+[(sx*58.3, 102.5, TOP_Z) for sx in (-1, 1)]


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def solid(m): return mf.Manifold(mf.Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))


def cyl(d, z0, z1, x=0.0, y=0.0, n=256): return mf.Manifold.cylinder(z1-z0, d/2, d/2, n).translate((x, y, z0))


def cone(d0, d1, z0, z1, x=0.0, y=0.0, n=256): return mf.Manifold.cylinder(z1-z0, d0/2, d1/2, n).translate((x, y, z0))


def cube(x0, y0, z0, x1, y1, z1): return mf.Manifold.cube((x1-x0, y1-y0, z1-z0)).translate((x0, y0, z0))


def union(parts): return mf.Manifold.batch_boolean(list(parts), mf.OpType.Add)


def prism(poly, z0, z1): return mf.Manifold.extrude(mf.CrossSection([list(shapely.geometry.polygon.orient(poly, 1).exterior.coords)[:-1]]), z1-z0).translate((0, 0, z0))


def lay(items):
    """Place (name, part, x, y, rot_deg) with the part's bounding-box corner at (x, y), on the bed.
    Returns the plate and each part's bed bbox and shift (local coords -> bed), for the G-code probes."""
    out, info = [], {}
    for k, m, x, y, rot in items:
        if rot: m = m.rotate((0, 0, rot))
        b = m.bounding_box(); t = (x-b[0], y-b[1], -b[2]); m = m.translate(t); bb = m.bounding_box()
        out.append(m); info[k] = dict(bbox=[round(bb[0], 2), round(bb[1], 2), round(bb[3], 2), round(bb[4], 2)], shift=[round(v, 4) for v in t], rot=rot)
    return union(out), info


def mesh(s): o = s.to_mesh64(); return tm.Trimesh(o.vert_properties[:, :3], o.tri_verts, process=True)


def ceil_z(y): return CEIL_Z0+(y-BAY_Y0)


def place_frame(m, origin, d):
    """Local (u across, v up, w along) -> body: u along n = z x d, v along +Z, w along d (horizontal)."""
    d = np.array([d[0], d[1], 0.0])/math.hypot(d[0], d[1]); n = np.array([-d[1], d[0], 0.0])
    M = np.c_[n, [0, 0, 1], d, origin]
    return m.transform(M.tolist())


def cs(poly): return mf.CrossSection([list(shapely.geometry.polygon.orient(poly.simplify(1e-4), 1).exterior.coords)[:-1]])


def tear_cyl(d, axis_from, length, axis, down=False, d_end=None):
    """Teardrop along a horizontal axis, 45 deg point toward +Z (a hole's roof) or -Z (down=True: a boss's underside).
    d_end tapers it to that diameter at the far end (a lead-in that keeps the teardrop roof)."""
    r = d/2; tip = r*math.sqrt(2); k = -1 if down else 1
    poly = Point(0, 0).buffer(r, quad_segs=32).union(Polygon([(-r/math.sqrt(2), k*r/math.sqrt(2)), (0, k*tip), (r/math.sqrt(2), k*r/math.sqrt(2))]))
    sc = (d_end/d, d_end/d) if d_end else (1.0, 1.0)
    m = mf.Manifold.extrude(cs(poly), length, 0, 0.0, sc)
    return place_frame(m, np.array(axis_from, float), axis)


def gable(c, half, z0, ridge, length=60.0):
    """45 deg roof: 2 * half wide at z0, closing to a ridge at z0 + half; the ridge runs along 'x' or 'y' through c (x, y)."""
    m = mf.Manifold.extrude(cs(Polygon([(-half, z0), (half, z0), (0, z0+half)])), length).translate((0, 0, -length/2))   # local: across, z, along
    return m.transform([[0, 0, 1, c[0]], [1, 0, 0, c[1]], [0, 1, 0, 0]] if ridge == 'x' else [[-1, 0, 0, c[0]], [0, 0, 1, c[1]], [0, 1, 0, 0]])


def tab_roof(sx, z0, dx=0.0, dy=0.0):
    """Pointed roof over a tab pocket from z0: a ridge along Y over the screw (two faces rising from the pocket's X sides)
    and a third face rising from its far (-Y) end. It stays a pointed arch where it runs out under the bulkhead into
    the bay, so no edge starts in mid-air. dx, dy pull the X faces / the end face in (the plate's tab)."""
    x, y = TAB_XY(sx)
    return gable((x, y), TAB_HALF-dx, z0, 'y') ^ gable((x, PLATE_Y0+dy+30.0), 30.0, z0, 'x')


def corbel(s, z0):
    """Everything at or above z0 + (distance to the nearer bay wall: side wall on side s, top wall): what may be solid in a
    bay corner without anything hanging flatter than 45 deg (each layer steps 0.2 mm out from the wall below)."""
    wx = Polygon([(s*(BAY_X+1), z0-1), (s*(BAY_X-14), z0+14), (s*(BAY_X-14), 60), (s*(BAY_X+1), 60)])
    wy = Polygon([(BAY_Y1+1, z0-1), (BAY_Y1-14, z0+14), (BAY_Y1-14, 60), (BAY_Y1+1, 60)])
    side = mf.Manifold.extrude(cs(wx), 40).transform([[1, 0, 0, 0], [0, 0, -1, BAY_Y1+2], [0, 1, 0, 0]])     # (X, z) section, run along -Y
    top = mf.Manifold.extrude(cs(wy), 40).transform([[0, 0, 1, s*(BAY_X-18)-20], [1, 0, 0, 0], [0, 1, 0, 0]])   # (Y, z) section, run along +X, 40 mm round the corner
    return side+top


def board_xyz(x, yb):
    """Board drawing (x along the connector edge, y into the board) -> body X, Z."""
    return 55.0-x, BOARD['edge_z']+yb


def board_env():
    b = BOARD; env = cube(-55, b['bottom_y']-3.0, b['edge_z'], 55, b['bottom_y']+b['h'], b['edge_z']+b['d'])   # pins 3 mm under the PCB
    keep = []        # the pads: D8 round each hole (copper keep-out D6.6; the extra 0.7 mm sits on solder mask), point toward the plate
    for x, yb in b['holes']:
        X, Z = board_xyz(x, yb); keep.append(tear_cyl(PAD_D+.1, (X, b['bottom_y']-3.01, Z), 3.02, (0, 1), down=True))
    return env-union(keep)


def frustum(poly, z_wide, z_narrow, grow):
    """45 deg frustum: poly grown by `grow` at z_wide, poly itself at z_narrow."""
    return mf.Manifold.hull(union([prism(poly.buffer(grow, quad_segs=8), z_wide, z_wide+.01), prism(poly, z_narrow-.01, z_narrow)]))


def bay_plate():
    """Body frame: outer face flush at Z = 0, inner face at Z = PLATE_T (tabs and screw bosses to TAB_T). Printed outer face down."""
    t = TRAY; zi = PLATE_T
    plate = frustum(OPEN.buffer(-PLATE_CLR, join_style='mitre'), 0.0, zi, PLATE_T)
    low = cube(-80, 0, -1, 80, BAY_Y0, TAB_T)
    # tabs: flat to the plate's thickness, then a roof that seats on the pocket roof's two X faces (its end face stays 0.3 clear)
    plate += union([prism(TAB(sx, .2).buffer(-1.3).buffer(1.3, quad_segs=8), 0, zi)+(tab_roof(sx, zi-.01, dx=-.01, dy=.3) ^ low) for sx in (-1, 1)])
    # top corners: a boss under each counterbore, cut back 0.5 mm under the body's corner corbel
    plate += union([cyl(8.4, zi-.5, TAB_T, x, y, 64)-corbel(math.copysign(1, x), zi) for x, y, z in PLATE_SCREWS if z == TOP_Z])
    fin = cube(-56.5, t['y0'], zi-.5, 56.5, t['y1'], t['z1'])
    rails = union(cube(sx*52.5-t['rail_hw'], t['y0']+.5, zi-.5, sx*52.5+t['rail_hw'], t['rail_y1'], t['z1']) for sx in (-1, 1))
    fyz = Polygon([(t['y0']+.5, t['z1']-15), (t['y0']+.5, t['z1']), (t['foot_y0'], t['z1']), (t['foot_y0'], t['z1']-15+t['y0']+.5-t['foot_y0'])])
    foot = mf.Manifold.extrude(cs(fyz), 113).transform([[0, 0, 1, -56.5], [1, 0, 0, 0], [0, 1, 0, 0]])   # rests on the bulkhead; 45 deg underside
    gusset = []                                                   # 45 deg root fillets under the fin and beside the window
    for x0, x1 in ((-56.5, -15.0), (2.0, 56.5)):
        tri = Polygon([(t['y1']-.5, zi-.5), (t['y1']+6.5, zi-.5), (t['y1']-.5, zi+6.5)])
        m = mf.Manifold.extrude(cs(tri), x1-x0); gusset.append(m.transform([[0, 0, 1, x0], [1, 0, 0, 0], [0, 1, 0, 0]]))
    pads, holes = [], []
    for x, yb in BOARD['holes']:
        X, Z = board_xyz(x, yb)
        pads.append(tear_cyl(PAD_D, (X, t['rail_y1']-1.3, Z), BOARD['bottom_y']-t['rail_y1']+1.3, (0, 1), down=True))   # D8 boss, point toward the plate; starts clear of the bore's end plane
        holes += [tear_cyl(PILOT_D, (X, BOARD['bottom_y']+.01, Z), DEPTH+.01, (0, -1)),
                  cone(PILOT_LEAD, PILOT_D-.15, 0, .7, 0, 0, 90).rotate((90, 0, 0)).translate((X, BOARD['bottom_y']+.02, Z))]   # lead-in; 90 facets and ending inside the bore so no edge lands on the bore's
    jx, jy, jd, jp = JACK; bx, by, bd, bp = BUTTON
    w, h = USB_WIN; ux, _ = board_xyz(BOARD['usb_x'], 0); uy = usb_y()
    cuts = [cyl(jd, -1, zi+1, jx, jy, 128), cyl(jp, LAND, zi+1, jx, jy, 128),
            cyl(bd, -1, zi+1, bx, by, 128), cyl(bp, LAND, zi+1, bx, by, 128),
            cube(ux-w/2, uy-h/2, -1, ux+w/2, uy+h/2, zi+1)]
    cuts += [cyl(CBORE[0], -1, CBORE[1], x, y, 64)+cyl(3.4, CBORE[1]-.1, TAB_T+1, x, y, 48) for x, y, _ in PLATE_SCREWS]
    void_yz = Polygon([(BAY_Y0, -10), (BAY_Y0, ceil_z(BAY_Y0)), (BAY_Y1, ceil_z(BAY_Y1)), (BAY_Y1, -10)]).buffer(-1.0, join_style='mitre')
    clip = mf.Manifold.extrude(cs(void_yz), 130).transform([[0, 0, 1, -65], [1, 0, 0, 0], [0, 1, 0, 0]])   # tray end bevelled 1 mm under the ceiling
    return (plate+(union([fin, rails, foot]+gusset+pads) ^ clip))-union(cuts+holes)


def usb_y(): return BOARD['bottom_y']+1.6+1.5
