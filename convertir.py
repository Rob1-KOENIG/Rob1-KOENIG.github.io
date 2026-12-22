# Transforme renders/<projet>/*.webp en videos/<projet>.mp4 (couleur en haut, transparence en bas)
# À lancer à la racine du site : py convertir.py      (ffmpeg doit être installé)
import pathlib, shutil, subprocess

LARGEUR = 1600   # 1400 / 1600 pour garder la finesse des PCB ; mets None pour garder la taille native
CRF = "25"       # plus bas = plus net / plus lourd (16-19 est un bon sweet spot)
PRESET = "slow"  # meilleur ratio netteté / poids que medium

scale_prefix = f"scale={LARGEUR}:-2:flags=lanczos," if LARGEUR else ""
FILTRE = (
    f"{scale_prefix}format=rgba,split[c][a];"
    "[a]alphaextract,format=yuv420p[m];"
    "[c]format=yuv420p[k];[k][m]vstack"
)

FFMPEG = shutil.which("ffmpeg") or r"C:\ffmpeg\bin\ffmpeg.exe"
pathlib.Path("videos").mkdir(exist_ok=True)

for dossier in sorted(pathlib.Path("renders").iterdir()):
    if not dossier.is_dir():
        continue
    images = [f for f in dossier.glob("*.webp") if f.stem.isdigit()]
    images.sort(key=lambda f: int(f.stem))
    if not images:
        continue
    chiffres = len(images[0].stem)
    sortie = f"videos/{dossier.name}.mp4"
    print(f"{dossier.name} : {len(images)} images")

    subprocess.run([
        FFMPEG, "-y", "-loglevel", "error",
        "-framerate", str(len(images) / 12),
        "-start_number", str(int(images[0].stem)),
        "-i", str(dossier / f"%0{chiffres}d.webp"),
        "-filter_complex", FILTRE,
        "-c:v", "libx264", "-crf", CRF, "-preset", PRESET, "-g", "1",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-an", sortie,
    ], check=True)
    print("  ->", sortie, round(pathlib.Path(sortie).stat().st_size / 1e6, 1), "Mo")