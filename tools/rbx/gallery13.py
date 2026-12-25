"""Geometría original en studs. Los mismos tamaños y ejes alimentan Studio y Blender."""
import math
import shutil
import subprocess
import xml.etree.ElementTree as ET

from . import meter14, perf14, audioplan as ap, gameplan as gp, toolchain as tc


def forms(cfg):
    result=[]
    accent,secondary=cfg["palette"]["accent"],cfg["palette"]["secondary"]
    ink,brass,cream="1C303D","D9A260","FFF0CD"
    def part(name, xyz, size, color, kind="block", material="Metal", angle=0):
        result.append(dict(name=name, pos=list(xyz),size=list(size),color=color,kind=kind,material=material,angle=angle))
    def drum(name,x,y,z,r,h,color):
        part(name,(x,y,z),(h,r*2,r*2),color,"cylinder",angle=90)
    if cfg["venue"]=="restaurant":
        # Carrito de aguas frescas, ruedas con tapacubos y dos dispensadores con grifo.
        for x in (-1.85,1.85):
            for z in (-.95,.95):
                part("Llanta",(x,.55,z),(.22,1.1,1.1),ink,"cylinder")
                part("Buje",(x,.55,z),(.28,.53,.53),brass,"cylinder")
            part("Puntal",(x,3.52,-.85),(.14,4.7,.14),brass)
        part("Carro",(0,1.66,0),(4.6,1.55,2.35),"356561",material="Wood")
        part("Cubierta",(0,2.48,0),(4.92,.2,2.65),cream)
        for j in range(-2,3):
            part("Listón",(j*.8,1.64,1.19),(.68,1.25,.12),"4A837C",material="Wood")
        for x,color in ((-1.1,"C44D48"),(1.1,"EEA733")):
            drum("Pie",x,2.77,0,.71,.39,ink)
            drum("Vitrolero",x,3.64,0,.66,1.35,color)
            drum("Tapa",x,4.36,0,.73,.15,brass)
            drum("Asa",x,4.53,0,.16,.2,cream)
            part("Grifo",(x,3.15,.77),(.15,.16,.45),brass)
            part("Llave",(x,3.33,.87),(.28,.29,.12),ink)
        for j in range(-4,5):
            color=cream if j%2 else "D94B39"
            part("Lona",(j*.58,5.91,0),(.581,.18,3.1),color,material="Fabric")
            part("Faldón",(j*.58,5.62,1.45),(.581,.48,.17),color,material="Fabric")
    elif cfg["venue"]=="tycoon":
        # Refrigerador de precisión con dos turbinas, rejillas y tubería de retorno.
        part("Skid",(0,.19,0),(5.2,.38,3.2),ink)
        part("Cuerpo",(0,3.23,0),(4.1,5.8,2.6),"477283")
        for x in (-2.19,2.19):
            drum("Tubo",x,3.16,.42,.15,5.6,brass)
            for y in (1.05,3.3,5.76):
                drum("Abrazadera",x,y,.42,.23,.19,ink)
        for y in (1.85,4.35):
            part("Rejilla",(0,y,1.34),(2.4,2.4,.15),ink)
            for j in range(6):
                angle=j*60+cfg["seed"]%60
                a=math.radians(angle)
                part("Aspa",(.7*math.cos(a),y+.7*math.sin(a),1.5),
                     (.93,.34,.14),"7EADBB",angle=angle+23)
            part("Motor",(0,y,1.6),(.65,.65,.27),secondary,"ball")
            for x in (-1.66,1.66):
                for j in range(-3,4):
                    part("Radiador",(x,y+j*.24,1.37),(.41,.09,.13),ink)
        part("Indicador",(0,5.91,1.32),(3.4,.08,.06),accent,material="Neon")
    else:
        # Bomba de salmuera con depósito a presión y rueda de válvula.
        drum("Cimiento",0,.21,0,1.75,.42,"3C4148")
        drum("Tanque",0,3.1,0,1.32,5.42,"416461")
        part("Bóveda",(0,5.78,0),(2.64,1.92,2.64),"527470","ball")
        for y in (.75,2.3,4.83,5.81):
            drum("Junta",0,y,0,1.43,.19,ink)
        for x in (-1.9,1.9):
            drum("Presión",x,2,0,.22,4,"AD613D")
            drum("Sello",x,.38,0,.35,.4,ink)
            part("Racor",(x*.63,4,0),(2.03,.46,.46),"AD613D","cylinder")
        for j in range(12):
            a=math.radians(j*30)
            part("Volante",(.93*math.cos(a),3.5+.93*math.sin(a),1.64),
                 (.51,.14,.12),"B8392D",angle=j*30+90)
        for j in range(3):
            part("Radio",(0,3.5,1.64),(1.76,.09,.14),"B8392D",angle=j*60)
        part("Rosca",(0,3.5,1.51),(.45,.45,.7),brass)
        part("Testigo",(0,6.78,0),(.38,.52,.38),accent,"ball","Neon")
    return result


