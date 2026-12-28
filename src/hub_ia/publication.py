"""Ce qui peut être publié sans approbation : les données collectées et les pages qui en découlent."""
import subprocess

# videos.json n'y est pas : la bibliothèque est choisie par Alexandre, elle attend son accord.
DONNEES = {f"donnees/{nom}.json" for nom in ("classements", "prix", "nouveautes", "etat", "tetes")}


def a_approuver(chemins):
    """Fichiers qui demandent un accord. docs/ est généré : il ne change que si les données ou le reste changent."""
    return sorted(c for c in chemins if c not in DONNEES and not c.startswith("docs/"))


def deja_collecte(etat, jour):
    """Vrai si toutes les sources ont réussi ce jour (UTC). Une seule en panne, et le passage de secours réessaie."""
    return bool(etat) and all(s.get("erreur") is None and (s.get("dernier_succes") or "").startswith(jour)
                              for s in etat.values())


def changements(racine, reference):
    # --no-renames : un fichier déplacé vers docs/ doit montrer aussi son ancien nom.
    # -z : sans lui, Git met entre guillemets les noms accentués.
    sortie = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", "--end-of-options", reference, "HEAD", "--"],
                            cwd=racine, check=True, capture_output=True, text=True).stdout
    return [c for c in sortie.split("\0") if c]
