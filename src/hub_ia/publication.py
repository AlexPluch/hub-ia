"""Ce qui peut être publié sans approbation : les données collectées et les pages qui en découlent."""
import subprocess

# videos.json n'y est pas : la bibliothèque est choisie par Alexandre, elle attend son accord.
DONNEES = {f"donnees/{nom}.json" for nom in ("classements", "prix", "nouveautes", "etat", "tetes")}


def a_approuver(chemins):
    """Fichiers qui demandent un accord. docs/ est généré : il ne change que si les données ou le reste changent."""
    return sorted(c for c in chemins if c not in DONNEES and not c.startswith("docs/"))


def changements(racine, reference):
    # --no-renames : un fichier déplacé vers docs/ doit montrer aussi son ancien nom.
    # -z : sans lui, Git met entre guillemets les noms accentués.
    sortie = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", "--end-of-options", reference, "HEAD", "--"],
                            cwd=racine, check=True, capture_output=True, text=True).stdout
    return [c for c in sortie.split("\0") if c]
