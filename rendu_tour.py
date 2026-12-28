# ----------------------
# Tour 360° d'un modèle (.obj ou .glb) en images WebP à fond transparent (Blender 5.3)
# ATTENTION : le script vide la scène ouverte. Lancez-le dans un nouveau fichier.
import bpy, math, os
from mathutils import Vector, Matrix

# ----- À MODIFIER -----
SITE = r"C:\Users\DB9ga\SynologyDrive\SynologyDrive\ECE\Github-portefolio\V2\Rob1-KOENIG.github.io"
NOM = "Hackathon-Demo"   # nom du dossier dans renders
CANDIDATS_MODELE = [
    os.path.join(SITE, "models", NOM + ".obj"),
    os.path.join(SITE, "models", NOM + ".glb"),
]
SORTIE = os.path.join(SITE, "renders", NOM)
APERCU = True       # True : une seule image pour régler ; False : le tour complet
IMAGES = 360
LARGEUR, HAUTEUR = 1400, 900
SAMPLES = 25
ELEVATION = 34       # angle de la caméra, en degrés
ROT_X_DEG = -90      # -90 : 90° en arrière sur X ; +90 : 90° en avant
# ----------------------

MODELE = next((p for p in CANDIDATS_MODELE if os.path.isfile(p)), None)
if not MODELE:
    raise FileNotFoundError("Aucun modèle trouvé parmi : " + ", ".join(CANDIDATS_MODELE))

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

ext = os.path.splitext(MODELE)[1].lower()
if ext == ".obj":
    # Importeur OBJ natif (Blender 4/5+) ; gère le .mtl s'il est à côté
    bpy.ops.wm.obj_import(filepath=MODELE, forward_axis='NEGATIVE_Z', up_axis='Y')
elif ext in {".glb", ".gltf"}:
    bpy.ops.import_scene.gltf(filepath=MODELE)
else:
    raise ValueError("Format non supporté : " + ext)

for o in list(bpy.context.scene.objects):
    if o.type in {'CAMERA', 'LIGHT'}:
        bpy.data.objects.remove(o, do_unlink=True)

scene = bpy.context.scene
bpy.context.view_layer.update()

# Rotation initiale sur X (avant calcul de la bounding box et du sol)
if ROT_X_DEG:
    rot_mat = Matrix.Rotation(math.radians(ROT_X_DEG), 4, 'X')
    for o in [obj for obj in scene.objects if obj.parent is None]:
        o.matrix_world = rot_mat @ o.matrix_world
bpy.context.view_layer.update()

# Centrage et mise à l'échelle (rayon = 1)
meshes = [o for o in scene.objects if o.type == 'MESH']
if not meshes:
    raise RuntimeError("Aucun objet MESH importé depuis : " + MODELE)

pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
mini = Vector([min(p[i] for p in pts) for i in range(3)])
maxi = Vector([max(p[i] for p in pts) for i in range(3)])
diag = (maxi - mini).length
centre, echelle = (mini + maxi) / 2, (2 / diag if diag > 0 else 1.0)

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
bpy.context.active_object.is_shadow_catcher = True

# 1. Recalculer / vérifier les normales si l'OBJ vient de Fusion
for o in meshes:
    mesh = o.data
    # Corrige les matériaux .mtl quasi noirs ou mal mappés
    for mat in mesh.materials:
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf:
            bc = bsdf.inputs["Base Color"].default_value
            if sum(bc[:3]) < 0.05:
                bsdf.inputs["Base Color"].default_value = (0.75, 0.75, 0.78, 1.0)
            if "Metallic" in bsdf.inputs and bsdf.inputs["Metallic"].default_value > 0.9:
                # Évite l'effet "miroir noir" si le .mtl a mis metallic=1 sans environnement
                bsdf.inputs["Metallic"].default_value = 0.2
            if "Roughness" in bsdf.inputs and bsdf.inputs["Roughness"].default_value < 0.05:
                bsdf.inputs["Roughness"].default_value = 0.35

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
    scene.view_settings.view_transform = 'Agx High Contrast'
except TypeError:
    pass

os.makedirs(SORTIE, exist_ok=True)
for i in range(1 if APERCU else IMAGES):
    racine.rotation_euler.z = 2 * math.pi * i / IMAGES
    r.filepath = os.path.join(SORTIE, f"{i:02d}.webp")
    bpy.ops.render.render(write_still=True)
    print(f"Image {i + 1} terminée")
print("Fini :", SORTIE)