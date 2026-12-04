"""Blender presentation mesh with attachment frames in MuJoCo metres."""
from math import cos, pi, sin, tau

import bpy
from mathutils import Vector


def material(name, color, metal=0, rough=.35):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    shader = m.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = rough
    return m


def attach(obj, parent, pos):
    bpy.context.collection.objects.link(obj)
    obj.parent = parent
    obj.location = pos
    return obj


def frame(name, pos=(0, 0, 0), parent=None):
    obj = attach(bpy.data.objects.new(name, None), parent, pos)
    obj.empty_display_size = .02
    return obj


def surface(name, loops, mat, pos, parent, smooth=True, close=False):
    n = len(loops[0])
    verts = [v for ring in loops for v in ring]
    faces = []
    for j in range(len(loops) if close else len(loops) - 1):
        a = j * n
        b = (j + 1) % len(loops) * n
        faces.extend((a+i, a+(i+1)%n, b+(i+1)%n, b+i) for i in range(n))
    if not close:
        faces += [tuple(reversed(range(n))), tuple(range(len(verts)-n, len(verts)))]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(mat)
    mesh.update()
    obj = attach(bpy.data.objects.new(name, mesh), parent, pos)
    if smooth:
        for poly in mesh.polygons[:len(faces) if close else -2]:
            poly.use_smooth = True
    return obj


def radial(name, profile, mat, parent=None, pos=(0, 0, 0), sides=64, close=False):
    return surface(name, [[(r*cos(tau*i/sides), r*sin(tau*i/sides), z)
                          for i in range(sides)] for r,z in profile],
                   mat, pos, parent, smooth=sides>12, close=close)


def outline(sx, sy, r, z, length=8):
    pts=[]
    for cx,cy,start in [(sx/2-r,sy/2-r,0),(-sx/2+r,sy/2-r,pi/2),
                        (-sx/2+r,-sy/2+r,pi),(sx/2-r,-sy/2+r,3*pi/2)]:
        for j in range(length+1):
            a=start+(pi/2)*j/length
            pts.append((cx+r*cos(a),cy+r*sin(a),z))
    return pts


def panel(name, pos, size, radius, mat, parent=None, bevel=.001):
    x,y,h=size
    b=min(bevel, radius*.75, h*.25)
    loops=[outline(x-2*d,y-2*d,radius-d,z)
           for d,z in [(b,-h/2),(b*.28,-h/2+b*.28),(0,-h/2+b),
                       (0,h/2-b),(b*.28,h/2-b*.28),(b,h/2)]]
    return surface(name,loops,mat,pos,parent)


def line(name, points, radius, mat, parent=None):
    curve=bpy.data.curves.new(name,'CURVE')
    curve.dimensions='3D'
    curve.resolution_u=10
    curve.bevel_depth=radius
    curve.bevel_resolution=3
    curve.use_fill_caps=True
    path=curve.splines.new('BEZIER')
    path.bezier_points.add(len(points)-1)
    for bp,p in zip(path.bezier_points,points):
        bp.co=p
        bp.handle_left_type=bp.handle_right_type='AUTO'
    curve.materials.append(mat)
    return attach(bpy.data.objects.new(name,curve),parent,(0,0,0))


def bolts(parent, points, radius, metal, socket):
    # Turned socket screws with an internal hexagonal drive.
    for x,y,z in points:
        radial("Socket cap",[(radius*.86,0),(radius,.0005),(radius,.0018),
                             (radius*.86,.0022)],metal,parent,(x,y,z),32)
        radial("Hex drive",[(radius*.49,.0022),(radius*.49,.00225)],
               socket,parent,(x,y,z),6)


