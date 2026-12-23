"""Génère le site statique (docs/) à partir des JSON de donnees/."""
from datetime import date, timedelta
from html import escape

from . import stockage

LIGNES, VISIBLES, JOURS = 30, 10, 90
MOIS = ("janvier février mars avril mai juin juillet août septembre octobre novembre décembre").split()
PAGES = [("index.html", "Accueil"), ("comparatifs.html", "Comparatifs"), ("nouveautes.html", "Nouveautés"),
         ("bibliotheque.html", "Bibliothèque")]
# Au-delà, une vidéo est « à revérifier ». Les outils changent vite, les fondamentaux non.
FRAICHEUR = {"fondamentaux": 365, "societe": 365}
FRAICHEUR_DEFAUT = 90
FINE = "\u202f"  # espace fine insécable
CSP = ("default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'self'; "
       "img-src 'self' data:; base-uri 'none'; form-action 'none'")
ICONE = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E"
         "%3Crect width='16' height='16' rx='3' fill='%230a5c63'/%3E%3Cpath d='M3 11h6M5 8h6M7 5h6' "
         "stroke='white' stroke-width='1.6' stroke-linecap='round'/%3E%3C/svg%3E")


# --- Mise en forme -----------------------------------------------------------

def nombre(valeur, decimales=0):
    return f"{valeur:,.{decimales}f}".replace(",", FINE).replace(".", ",")


def date_fr(iso, annee=True):
    d = date.fromisoformat(iso[:10])
    jour = "1er" if d.day == 1 else str(d.day)
    return f"{jour} {MOIS[d.month - 1]}" + (f" {d.year}" if annee else "")


def montant(valeur):
    """2 décimales, ou 3 si l'arrondi changerait le prix (0,105 $)."""
    if valeur == int(valeur):
        return nombre(valeur)
    return nombre(valeur, 2 if abs(round(valeur, 2) - valeur) < 1e-9 else 3)


def tarif(modele):
    if not modele or not modele["prix_entree"] or not modele["prix_sortie"]:
        return None
    return f"{montant(modele['prix_entree'])}\u00a0/\u00a0{montant(modele['prix_sortie'])}{FINE}$"


def contexte(modele):
    valeur = modele and modele["contexte"]
    if not valeur:
        return None
    return f"{nombre(valeur / 1e6, 0 if valeur % 1e6 < 1e5 else 1)}{FINE}M" if valeur >= 1e6 \
        else f"{nombre(valeur / 1000)}{FINE}k"


def lien(url, texte, langue=None):
    if not url.startswith("https://"):
        raise ValueError(f"lien refusé : {url}")
    attribut = f' lang="{langue}"' if langue else ""
    return f'<a href="{escape(url)}"{attribut} rel="noopener">{escape(texte)}</a>'


# --- Données dérivées --------------------------------------------------------

def nom_affiche(modele, prix):
    """Epoch AI donne des identifiants techniques : on affiche le nom commercial s'il est connu."""
    connu = prix.get(modele["prix_cle"])
    return connu["nom"] if connu and "effort" in modele else modele["nom"]


def ouvert(modele, prix):
    if "licence" in modele:
        return modele["licence"].lower() not in ("proprietary", "propriétaire", "")
    connu = prix.get(modele["prix_cle"])
    return bool(connu and connu["poids_ouverts"])


def ex_aequo(classement):
    """Modèles dont la marge d'erreur recouvre celle du premier. None si la source ne la donne pas."""
    premier = classement["modeles"][0]
    if "bas" not in premier:
        return None
    return [m for m in classement["modeles"][1:] if m["haut"] >= premier["bas"]]


def moins_cher(classement, prix, parmi=10):
    candidats = [(prix[m["prix_cle"]]["prix_sortie"], m["rang"], m) for m in classement["modeles"][:parmi]
                 if tarif(prix.get(m["prix_cle"]))]
    return min(candidats, key=lambda c: c[:2])[2] if candidats else None


# --- Pages -------------------------------------------------------------------

