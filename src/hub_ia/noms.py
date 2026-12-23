"""Rapprochement des noms de modèles entre les sources.

Règle : on ne devine jamais. Un nom qui ne correspond pas exactement (après
normalisation) reste sans prix et il est signalé.
"""
import re

# Niveaux de réflexion : même modèle, même prix. Les autres parenthèses sont conservées.
EFFORT = re.compile(r"\s*\((?:max|xhigh|high|medium|low|minimal|none)\)\s*$", re.I)


def normaliser(nom):
    """« Claude Opus 5.5 (Max) » et « claude-opus-5-5_max » donnent « claude-opus-5-5 »."""
    nom = EFFORT.sub("", nom.strip())
    nom = nom.split("_")[0].replace("+", " plus")
    return re.sub(r"[^a-z0-9]+", "-", nom.lower()).strip("-")


def sans_date(cle):
    """Retire une date complète finale : « gpt-5-2025-08-07 » donne « gpt-5 »."""
    return re.sub(r"-20\d{2}-?\d{2}-?\d{2}$", "", cle)


def index_prix(modeles):
    """Nom normalisé -> clé. Un nom partagé par des modèles aux prix différents est exclu."""
    index, tarifs = {}, {}
    for modele in modeles:
        for nom in {normaliser(modele["id"]), normaliser(modele["nom"])}:
            index.setdefault(nom, modele["cle"])
            tarifs.setdefault(nom, set()).add((modele.get("prix_entree"), modele.get("prix_sortie")))
    return {nom: cle for nom, cle in index.items() if len(tarifs[nom]) == 1}


def rapprocher(nom, index, corrections):
    if nom in corrections:
        return corrections[nom]
    cle = normaliser(nom)
    return index.get(cle) or index.get(sans_date(cle))
