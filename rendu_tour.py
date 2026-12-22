# Tour 360° d'un modèle .glb en images WebP à fond transparent (Blender 5.3)
# ATTENTION : le script vide la scène ouverte. Lancez-le dans un nouveau fichier.
import bpy, math, os
from mathutils import Vector

# ----- À MODIFIER -----
SITE = r"C:\chemin\vers\site"
NOM = "flight-controller"   # nom du dossier dans renders
MODELE = os.path.join(SITE, "models", NOM + ".glb")
SORTIE = os.path.join(SITE, "renders", NOM)
APERCU = False       # True : une seule image pour régler ; False : le tour complet
IMAGES = 180
LARGEUR, HAUTEUR = 1200, 750
SAMPLES = 32
ELEVATION = 28       # angle de la caméra, en degrés
# ----------------------

if not os.path.isfile(MODELE):
    raise FileNotFoundError("Modèle introuvable : " + MODELE)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.import_scene.gltf(filepath=MODELE)
for o in list(bpy.context.scene.objects):
    if o.type in {'CAMERA', 'LIGHT'}:
        bpy.data.objects.remove(o, do_unlink=True)

scene = bpy.context.scene
bpy.context.view_layer.update()

# Centrage et mise à l'échelle (rayon = 1)
pts = [o.matrix_world @ Vector(c) for o in scene.objects if o.type == 'MESH' for c in o.bound_box]
mini = Vector([min(p[i] for p in pts) for i in range(3)])
maxi = Vector([max(p[i] for p in pts) for i in range(3)])
centre, echelle = (mini + maxi) / 2, 2 / (maxi - mini).length

tops = [o for o in scene.objects if o.parent is None]
racine = bpy.data.objects.new("Tour", None)
scene.collection.objects.link(racine)
racine.location = centre
bpy.context.view_layer.update()
for o in tops:
    o.parent = racine
    o.matrix_parent_inverse = racine.matrix_world.inverted()
racine.location = (0, 0, 0)
racine.scale = (echelle,) * 3
sol_z = (mini.z - centre.z) * echelle

def viser(obj, position):
    obj.location = position
    obj.rotation_euler = (-Vector(position)).to_track_quat('-Z', 'Y').to_euler()

# Caméra
cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
scene.collection.objects.link(cam)
cam.data.lens = 70
angle_y = 2 * math.atan(18 / 70 * HAUTEUR / LARGEUR)
dist = 0.92 / math.sin(angle_y / 2)
a = math.radians(ELEVATION)
viser(cam, (0, -dist * math.cos(a), dist * math.sin(a)))
scene.camera = cam

# Studio : trois grandes boîtes à lumière
for nom, pos, puissance, taille in [("Principale", (-3, -3, 4), 150, 4),
                                    ("Debouchage", (4, -2, 1.5), 60, 4),
                                    ("Contour", (1, 4, 3), 180, 1.5)]:
    data = bpy.data.lights.new(nom, 'AREA')
    data.energy, data.size = puissance, taille
    lum = bpy.data.objects.new(nom, data)
    scene.collection.objects.link(lum)
    viser(lum, pos)

world = scene.world or bpy.data.worlds.new("Studio")
scene.world = world
world.use_nodes = True
fond = world.node_tree.nodes.get("Background")
if fond:
    fond.inputs["Color"].default_value = (0.8, 0.8, 0.82, 1)
    fond.inputs["Strength"].default_value = 0.3

# Sol invisible qui ne garde que l'ombre
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, sol_z - 0.002))
bpy.context.object.is_shadow_catcher = True

# Rendu
scene.render.engine = 'CYCLES'
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.cycles.adaptive_threshold = 0.03
scene.render.use_persistent_data = True   # ne recharge pas la scène à chaque image
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for type_gpu in ('OPTIX', 'CUDA', 'HIP', 'METAL', 'ONEAPI'):
        try:
            prefs.compute_device_type = type_gpu
        except TypeError:
            continue
        prefs.get_devices()
        if any(d.type == type_gpu for d in prefs.devices):
            for d in prefs.devices:
                d.use = d.type == type_gpu
            scene.cycles.device = 'GPU'
            print("Rendu sur GPU :", type_gpu)
            break
except Exception as e:
    print("GPU non configuré, rendu sur processeur :", e)

r = scene.render
r.resolution_x, r.resolution_y, r.resolution_percentage = LARGEUR, HAUTEUR, 100
r.film_transparent = True
r.image_settings.file_format = 'WEBP'
r.image_settings.color_mode = 'RGBA'
r.image_settings.quality = 85
try:
    scene.view_settings.view_transform = 'Khronos PBR Neutral'
except TypeError:
    pass

os.makedirs(SORTIE, exist_ok=True)
for i in range(1 if APERCU else IMAGES):
    racine.rotation_euler.z = 2 * math.pi * i / IMAGES
    r.filepath = os.path.join(SORTIE, f"{i:02d}.webp")
    bpy.ops.render.render(write_still=True)
    print(f"Image {i + 1} terminée")
print("Fini :", SORTIE)