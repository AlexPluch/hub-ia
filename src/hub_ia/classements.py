"""Classements : Arena (votes d'utilisateurs) et Epoch AI (tests techniques)."""
import csv
import io
import json
import threading
import urllib.parse
import zipfile
from concurrent.futures import ThreadPoolExecutor

ARENA = "https://datasets-server.huggingface.co/filter"
ARENA_PAGE = "https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset"
EPOCH_ZIP = "https://epoch.ai/data/benchmark_data.zip"
EPOCH_PAGE = "https://epoch.ai/benchmarks"
LIGNES = 100


def lire_arena(contenu, usage):
    lignes = [x["row"] for x in json.loads(contenu)["rows"]]
    if not lignes:
        raise ValueError(f"Arena : aucun résultat pour « {usage['id']} »")
    modeles = []
    for x in lignes:
        agent = x.get("rating") is None
        score = x["score"] if agent else x["rating"]
        bas = x["score_ci_lower"] if agent else x["rating_lower"]
        haut = x["score_ci_upper"] if agent else x["rating_upper"]
        chiffres = 4 if agent else 1
        modeles.append({
            "rang": int(x["rank"]), "nom": x["model_name"], "editeur": x["organization"],
            "licence": x["license"], "score": round(score, chiffres),
            "bas": round(bas, chiffres), "haut": round(haut, chiffres),
            "votes": int(x.get("vote_count") or x.get("session_count") or 0),
        })
    modeles.sort(key=lambda m: (m["rang"], m["nom"]))
    return {
        "id": usage["id"], "titre": usage["titre"], "source": "Arena", "lien": ARENA_PAGE,
        "licence_donnees": "CC-BY-4.0", "unite": "score IPS" if agent else "score Arena",
        "date": max(x["leaderboard_publish_date"] for x in lignes), "modeles": modeles,
    }


def lire_epoch(archive, test):
    with archive.open(test["fichier"]) as brut:
        lignes = list(csv.DictReader(io.TextIOWrapper(brut, "utf-8")))
    # Un modèle apparaît une fois par niveau de réflexion : on garde son meilleur résultat.
    meilleurs = {}
    for x in lignes:
        if not x.get("mean_score") or not x.get("stderr") or not x.get("Model version"):
            continue
        version, _, effort = x["Model version"].partition("_")
        score = float(x["mean_score"]) * 100
        marge = 1.96 * float(x["stderr"]) * 100  # intervalle de confiance à 95 %
        if version not in meilleurs or score > meilleurs[version]["score"]:
            meilleurs[version] = {
                "nom": version, "effort": effort or None, "editeur": x["Organization"],
                "score": score, "bas": max(0, score - marge), "haut": min(100, score + marge),
                "sortie": (x.get("Release date") or "")[:10],
            }
    if not meilleurs:
        raise ValueError(f"Epoch AI : aucun résultat dans {test['fichier']}")
    modeles = sorted(meilleurs.values(), key=lambda m: (-m["score"], m["nom"]))
    for rang, modele in enumerate(modeles, 1):
        modele["rang"] = rang
        modele.update({c: round(modele[c], 1) for c in ("score", "bas", "haut")})
    return {
        "id": test["id"], "titre": test["titre"], "source": "Epoch AI", "lien": EPOCH_PAGE,
        "licence_donnees": "CC-BY-4.0", "unite": "% de réussite",
        "date": max(m["sortie"] for m in modeles), "modeles": modeles[:LIGNES],
    }


def collecter_arena(usages, telecharger):
    panne = threading.Event()  # après un échec définitif, inutile de faire attendre les classements suivants

    def un(usage):
        if panne.is_set():
            raise ValueError("Arena : abandon après l'échec d'un autre classement")
        parametres = urllib.parse.urlencode({
            "dataset": "lmarena-ai/leaderboard-dataset", "config": usage["config"],
            "split": "latest", "where": f"\"category\"='{usage['categorie']}'",
            "orderby": '"rank"', "length": LIGNES,
        })
        try:
            return lire_arena(telecharger(f"{ARENA}?{parametres}"), usage)
        except Exception:
            panne.set()
            raise
    with ThreadPoolExecutor(4) as groupe:
        return list(groupe.map(un, usages))


def collecter_epoch(tests, telecharger):
    with zipfile.ZipFile(io.BytesIO(telecharger(EPOCH_ZIP))) as archive:
        return [lire_epoch(archive, test) for test in tests]
