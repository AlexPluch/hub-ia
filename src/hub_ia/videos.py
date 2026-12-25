"""Bibliothèque de vidéos : lit la playlist YouTube avec yt-dlp, sans jamais la modifier.

Une vidéo n'est publiée que si elle a une rubrique dans config/bibliotheque.json.
Les autres restent dans prive/ (hors Git), en attente de classement.
"""
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

from . import reseau, stockage

IDENTIFIANT = re.compile(r"[A-Za-z0-9_-]{11}")
CHAMPS = "%(.{id,upload_date,duration,channel,title})j"
PROCESSUS = 4


def executer(arguments):
    """yt-dlp rend un code d'erreur dès qu'une vidéo manque : on garde ce qui a été lu."""
    resultat = subprocess.run(["yt-dlp", "--ignore-config", "--no-warnings", "--ignore-errors", *arguments],
                              capture_output=True, text=True, timeout=900)
    if not resultat.stdout.strip():
        raise ValueError(f"yt-dlp : {resultat.stderr.strip()[-300:] or 'aucun résultat'}")
    return resultat.stdout


def lire_playlist(playlist, lancer):
    brut = json.loads(lancer(["--flat-playlist", "-J", f"https://www.youtube.com/playlist?list={playlist}"]))
    disponibles, absentes = [], 0
    for v in brut["entries"]:
        # Une vidéo privée ou supprimée n'a plus de chaîne.
        if v and v.get("channel") and IDENTIFIANT.fullmatch(v["id"]):
            disponibles.append({"id": v["id"], "titre": " ".join(v["title"].split()), "chaine": v["channel"].strip()})
        else:
            absentes += 1
    return disponibles, absentes


def lire_titres(identifiants, telecharger):
    """Titre d'origine, par oEmbed : la playlist renvoie parfois une traduction automatique."""
    def un(i):
        try:
            brut = telecharger(f"https://www.youtube.com/oembed?url=https://youtu.be/{i}&format=json")
            return i, " ".join(json.loads(brut)["title"].split())
        except (reseau.ErreurReseau, ValueError, KeyError):
            return i, None
    with ThreadPoolExecutor(PROCESSUS) as groupe:
        return {i: titre for i, titre in groupe.map(un, identifiants) if titre}


def lire_details(identifiants, lancer):
    """Date et durée, absentes de la liste : une requête par vidéo, seulement pour les nouvelles."""
    if not identifiants:
        return {}
    lots = [identifiants[i::PROCESSUS] for i in range(PROCESSUS) if identifiants[i::PROCESSUS]]
    adresses = [[f"https://www.youtube.com/watch?v={i}" for i in lot] for lot in lots]
    details = {}
    with ThreadPoolExecutor(PROCESSUS) as groupe:
        for sortie in groupe.map(lambda a: lancer(["--skip-download", "--print", CHAMPS, *a]), adresses):
            for ligne in sortie.splitlines():
                d = json.loads(ligne)
                jour = d.get("upload_date")
                details[d["id"]] = {
                    "date": f"{jour[:4]}-{jour[4:6]}-{jour[6:]}" if jour else None,
                    "minutes": max(1, round((d.get("duration") or 0) / 60))}
    return details


def synchroniser(connues, presentes, details, titres, aujourdhui):
    """Vidéo retirée de la playlist : conservée, avec sa date de retrait."""
    resultat = {}
    for v in presentes:
        ancienne = connues.get(v["id"], {"ajout": aujourdhui, "date": None, "minutes": None})
        resultat[v["id"]] = {**ancienne, **v, **details.get(v["id"], {}), "retrait": None}
        # Le titre d'origine, une fois connu, n'est plus remplacé par celui de la playlist.
        origine = titres.get(v["id"]) or ancienne.get("titre_origine")
        if origine:
            resultat[v["id"]].update(titre=origine, titre_origine=origine)
    for i, v in connues.items():
        if i not in resultat:
            resultat[i] = {**v, "retrait": v["retrait"] or aujourdhui}
    return resultat


def importer(racine, simulation, aujourdhui, lancer=executer, afficher=print,
             telecharger=reseau.telecharger, accepter_baisse=False):
    reglages = stockage.lire(racine / "prive/reglages.json", None)
    if not reglages:
        raise SystemExit("prive/reglages.json absent : il contient l'identifiant de la playlist.")
    rubriques = stockage.lire(racine / "config/bibliotheque.json", {"videos": {}})["videos"]
    masquees = stockage.lire(racine / "prive/videos-masquees.json", {})
    publiques = stockage.lire(racine / "donnees/videos.json", [])
    attente = stockage.lire(racine / "prive/videos-a-classer.json", [])
    connues = {v["id"]: v for v in publiques + attente}

    presentes, absentes = lire_playlist(reglages["playlist"], lancer)
    presentes = [v for v in presentes if v["id"] not in masquees]
    avant = sum(not v["retrait"] for v in connues.values())
    # Après un tri voulu, la baisse est acceptée ; une playlist vide reste refusée (source sans doute en panne).
    if not (accepter_baisse and presentes):
        stockage.verifier_volume("playlist", avant, len(presentes))
    a_detailler = [v["id"] for v in presentes if not connues.get(v["id"], {}).get("date")]
    if simulation:
        afficher(f"Playlist : {len(presentes)} vidéos, {absentes} indisponibles, {len(masquees)} masquées, "
                 f"{len(a_detailler)} nouvelles, {avant} avant")
        afficher("(simulation : rien n'a été écrit)")
        return 0
    sans_titre = [v["id"] for v in presentes if not connues.get(v["id"], {}).get("titre_origine")]
    toutes = synchroniser(connues, presentes, lire_details(a_detailler, lancer),
                          lire_titres(sans_titre, telecharger), aujourdhui)
    toutes = [v for i, v in toutes.items() if i not in masquees]
    toutes.sort(key=lambda v: (v["date"] or "", v["id"]), reverse=True)
    publiees = [v for v in toutes if v["id"] in rubriques]
    restantes = [v for v in toutes if v["id"] not in rubriques]
    stockage.ecrire(racine / "donnees/videos.json", publiees)
    stockage.ecrire(racine / "prive/videos-a-classer.json", restantes)
    afficher(f"Vidéos : {len(publiees)} publiables, {len(restantes)} à classer, {absentes} indisponibles, "
             f"{sum(bool(v['retrait']) for v in toutes)} retirées, {sum(not v['date'] for v in toutes)} sans date, "
             f"{sum(not v.get('titre_origine') for v in toutes)} sans titre d'origine")
    return 0