def page(fichier, titre, description, corps, collecte):
    menu = "".join(
        f'<a href="{f}"{" aria-current=page" if f == fichier else ""}>{t}</a>' for f, t in PAGES)
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<title>{escape(titre)}</title>
<meta name="description" content="{escape(description)}">
<link rel="icon" href="{ICONE}">
<link rel="stylesheet" href="style.css">
<script src="hub.js" defer></script>
</head>
<body>
<a class="evitement" href="#contenu">Aller au contenu</a>
<header class="tete"><div class="cadre">
<a class="marque" href="index.html">Hub IA</a>
<nav aria-label="Pages">{menu}</nav>
</div></header>
<main id="contenu" class="cadre">
{corps}
</main>
<footer class="cadre">
<p>Données collectées le {date_fr(collecte)}, sélectionnées et mises en forme pour ce site. Classements :
{lien("https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset", "Arena")} et
{lien("https://epoch.ai/benchmarks", "Epoch AI")}, sous licence
{lien("https://creativecommons.org/licenses/by/4.0/deed.fr", "CC BY 4.0")}. Prix et caractéristiques :
{lien("https://models.dev", "models.dev")}, sous licence MIT.</p>
</footer>
</body>
</html>
"""


def accueil(classements, prix, frise, etat):
    lignes = []
    for c in classements:
        premier, egaux, eco = c["modeles"][0], ex_aequo(c), moins_cher(c, prix)
        if egaux:
            suite = f"<small>à égalité avec {escape(nom_affiche(egaux[0], prix))}"
            suite += f" et {len(egaux) - 1} autre{'s' if len(egaux) > 2 else ''}</small>" if len(egaux) > 1 else "</small>"
        else:
            suite = ""
        if eco:
            choix = f'{escape(nom_affiche(eco, prix))} <small>{eco["rang"]}<sup>e</sup>, {tarif(prix[eco["prix_cle"]])}</small>'
            if eco is premier:
                choix = f'Le premier <small>{tarif(prix[eco["prix_cle"]])}</small>'
        else:
            choix = '<span class="absent">prix non connus</span>'
        lignes.append(
            f'<tr><th scope="row"><a href="comparatifs.html#{c["id"]}">{escape(c["titre"].partition(" (")[0])}</a></th>'
            f'<td data-nom="En tête"><strong>{escape(nom_affiche(premier, prix))}</strong> {suite}</td>'
            f'<td data-nom="Le moins cher du top 10">{choix}</td></tr>')

    sorties = [e for e in frise if e["type"] == "modèle" and not e["mineure"]][:8]
    modeles = "".join(entree(e, prix) for e in sorties)
    outils, vus = [], set()
    for e in frise:
        produit = e["titre"].split(" ")[0] if e["type"] == "outil" else None
        if e["type"] == "outil" and not e["mineure"] and (e["editeur"], produit) not in vus:
            vus.add((e["editeur"], produit))
            outils.append(entree(e, prix))
    pannes = [nom for nom, s in etat.items() if s["erreur"]]
    alerte = (f'<p class="alerte"><strong>Données incomplètes.</strong> Sources en échec à la dernière collecte : '
              f'{escape(", ".join(pannes))}. Leurs dernières données connues sont affichées.</p>') if pannes else ""
    return f"""{alerte}<h1>Quel modèle d'IA pour quel usage</h1>
