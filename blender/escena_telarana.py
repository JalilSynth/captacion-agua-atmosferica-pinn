"""Escena de Blender: telaraña con rocío animada con las trayectorias del modelo físico.

Las gotas NO las inventa Blender: se leen cuadro por cuadro de resultados/trayectorias_<modo>.npz
(generado con src/telarana.py). Datos sintéticos de un modelo simplificado.

Render por consola (recomendado, usa tu GPU), desde la raíz del repo:
    blender -b -P blender/escena_telarana.py -- --render
Prueba rápida de un cuadro:
    blender -b -P blender/escena_telarana.py -- --render --cuadro 120 --muestras 32 --res 50
Abrir y ajustar a mano (cámara, luz):
    blender -P blender/escena_telarana.py -- --guardar resultados/blender/telarana.blend
    (las gotas se actualizan al mover la línea de tiempo mientras esa sesión esté abierta)

Opciones: --datos RUTA.npz  --salida CARPETA  --muestras N  --res PORCIENTO  --cpu
"""

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh  # noqa: E402  (bpy primero, como módulo de Python)
import numpy as np
from mathutils import Matrix, Vector

RAIZ = Path(__file__).resolve().parent.parent


def argumentos():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--datos", default=str(RAIZ / "resultados" / "trayectorias_nudos.npz"))
    ap.add_argument("--salida", default=str(RAIZ / "resultados" / "blender" / "cuadros"))
    ap.add_argument("--muestras", type=int, default=128)
    ap.add_argument("--res", type=int, default=100, help="porcentaje de 1920x1080")
    ap.add_argument("--cuadro", type=int, default=0, help="renderiza solo este cuadro (1..N)")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--fstop", type=float, default=0.02, help="desenfoque: menor = fondo más borroso (1 unidad = 1 mm)")
    ap.add_argument("--guardar", default="")
    return ap.parse_args(argv)


A = argumentos()
D = np.load(A.datos)
GOTAS, INICIO, CONTEO = D["gotas"], D["inicio"], D["conteo"]
SEG, RAYOS = D["seg"], D["rayos"]
N = len(CONTEO)
CON_NUDOS = "nudos" in Path(A.datos).stem


