"""Podcast : faits de la semaine à raconter, et texte préparé pour la voix. Aucun modèle n'est appelé ici."""
import json
import re
from datetime import date, timedelta

from . import stockage

DUREE = 7  # jours


def tetes(classements):
    return {c["id"]: c["modeles"][0]["nom"] for c in classements if c["modeles"]}


def noter_tetes(historique, classements, jour):
    """Garde le premier de chaque classement, seulement les jours où quelque chose change."""
    actuelles = tetes(classements)
    if historique and historique[-1]["tetes"] == actuelles:
        return historique
    return [h for h in historique if h["date"] != jour] + [{"date": jour, "tetes": actuelles}]


def changements(historique, depuis):
    """Premiers qui ont changé depuis cette date. None si l'historique ne remonte pas assez loin."""
    avant = [h for h in historique if h["date"] <= depuis]
    if not avant:
        return None
    ancien, actuel = avant[-1]["tetes"], historique[-1]["tetes"]
    return {i: (ancien[i], nom) for i, nom in actuel.items() if i in ancien and ancien[i] != nom}


def pour_la_voix(texte, prononciation):
    """« 5.6 » se dit « 5 point 6 » ; les noms de la table sont remplacés par leur écriture phonétique."""
    texte = re.sub(r"(\d)\.(\d)", r"\1 point \2", texte)
    texte = re.sub(r"(\d),(\d)", r"\1 virgule \2", texte)
    for nom in sorted(prononciation, key=len, reverse=True):
        texte = re.sub(rf"(?<!\w){re.escape(nom)}(?!\w)", lambda _: prononciation[nom], texte)
    return texte


def afficher_faits(racine, jour, afficher=print):
    donnees = racine / "donnees"
    depuis = (date.fromisoformat(jour) - timedelta(days=DUREE)).isoformat()
    prix = {m["cle"]: m for m in stockage.lire(donnees / "prix.json", [])}
    recentes = [e for e in stockage.lire(donnees / "nouveautes.json", [])
                if depuis < e["date"] <= jour and not e["mineure"]]
    afficher(f"Du {depuis} (exclu) au {jour}")
    for genre in ("modèle", "prix", "retrait", "outil", "annonce"):
        for e in [x for x in recentes if x["type"] == genre]:
            m = prix.get(e.get("modele"))
            cout = f"  {m['prix_entree']} / {m['prix_sortie']} $" if m else ""
            afficher(f"  {e['date']}  [{genre}] {e['editeur']} : {e['titre']}{cout}  {e.get('lien') or ''}")
    bouge = changements(stockage.lire(donnees / "tetes.json", []), depuis)
    if bouge is None:
        afficher("Premiers des classements : historique trop court pour comparer.")
    for usage, (ancien, nouveau) in (bouge or {}).items():
        afficher(f"  [tête] {usage} : {ancien} → {nouveau}")
    return 0


def preparer_voix(racine, source, sortie, simulation, afficher=print):
    episode = json.loads(source.read_text(encoding="utf-8"))
    table = stockage.lire(racine / "config/prononciation.json", {})
    paragraphes = [pour_la_voix(p, table) for p in episode["paragraphes"]]
    mots = sum(len(p.split()) for p in paragraphes)
    afficher(f"{len(paragraphes)} paragraphes, {mots} mots, environ {mots / 150:.1f} min")
    if simulation:
        afficher("\n".join(paragraphes))
        afficher("(simulation : rien n'a été écrit)")
    else:
        stockage.ecrire(sortie, {"date": episode["date"], "paragraphes": paragraphes})
        afficher(f"Écrit : {sortie}")
    return 0