def bench(p):
    al, charcoal, deck=p['al'],p['dark'],p['deck']
    panel('Work surface',(.30,0,.044),(.84,.73,.032),.013,deck,bevel=.002)
    # Extruded T-slot cross-section, including the undercuts in each face.
    def beam(name, start, end, width):
        h=width/2
        side=[(-h+.001,h),(-.004,h),(-.004,h-.002),(-.007,h-.002),
              (-.007,h-.004),(-.004,h-.007),(.004,h-.007),(.007,h-.004),
              (.007,h-.002),(.004,h-.002),(.004,h),(h-.001,h)]
        points=[]
        for k in range(4):
            a=k*pi/2
            points.extend((x*cos(a)-y*sin(a),x*sin(a)+y*cos(a)) for x,y in reversed(side))
        axis=Vector(end)-Vector(start)
        obj=surface(name,[[(x,y,z) for x,y in points] for z in (0,axis.length)],
                    al,start,None,smooth=False)
        obj.rotation_euler=axis.to_track_quat('Z','Y').to_euler()
    for y in (-.34,.34):
        beam("T-slot stretcher",(-.105,y,.006),(.705,y,.006),.042)
    for x in (-.084,.684):
        beam("Crossmember",(x,-.318,.006),(x,.318,.006),.042)
        for y in (-.34,.34):
            beam("Table standard",(x,y,-.42),(x,y,-.015),.042)
    for y in (-.29,.335):
        for x in (.06,.33,.60):
            radial('Optical calibration target',[(.010,0),(.010,.00035)],p['fid'],
                   pos=(x,y,.060))
    bolts(None,[(x,y,.060) for x in (-.085,.682) for y in (-.34,.34)],
          .0034,al,charcoal)


def pedestal(p):
    paint, dark, al=p['paint'],p['dark'],p['al']
    panel("Base isolator",(0,0,.065),(.160,.150,.010),.018,dark)
    panel("Machined mounting flange",(0,0,.074),(.158,.148,.010),.018,al)
    bolts(None,[(x,y,.079) for x in (-.062,.062) for y in (-.057,.057)],.006,al,dark)
    # Tapered rear column, cast foot and overhanging bearing carrier.
    rings=[(.144,.131,.028,.079),(.144,.131,.028,.087),(.138,.125,.030,.096),
           (.115,.108,.029,.119),(.101,.096,.023,.149),(.093,.090,.022,.382),
           (.100,.094,.024,.410),(.106,.101,.029,.423),(.106,.101,.029,.432)]
    surface("Column casting",[outline(*r) for r in rings],paint,(0,0,0),None)
    for side in (-1,1):
        # Separate access plates and recessed vertical cooling fins.
        cover=panel("Service cover",(-.002,side*.047,.264),(.066,.234,.003),
                    .012,dark,bevel=.0007)
        cover.rotation_euler.x=pi/2
        for i in range(-3,4):
            fin=panel("Heat sink fin",(-.002+i*.008,side*.050,.266),(.0033,.200,.005),
                      .0016,p['graphite'],bevel=.0007)
            fin.rotation_euler.x=pi/2
    radial("Shoulder bearing seat",[(.051,.426),(.056,.433),(.056,.444),(.052,.446)],
           dark)
    radial("Bearing race",[(.051,.445),(.051,.449),(.048,.451)],al)
    radial("Rotary interface",[(.048,.449),(.048,.457)],dark)


def casting(name, parent, stations, mat):
    """Loft rounded rectangular Y/Z profiles along the link's local X axis."""
    loops = []
    for x, width, bottom, top in stations:
        height = top - bottom
        radius = min(width, height) * .30
        section = outline(width, height, radius, 0)
        loops.append([(x, y, z + (bottom + top) / 2) for y, z, _ in section])
    return surface(name, loops, mat, (0, 0, 0), parent)