def model(parts,lite=False):
    if not 1<=len(parts)<=80:
        raise ValueError("Presupuesto de utilería excedido.")
    root=ET.Element("roblox",version="4")
    group=ET.SubElement(root,"Item",{"class":"Model","referent":"RBX0"})
    ET.SubElement(ET.SubElement(group,"Properties"),"string",name="Name").text="Set"
    positions=((1,1),(-1,-1),(1,-1),(-1,1))
    for quadrant,(sx,sz) in enumerate(positions[:1] if lite else positions):
        for i,b in enumerate(parts):
            x,y,z=b["pos"]
            if min(b["size"])<=0 or max(abs(x),abs(z))>3 or not 0<=y<=11:
                raise ValueError("Pieza fuera del decorado.")
            item=ET.SubElement(group,"Item",{"class":"Part","referent":f"RBX{1+i+quadrant*100}"})
            p=ET.SubElement(item,"Properties")
            ET.SubElement(p,"string",name="Name").text=b["name"]
            for name,value in (("Anchored","true"),("CanCollide","false"),("CanQuery","false"),("CanTouch","false")):
                ET.SubElement(p,"bool",name=name).text=value
            ET.SubElement(p,"token",name="shape").text=str({"block":1,"ball":0,"cylinder":2}[b["kind"]])
            ET.SubElement(p,"token",name="Material").text=str({"Neon":288,"Metal":1088,"Fabric":1312,"Wood":512}[b["material"]])
            ET.SubElement(p,"Color3uint8",name="Color3uint8").text=str(int("FF"+b["color"],16))
            size=ET.SubElement(p,"Vector3",name="size")
            for k,v in zip("XYZ",b["size"]):
                ET.SubElement(size,k).text=str(v)
            f=ET.SubElement(p,"CoordinateFrame",name="CFrame")
            a=math.radians(b["angle"])
            c,s,d=math.cos(a),math.sin(a),-sz
            for k,v in zip(["X","Y","Z","R00","R01","R02","R10","R11","R12","R20","R21","R22"],
                           [sx*26+d*x,y,sz*20+d*z,d*c,-d*s,0,s,c,0,0,0,d]):
                ET.SubElement(f,k).text=str(round(v,7))
    return ET.tostring(root,encoding="utf-8")


def install(out,cfg):
    parts=forms(cfg)
    path=out/"art"
    ap.save(path/"shape.json",parts)
    lite=cfg.get("lite",False)
    tc.write(path/"Set.rbxmx",model(parts,lite))
    project=gp.read(out/"default.project.json")
    project["tree"]["Workspace"]={"$className":"Workspace","Details":{"$path":"art/Set.rbxmx"}}
    ap.save(out/"default.project.json",project)
    return dict(pieces=(1 if lite else 4)*len(parts),materials=sorted({b["material"] for b in parts}),
                geometry=gp.digest(parts),origin="local",visual_review="pending")


def render(out):
    executable=shutil.which("blender")
    if not executable:
        raise ValueError("El render solicitado necesita Blender local.")
    meter14.run([executable,"-b","--factory-startup","--disable-autoexec","-t",str(min(2, perf14.workers())),
                    "--python-exit-code","1","--python",str(tc.ROOT/"tools/venue/render.py"),
                    "--",str(out/"art")],timeout=180,check=True,stdout=subprocess.PIPE)
    images=[out/"art"/f"view{i}.png" for i in range(3)]
    if not all(p.read_bytes().startswith(b"\x89PNG") and p.stat().st_size>2048 for p in images):
        raise ValueError("Incompleta la revisión del modelo.")
    from . import eyes
    review=eyes.inspect_views({p.stem:p for p in images})
    if review["issues"]:
        raise ValueError(str(review["issues"]))
    ap.save(out/"art"/"views.json",review)
    return [p.name for p in images]
