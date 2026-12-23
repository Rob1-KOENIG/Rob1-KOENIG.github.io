# ----------------------
# Tour 360° d'un modèle (.obj ou .glb) en images WebP à fond transparent (Blender 5.3)
# ATTENTION : le script vide la scène ouverte. Lancez-le dans un nouveau fichier.
import bpy, math, os
from mathutils import Vector

# ----- À MODIFIER -----
SITE = r"C:\Users\DB9ga\SynologyDrive\SynologyDrive\ECE\Github-portefolio\Rob1-KOENIG.github.io"
NOM = "Assemblage-PFE-V2.0"   # nom du dossier dans renders
CANDIDATS_MODELE = [
    os.path.join(SITE, "models", NOM + ".obj"),
    os.path.join(SITE, "models", NOM + ".glb"),
]
SORTIE = os.path.join(SITE, "renders", NOM)
APERCU = True               # True : une seule image pour régler ; False : le tour complet

COUVERCLE_NOM = "Top-panel-1"
VERRE_BASE_COLOR = (0.96, 0.98, 1.0, 1.0)
VERRE_ROUGHNESS = 0.03
VERRE_IOR = 1.5
VERRE_TRANSMISSION = 1.0
COAT_AUTRES_PIECES = 0.18   # léger vernis sur le reste pour accrocher les reflets (0.0 pour désactiver)

WORLD_STRENGTH = 0.85
WORLD_BAND_DARK = (0.04, 0.04, 0.05, 1.0)
WORLD_BAND_LIGHT = (1.0, 1.0, 1.0, 1.0)

IMAGES = 360
LARGEUR, HAUTEUR = 1400, 900
SAMPLES = 25
ELEVATION = 60              # angle de la caméra, en degrés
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

# Studio : éclairage contrasté + bandes de réflexion dans le World
for nom, pos, puissance, taille in [
    ("Principale", (-3.5, -2.5, 3.8), 220, 1.8),
    ("Debouchage", (4.5, -1.5, 1.2), 35, 3.5),
    ("Contour", (1.2, 4.2, 2.6), 340, 0.9),
]:
    data = bpy.data.lights.new(nom, 'AREA')
    data.energy, data.size = puissance, taille
    lum = bpy.data.objects.new(nom, data)
    scene.collection.objects.link(lum)
    viser(lum, pos)

world = scene.world or bpy.data.worlds.new("Studio")
scene.world = world
world.use_nodes = True
nt = world.node_tree
nt.nodes.clear()

out = nt.nodes.new("ShaderNodeOutputWorld")
bg = nt.nodes.new("ShaderNodeBackground")
bg.inputs["Strength"].default_value = WORLD_STRENGTH

tex_coord = nt.nodes.new("ShaderNodeTexCoord")
mapping = nt.nodes.new("ShaderNodeMapping")
mapping.inputs["Rotation"].default_value = (0.0, math.radians(25), math.radians(35))

wave = nt.nodes.new("ShaderNodeTexWave")
wave.wave_type = 'BANDS'
wave.bands_direction = 'DIAGONAL'
wave.inputs["Scale"].default_value = 2.2
wave.inputs["Distortion"].default_value = 0.0

ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.25
ramp.color_ramp.elements[0].color = WORLD_BAND_DARK
ramp.color_ramp.elements[1].position = 0.72
ramp.color_ramp.elements[1].color = WORLD_BAND_LIGHT

nt.links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])
nt.links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

# Sol invisible qui ne garde que l'ombre
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, sol_z - 0.002))
bpy.context.active_object.is_shadow_catcher = True

def est_couvercle(obj):
    cible = COUVERCLE_NOM.lower().replace("-", "").replace("_", "")
    nom = obj.name.lower().replace("-", "").replace("_", "")
    return obj.name == COUVERCLE_NOM or cible in nom