def arms(parts, p):
    shoulder, elbow = parts['shoulder'], parts['elbow']
    slide, stage, tool = parts['slide'], parts['lift_stage'], parts['tool']
    coat, alloy, dark = p['paint'], p['al'], p['dark']
    blue = material("Deep cobalt powder coat", (.022, .075, .37), .32, .33)
    trim = material("Anodized slate", (.078, .11, .15), .73, .31)

    # Cast flanks rise at the motor, waist in the middle and flare at the joint.
    casting("Shoulder monocoque", shoulder, [
        (-.055,.064,-.043,.014),(-.047,.107,-.047,.023),
        (-.016,.125,-.048,.035),(.044,.121,-.045,.039),
        (.093,.087,-.031,.028),(.197,.066,-.019,.013),
        (.268,.077,-.020,.012),(.307,.088,-.022,.016),
        (.340,.068,-.020,.012),(.355,.042,-.013,.007)], coat)
    radial("Shoulder spindle plate",[(.047,.034),(.047,.038),(.040,.041)],trim,shoulder)
    bolts(shoulder,[(x,y,.039) for x,y in ((-.028,0),(.028,0),(0,.028),(0,-.028))],
          .003,alloy,dark)
    for side in (-1,1):
        line("Shoulder side joint",[(.038,side*.060,-.015),(.095,side*.043,-.011),
             (.194,side*.033,-.006),(.254,side*.037,-.005)],.0016,trim,shoulder)

    radial("Elbow servo bearing",[(.042,.004),(.047,.010),(.047,.022),
           (.044,.026),(.043,.043)],trim,elbow)
    casting("Forearm drive housing", elbow, [
        (-.042,.062,.027,.074),(-.032,.094,.024,.085),
        (.005,.103,.024,.094),(.045,.099,.027,.091),
        (.085,.078,.038,.074),(.157,.059,.042,.063),
        (.216,.060,.036,.064),(.253,.078,.025,.072),
        (.285,.083,.022,.074),(.314,.058,.028,.069)], blue)
    radial("Elbow encoder recess",[(.036,.090),(.035,.094),(.032,.095)],dark,elbow)
    radial("Encoder cover",[(.031,.094),(.031,.096),(.028,.098)],alloy,elbow)
    # Bundled pneumatic line protected by the upper link; moves in its own link frame.
    line("Vacuum line",[(.026,0,.094),(.058,-.019,.106),(.094,-.024,.099),
         (.143,-.020,.083),(.195,-.020,.082),(.247,-.018,.100),
         (.262,-.015,.108)],.0044,dark,elbow)
    for x in (.116,.203):
        panel("Hose keeper",(x,-.019,.082),(.008,.014,.013),.003,trim,elbow)

    # Compact linear-axis cartridge with a rectangular motor fairing and visible guides.
    panel("Quill drive",(.279,0,.117),(.063,.070,.137),.017,trim,elbow,bevel=.004)
    panel("Quill cowl",(.277,0,.178),(.064,.071,.036),.017,blue,elbow,bevel=.006)
    for side in (-1,1):
        plate=panel("Cartridge side cover",(.278,side*.035,.127),
                    (.046,.081,.0025),.007,alloy,elbow)
        plate.rotation_euler.x=pi/2
    radial("Guide bush",[(.021,.012),(.024,.014),(.024,.021),(.019,.026)],trim,elbow,(.28,0,0))
    radial("Telescoping sleeve",[(.014,-.009),(.014,.212)],alloy,stage)
    radial("Wiper seal",[(.015,-.012),(.016,-.009),(.016,-.005)],dark,stage)
    radial("Ground spindle",[(.0085,-.003),(.0085,.208)],p['steel'],slide)

    # Offset vacuum manifold, enclosed guide and shallow seal on the logged contact plane.
    panel("Coupler flange",(0,0,.022),(.055,.043,.012),.009,trim,tool,bevel=.002)
    panel("Vacuum tool body",(0,0,.005),(.051,.040,.027),.008,alloy,tool,bevel=.003)
    panel("Valve cover",(0,-.020,.005),(.034,.003,.017),.0013,blue,tool)
    bolts(tool,[(x,y,.028) for x in (-.019,.019) for y in (-.013,.013)],.0026,alloy,dark)
    for x,r,h,mat in [(.021,.005,.008,trim),(.029,.0054,.004,alloy)]:
        fitting=radial("Pneumatic union",[(r,0),(r,h)],mat,tool,(x,0,.006),sides=12)
        fitting.rotation_euler.y=pi/2
    line("PU service loop",[(.032,0,.006),(.040,0,.011),(.041,0,.034),
         (.035,0,.047),(.016,0,.043),(.009,0,.040)],.0028,dark,tool)
    # A smooth cartridge hides the guide above the short polished stem.
    panel("Anodized guide cartridge",(0,0,-.014),(.030,.025,.016),.005,trim,tool,bevel=.002)
    radial("Ground guide stem",[(.007,-.027),(.007,-.020)],p['steel'],tool)
    radial("Vacuum pad shoe",[(.016,-.034),(.016,-.031),(.011,-.026),
           (.008,-.025)],alloy,tool)
    # The single sealing skirt terminates at the original contact plane.
    profile=[(.014,-.032),(.018,-.035),(.022,-.0385),(.022,-.040),
             (.018,-.040),(.012,-.035),(.011,-.032)]
    radial("Flat vacuum skirt",list(reversed(profile)),p['rubber'],tool,close=True)


