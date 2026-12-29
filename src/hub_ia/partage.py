"""Images d'aperçu des liens partagés (1200 × 630), dessinées avec les robots et les couleurs du site.

Demande Chrome et ffmpeg : à relancer seulement si le dessin ou un titre change. Aucune donnée collectée dedans.
"""
import subprocess
import tempfile
from pathlib import Path

from .site import COULEURS, robot

LARGEUR, HAUTEUR = 1200, 630
IMAGES = {  # page : (titre, phrase, robots)
    "index": ("Quel modèle d’IA<br>pour quel usage ?", "",
              (("blanc",), ("jaune", "", "couronne"), ("vert",), ("lilas", "", "casque"), ("rose", "", "livre"))),
    "comparatifs": ("Comparatifs", "Les meilleurs modèles d’IA, usage par usage.",
                    (("jaune", "2"), ("blanc", "1", "couronne"), ("rose", "3"))),
    "nouveautes": ("Nouveautés", "Les sorties de modèles et d’outils d’IA.", (("blanc", "", "porte-voix"),)),
    "pc": ("L’IA sur PC", "Des modèles gratuits, mesurés sur un portable ordinaire.", (("blanc", "", "casque"),)),
    "pratiques": ("Bonnes<br>pratiques", "", (("blanc", "", "coche"),)),
    "bibliotheque": ("Bibliothèque", "Vidéos et outils sur l’IA, classés par sujet.", (("blanc", "", "livre"),)),
    "podcast": ("Podcast", "L’actualité de l’IA en quelques minutes.", (("blanc", "", "casque"),)),
}
STYLE = """
body { margin: 0; background: var(--c); color: var(--encre); overflow: hidden; }
.vue { position: relative; width: 1200px; height: 630px; overflow: hidden; }
.vue > b { position: absolute; left: 64px; top: 48px; font-size: 40px; font-weight: 900; letter-spacing: -.03em; }
.vue h1 { position: absolute; left: 60px; top: 132px; font-size: 120px; line-height: .92; white-space: nowrap; }
.vue p { position: absolute; left: 64px; top: 284px; margin: 0; width: 470px; font-size: 38px; line-height: 1.2; font-weight: 600; }
.vue div { position: absolute; bottom: -8px; right: 56px; display: flex; align-items: end; }
.vue .robot { width: 270px; }
.un .robot { width: 300px; } .un div { right: 84px; }
.trois .robot { width: 196px; } .trois .robot:nth-child(2) { width: 236px; }
.cinq h1 { font-size: 118px; top: 116px; }
.cinq div { left: 64px; right: 64px; bottom: -44px; justify-content: space-between; } .cinq .robot { width: 162px; }
"""


def html(nom, racine):
    titre, phrase, robots = IMAGES[nom]
    genre = {1: "un", 3: "trois", 5: "cinq"}[len(robots)]
    return (f'<!doctype html><meta charset="utf-8"><base href="{(racine / "assets").as_uri()}/"><link rel="stylesheet" href="style.css">'
            f'<style>{STYLE}</style><body class="{COULEURS[nom + ".html"]}"><div class="vue {genre}"><b>Hub IA</b><h1>{titre}</h1>'
            f'<p>{phrase}</p><div>{"".join(robot(*r) for r in robots)}</div></div>')


def dessiner(racine, simulation, afficher=print):
    sortie = racine / "assets/partage"
    for nom in IMAGES:
        afficher(f"  {sortie / nom}.png")
        if simulation:
            continue
        sortie.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory() as dossier:
            page, brute = Path(dossier) / "page.html", Path(dossier) / "brute.png"
            page.write_text(html(nom, racine), encoding="utf-8")
            # Fenêtre plus haute que l'image : Chrome sans écran en garde une partie pour lui. ffmpeg recadre.
            subprocess.run(["google-chrome", "--headless", "--disable-gpu", "--hide-scrollbars", "--force-prefers-reduced-motion",
                            f"--user-data-dir={dossier}/profil", f"--window-size={LARGEUR},{HAUTEUR + 200}",
                            "--virtual-time-budget=2000", f"--screenshot={brute}", page.as_uri()], check=True, capture_output=True, timeout=60)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(brute), "-vf", f"crop={LARGEUR}:{HAUTEUR}:0:0",
                            "-frames:v", "1", str(sortie / f"{nom}.png")], check=True, timeout=60)
    if simulation:
        afficher("(simulation : rien n'a été écrit)")
    return 0
