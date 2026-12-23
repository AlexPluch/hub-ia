"""Lecture et écriture des JSON. Écriture atomique : jamais de fichier à moitié écrit."""
import json
import os
import tempfile


def lire(chemin, defaut):
    try:
        return json.loads(chemin.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return defaut


def ecrire(chemin, donnees):
    ecrire_texte(chemin, json.dumps(donnees, ensure_ascii=False, indent=1) + "\n")


def ecrire_texte(chemin, texte):
    ecrire_octets(chemin, texte.encode("utf-8"))


def ecrire_octets(chemin, octets):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    descripteur, temporaire = tempfile.mkstemp(dir=chemin.parent, suffix=".tmp")
    try:
        with os.fdopen(descripteur, "wb") as fichier:
            fichier.write(octets)
        os.chmod(temporaire, 0o644)
        os.replace(temporaire, chemin)
    except BaseException:
        os.unlink(temporaire)
        raise


def verifier_volume(nom, avant, apres):
    """Refuse une collecte qui perd plus de la moitié des données : source sans doute cassée."""
    if avant and apres < avant / 2:
        raise ValueError(f"{nom} : {apres} éléments au lieu de {avant}, anciennes données gardées")
