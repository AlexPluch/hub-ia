"""Calculs des graphiques : positions des points, meilleurs rapports score/prix, records, rangs par éditeur."""
from datetime import date
from math import ceil, floor, log10

GRADUATIONS_PRIX = (0.1, 0.3, 1, 3, 10, 30, 100, 300)


def points_prix(classement, prix):
    """Un point par modèle dont le prix est connu : sa meilleure ligne du classement, avec son prix de sortie."""
    points = {}
    for m in classement["modeles"]:
        connu = prix.get(m["prix_cle"])
        if connu and connu["prix_sortie"] and m["prix_cle"] not in points:
            points[m["prix_cle"]] = {"modele": m, "x": connu["prix_sortie"], "y": m["score"]}
    return list(points.values())


def frontiere(points):
    """Points qu'aucun modèle moins cher, ou au même prix, n'égale. Du moins cher au plus cher."""
    gardes = []
    for p in sorted(points, key=lambda p: (p["x"], -p["y"])):
        if not gardes or p["y"] > gardes[-1]["y"]:
            gardes.append(p)
    return gardes


def points_dates(classement):
    return [{"modele": m, "x": date.fromisoformat(m["sortie"]).toordinal(), "y": m["score"]}
            for m in classement["modeles"] if m.get("sortie")]


def rangs(classement, marque):
    """Meilleur rang de chaque marque dans ce classement."""
    meilleurs = {}
    for m in classement["modeles"]:
        nom = marque(m.get("editeur"))
        if nom:
            meilleurs[nom] = min(m["rang"], meilleurs.get(nom, m["rang"]))
    return meilleurs


def echelle(bas, haut, logarithme=False):
    """Fonction valeur → position en %, avec 4 % de marge de chaque côté."""
    f = log10 if logarithme else float
    a, b = f(bas), f(haut)
    etendue = (b - a) or 1
    return lambda v: round(4 + (f(v) - a) / etendue * 92, 2)


def graduations(bas, haut, nombre=5):
    """Valeurs rondes entre bas et haut."""
    brut = ((haut - bas) or 1) / nombre
    base = 10 ** floor(log10(brut))
    pas = next(base * k for k in (1, 2, 2.5, 5, 10) if base * k >= brut * 0.8)
    return [round(i * pas, 6) for i in range(ceil(bas / pas), floor(haut / pas) + 1)]


def escalier(positions, fin=100):
    """Tracé en marches : la valeur reste acquise jusqu'au point suivant. y part du haut, comme en SVG."""
    x, y = positions[0]
    trace = [f"M{x} {round(100 - y, 2)}"]
    for x, y in positions[1:]:
        trace.append(f"H{x}V{round(100 - y, 2)}")
    return "".join(trace) + f"H{fin}"
