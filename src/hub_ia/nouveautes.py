"""Frise des nouveautés : annonces, versions d'outils, modèles, prix et retraits.

On ne garde que le titre et le lien : les textes des éditeurs ne sont pas recopiés.
"""
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

ATOM = "{http://www.w3.org/2005/Atom}"
# Déclinaison d'un modèle déjà sorti : repliée par défaut dans la frise.
VARIANTE = re.compile(r"[ -](healthcare|legal|highspeed|ultraspeed|exp)\b", re.I)
PREVERSION = re.compile(r"alpha|beta|preview|nightly|canary|dev|(?<![a-z])rc", re.I)


def est_mineure(version):
    """Mineure = préversion, ou correctif (X.Y.Z avec Z différent de 0)."""
    if PREVERSION.search(version):
        return True
    trouve = re.search(r"(\d+)\.(\d+)\.(\d+)", version)
    return bool(trouve) and trouve.group(3) != "0"


def _date(texte):
    texte = texte.strip()
    try:
        date = datetime.fromisoformat(texte.replace("Z", "+00:00"))
    except ValueError:
        date = parsedate_to_datetime(texte)
    if date.tzinfo is None:
        date = date.replace(tzinfo=timezone.utc)
    return date.astimezone(timezone.utc).date().isoformat()


def lire_flux(contenu, flux):
    # Pas de DTD dans un flux légitime : on refuse, par prudence (entités XML piégées).
    if b"<!DOCTYPE" in contenu[:2000] or b"<!ENTITY" in contenu:
        raise ValueError(f"flux refusé (DTD) : {flux['url']}")
    racine = ET.fromstring(contenu)
    elements = racine.findall(".//item") or racine.findall(f"{ATOM}entry")
    if not elements:
        raise ValueError(f"flux vide : {flux['url']}")
    resultat = []
    for e in elements:
        titre = e.findtext("title") or e.findtext(f"{ATOM}title") or ""
        date = e.findtext("pubDate") or e.findtext(f"{ATOM}updated")
        lien = e.findtext("link")
        if not lien:
            balise = e.find(f"{ATOM}link")
            lien = balise.get("href") if balise is not None else None
        titre = " ".join(titre.split())
        if not (titre and date and lien and lien.strip().startswith("https://")):
            continue
        entree = {"id": lien.strip(), "date": _date(date), "type": flux["type"],
                  "editeur": flux["editeur"], "titre": titre, "lien": lien.strip(), "mineure": False}
        if flux["type"] == "outil":
            if not re.search(r"\d+\.\d+", titre):
                continue  # étiquette mobile (« stable », « v2 »), pas une version
            entree["mineure"] = est_mineure(titre)
            if flux["produit"].lower() not in titre.lower():
                entree["titre"] = f"{flux['produit']} {titre}"
        resultat.append(entree)
    return resultat


def lire_notes_anthropic(contenu, url):
    page = url.removesuffix(".md")
    blocs = re.split(r"^#{2,3} +([A-Z][a-z]+ \d{1,2}(?:st|nd|rd|th)?, \d{4})\s*$",
                     contenu.decode("utf-8"), flags=re.M)
    resultat = []
    for jour, texte in zip(blocs[1::2], blocs[2::2]):
        propre = re.sub(r"(\d)(st|nd|rd|th),", r"\1,", jour)
        date = datetime.strptime(propre, "%B %d, %Y").date().isoformat()
        nombre = len(re.findall(r"^[*-] ", texte, flags=re.M))
        resultat.append({
            "id": f"notes-claude-{date}", "date": date, "type": "outil", "editeur": "Anthropic",
            "titre": f"Claude Platform : {nombre} changement{'s' if nombre > 1 else ''} dans l'API",
            "lien": page, "mineure": False})
    if not resultat:
        raise ValueError("notes de version d'Anthropic : format non reconnu")
    return resultat


def depuis_prix(anciens, nouveaux, aujourdhui):
    """Sorties de modèles, et changements de prix ou retraits depuis le dernier passage."""
    evenements = []
    avant = {m["cle"]: m for m in anciens}

    def ajouter(modele, genre, date, titre):
        evenements.append({
            "id": f"{genre}:{modele['cle']}:{date}", "date": date, "type": genre,
            "editeur": modele["editeur"], "titre": titre,
            "lien": "https://models.dev", "modele": modele["cle"],
            "mineure": genre == "modèle" and bool(VARIANTE.search(modele["nom"]))})

    for m in nouveaux:
        if m["sortie"] and re.fullmatch(r"\d{4}-\d{2}-\d{2}", m["sortie"]):
            ajouter(m, "modèle", m["sortie"], m["nom"])
        ancien = avant.get(m["cle"])
        if not ancien:
            continue
        tarif = lambda x: (x["prix_entree"], x["prix_sortie"])
        if tarif(ancien) != tarif(m) and None not in tarif(ancien) + tarif(m):
            ajouter(m, "prix", aujourdhui,
                    f"{m['nom']} : {ancien['prix_entree']} / {ancien['prix_sortie']} $ → "
                    f"{m['prix_entree']} / {m['prix_sortie']} $ par million de tokens")
        if m["statut"] == "deprecated" and ancien["statut"] != "deprecated":
            ajouter(m, "retrait", aujourdhui, f"{m['nom']} : retrait annoncé")
    return evenements


def fusionner(existantes, recues, aujourdhui, jours=180):
    """Ajoute sans doublon. Les entrées déjà connues sont conservées, même anciennes."""
    limite = (datetime.fromisoformat(aujourdhui) - timedelta(days=jours)).date().isoformat()
    connues = {e["id"]: e for e in existantes}
    # Par date croissante : si un flux répète une adresse, l'article le plus récent l'emporte.
    for e in sorted(recues, key=lambda e: e["date"]):
        if e["id"] in connues:
            connues[e["id"]] = {**connues[e["id"]], **e}
        elif limite <= e["date"] <= aujourdhui:
            connues[e["id"]] = e
    return sorted(connues.values(), key=lambda e: (e["date"], e["id"]), reverse=True)