<p class="chapo">Les meilleurs modèles du moment, usage par usage, et ce qui vient de sortir.</p>
<table class="usages">
<thead><tr><th scope="col">Usage</th><th scope="col">En tête</th><th scope="col">Le moins cher du top 10</th></tr></thead>
<tbody>{"".join(lignes)}</tbody></table>
<p class="legende">« À égalité » : les marges d'erreur se recouvrent, l'ordre entre ces modèles n'est donc pas certain.
Prix en dollars par million de tokens, en entrée / en sortie.</p>
<div class="colonnes">
<section><h2>Derniers modèles</h2><ol class="frise">{modeles}</ol>
<p><a href="nouveautes.html">Toutes les nouveautés</a></p></section>
<section><h2>Dernières versions des outils</h2><ol class="frise">{"".join(outils)}</ol></section>
</div>"""


def entree(e, prix):
    details = ""
    if e["type"] == "modèle":
        m = prix.get(e.get("modele"))
        faits = [f"{tarif(m)} par million de tokens" if tarif(m) else None,
                 f"contexte {contexte(m)}" if contexte(m) else None,
                 "poids ouverts" if m and m["poids_ouverts"] else None]
        details = ", ".join(f for f in faits if f)
        titre = f"<strong>{escape(e['titre'])}</strong>"
    elif e["type"] == "annonce":
        titre = lien(e["lien"], e["titre"], "en")
    else:
        titre = lien(e["lien"], e["titre"])
    details = f"<small>{details}</small>" if details else ""
    return (f'<li data-type="{escape(e["type"])}" data-editeur="{escape(e["editeur"])}"'
            f'{" data-mineure" if e["mineure"] else ""}>'
            f'<time datetime="{e["date"]}">{date_fr(e["date"], annee=False)}</time>'
            f'<div>{titre} <span class="editeur">{escape(e["editeur"])}</span>{details}</div></li>')


def tableau(c, prix):
    modeles = c["modeles"][:LIGNES]
    marge = "bas" in modeles[0]
    agents = c["unite"] == "score IPS"
    decimales = 3 if agents else 1 if c["source"] == "Epoch AI" else 0
    bas = min(m.get("bas", m["score"]) for m in modeles)
    haut = max(m.get("haut", m["score"]) for m in modeles)
    etendue = (haut - bas) or 1
    pos = lambda v: round((v - bas) / etendue * 100, 1)
    egaux = {id(m) for m in ex_aequo(c) or []}
    lignes = []
    for i, m in enumerate(modeles):
        connu = prix.get(m["prix_cle"])
        nom = nom_affiche(m, prix)
        score = nombre(m["score"], decimales)
        if marge:
            trace = (f'<span class="marge" title="Entre {nombre(m["bas"], decimales)} et {nombre(m["haut"], decimales)}">'
                     f'<i style="left:{pos(m["bas"])}%;width:{round(pos(m["haut"]) - pos(m["bas"]), 1)}%"></i>'
                     f'<b style="left:{pos(m["score"])}%"></b></span>')
        else:
            trace = f'<span class="marge" title="{score}"><b style="left:{pos(m["score"])}%"></b></span>'
        etiquettes = '<span class="etiquette">poids ouverts</span>' if ouvert(m, prix) else ""
        if id(m) in egaux:
            etiquettes += '<span class="etiquette egal">à égalité</span>'
        cout, ctx = tarif(connu), contexte(connu)
        lignes.append(
            f'<tr data-nom="{escape(nom.lower())}"{" data-ouvert" if ouvert(m, prix) else ""}'
            f'{" class=suite" if i >= VISIBLES else ""}>'
            f'<td class="n" data-tri="{m["rang"]}">{m["rang"]}</td>'
            f'<th scope="row">{escape(nom)} {etiquettes}</th>'
            f'<td class="n" data-tri="{-m["score"]}">{score}</td><td class="trace">{trace}</td>'
            f'<td class="n" data-tri="{connu["prix_sortie"] if cout else ""}">{cout or "<span class=absent>–</span>"}</td>'
            f'<td class="n ctx" data-tri="{-connu["contexte"] if ctx else ""}">{ctx or "<span class=absent>–</span>"}</td></tr>')
    unite = {"score IPS": "Score", "score Arena": "Score"}.get(c["unite"], "Réussite (%)")
    echelle = f"{nombre(bas, decimales)} à {nombre(haut, decimales)}"
    reste = len(modeles) - VISIBLES
    bouton = f'<button type="button" class="plus" hidden>Afficher {reste} modèles de plus</button>' if reste > 0 else ""
    tri = lambda t: f'<button type="button">{t}</button>'
    return f"""<section class="classement" id="{c["id"]}">
<h2>{escape(c["titre"])}</h2>
<p>{escape(c["note"])} <span class="source">{lien(c["lien"], c["source"])}, {
        "relevé" if c["source"] == "Arena" else "dernier modèle testé sorti le" if c["source"] == "Epoch AI" else ""} {
        "du " if c["source"] == "Arena" else ""}{date_fr(c["date"])}</span></p>
