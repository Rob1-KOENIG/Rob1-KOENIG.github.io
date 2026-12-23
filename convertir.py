# Transforme renders/<projet>/ (PNG ou WebP transparents) en videos/<projet>.mp4
# À lancer à la racine du site : py convertir.py             (tous les projets)
#                            ou : py convertir.py nom-projet (un seul)
import pathlib, re, shutil, subprocess, sys, tempfile

OPACITE_OMBRE = 1.0   # 0 = supprime l'ombre au sol ; 0.5 = ombre à moitié
LARGEUR = 800         # 1400 / 1600 pour plus de finesse ; None pour garder la taille native
CRF = "23"            # 17-19 plus net / plus lourd ; 23 plus léger
PRIORITE_EXT = (".png", ".webp")

# Les pixels semi-transparents (ombre, reflet au sol) deviennent noirs : corrects sur fond clair ET sombre
NOIR = "clip((alpha(X,Y)-180)/60,0,1)"
ALPHA = f"if(lt(alpha(X,Y),200),alpha(X,Y)*{OPACITE_OMBRE},alpha(X,Y))"
scale_prefix = f"scale={LARGEUR}:-2," if LARGEUR else ""
FILTRE = (
    f"{scale_prefix}format=rgba,"
    f"geq=r='r(X,Y)*{NOIR}':g='g(X,Y)*{NOIR}':b='b(X,Y)*{NOIR}':a='{ALPHA}',"
    "format=rgba,split[c][a];[a]alphaextract,format=yuv420p[m];[c]format=yuv420p[k];[k][m]vstack"
)

FFMPEG = shutil.which("ffmpeg") or r"C:\ffmpeg\bin\ffmpeg.exe"


def numero(f: pathlib.Path) -> int:
    n = re.findall(r"\d+", f.stem)
    return int(n[-1]) if n else 0


def collecter_images(dossier: pathlib.Path):
    par_ext = {
        ext: sorted(
            (f for f in dossier.iterdir() if f.is_file() and f.suffix.lower() == ext),
            key=numero,
        )
        for ext in PRIORITE_EXT
    }
    for ext in PRIORITE_EXT:
        if par_ext[ext]:
            # Déduplique si deux fichiers ont le même numéro dans la même extension
            uniques = {}
            for f in par_ext[ext]:
                uniques.setdefault(numero(f), f)
            return ext, [uniques[k] for k in sorted(uniques)]
    return None, []


renders_dir = pathlib.Path("renders")
if not renders_dir.is_dir():
    raise FileNotFoundError("Dossier 'renders' introuvable.")

pathlib.Path("videos").mkdir(exist_ok=True)
for dossier in sorted(renders_dir.iterdir()):
    if not dossier.is_dir():
        continue
    if len(sys.argv) > 1 and dossier.name != sys.argv[1]:
        continue

    ext, images = collecter_images(dossier)
    if not images:
        continue

    duree = 12 / len(images)   # un tour en 12 secondes
    liste_path = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as liste:
            liste_path = pathlib.Path(liste.name)
            for f in images:
                chemin = f.resolve().as_posix().replace("'", "'\\''")
                liste.write(f"file '{chemin}'\nduration {duree}\n")
            # Répète la dernière image pour éviter que concat tronque la dernière frame
            dernier = images[-1].resolve().as_posix().replace("'", "'\\''")
            liste.write(f"file '{dernier}'\n")

        sortie = f"videos/{dossier.name}.mp4"
        print(f"{dossier.name} : {len(images)} images ({ext})")
        subprocess.run([
            FFMPEG, "-y", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(liste_path),
            "-filter_complex", FILTRE,
            "-r", str(len(images) / 12),
            "-c:v", "libx264", "-crf", CRF, "-g", "1",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", sortie,
        ], check=True)
        print("  ->", sortie, round(pathlib.Path(sortie).stat().st_size / 1e6, 1), "Mo")
    finally:
        if liste_path and liste_path.exists():
            liste_path.unlink()