def tote(parent,p):
    # One nested, drafted injection-moulded shell with a rolled stacking rim.
    sections=[(.206,.170,.011,.061),(.211,.174,.013,.063),(.213,.176,.013,.068),
              (.225,.183,.014,.119),(.230,.188,.015,.121),(.230,.188,.015,.1275),
              (.228,.186,.014,.130),(.214,.174,.011,.130),(.210,.170,.010,.128),
              (.207,.167,.010,.119),(.199,.159,.010,.076),(.196,.156,.010,.072)]
    surface("Moulded tote", [outline(*r) for r in sections], p['tote'],(0,0,0),parent)
    for s in (-1,1):
        for x in (-.080,-.049,.049,.080):
            rib=panel("Tote anti-buckling rib",(x,s*.089,.094),
                      (.0035,.050,.004),.0014,p['tote'])
            rib.parent=parent
            rib.rotation_euler.x=s*1.50
        # Moulded hand grip, dark underside beneath raised stacking lip.
        grip=panel("Tote grip recess",(0,s*.092,.115),
                   (.067,.011,.0015),.0048,p['grip'],parent)
        grip.rotation_euler.x=pi/2
        lip=panel("Tote handle lip",(0,s*.094,.119),
                  (.071,.005,.004),.002,p['tote'],parent)
    panel("Interior floor", (0,0,.0715), (.197,.157,.001), .009,p['tote'],parent)


def ink(name,pos,size,mat,parent,angle=0):
    obj=panel(name,pos,size,min(size[0],size[1])*.04,mat,parent,bevel=.00001)
    obj.rotation_euler.z=angle
    return obj


def print_text(parent,txt,pos,rotation,size,mat):
    data=bpy.data.curves.new('Package printing','FONT')
    data.body=txt
    data.size=size
    data.materials.append(mat)
    obj=attach(bpy.data.objects.new('Carton print '+txt,data),parent,pos)
    obj.rotation_euler=rotation