<table><thead><tr><th scope="col" class="n" aria-sort="ascending">{tri("Rang")}</th><th scope="col">Modèle</th>
<th scope="col" class="n">{tri(unite)}</th><th scope="col" class="trace">{"Marge d'erreur" if marge else "Position"} <small>{echelle}</small></th>
<th scope="col" class="n">{tri("Prix")}</th><th scope="col" class="n ctx">{tri("Contexte")}</th></tr></thead>
<tbody>{"".join(lignes)}</tbody></table>{bouton}
</section>"""


def comparatifs(classements, prix):
    menu = "".join(f'<a href="#{c["id"]}">{escape(c["titre"].partition(" (")[0])}</a>' for c in classements)
    return f"""<h1>Comparatifs</h1>
<p class="chapo">Un classement par usage, jamais de note globale : ces tests ne mesurent pas la même chose.</p>
<nav class="sommaire" aria-label="Classements">{menu}</nav>
<form class="filtres" id="filtre-modeles" hidden>
<label>Chercher un modèle <input type="search" name="nom" autocomplete="off"></label>
<label class="case"><input type="checkbox" name="ouvert"> Poids ouverts seulement</label>
<output></output></form>
<p class="legende">Les {LIGNES} premiers de chaque classement. Prix en dollars par million de tokens, en entrée / en sortie,
trié sur la sortie. Un tiret signale une donnée inconnue. « Poids ouverts » : le modèle peut être téléchargé.
« À égalité » : sa marge d'erreur recouvre celle du premier.</p>
{"".join(tableau(c, prix) for c in classements)}"""


def nouveautes(frise, prix, jusqua):
    limite = (date.fromisoformat(jusqua[:10]) - timedelta(days=JOURS)).isoformat()
    recentes = [e for e in frise if e["date"] >= limite]
    mois, blocs = None, []
    for e in recentes:
        if e["date"][:7] != mois:
            mois = e["date"][:7]
            blocs.append(f'{"</ol></section>" if blocs else ""}<section class="mois"><h2>'
                         f'{MOIS[int(mois[5:]) - 1].capitalize()} {mois[:4]}</h2><ol class="frise">')
        blocs.append(entree(e, prix))
    blocs.append("</ol></section>" if blocs else "<p>Aucune nouveauté.</p>")
    libelles = {"modèle": "Modèles", "outil": "Outils", "prix": "Prix", "retrait": "Retraits", "annonce": "Annonces"}
    presents = {e["type"] for e in recentes}
    cases = "".join(
        f'<label class="case"><input type="checkbox" name="type" value="{t}"{"" if t == "annonce" else " checked"}> '
        f'{l} ({sum(e["type"] == t for e in recentes)})</label>'
        for t, l in libelles.items() if t in presents)
    editeurs = "".join(f"<option>{escape(x)}</option>" for x in sorted({e["editeur"] for e in recentes}, key=str.lower))
    return f"""<h1>Nouveautés</h1>
<p class="chapo">Modèles, outils, prix et annonces des {JOURS} derniers jours.</p>
<form class="filtres" id="filtre-frise" hidden>{cases}
<label class="case"><input type="checkbox" name="mineure"> Versions mineures</label>
<label>Éditeur <select name="editeur"><option value="">Tous</option>{editeurs}</select></label>
<output></output></form>
{"".join(blocs)}"""


def statut(video, rubrique, jour):
    if video["retrait"]:
        return "dépassé"
    if not video["date"]:
        return "à revérifier"
    age = (date.fromisoformat(jour[:10]) - date.fromisoformat(video["date"])).days
    return "à revérifier" if age > FRAICHEUR.get(rubrique, FRAICHEUR_DEFAUT) else "à jour"


def bibliotheque(videos, config, jour):
    par_rubrique = {r["id"]: [] for r in config["rubriques"]}
    for v in videos:
        par_rubrique[config["videos"][v["id"]]].append(v)
    blocs, options, comptes = [], [], {"à jour": 0, "à revérifier": 0, "dépassé": 0}
    for r in config["rubriques"]:
        fiches = []
        for v in par_rubrique[r["id"]]:
            etat = statut(v, r["id"], jour)
            comptes[etat] += 1
            quand = f'<time datetime="{v["date"]}">{date_fr(v["date"])}</time>' if v["date"] else "<span>Date inconnue</span>"
            duree = f"{v['minutes']}{FINE}min" if v["minutes"] else ""
            fiches.append(
                f'<li data-statut="{etat}" data-nom="{escape((v["titre"] + " " + v["chaine"]).lower())}">{quand}'
                f'<div>{lien("https://www.youtube.com/watch?v=" + v["id"], v["titre"])}'
                f'<small>{escape(v["chaine"])}{", " + duree if duree else ""}'
                f'{"" if etat == "à jour" else f' <span class="etiquette">{etat}</span>'}</small></div></li>')
        if fiches:
            options.append(f'<option value="{r["id"]}">{escape(r["titre"])} ({len(fiches)})</option>')
            blocs.append(f'<section class="rubrique" id="{r["id"]}"><h2>{escape(r["titre"])}</h2>'
                         f'<ol class="frise longue">{"".join(fiches)}</ol></section>')
    cases = "".join(f'<label class="case"><input type="checkbox" name="statut" value="{s}"'
                    f'{"" if s == "dépassé" else " checked"}> {s.capitalize()} ({n})</label>'
                    for s, n in comptes.items() if n)
    return f"""<h1>Bibliothèque</h1>