# ---------------------------------------------------------------- utilidades
def limpiar():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(nombre, color, rugosidad=0.5, transmision=0.0, ior=1.45, emision=None, fuerza=0.0):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    p = nodo(m.node_tree, "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rugosidad
    p.inputs["IOR"].default_value = ior
    p.inputs["Transmission Weight"].default_value = transmision
    if emision:
        p.inputs["Emission Color"].default_value = (*emision, 1)
        p.inputs["Emission Strength"].default_value = fuerza
    return m


def nodo(arbol, tipo):
    """Nodo por tipo: los nombres se traducen si Blender está en otro idioma."""
    return next(n for n in arbol.nodes if n.type == tipo)


def a3(x, y, z=0.0):
    """Simulación (x, y) en mm -> Blender (x, z=y): la red queda vertical, gravedad en -Z."""
    return Vector((x, z, y))


# ---------------------------------------------------------------- escena
def seda():
    cu = bpy.data.curves.new("Seda", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.008          # 8 µm de radio (seda real ~3 µm, apenas exagerada)
    cu.bevel_resolution = 2
    lineas = [(Vector((x0, 0, y0)), Vector((x0 + tx * L, 0, y0 + ty * L))) for x0, y0, tx, ty, L, _ in SEG]
    for cx, cy in RAYOS:
        lineas.append((a3(cx * 1.0, cy * 1.0), a3(cx * 14.5, cy * 14.5)))
    for a, b in [((-14, 14.5), (14, 14.5)), ((-14, 14.5), (-14, -14)), ((14, 14.5), (14, -14))]:
        lineas.append((a3(*a), a3(*b)))   # hilos de marco
    for a, b in lineas:
        sp = cu.splines.new("POLY")
        sp.points.add(1)
        sp.points[0].co = (*a, 1)
        sp.points[1].co = (*b, 1)
    ob = bpy.data.objects.new("Seda", cu)
    ob.data.materials.append(material("Seda", (0.92, 0.93, 0.95), rugosidad=0.25, transmision=0.3))
    bpy.context.collection.objects.link(ob)


def nudos():
    """Nudos de la seda: una esfera plantilla copiada con from_pydata (rápido incluso en Blender 5)."""
    tmp = bmesh.new()
    bmesh.ops.create_uvsphere(tmp, u_segments=10, v_segments=6, radius=1.0)
    base = [v.co.copy() for v in tmp.verts]
    caras = [[v.index for v in f.verts] for f in tmp.faces]
    tmp.free()
    verts, faces = [], []
    for x0, y0, tx, ty, L, nk in SEG:
        nk = int(nk)
        lam = L / nk
        rot = Vector((1, 0, 0)).rotation_difference(Vector((tx, 0, ty))).to_matrix().to_4x4()
        for k in range(nk):
            d = (k + 0.5) * lam
            m = Matrix.Translation(a3(x0 + tx * d, y0 + ty * d)) @ rot @ Matrix.Diagonal((lam * 0.22, 0.03, 0.03, 1))
            off = len(verts)
            verts.extend(m @ c for c in base)
            faces.extend([i + off for i in f] for f in caras)
    me = bpy.data.meshes.new("Nudos")
    me.from_pydata(verts, [], faces)
    me.update()
    me.shade_smooth() if hasattr(me, "shade_smooth") else [setattr(p, "use_smooth", True) for p in me.polygons]
    ob = bpy.data.objects.new("Nudos", me)
    ob.data.materials.append(bpy.data.materials["Seda"])
    bpy.context.collection.objects.link(ob)


def gotas():
    me = bpy.data.meshes.new("Gotas")
    ob = bpy.data.objects.new("Gotas", me)
    bpy.context.collection.objects.link(ob)
    agua = material("Agua", (1, 1, 1), rugosidad=0.0, transmision=1.0, ior=1.333)
    t = bpy.data.node_groups.new("GotasGN", "GeometryNodeTree")
    t.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    t.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n, l = t.nodes, t.links
    gi, go = n.new("NodeGroupInput"), n.new("NodeGroupOutput")
    esf = n.new("GeometryNodeMeshUVSphere")
    esf.inputs["Segments"].default_value = 32
    esf.inputs["Rings"].default_value = 16
    suave = n.new("GeometryNodeSetShadeSmooth")
    radio = n.new("GeometryNodeInputNamedAttribute")
    radio.data_type = "FLOAT"
    radio.inputs["Name"].default_value = "radio"
    escala = n.new("ShaderNodeVectorMath")
    escala.operation = "SCALE"
    escala.inputs[0].default_value = (1.0, 1.0, 1.08)   # gota un poco alargada por su peso
    inst = n.new("GeometryNodeInstanceOnPoints")
    mat = n.new("GeometryNodeSetMaterial")
    mat.inputs["Material"].default_value = agua
    l.new(esf.outputs["Mesh"], suave.inputs["Geometry"])
    l.new(gi.outputs["Geometry"], inst.inputs["Points"])
    l.new(suave.outputs["Geometry"], inst.inputs["Instance"])
    l.new(radio.outputs["Attribute"], escala.inputs["Scale"])
    l.new(escala.outputs["Vector"], inst.inputs["Scale"])
    l.new(inst.outputs["Instances"], mat.inputs["Geometry"])
    l.new(mat.outputs["Geometry"], go.inputs["Geometry"])
    ob.modifiers.new("Gotas", "NODES").node_group = t
    return ob


def poner_gotas(escena, *_):
    """Carga las gotas del cuadro actual (handler de cambio de cuadro)."""
    ob = bpy.data.objects.get("Gotas")
    if ob is None:
        return
    f = min(max(escena.frame_current - escena.frame_start, 0), N - 1)
    g = GOTAS[INICIO[f]:INICIO[f] + CONTEO[f]]
    me = ob.data
    me.clear_geometry()
    me.vertices.add(len(g))
    co = np.zeros((len(g), 3), np.float32)
    co[:, 0], co[:, 2] = g[:, 0], g[:, 1] - 0.25 * g[:, 2]   # cuelgan un poco bajo el hilo
    me.vertices.foreach_set("co", co.ravel())
    at = me.attributes.get("radio") or me.attributes.new("radio", "FLOAT", "POINT")
    at.data.foreach_set("value", g[:, 2].astype(np.float32))
    me.update()


def entorno():
    esc = bpy.context.scene
    mundo = bpy.data.worlds.new("Amanecer")
    esc.world = mundo
    mundo.use_nodes = True
    nt = mundo.node_tree
    cielo = nt.nodes.new("ShaderNodeTexSky")
    tipos = [i.identifier for i in cielo.bl_rna.properties["sky_type"].enum_items]
    for t in ("NISHITA", "MULTIPLE_SCATTERING", "SINGLE_SCATTERING"):   # cambia de nombre entre versiones
        if t in tipos:
            cielo.sky_type = t
            break
    for prop, val in (("sun_elevation", math.radians(4)), ("sun_rotation", math.radians(200)),
                      ("altitude", 500), ("air_density", 1.4), ("dust_density", 3.0)):
        if hasattr(cielo, prop):
            setattr(cielo, prop, val)
    fondo = nodo(nt, "BACKGROUND")
    nt.links.new(cielo.outputs["Color"], fondo.inputs["Color"])
    fondo.inputs["Strength"].default_value = 0.35
    # sol bajo detrás de la red: contraluz que enciende las gotas
    sol = bpy.data.objects.new("Sol", bpy.data.lights.new("Sol", "SUN"))
    sol.data.energy = 4.0
    sol.data.color = (1.0, 0.78, 0.6)
    sol.data.angle = math.radians(1.5)
    sol.rotation_euler = (math.radians(-80), math.radians(-25), 0)
    bpy.context.collection.objects.link(sol)
    rel = bpy.data.objects.new("Relleno", bpy.data.lights.new("Relleno", "AREA"))
    rel.data.energy = 0.08
    rel.data.size = 30
    rel.data.color = (0.7, 0.85, 1.0)
    rel.location = (-20, -40, 25)
    rel.rotation_euler = (math.radians(60), 0, math.radians(-25))
    bpy.context.collection.objects.link(rel)
    # follaje lejano desenfocado (bokeh)
    rng = np.random.default_rng(3)
    hojas = [material("Hoja", (0.05, 0.16, 0.08), 0.6), material("HojaSol", (0.35, 0.3, 0.08), 0.5,
             emision=(1.0, 0.7, 0.35), fuerza=0.6)]
    for i in range(70):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=rng.uniform(6, 22), segments=24, ring_count=12,
                                             location=(rng.uniform(-260, 260), rng.uniform(350, 700), rng.uniform(-180, 120)))
        o = bpy.context.object
        o.data.materials.append(hojas[1] if rng.random() < 0.25 else hojas[0])
    # canaleta colectora
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -15.8))
    can = bpy.context.object
    can.scale = (30, 3, 0.35)
    can.data.materials.append(material("Canaleta", (0.55, 0.6, 0.6), 0.3))