def creer_mat_verre():
    mat = bpy.data.materials.get("Verre_Couvercle") or bpy.data.materials.new("Verre_Couvercle")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = VERRE_BASE_COLOR
    bsdf.inputs["Roughness"].default_value = VERRE_ROUGHNESS
    if "IOR" in bsdf.inputs:
        bsdf.inputs["IOR"].default_value = VERRE_IOR
    if "Transmission Weight" in bsdf.inputs:
        bsdf.inputs["Transmission Weight"].default_value = VERRE_TRANSMISSION
    elif "Transmission" in bsdf.inputs:
        bsdf.inputs["Transmission"].default_value = VERRE_TRANSMISSION
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.85
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.4
        bsdf.inputs["Coat Roughness"].default_value = 0.02
    if "Alpha" in bsdf.inputs:
        bsdf.inputs["Alpha"].default_value = 1.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat

couvercles = [o for o in meshes if est_couvercle(o)]
mat_verre = creer_mat_verre() if couvercles else None
for o in couvercles:
    o.data.materials.clear()
    o.data.materials.append(mat_verre)
    print("Matériau verre assigné à :", o.name)
if not couvercles:
    print("Attention : aucun objet correspondant à", COUVERCLE_NOM, "trouvé.")

# Ratrapage des matériaux importés (hors couvercle)
for o in meshes:
    if o in couvercles:
        continue
    mesh = o.data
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
                bsdf.inputs["Metallic"].default_value = 0.2
            if "Roughness" in bsdf.inputs and bsdf.inputs["Roughness"].default_value < 0.05:
                bsdf.inputs["Roughness"].default_value = 0.35
            if COAT_AUTRES_PIECES > 0 and "Coat Weight" in bsdf.inputs:
                bsdf.inputs["Coat Weight"].default_value = max(
                    bsdf.inputs["Coat Weight"].default_value,
                    COAT_AUTRES_PIECES,
                )
                bsdf.inputs["Coat Roughness"].default_value = 0.12

# Rendu
scene.render.engine = 'CYCLES'
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = True
scene.cycles.adaptive_threshold = 0.03
scene.cycles.max_bounces = 12
scene.cycles.transmission_bounces = 12
scene.cycles.transparent_max_bounces = 12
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

# ===== À coller juste AVANT la ligne « os.makedirs(SORTIE, exist_ok=True) » =====
COULEUR_COQUE = (0.018, 0.022, 0.03, 1.0)  # anthracite bleuté
NOMS_COQUE = []   # vide = détection par la taille ; sinon ex. ["Boitier", "Corps12"]

# 1. Un vrai matériau pour le boîtier (les grandes pièces)
def taille(o):
    p = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return Vector([max(v[i] for v in p) - min(v[i] for v in p) for i in range(3)]).length

bpy.context.view_layer.update()
coque = bpy.data.materials.new("Coque")
coque.use_nodes = True
b = next(n for n in coque.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
b.inputs["Base Color"].default_value = COULEUR_COQUE
b.inputs["Roughness"].default_value = 0.32
for o in meshes:
    if o in couvercles:
        continue
    if (o.name in NOMS_COQUE) if NOMS_COQUE else (taille(o) > 0.6 * 2):  # le modèle entier mesure 2
        o.data.materials.clear()
        o.data.materials.append(coque)
        print("Coque :", o.name)

# 2. Moins de lumière ambiante, lumières plus dirigées
bg.inputs["Strength"].default_value = 0.25
for nom, watts, dim in [("Principale", 200, 2.5), ("Debouchage", 25, 4), ("Contour", 300, 1.0)]:
    lampe = bpy.data.objects[nom].data
    lampe.energy, lampe.size = watts, dim

# 3. Courbe plus contrastée
scene.view_settings.view_transform = 'AgX'
try:
    scene.view_settings.look = 'AgX - Medium High Contrast'
except TypeError:
    pass
# ===== fin du bloc =====

os.makedirs(SORTIE, exist_ok=True)
for i in range(1 if APERCU else IMAGES):
    racine.rotation_euler.z = 2 * math.pi * i / IMAGES
    r.filepath = os.path.join(SORTIE, f"{i:02d}.webp")
    bpy.ops.render.render(write_still=True)
    print(f"Image {i + 1} terminée")
print("Fini :", SORTIE)