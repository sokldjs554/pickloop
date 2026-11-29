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


def shell(name, parent, length, radii, rings, mat, pos=(0,0,0)):
    # Each station changes the inset of the casting on its way to the crown.
    def ring(inset,z):
        pts=[]
        for cx,r,start in [(length,radii[1],-pi/2),(0,radii[0],pi/2)]:
            for i in range(33):
                angle=start+pi*i/32
                pts.append((cx+(r-inset)*cos(angle),(r-inset)*sin(angle),z))
        return pts
    return surface(name,[ring(*r) for r in rings],mat,pos,parent)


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


def arms(parts,p):
    sh,el,slide,tool,stage=[parts[n] for n in ('shoulder','elbow','slide','tool','lift_stage')]
    paint, dark, al, graphite=p['paint'],p['dark'],p['al'],p['graphite']
    shell("Shoulder lower casting",sh,.32,(.060,.043),
          [(.008,-.045),(.004,-.044),(0,-.039),(0,-.023),(.002,-.020)],graphite)
    shell("Shoulder cover seam",sh,.32,(.060,.043),[(.002,-.021),(.002,-.018)],dark)
    shell("Shoulder pressure casting",sh,.32,(.060,.043),
          [(.001,-.018),(0,-.016),(.0005,-.009),(.004,.005),(.011,.016),
           (.015,.018)],paint)
    # Integral narrow inspection hatch with a continuous recessed joint.
    shell("Shoulder hatch gasket",sh,.169,(.028,.020),[(0,.0177),(0,.0194)],
          dark,(.052,0,0))
    shell("Shoulder inspection hatch",sh,.169,(.027,.019),
          [(0,.0192),(.0007,.0208),(.002,.0212)],p['inset'],(.052,0,0))
    bolts(sh,[(.050,y,.0212) for y in (-.019,.019)]+[(.213,y,.0212) for y in (-.012,.012)],
          .0023,al,dark)
    radial("Elbow radial seal",[(.041,.017),(.043,.020),(.043,.025),(.040,.027)],dark,el)
    radial("Elbow polished race",[(.040,.025),(.040,.030)],al,el)
    shell("Forearm load frame",el,.28,(.047,.034),
          [(.004,.029),(0,.032),(0,.044),(.001,.047)],graphite)
    shell("Forearm enclosure",el,.28,(.047,.034),
          [(0,.047),(0,.054),(.003,.065),(.010,.074),(.015,.076)],paint)
    shell("Forearm service seam",el,.145,(.019,.014),[(0,.0758),(0,.0768)],
          dark,(.068,0,0))
    shell("Forearm service hatch",el,.145,(.018,.013),
          [(0,.0768),(.001,.078)],p['inset'],(.068,0,0))
    radial("Elbow access lid",[(.032,.075),(.034,.077),(.033,.079),(.031,.080)],
           graphite,el)
    bolts(el,[(.025*cos(i*tau/6),.025*sin(i*tau/6),.080) for i in range(6)],.002,al,dark)
    base=(.28,0,0)
    radial("Spline guide housing",[(.024,-.017),(.028,-.012),(.028,.075),(.029,.078),
           (.029,.086),(.025,.091),(.022,.200),(.025,.205),(.025,.215),(.022,.219)],
           graphite,el,base)
    for z in (-.019,.089,.204,.218):
        radial("Guide retaining collar",[(.023,z),(.024,z+.001),(.024,z+.004),
                (.023,z+.005)],al,el,base)
    radial("Guide wiper",[(.022,.222),(.020,.225),(.015,.2255)],dark,el,base)
    for z in (.106,.120,.134,.148,.162,.176,.190):
        radial("Guide machined ridge",[(.023,z),(.024,z+.001),(.024,z+.003),
                                     (.023,z+.004)],graphite,el,base)
    radial("Telescoping lift sleeve",[(.015,-.010),(.015,.216)],al,stage)
    radial("Lift sleeve dust seal",[(.016,-.011),(.016,-.006),(.015,-.004)],dark,stage)
    radial("Ground hollow spindle",[(.009,-.010),(.009,.208)],p['steel'],slide)
    line("Spindle spline",[(.0088,0,.015),(.0088,0,.205)],.0005,graphite,slide)
    radial("Wrist spindle collet",[(.011,.001),(.014,.003),(.014,.008),
                                  (.012,.010),(.011,.016)],al,tool)
    radial("Vacuum cartridge",[(.013,-.018),(.018,-.016),(.018,-.014),(.020,-.012),
                           (.020,-.001),(.017,.002),(.013,.002)],graphite,tool,sides=12)
    radial("Cup retaining nut",[(.010,-.022),(.013,-.021),(.013,-.017),
                               (.011,-.015)],al,tool,sides=6)
    # Hollow elastomer bellows; the lip ends on the recorded tool contact plane.
    cup=[(.009,-.019),(.010,-.020),(.010,-.023),(.013,-.024),
         (.0134,-.0252),(.010,-.0270),(.0098,-.0277),(.0154,-.0302),
         (.0157,-.0316),(.0111,-.0332),(.011,-.034),(.0176,-.0382),
         (.0178,-.0394),(.0174,-.040),(.0155,-.040),(.0094,-.035),
         (.0087,-.032),(.008,-.027),(.006,-.024),(.006,-.019)]
    radial("Vacuum bellows and sealing lip",list(reversed(cup)),p['rubber'],tool,close=True)
    for x,r,length,mat in [(.017,.005,.009,al),(.026,.0046,.0035,dark),
                            (.029,.005,.0025,p['inset'])]:
        fitting=radial("Push-in vacuum fitting",[(r,0),(r,length)],mat,tool,(x,0,-.007))
        fitting.rotation_euler.y=pi/2
    line("Vacuum return tube",[(.030,0,-.007),(.035,0,-.006),(.037,0,0),
         (.036,0,.015),(.031,0,.022),(.019,0,.024),(.010,0,.024)],.0026,dark,tool)
    radial("Spindle feed collar",[(.010,.019),(.011,.020),(.011,.027),
                                 (.010,.028)],graphite,tool)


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
    paint=material("Warm ceramic powder coat",(.65,.64,.585),.18,.30)
    p=dict(paint=paint,inset=material("Access panel enamel",(.49,.49,.45),.26,.32),
           al=material("Machined aluminium",(.53,.58,.62),.86,.27),
           steel=material("Ground stainless steel",(.55,.62,.66),.94,.21),
           graphite=material("Graphite casting",(.064,.079,.085),.65,.29),
           dark=material("Interface seals",(.014,.019,.021),.08,.42),
           rubber=material("Smoky amber elastomer",(.33,.128,.048),.04,.33),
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
    rubber.inputs['Transmission Weight'].default_value=.18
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
