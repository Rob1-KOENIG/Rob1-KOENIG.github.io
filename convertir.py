# Transforme renders/<projet>/*.{webp,png} en videos/<projet>.mp4 (couleur en haut, transparence en bas)
# À lancer à la racine du site : py convertir.py      (ffmpeg doit être installé)
import pathlib, shutil, subprocess

LARGEUR = 1600                 # 1400 / 1600 pour garder la finesse des PCB ; mets None pour garder la taille native
CRF = "25"                     # attention : 25 compresse fort ; 17-19 garde mieux les pistes/textes
PRESET = "slow"                # meilleur ratio netteté / poids que medium
PRIORITE_EXT = (".webp", ".png")

scale_prefix = f"scale={LARGEUR}:-2:flags=lanczos," if LARGEUR else ""
FILTRE = (
    f"{scale_prefix}format=rgba,split[c][a];"
    "[a]alphaextract,format=yuv420p[m];"
    "[c]format=yuv420p[k];[k][m]vstack"
)

FFMPEG = shutil.which("ffmpeg") or r"C:\ffmpeg\bin\ffmpeg.exe"
pathlib.Path("videos").mkdir(exist_ok=True)


def trouver_sequence(dossier: pathlib.Path):
    for ext in PRIORITE_EXT:
        images = [f for f in dossier.glob(f"*{ext}") if f.stem.isdigit()]
        if images:
            images.sort(key=lambda f: int(f.stem))
            return ext, images
    return None, []


renders_dir = pathlib.Path("renders")
if not renders_dir.is_dir():
    raise FileNotFoundError("Dossier 'renders' introuvable.")

for dossier in sorted(renders_dir.iterdir()):
    if not dossier.is_dir():
        continue
    ext, images = trouver_sequence(dossier)
    if not images:
        continue

    chiffres = len(images[0].stem)
    start_num = int(images[0].stem)
    sortie = f"videos/{dossier.name}.mp4"
    print(f"{dossier.name} : {len(images)} images ({ext})")

    subprocess.run([
        FFMPEG, "-y", "-loglevel", "error",
        "-framerate", str(len(images) / 12),
        "-start_number", str(start_num),
        "-i", str(dossier / f"%0{chiffres}d{ext}"),
        "-filter_complex", FILTRE,
        "-c:v", "libx264", "-crf", CRF, "-preset", PRESET, "-g", "1",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", sortie,
    ], check=True)
    print("  ->", sortie, round(pathlib.Path(sortie).stat().st_size / 1e6, 1), "Mo")