<p class="chapo">Les vidéos que j'ai gardées sur l'IA, classées par sujet.</p>
<form class="filtres" id="filtre-biblio" hidden>
<label>Chercher <input type="search" name="nom" autocomplete="off"></label>
<label>Sujet <select name="rubrique"><option value="">Tous</option>{"".join(options)}</select></label>
{cases}<output></output></form>
<p class="legende">« À revérifier » : vidéo de plus de {FRAICHEUR_DEFAUT} jours sur un outil, ou de plus d'un an sur un sujet de fond.
Son contenu a pu changer depuis.</p>
{"".join(blocs)}"""


# --- Génération --------------------------------------------------------------

def construire(racine):
    donnees = racine / "donnees"
    config = stockage.lire(racine / "config/sources.json", {})
    notes = {x["id"]: x["note"] for x in config["arena"] + config["epoch"]}
    classements = [{**c, "note": notes[c["id"]]} for c in stockage.lire(donnees / "classements.json", [])]
    prix = {m["cle"]: m for m in stockage.lire(donnees / "prix.json", [])}
    frise = stockage.lire(donnees / "nouveautes.json", [])
    etat = stockage.lire(donnees / "etat.json", {})
    videos = stockage.lire(donnees / "videos.json", [])
    rubriques = stockage.lire(racine / "config/bibliotheque.json", {})
    if not (classements and prix and frise):
        raise SystemExit("Données absentes : lancer d'abord « make collecter ».")
    collecte = max(s["dernier_succes"] for s in etat.values() if s["dernier_succes"])
    return {
        "index.html": page("index.html", "Hub IA : quel modèle pour quel usage",
                           "Les meilleurs modèles d'IA par usage, leurs prix et les dernières sorties.",
                           accueil(classements, prix, frise, etat), collecte),
        "comparatifs.html": page("comparatifs.html", "Comparatifs des modèles | Hub IA",
                                 "Classements des modèles d'IA par usage, avec score, marge d'erreur, prix et contexte.",
                                 comparatifs(classements, prix), collecte),
        "nouveautes.html": page("nouveautes.html", "Nouveautés de l'IA | Hub IA",
                                "Les sorties de modèles et d'outils d'IA, filtrables par éditeur et par type.",
                                nouveautes(frise, prix, collecte), collecte),
        "bibliotheque.html": page("bibliotheque.html", "Bibliothèque | Hub IA",
                                  "Une sélection de vidéos sur l'IA, classées par sujet et par fraîcheur.",
                                  bibliotheque(videos, rubriques, collecte), collecte),
        "style.css": (racine / "assets/style.css").read_text(encoding="utf-8"),
        "hub.js": (racine / "assets/hub.js").read_text(encoding="utf-8"),
        ".nojekyll": "",
    }


def generer(racine, simulation, afficher=print):
    sortie = racine / "docs"
    for nom, contenu in construire(racine).items():
        chemin = sortie / nom
        inchange = chemin.exists() and chemin.read_text(encoding="utf-8") == contenu
        afficher(f"  {'inchangé' if inchange else 'modifié '}  {nom}  ({len(contenu.encode()) // 1024} Ko)")
        if not simulation and not inchange:
            stockage.ecrire_texte(chemin, contenu)
    afficher("(simulation : rien n'a été écrit)" if simulation else f"Site dans {sortie}")
    return 0