def camara():
    cam = bpy.data.objects.new("Camara", bpy.data.cameras.new("Camara"))
    bpy.context.collection.objects.link(cam)
    c = cam.data
    c.lens = 100
    c.clip_start = 0.5
    c.clip_end = 2000
    foco = bpy.data.objects.new("Foco", None)
    foco.location = (2.5, 0, 1.0)
    bpy.context.collection.objects.link(foco)
    c.dof.use_dof = True
    c.dof.focus_object = foco
    c.dof.aperture_fstop = A.fstop
    c.dof.aperture_blades = 7
    tr = cam.constraints.new("TRACK_TO")
    tr.target = foco
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    esc = bpy.context.scene
    esc.camera = cam
    # travelling lento: de plano medio a detalle de los nudos
    for f, loc in [(1, (-6, -95, 6)), (N, (5, -55, 3))]:
        cam.location = loc
        cam.keyframe_insert("location", frame=f)
    # la interpolación por defecto ya es suave (Bézier); no se toca, la API de acciones cambió en Blender 5


def render():
    esc = bpy.context.scene
    # 1 unidad de Blender = 1 mm (sin escala de unidades, para que el desenfoque sea realista a esta escala)
    esc.frame_start, esc.frame_end = 1, N
    esc.render.fps = int(json.loads(str(D["meta"])).get("fps", 24))
    esc.render.engine = "CYCLES"
    esc.cycles.samples = A.muestras
    esc.cycles.use_denoising = True
    esc.cycles.max_bounces = 16
    esc.cycles.transmission_bounces = 16
    esc.cycles.transparent_max_bounces = 16
    esc.render.resolution_x, esc.render.resolution_y = 1920, 1080
    esc.render.resolution_percentage = A.res
    try:
        esc.view_settings.view_transform = "AgX"
        looks = [i.identifier for i in esc.view_settings.bl_rna.properties["look"].enum_items]
        esc.view_settings.look = next((l for l in looks if "Medium High Contrast" in l), "None")
    except Exception as e:
        print("Ajuste de color por defecto:", e)
    esc.render.image_settings.file_format = "PNG"
    esc.render.filepath = str(Path(A.salida) / "cuadro_")
    if not A.cpu:
        try:
            pref = bpy.context.preferences.addons["cycles"].preferences
            for tipo in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
                try:
                    pref.compute_device_type = tipo
                    pref.get_devices()
                    if any(d.type == tipo for d in pref.devices):
                        for d in pref.devices:
                            d.use = d.type == tipo
                        esc.cycles.device = "GPU"
                        print("Cycles usa GPU:", tipo)
                        break
                except TypeError:
                    continue
        except Exception as e:  # sin GPU compatible
            print("GPU no disponible, se usa CPU:", e)


# ---------------------------------------------------------------- armado
limpiar()
seda()
if CON_NUDOS:
    nudos()
gotas()
entorno()
camara()
render()
bpy.app.handlers.frame_change_pre.clear()
bpy.app.handlers.frame_change_pre.append(poner_gotas)
bpy.context.scene.render.use_lock_interface = True
bpy.context.scene.frame_set(1)
print(f"Blender {bpy.app.version_string} · Escena lista: {N} cuadros, modo {'nudos' if CON_NUDOS else 'liso'}, datos {A.datos}")

if A.guardar:
    Path(A.guardar).parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(A.guardar).resolve()))
if A.render:
    Path(A.salida).mkdir(parents=True, exist_ok=True)
    esc = bpy.context.scene
    if A.cuadro:
        esc.frame_set(A.cuadro)
        esc.render.filepath = str(Path(A.salida) / f"prueba_{A.cuadro:04d}.png")
        bpy.ops.render.render(write_still=True)
    else:
        bpy.ops.render.render(animation=True)
    print("Render terminado en", A.salida)
