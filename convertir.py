# Transforme renders/<projet>/ (PNG ou WebP transparents) en videos/<projet>.mp4
# À lancer à la racine du site : py convertir.py             (tous les projets)
#                            ou : py convertir.py nom-projet (un seul)
import pathlib, re, subprocess, sys, tempfile

OPACITE_OMBRE = 1.0   # 0 = supprime l'ombre au sol ; 0.5 = ombre à moitié
# Les pixels semi-transparents (ombre, reflet au sol) deviennent noirs : corrects sur fond clair ET sombre
NOIR = "clip((alpha(X,Y)-180)/60,0,1)"
ALPHA = f"if(lt(alpha(X,Y),200),alpha(X,Y)*{OPACITE_OMBRE},alpha(X,Y))"
FILTRE = ("scale=800:-2,format=rgba,"
          f"geq=r='r(X,Y)*{NOIR}':g='g(X,Y)*{NOIR}':b='b(X,Y)*{NOIR}':a='{ALPHA}',"
          "format=rgba,split[c][a];[a]alphaextract,format=yuv420p[m];[c]format=yuv420p[k];[k][m]vstack")

def numero(f):
    n = re.findall(r"\d+", f.stem)
    return int(n[-1]) if n else 0

pathlib.Path("videos").mkdir(exist_ok=True)
for dossier in sorted(pathlib.Path("renders").iterdir()):
    if len(sys.argv) > 1 and dossier.name != sys.argv[1]:
        continue
    images = sorted((f for f in dossier.glob("*") if f.suffix.lower() in (".png", ".webp")), key=numero)
    if not images:
        continue
    duree = 12 / len(images)   # un tour en 12 secondes
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as liste:
        for f in images:
            chemin = f.resolve().as_posix().replace("'", "'\\''")
            liste.write(f"file '{chemin}'\nduration {duree}\n")
    # (suffixe, largeur, images/s maximum, qualité : plus le crf est grand, plus le fichier est léger)
    for suffixe, largeur, ips_max, crf in [("", 1400, 30, 25), (".mobile", 800, 30, 35)]:
        sortie = f"videos/{dossier.name}{suffixe}.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", liste.name,
                        "-filter_complex", FILTRE.replace("scale=800:-2", f"scale='min({largeur},iw)':-2:flags=lanczos"),
                        "-r", str(min(ips_max, len(images) / 12)), "-c:v", "libx264", "-profile:v", "high" if not suffixe else "main", "-preset", "slow",
                        "-crf", str(crf), "-g", "6" if not suffixe else "4", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", "-an", sortie], check=True)
        print("  ->", sortie, round(pathlib.Path(sortie).stat().st_size / 1e6, 2), "Mo")
    pathlib.Path(liste.name).unlink()