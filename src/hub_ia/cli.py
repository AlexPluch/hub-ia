"""Commandes : python3 -m hub_ia collecter|videos|site|partage|apercu|faits|voix|mesurer|a-approuver|deja-collecte [--dry-run]"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from . import apercu, classements, mesures, nouveautes, partage, podcast, prix, publication, site, stockage, videos
from .noms import index_prix, rapprocher
from .reseau import telecharger as telecharger_reseau

RACINE = Path(__file__).resolve().parents[2]


def collecter(racine, simulation, telecharger=telecharger_reseau, maintenant=None, afficher=print):
    maintenant = maintenant or datetime.now(timezone.utc)
    aujourdhui = maintenant.date().isoformat()
    donnees = racine / "donnees"
    config = stockage.lire(racine / "config/sources.json", None)
    corrections = stockage.lire(racine / "config/correspondances.json", {})
    anciens_prix = stockage.lire(donnees / "prix.json", [])
    anciens_classements = {c["id"]: c for c in stockage.lire(donnees / "classements.json", [])}
    anciennes_nouveautes = stockage.lire(donnees / "nouveautes.json", [])
    etat = stockage.lire(donnees / "etat.json", {})

    taches = {
        "arena": lambda: classements.collecter_arena(config["arena"], telecharger),
        "epoch": lambda: classements.collecter_epoch(config["epoch"], telecharger),
        "models.dev": lambda: prix.collecter(config["editeurs"], telecharger),
        "notes-anthropic": lambda: nouveautes.lire_notes_anthropic(
            telecharger(config["notes_anthropic"]), config["notes_anthropic"]),
    }
    for flux in config["flux"]:
        taches[f"flux:{flux.get('produit') or flux['editeur']}"] = (
            lambda f=flux: nouveautes.lire_flux(telecharger(f["url"]), f))

    # Les sources sont indépendantes : une panne n'empêche pas les autres d'avancer.
    resultats, echecs = {}, {}
    with ThreadPoolExecutor(8) as groupe:
        futurs = {nom: groupe.submit(tache) for nom, tache in taches.items()}
    volumes = {"models.dev": len(anciens_prix)}
    # Un classement retiré exprès de la configuration n'est pas un classement disparu.
    suivis = {nom: [anciens_classements[x["id"]] for x in config[nom] if x["id"] in anciens_classements]
              for nom in ("arena", "epoch")}
    for nom, futur in futurs.items():
        try:
            resultat = futur.result()
            stockage.verifier_volume(nom, volumes.get(nom, 0), len(resultat))
            if nom in suivis:
                stockage.verifier_classements(suivis[nom], resultat)
            resultats[nom] = resultat
            etat[nom] = {"dernier_succes": maintenant.isoformat(timespec="seconds"), "erreur": None}
        except Exception as erreur:  # noqa: BLE001 - toute panne de source est signalée, pas fatale
            echecs[nom] = str(erreur)
            etat[nom] = {**etat.get(nom, {"dernier_succes": None}), "erreur": str(erreur)}

    nouveaux_prix = resultats.get("models.dev", anciens_prix)
    index = index_prix(nouveaux_prix)
    tous = dict(anciens_classements)
    for nom in ("arena", "epoch"):
        tous.update({c["id"]: c for c in resultats.get(nom, [])})
    ordre = [x["id"] for x in config["arena"] + config["epoch"]]
    tous = [tous[i] for i in ordre if i in tous]
    for classement in tous:
        for modele in classement["modeles"]:
            modele["prix_cle"] = rapprocher(modele["nom"], index, corrections)

    recues = [e for nom, r in resultats.items() if nom.startswith(("flux:", "notes-")) for e in r]
    if "models.dev" in resultats:
        recues += nouveautes.depuis_prix(anciens_prix, nouveaux_prix, aujourdhui)
    frise = nouveautes.fusionner(anciennes_nouveautes, recues, aujourdhui)

    afficher(f"Classements : {len(tous)}")
    for c in tous:
        tete = c["modeles"][0]
        sans = sum(1 for m in c["modeles"][:20] if not m["prix_cle"])
        afficher(f"  {c['titre']:<48} {c['date']}  1er : {tete['nom']} ({tete['score']})"
                 f"  sans prix dans le top 20 : {sans}")
    connues = {e["id"] for e in anciennes_nouveautes}
    ajouts = [e for e in frise if e["id"] not in connues]
    afficher(f"Prix : {len(nouveaux_prix)} modèles")
    afficher(f"Nouveautés : {len(frise)} dont {len(ajouts)} ajoutées")
    for e in [x for x in ajouts if not x["mineure"]][:10]:
        afficher(f"  {e['date']}  [{e['type']}] {e['editeur']} : {e['titre'][:90]}")
    for nom, erreur in echecs.items():
        afficher(f"ÉCHEC {nom} : {erreur}")

    if simulation:
        afficher("(simulation : rien n'a été écrit)")
    else:
        stockage.ecrire(donnees / "prix.json", nouveaux_prix)
        stockage.ecrire(donnees / "classements.json", tous)
        stockage.ecrire(donnees / "nouveautes.json", frise)
        stockage.ecrire(donnees / "etat.json", etat)
        historique = stockage.lire(donnees / "tetes.json", [])
        stockage.ecrire(donnees / "tetes.json", podcast.noter_tetes(historique, tous, aujourdhui))
        afficher(f"Écrit dans {donnees}")
    return 1 if echecs else 0


def main(arguments=None):
    analyseur = argparse.ArgumentParser(prog="hub_ia", description=__doc__)
    commandes = analyseur.add_subparsers(dest="commande", required=True)
    c = commandes.add_parser("collecter", help="récupère classements, prix et nouveautés")
    c.add_argument("--dry-run", action="store_true", help="affiche le résultat sans rien écrire")
    s = commandes.add_parser("site", help="génère les pages dans docs/ à partir de donnees/")
    s.add_argument("--dry-run", action="store_true", help="liste les pages modifiées sans rien écrire")
    s.add_argument("--brouillons", action="store_true",
                   help="aperçu privé dans prive/apercu/, avec les épisodes de podcast non validés")
    i = commandes.add_parser("partage", help="dessine les images des liens partagés (Chrome et ffmpeg)")
    i.add_argument("--dry-run", action="store_true", help="liste les images sans rien écrire")
    v = commandes.add_parser("videos", help="importe la playlist YouTube, en lecture seule")
    v.add_argument("--dry-run", action="store_true", help="compte les vidéos sans rien écrire")
    v.add_argument("--accepter-baisse", action="store_true",
                   help="après un tri voulu : accepte que la playlist ait perdu plus de la moitié de ses vidéos")
    a = commandes.add_parser("apercu", help="sert le site en local, sur cette machine seulement")
    a.add_argument("--brouillons", action="store_true", help="sert l'aperçu privé (port 8771)")
    commandes.add_parser("faits", help="podcast : affiche les faits des 7 derniers jours")
    x = commandes.add_parser("voix", help="podcast : prépare le texte d'un épisode pour la synthèse vocale")
    x.add_argument("episode", type=Path)
    x.add_argument("sortie", type=Path)
    x.add_argument("--dry-run", action="store_true", help="affiche le texte sans rien écrire")
    p = commandes.add_parser("a-approuver", help="liste ce qui a changé, hors données, depuis une version publiée")
    p.add_argument("reference", help="commit de la version en ligne")
    m = commandes.add_parser("mesurer", help="mesure un modèle local avec Ollama, résultat dans donnees/mesures.json")
    m.add_argument("modele", help="nom exact dans « ollama list »")
    m.add_argument("--dry-run", action="store_true", help="vérifie le modèle et la mémoire, sans rien lancer")
    commandes.add_parser("deja-collecte", help="true si toutes les sources ont réussi aujourd'hui (UTC), sinon false")
    options = analyseur.parse_args(arguments)
    if options.commande == "deja-collecte":
        etat = stockage.lire(RACINE / "donnees/etat.json", {})
        fait = publication.deja_collecte(etat, datetime.now(timezone.utc).date().isoformat())
        print("true" if fait else "false")
        return 0
    if options.commande == "a-approuver":
        print(*publication.a_approuver(publication.changements(RACINE, options.reference)), sep="\n", end="")
        return 0
    if options.commande == "mesurer":
        return mesures.mesurer(options.modele, RACINE / "donnees/mesures.json", options.dry_run,
                               datetime.now(timezone.utc).date().isoformat())
    if options.commande == "faits":
        return podcast.afficher_faits(RACINE, datetime.now(timezone.utc).date().isoformat())
    if options.commande == "apercu":
        dossier, port = ("prive/apercu", 8771) if options.brouillons else ("docs", 8770)
        return apercu.servir(RACINE / dossier, port)
    if options.commande == "voix":
        return podcast.preparer_voix(RACINE, options.episode, options.sortie, options.dry_run)
    if options.commande == "site":
        return site.generer(RACINE, options.dry_run, brouillons=options.brouillons)
    if options.commande == "partage":
        return partage.dessiner(RACINE, options.dry_run)
    if options.commande == "videos":
        return videos.importer(RACINE, options.dry_run, datetime.now(timezone.utc).date().isoformat(),
                               accepter_baisse=options.accepter_baisse)
    return collecter(RACINE, options.dry_run)