def package(parent,kind,p):
    board=p['red'] if kind in 'ab' else p['green']
    panel('Printed folding carton',(0,0,0),(.064,.052,.050),.0012,board,parent,bevel=.0007)
    # Source observing camera sees one stripe, two stripes or a cross on top.
    if kind=='u':
        for a,z in [(-.68,.02503),(.68,.02509)]:
            ink('Cross marking',(0,0,z),(.061,.009,.00004),p['paper'],parent,a)
    else:
        for y in ((0,) if kind=='a' else (-.010,.010)):
            ink('Stripe marking',(0,y,.02503),(.063,.013 if kind=='a' else .0065,.00004),
                p['paper'],parent)
    # Natural board band wraps all four faces; the back has a bonded overlap.
    surface("Carton lower stock", [outline(.06416,.05216,.0012,z)
                                   for z in (-.0245,.0135)],
            p['board'],(0,0,0),parent)
    surface("Ink register rule",[outline(.06420,.05220,.0012,z)
                                  for z in (.0103,.0114)],board,(0,0,0),parent)
    panel("Glue flap seam",(.026,.02614,-.0055),(.005,.00016,.037),
          .00007,p['fold'],parent,bevel=.000015)
    label={'a':'RED / A','b':'RED / B','u':'UNSORTED'}[kind]
    for pos,rot in [((-.026,-.02614,.0001),(pi/2,0,0)),
                    ((.03214,-.021,.0001),(pi/2,0,pi/2))]:
        print_text(parent,label,pos,rot,.0064,p['ink'])
        print_text(parent,'PICKLOOP', (pos[0],pos[1],.017),rot,.0033,p['paper'])
        print_text(parent,'SORTATION SAMPLE', (pos[0],pos[1],-.0056),rot,.0024,p['ink'])
    # Printed handling bars and a thin closing crease towards the carton foot.
    for x,w in [(-.026,.0004),(-.0248,.0012),(-.0229,.0005),(-.0217,.0009),
                (-.0198,.0012),(-.0178,.0004),(-.0167,.0004),(-.0153,.0009)]:
        panel("Carton handling mark",(x,-.02615,-.0158),(w,.00006,.006),
              .00002,p['ink'],parent,bevel=.000005)
    panel("Side folding crease",(.03213,.0207,-.006),(.00005,.00065,.036),
          .00002,p['fold'],parent,bevel=.000005)


def build_cell():
    """Create the cell. Animate returned local frames directly from recorded q."""
    paint=material("Pearl grey powder coat",(.61,.675,.72),.28,.33)
    p=dict(paint=paint,
           al=material("Machined aluminium",(.53,.58,.62),.86,.27),
           steel=material("Ground stainless steel",(.55,.62,.66),.94,.21),
           graphite=material("Graphite casting",(.064,.079,.085),.65,.29),
           dark=material("Interface seals",(.014,.019,.021),.08,.42),
           rubber=material("Graphite polyurethane",(.033,.042,.050),.02,.45),
           deck=material("Satin work surface",(.27,.31,.32),.44,.36),
           tote=material("Deep petrol polypropylene",(.036,.117,.131),.06,.35),
           grip=material("Tote handle underside",(.017,.045,.049),.04,.45),
           fid=material("Optical reference enamel",(.32,.015,.20),.04,.36),
           red=material("Vermilion printed board",(.49,.014,.021),0,.50),
           green=material("Fern printed board",(.019,.305,.049),0,.50),
           board=material("Warm unbleached carton stock",(.72,.66,.51),0,.66),
           fold=material("Folded carton edge",(.52,.46,.34),0,.65),
           ink=material("Packaging ink",(.043,.044,.038),0,.52),
           paper=material("Uncoated cream print",(.89,.88,.79),0,.53))
    rubber=p['rubber'].node_tree.nodes.get("Principled BSDF")
    rubber.inputs['Transmission Weight'].default_value=.02
    rubber.inputs['IOR'].default_value=1.42
    parts={}
    parts['shoulder']=frame('Shoulder pivot',(0,0,.50))
    parts['elbow']=frame('Elbow pivot',(.32,0,0),parts['shoulder'])
    for name in ('slide','lift_stage'):
        parts[name]=frame(name,(.28,0,0),parts['elbow'])
    parts['tool']=frame('Wrist pivot',parent=parts['slide'])
    bench(p)
    pedestal(p)
    arms(parts,p)
    parts['tote']=frame("Tote fixture",(.38,.22,0))
    tote(parts['tote'],p)
    for kind,xy in zip('abu',[(.34,-.19),(.49,-.16),(.20,-.12)]):
        parent=frame('Parcel '+kind,(*xy,.085))
        parts['parcel_'+kind]=parent
        package(parent,kind,p)
    return parts
