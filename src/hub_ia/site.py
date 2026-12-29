"""Génère le site statique (docs/) à partir des JSON de donnees/."""
import re
from datetime import date, datetime, time, timedelta, timezone
from email.utils import format_datetime
from html import escape
from urllib.parse import urlsplit

from . import graphiques, mesures, podcast, stockage

LIGNES, VISIBLES, JOURS = 30, 10, 90
JOURS_FLUX = 30
MOIS = ("janvier février mars avril mai juin juillet août septembre octobre novembre décembre").split()
PAGES = [("index.html", "Accueil"), ("comparatifs.html", "Comparatifs"), ("nouveautes.html", "Nouveautés"),
         ("bibliotheque.html", "Bibliothèque")]
DESCRIPTIONS = {
    "index.html": "Le podium des meilleurs modèles, usage par usage.",
    "comparatifs.html": "Les classements complets, avec les scores et les prix.",
    "nouveautes.html": "Les dernières sorties de modèles et d'outils.",
    "bibliotheque.html": "Des vidéos, des outils et des liens, classés par sujet.",
    "pc.html": "Des modèles gratuits, essayés sur un ordinateur portable.",
    "pratiques.html": "Mieux demander, vérifier et protéger ses données.",
    "podcast.html": "L'actualité de l'IA en quelques minutes, chaque semaine."}
PAGE_ERREUR = "404.html"
PAGE_PC = ("pc.html", "Sur PC")  # au menu dès qu'il y a des mesures
PAGE_PRATIQUES = ("pratiques.html", "Pratiques")  # au menu dès que config/pratiques.json existe
LECTURE = 4  # mots lus par seconde, en silence : ordre de grandeur
PAGE_PODCAST = ("podcast.html", "Podcast")  # au menu dès qu'il y a un épisode
# Au-delà, une vidéo est « à revérifier ». Les outils changent vite, les fondamentaux non.
FRAICHEUR = {"fondamentaux": 365, "societe": 365}
FRAICHEUR_DEFAUT = 90
FINE = "\u202f"  # espace fine insécable
CSP = ("default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'self'; font-src 'self'; "
       "img-src 'self' data:; media-src 'self'; base-uri 'none'; form-action 'none'")
ICONE = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E"
         "%3Crect width='16' height='16' rx='4' fill='%23ff7a52'/%3E%3Crect x='2.5' y='4' width='11' height='8.5' rx='2.4' "
         "fill='%2317171c'/%3E%3Crect x='5' y='6.4' width='1.7' height='3.6' rx='.85' fill='%23fff'/%3E"
         "%3Crect x='9.3' y='6.4' width='1.7' height='3.6' rx='.85' fill='%23fff'/%3E%3C/svg%3E")
# Une couleur par page : pleine en haut, par touches ensuite.
COULEURS = {"index.html": "corail", "comparatifs.html": "lilas", "nouveautes.html": "jaune",
            "bibliotheque.html": "vert", "podcast.html": "rose", "pc.html": "ciel",
            "pratiques.html": "citron"}
TEINTES = {"blanc": "#fff", "jaune": "#ffd45c", "vert": "#8fd9a8", "lilas": "#b3bcff", "rose": "#ff9ec4", "corail": "#ff7a52", "ciel": "#8ed4f5", "citron": "#d3e86b"}
ICONES_USAGES = {
    "conversation": "message-circle", "francais": "languages", "redaction": "pen-line", "maths": "sigma",
    "code-web": "code", "agents": "bot", "vision": "scan-eye", "recherche": "globe", "image": "image",
    "retouche": "wand-sparkles", "video": "clapperboard", "raisonnement-scientifique": "flask-conical",
    "maths-avancees": "square-function", "exactitude": "badge-check"}
ICONES_RUBRIQUES = {
    "modeles": "box", "code": "code", "local": "cpu", "image": "image", "audio": "audio-lines",
    "automatisation": "workflow", "fondamentaux": "graduation-cap", "societe": "users"}
# Début ou partie du nom d'éditeur → logo de assets/icones.svg. Sans correspondance, pas de logo.
MARQUES = {
    "hugging": "huggingface", "openai": "openai", "anthropic": "anthropic", "google": "google", "mistral": "mistral", "ministral": "mistral",
    "meta": "meta", "alibaba": "qwen", "qwen": "qwen", "z.ai": "zai", "zai": "zai", "xai": "xai", "minimax": "minimax",
    "moonshot": "moonshot", "xiaomi": "xiaomimimo", "deepseek": "deepseek", "cohere": "cohere", "ollama": "ollama",
    "comfyui": "comfyui", "n8n": "n8n"}
# Colonnes du tableau « Qui est bon à quoi » : les marques présentes dans le plus de classements.
MARQUES_COMPAREES = {"openai": "OpenAI", "anthropic": "Anthropic", "google": "Google", "meta": "Meta", "xai": "xAI",
                     "qwen": "Alibaba", "moonshot": "Moonshot", "deepseek": "DeepSeek", "zai": "Z.ai", "mistral": "Mistral"}
USAGES_ACCUEIL = ("conversation", "francais", "code-web", "agents", "exactitude")
# Questions de « Trouver mon IA » : classement → usage, en mots simples.
USAGES_GUIDE = {
    "francais": "Discuter en français", "redaction": "Écrire", "code-web": "Coder",
    "agents": "Longue tâche", "recherche": "Chercher sur le web", "maths": "Calculer",
    "vision": "Lire une image", "image": "Créer une image", "retouche": "Retoucher", "video": "Créer une vidéo"}
RECORDS = ("maths-avancees", "exactitude")
IMAGES = {  # fichier : (largeur, hauteur, description, crédit, page d'origine)
    "turc": (900, 911, "Gravure d'un automate joueur d'échecs, un homme caché dans son meuble", "Joseph Racknitz, le Turc mécanique, 1789",
             "https://commons.wikimedia.org/wiki/File:Racknitz_-_The_Turk_3.jpg"),
    "lecture": (1000, 579, "Gravure d'une immense salle de lecture sous une coupole", "Salle de lecture du British Museum, 1859",
                "https://commons.wikimedia.org/wiki/File:Reading-room_of_the_British_Museum_LCCN2007682650.jpg")}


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


def icone(nom):
    return f'<svg class="ic" aria-hidden="true"><use href="icones.svg#{nom}"/></svg>'


def marque(editeur):
    nom = (editeur or "").lower()
    return next((fichier for cle, fichier in MARQUES.items() if cle in nom), None)


def logo(editeur):
    nom = marque(editeur)
    return icone("m-" + nom) if nom else ""


def image(nom, differee=True):
    largeur, hauteur, description, _, _ = IMAGES[nom]
    return (f'<img src="images/{nom}.webp" width="{largeur}" height="{hauteur}" alt="{escape(description)}"'
            f'{" loading=lazy" if differee else ""}>')


def bande(couleur, contenu, classe="", attributs=""):
    """Section pleine largeur. « plein » garde sa couleur même en thème sombre."""
    return f'<section class="bande {couleur}{" " + classe if classe else ""}"{attributs}><div class="cadre">{contenu}</div></section>'


COEUR = "M0 9C-3 4-10 1-10-4C-10-8-7-10-5-10C-2-10 0-8 0-6C0-8 2-10 5-10C7-10 10-8 10-4C10 1 3 4 0 9Z"
ACCESSOIRES = {
    "coche": '<circle class="or" cx="112" cy="-486" r="54"/><path class="arc" d="M86-486 106-464 140-508"/>',
    "couronne": '<path class="or" d="M-80-462-92-548-44-506 0-560 44-506 92-548 80-462Z"/>',
    "casque": '<path class="arc" d="M-138-350V-372A138 128 0 0 1 138-372V-350"/>'
              '<rect class="or" x="-166" y="-396" width="46" height="104" rx="22"/><rect class="or" x="120" y="-396" width="46" height="104" rx="22"/>',
    "livre": '<path class="or" d="M0-96C-30-122-84-124-124-112V-226C-84-238-30-236 0-210C30-236 84-238 124-226V-112C84-124 30-122 0-96ZM0-96V-210"/>',
    "porte-voix": '<path class="or" d="M96-196 214-262V-104L96-160ZM96-196H62V-160H96Z"/>',
    "question": '<text class="or" x="112" y="-468" text-anchor="middle" transform="rotate(14 112 -500)">?</text>'}


def robot(teinte="blanc", ventre="", accessoire=""):
    """Robot dessiné, purement décoratif. « ventre » : logo d'éditeur ou chiffre. Les yeux suivent le pointeur (hub.js)."""
    if ventre.isdigit():
        dessin = f'<text x="0" y="-122" text-anchor="middle">{ventre}</text>'
    elif ventre:
        dessin = f'<svg x="-40" y="-190" width="80" height="80"><use href="icones.svg#m-{ventre}"/></svg>'
    else:
        dessin = f'<path transform="translate(0 -148) scale(3)" d="{COEUR}"/>'
    antenne = "" if accessoire in ("couronne", "casque") else '<path class="n" d="M-5-492H5V-448H-5Z"/><circle class="n" cy="-502" r="20"/>'
    return (f'<svg class="robot" viewBox="-170 -570 340 580" aria-hidden="true" style="--t:{TEINTES[teinte]}"><g class="corps">'
            f'<path class="n" d="M-52-72H-22V6H-52ZM22-72H52V6H22Z"/><rect class="n bras g" x="-107" y="-215" width="30" height="128" rx="15"/>'
            f'<rect class="n bras d" x="77" y="-215" width="30" height="128" rx="15"/><rect class="n" x="-84" y="-236" width="168" height="176" rx="36"/>'
            f'<g class="t">{dessin}</g>{antenne}<rect class="n" x="-128" y="-452" width="256" height="206" rx="48"/>'
            f'<g class="t yeux"><rect x="-61" y="-392" width="26" height="56" rx="13"/><rect x="35" y="-392" width="26" height="56" rx="13"/></g>'
            f'<g class="t amour"><path transform="translate(-48 -364) scale(3)" d="{COEUR}"/><path transform="translate(48 -364) scale(3)" d="{COEUR}"/></g>'
            f'<path class="bouche" d="{"M-32-286Q-16-302 0-286T32-286" if accessoire == "question" else "M-30-296Q0-276 30-296"}"/>{ACCESSOIRES.get(accessoire, "")}</g></svg>')


def banniere(titre, chapo, robots, couleur):
    return (f'<div class="bande plein {couleur} banniere"><div class="cadre"><div><h1>{titre}</h1><p class="chapo">{chapo}</p></div>'
            f'<div class="troupe">{robots}</div></div></div>')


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


def ecrire_score(classement, valeur):
    if classement["source"] == "Epoch AI":
        return f"{nombre(valeur, 1)}{FINE}%"
    return nombre(valeur, 3 if classement["unite"] == "score IPS" else 0)


# --- Graphiques --------------------------------------------------------------
# Des éléments HTML placés en pourcentage : le texte garde sa taille sur téléphone, un SVG réduit deviendrait illisible.

def plan(points, retenus, x, y, reperes_x, reperes_y, infos, titre, numeros=False, coin=""):
    """Nuage de points. « retenus » : points mis en avant, reliés par une ligne en marches."""
    choisis = {id(p) for p in retenus}
    grille = "".join(f'<span class="gy" style="bottom:{y(v)}%"><i>{t}</i></span>' for v, t in reperes_y)
    grille += "".join(f'<span class="gx" style="left:{x(v)}%"><i>{t}</i></span>' for v, t in reperes_x)
    trace = graphiques.escalier([(x(p["x"]), y(p["y"])) for p in retenus])
    ronds = "".join(
        f'<b style="left:{x(p["x"])}%;bottom:{y(p["y"])}%" data-info="{escape(infos(p))}"></b>'
        for p in points if id(p) not in choisis)
    ronds += "".join(
        f'<b class="cle" style="left:{x(p["x"])}%;bottom:{y(p["y"])}%" data-info="{escape(infos(p))}">'
        f'{len(retenus) - i if numeros else ""}</b>' for i, p in enumerate(retenus))
    return (f'<div class="plan{" numerote" if numeros else ""}" role="img" aria-label="{escape(titre)}">{grille}'
            f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="{trace}"/></svg>'
            f'{coin}{ronds}</div>')


def nuage_prix(c, prix):
    """Score et prix d'un classement, avec la liste des meilleurs choix. Vide si trop peu de prix connus."""
    points = graphiques.points_prix(c, prix)
    if len(points) < 8:
        return ""
    retenus = graphiques.frontiere(points)
    xs, ys = [p["x"] for p in points], [p["y"] for p in points]
    decimales = 1 if c["unite"] == "score IPS" else 0
    unite = f"{FINE}%" if c["source"] == "Epoch AI" else ""
    nom = lambda p: nom_affiche(p["modele"], prix)
    dessin = plan(
        points, retenus, graphiques.echelle(min(xs), max(xs), True), graphiques.echelle(min(ys), max(ys)),
        [(v, f"{nombre(v, 1 if v < 1 else 0)}{FINE}$") for v in graphiques.GRADUATIONS_PRIX if min(xs) <= v <= max(xs)],
        [(v, nombre(v, decimales) + unite) for v in graphiques.graduations(min(ys), max(ys))],
        lambda p: f'{nom(p)}|{ecrire_score(c, p["y"])}, {montant(p["x"])}{FINE}$',
        f"Score et prix de {len(points)} modèles. Les meilleurs choix à chaque prix sont dans la liste qui suit.",
        numeros=True, coin='<span class="coin">↖ mieux et moins cher</span>')
    choix = "".join(
        f'<li><span>{logo(p["modele"].get("editeur"))}{escape(nom(p))}</span>'
        f'<small>{montant(p["x"])}{FINE}$, score {ecrire_score(c, p["y"])}</small></li>' for p in reversed(retenus))
    return (f'<div class="nuage"><figure>{dessin}<figcaption>Prix de sortie par million de tokens (échelle logarithmique) ; '
            f'score vers le haut</figcaption></figure>'
            f'<div><h3>Le meilleur à chaque prix</h3><ol class="choix">{choix}</ol></div></div>')


def score_et_prix(classements, prix):
    par_id = {c["id"]: c for c in classements}
    vues = [(par_id[i], v) for i in USAGES_ACCUEIL if i in par_id and (v := nuage_prix(par_id[i], prix))]
    if not vues:
        return ""
    # Sans JavaScript, ces liens mènent au même graphique dans les comparatifs.
    menu = "".join(f'<a href="comparatifs.html#{c["id"]}" data-vue="{c["id"]}"{"" if i else " aria-current=true"}>'
                   f'{icone(ICONES_USAGES.get(c["id"], "box"))}{escape(c["titre"].partition(" (")[0])}</a>'
                   for i, (c, _) in enumerate(vues))
    blocs = "".join(f'<div class="vue" data-vue="{c["id"]}"{" hidden" if i else ""}>{v}</div>' for i, (c, v) in enumerate(vues))
    return bande("corail", f"""<h2>Payer plus cher, pour gagner combien&nbsp;?</h2>
<p>Chaque point est un modèle. Les numéros relient les meilleurs choix : aucun modèle moins cher ne fait mieux.</p>
<nav class="sommaire" aria-label="Usage affiché">{menu}</nav>{blocs}
<p class="legende">Deux scores proches peuvent être à égalité : voir la marge d'erreur dans les
<a href="comparatifs.html">comparatifs</a>. Seuls les modèles au prix connu sont affichés.</p>""", "graphique")


def qui_est_bon(classements):
    entetes = "".join(f'<th scope="col">{icone("m-" + m)}<span>{nom}</span></th>' for m, nom in MARQUES_COMPAREES.items())
    lignes = []
    for c in classements:
        r = graphiques.rangs(c, marque)
        cases = "".join(
            f'<td class="r{1 if r[m] == 1 else 2 if r[m] <= 3 else 3 if r[m] <= 10 else 4 if r[m] <= 30 else 5}">{r[m]}</td>'
            if m in r else '<td class="r5"><span class="absent">–</span></td>' for m in MARQUES_COMPAREES)
        lignes.append(f'<tr><th scope="row"><a href="comparatifs.html#{c["id"]}">{icone(ICONES_USAGES.get(c["id"], "box"))}'
                      f'{escape(c["titre"].partition(" (")[0])}</a></th>{cases}</tr>')
    return bande("corail", f"""<h2>Qui est bon à quoi</h2>
<p>Le rang du meilleur modèle de chaque éditeur. Plus la case est colorée, mieux il est classé.</p>
<table class="rangs"><thead><tr><td></td>{entetes}</tr></thead><tbody>{"".join(lignes)}</tbody></table>
<p class="legende"><span class="noms">De gauche à droite : {", ".join(MARQUES_COMPAREES.values())}. </span>Un tiret : aucun modèle dans les 100 premiers. Une ligne sans « 1 » : la première place revient à un éditeur absent du tableau.</p>""", "graphique")


def records(classements, prix):
    blocs = []
    for c in classements:
        points = graphiques.points_dates(c) if c["id"] in RECORDS else []
        if len(points) < 8:
            continue
        retenus = graphiques.frontiere(points)
        xs = [p["x"] for p in points]
        debut, fin = date.fromordinal(min(xs)), date.fromordinal(max(xs))
        mois = [date(a, m, 1) for a in range(debut.year, fin.year + 1) for m in (1, 7) if debut <= date(a, m, 1) <= fin]
        quand = lambda p: f"{MOIS[date.fromordinal(p['x']).month - 1]} {date.fromordinal(p['x']).year}"
        # « o4-mini-2025-04-16 » → « o4-mini » : la date de sortie est déjà affichée à côté.
        nom = lambda p: re.sub(r"[- ]\(?\d{4}-\d\d-\d\d\)?$", "", nom_affiche(p["modele"], prix))
        premier, dernier = retenus[0], retenus[-1]
        dessin = plan(
            points, retenus, graphiques.echelle(min(xs), max(xs)), graphiques.echelle(0, 100),
            [(d.toordinal(), f"{'janv.' if d.month == 1 else 'juil.'} {d.year}") for d in mois],
            [(v, f"{v}{FINE}%") for v in (0, 25, 50, 75, 100)],
            lambda p: f"{nom(p)}|{ecrire_score(c, p['y'])}, {quand(p)}",
            f"Résultats selon la date de sortie des modèles. Le record passe de {ecrire_score(c, premier['y'])} à {ecrire_score(c, dernier['y'])}.")
        liste = "".join(f"<li>{escape(nom(p))} <small>{ecrire_score(c, p['y'])}, {quand(p)}</small></li>" for p in reversed(retenus))
        blocs.append(f"""<div><h3>{escape(c["titre"])}</h3>
<p>De <strong>{ecrire_score(c, premier["y"])}</strong> ({escape(nom(premier))}, {quand(premier)})
à <strong>{ecrire_score(c, dernier["y"])}</strong> ({escape(nom(dernier))}, {quand(dernier)}).</p>
<figure>{dessin}</figure><details><summary>Voir les {len(retenus)} records</summary><ol class="choix simple">{liste}</ol></details></div>""")
    if not blocs:
        return ""
    return bande("jaune", f"""<h2>À quelle vitesse les modèles progressent</h2>
<p>Chaque point est un modèle, placé à sa date de sortie. La ligne suit le meilleur résultat obtenu jusque-là.</p>
<div class="colonnes">{"".join(blocs)}</div>
<p class="legende">Source : {lien("https://epoch.ai/benchmarks", "Epoch AI")}. Seuls les 100 meilleurs résultats de chaque test sont pris en compte.</p>""", "graphique")


# --- Pages -------------------------------------------------------------------

def apercu_partage(fichier, titre, description, adresse):
    """Balises lues par Slack, WhatsApp ou LinkedIn. Elles demandent des adresses complètes. Images : partage.py."""
    page = adresse + ("" if fichier == "index.html" else fichier)
    proprietes = {"og:type": "website", "og:site_name": "Hub IA", "og:locale": "fr_FR", "og:title": titre,
                  "og:description": description, "og:url": page,
                  "og:image": f"{adresse}partage/{fichier.removesuffix('.html')}.png", "og:image:type": "image/png",
                  "og:image:width": "1200", "og:image:height": "630", "og:image:alt": f"{titre}, avec les robots du site"}
    return (f'<link rel="canonical" href="{escape(page)}">\n'
            + "\n".join(f'<meta property="{p}" content="{escape(v)}">' for p, v in proprietes.items())
            + '\n<meta name="twitter:card" content="summary_large_image">')


def page(fichier, titre, description, corps, collecte, pages, adresse):
    # La page d'erreur n'a pas d'adresse à elle : ni image de partage, ni moteurs de recherche.
    entete = (apercu_partage(fichier, titre, description, adresse) if fichier != PAGE_ERREUR
              else '<meta name="robots" content="noindex">')
    menu = "".join(
        f'<a href="{f}"{" aria-current=page" if f == fichier else ""}>{t}</a>' for f, t in pages)
    abonnements = [("Nouveautés Hub IA", "nouveautes.xml")] + ([("Podcast Hub IA", "podcast.xml")] if PAGE_PODCAST in pages else [])
    flux = "".join(f'<link rel="alternate" type="application/rss+xml" title="{t}" href="{f}">\n' for t, f in abonnements)
    credits = "".join(f"<li>{lien(url, credit)}</li>" for _, _, _, credit, url in IMAGES.values())
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<title>{escape(titre)}</title>
<meta name="description" content="{escape(description)}">
{entete}
<link rel="icon" href="{ICONE}">
<link rel="preload" href="polices/schibsted-grotesk-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="style.css">
{flux}<script src="hub.js" defer></script>
</head>
<body>
<a class="evitement" href="#contenu">Aller au contenu</a>
<header class="tete plein {COULEURS.get(fichier, "corail")}"><div class="cadre">
<a class="marque" href="index.html">Hub IA</a>
<nav aria-label="Pages">{menu}</nav>
</div></header>
<main id="contenu">
{corps}
</main>
<footer><div class="cadre">
<p>Données collectées le {date_fr(collecte)}, sélectionnées et mises en forme pour ce site. Classements :
{lien("https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset", "Arena")} et
{lien("https://epoch.ai/benchmarks", "Epoch AI")}, sous licence
{lien("https://creativecommons.org/licenses/by/4.0/deed.fr", "CC BY 4.0")}. Prix et caractéristiques :
{lien("https://models.dev", "models.dev")}, sous licence MIT.</p>
<details><summary>Crédits des images, icônes et logos</summary>
<p>Gravures et dessins du domaine public, par Wikimedia Commons :</p><ul>{credits}</ul>
<p>Icônes {lien("https://lucide.dev", "Lucide")} (ISC), logos {lien("https://github.com/lobehub/lobe-icons", "Lobe Icons")} (MIT),
police {lien("https://github.com/schibsted/schibsted-grotesk", "Schibsted Grotesk")} (OFL). Les logos sont des marques
de leurs propriétaires ; ce site n'est lié à aucun d'eux.</p></details>
</div></footer>
</body>
</html>
"""


def page_introuvable(collecte, pages, adresse):
    """GitHub Pages l'affiche pour toute adresse inconnue, à n'importe quelle profondeur (/hub-ia/a/b) :
    un lien relatif y casserait, donc tout part de la racine du site. La CSP interdit <base>."""
    liste = "".join(f'<li><div><a href="{f}">{t}</a><small>{DESCRIPTIONS[f]}</small></div></li>' for f, t in pages)
    corps = (banniere("Page introuvable", "L'adresse est fausse, ou la page a changé de place.", robot("blanc", "", "question"), "corail")
             + bande("corail", f'<div class="cote"><h2>Où aller&nbsp;?</h2><ol class="frise seule">{liste}</ol></div>'))
    html = page(PAGE_ERREUR, "Page introuvable | Hub IA", "Cette page n'existe pas.", corps, collecte, pages, adresse)
    return re.sub(r'(href|src)="(?!https:|data:|#)', rf'\1="{urlsplit(adresse).path}', html)


# Usages où l'on paie une image ou une vidéo : un prix par million de tokens y dit peu de chose.
VISUELS = {"image", "retouche", "video"}
COUT_VISUEL = ("Le coût d'une image ou d'une vidéo dépend souvent de sa taille ou de sa durée\u00a0: "
               "il se compare mal à un prix par million de tokens.")


def note_prix(c, prix):
    """Sous le podium : l'unité des prix affichés, et pourquoi il en manque."""
    connus = [bool(tarif(prix.get(m["prix_cle"]))) for m in c["modeles"][:3]]
    phrases = ["Prix par million de tokens, entrée / sortie."] if any(connus) else []
    if not all(connus):
        phrases.append("«\u00a0Prix non connu\u00a0»\u00a0: notre source, models.dev, n'indique pas de prix officiel pour ce modèle, "
                       "ou le nomme autrement. Aucun prix n'est deviné.")
        if c["id"] in VISUELS:
            phrases.append(COUT_VISUEL)
    return " ".join(phrases)


def podium(c, prix):
    egaux = {id(m) for m in ex_aequo(c) or []}
    marches = []
    for i in (1, 0, 2):  # l'ordre d'un vrai podium : deuxième, premier, troisième
        if i >= len(c["modeles"]):
            continue
        m = c["modeles"][i]
        cout = tarif(prix.get(m["prix_cle"]))
        egal = '<span class="etiquette">à égalité</span>' if id(m) in egaux else ""
        marches.append(
            f'<li class="m{i + 1}">{robot(("blanc", "jaune", "rose")[i], marque(m.get("editeur")) or "", "" if i else "couronne")}'
            f'<div class="marche"><span class="place">{m["rang"]}</span><strong>{escape(nom_affiche(m, prix))}</strong>'
            f'<span>{cout or "Prix non connu"}</span>{egal}</div></li>')
    eco = moins_cher(c, prix)
    conseil = (f'<p><strong>Le moins cher du top 10 :</strong> {escape(nom_affiche(eco, prix))}, {tarif(prix[eco["prix_cle"]])}.</p>'
               if eco and eco is not c["modeles"][0] else "")
    return (f'<ol class="podium">{"".join(marches)}</ol><div class="pied-podium">{conseil}<p>{note_prix(c, prix)}</p>'
            f'<p><a href="comparatifs.html#{c["id"]}">Voir le classement complet</a>. Source : {lien(c["lien"], c["source"])}, {date_fr(c["date"])}.</p></div>')


def conseiller(c, prix, budget, libre):
    """Conseils de « Trouver mon IA » : [(modèle, raison)], et le modèle en cours de retrait écarté alors qu'il était mieux classé.

    « meilleur » : le mieux classé, et au plus deux autres que la marge d'erreur ne départage pas.
    « eco » : le moins cher des 10 premiers dont le prix est connu.
    """
    retire = lambda m: (prix.get(m["prix_cle"]) or {}).get("statut") == "deprecated"
    possibles = [m for m in c["modeles"] if ouvert(m, prix) or not libre]
    restants = [m for m in possibles if not retire(m)]
    if not restants:
        return [], None
    premier, genre = restants[0], " à poids ouverts" if libre else ""
    ecarte = possibles[0] if possibles[0] is not premier else None
    if budget == "eco":
        premiers = [m for m in possibles[:10] if not retire(m)]
        choix = moins_cher({"modeles": premiers}, prix)
        if not choix:
            return [], None
        parmi = min(10, len(possibles))
        raison = f"Le moins cher des {parmi} mieux classés{genre}, parmi les prix connus." if parmi > 1 else f"Le seul modèle{genre} de ce classement."
        return [(choix, raison)], None
    conseils, vus = [(premier, f"Le mieux classé{genre}{', hors modèles retirés' if ecarte else ''}.")], {premier["nom"].partition(" (")[0]}
    for m in ex_aequo({"modeles": restants}) or []:
        nom = m["nom"].partition(" (")[0]  # un même modèle paraît avec plusieurs réglages : « (High) », « (Max) »
        if nom not in vus and len(conseils) < 3:
            vus.add(nom)
            conseils.append((m, "À égalité avec le premier conseil, vu la marge d'erreur."))
    return conseils, ecarte


def guide(classements, prix):
    """« Trouver mon IA » : toutes les réponses sont calculées ici ; hub.js montre seulement celle qui correspond."""
    connus = {c["id"]: c for c in classements}
    usages = [(connus[i], libelle) for i, libelle in USAGES_GUIDE.items() if i in connus]
    if not usages:
        return ""
    reponses = []
    for c, _ in usages:
        for budget in ("meilleur",) if c["id"] in VISUELS else ("meilleur", "eco"):
            for libre in (False, True):
                conseils, ecarte = conseiller(c, prix, budget, libre)
                fiches = "".join(
                    f'<li><strong>{logo(m.get("editeur"))}{escape(nom_affiche(m, prix))}</strong><p>{raison}</p>'
                    f'<small>{m["rang"]}{"er" if m["rang"] == 1 else "e"} sur {len(c["modeles"])}. '
                    f'{(tarif(prix.get(m["prix_cle"])) or "Prix non connu") + "." if c["id"] not in VISUELS else ""}</small></li>'
                    for m, raison in conseils)
                corps = f"<ol>{fiches}</ol>" if fiches else (
                    "<p><strong>Pas de conseil possible.</strong> "
                    + ("Aucun prix connu pour ces modèles." if budget == "eco" else "Aucun modèle de ce classement ne correspond.") + "</p>")
                if ecarte:
                    corps += f"<p>{escape(nom_affiche(ecarte, prix))} est mieux classé, mais son retrait est annoncé.</p>"
                if libre and conseils:
                    corps += "<p>Téléchargeable ne veut pas dire léger : beaucoup demandent une machine puissante. Lire aussi la licence.</p>"
                reponses.append(f'<div class="conseil" data-choix="{c["id"]} {budget} {"libre" if libre else "tous"}" hidden>{corps}'
                                f'<p><a href="comparatifs.html#{c["id"]}">Voir le classement complet</a>, du {date_fr(c["date"])}.</p></div>')
    puce = lambda nom, valeur, texte, coche, plus="": (
        f'<label class="puce"><input type="radio" name="{nom}" value="{valeur}"{" checked" if coche else ""}{plus}><span>{texte}</span></label>')
    choix_usages = "".join(puce("usage", c["id"], icone(ICONES_USAGES.get(c["id"], "box")) + libelle, i == 0,
                                " data-visuel" if c["id"] in VISUELS else "") for i, (c, libelle) in enumerate(usages))
    return bande("corail", f'''<h2>Trouver mon IA</h2><div class="questions"><form>
<fieldset><legend>Pour quoi faire ?</legend>{choix_usages}</fieldset>
<fieldset class="budget"><legend>Quel budget ?</legend>{puce("budget", "meilleur", "Le meilleur", True)}{puce("budget", "eco", "Le moins cher parmi les bons", False)}</fieldset>
<fieldset><legend>Une contrainte ?</legend>{puce("contrainte", "tous", "Aucune", True)}{puce("contrainte", "libre", "Un modèle téléchargeable", False)}</fieldset></form>
<div class="reponse" aria-live="polite"><div class="tete-reponse"><h3>Notre conseil</h3>{robot("blanc")}</div>{"".join(reponses)}</div></div>
<p class="legende">Prix pour les développeurs, en dollars par million de tokens, entrée / sortie. Un abonnement se paie autrement.
Un classement ne remplace pas un essai sur votre propre travail.</p>''', "guide", " hidden")


def podiums(classements, prix):
    menu = "".join(f'<a href="comparatifs.html#{c["id"]}" data-vue="{c["id"]}"{"" if i else " aria-current=true"}>'
                   f'{icone(ICONES_USAGES.get(c["id"], "box"))}{escape(c["titre"].partition(" (")[0])}</a>'
                   for i, c in enumerate(classements))
    vues = "".join(f'<div class="vue" data-vue="{c["id"]}"{" hidden" if i else ""}>{podium(c, prix)}</div>'
                   for i, c in enumerate(classements))
    return bande("corail", f'''<h2>Le podium pour…</h2><nav class="sommaire" aria-label="Usage du podium">{menu}</nav>{vues}''',
                 "graphique scene", ' id="podium"')


def accueil(classements, prix, frise, etat, nb_videos, nb_liens, episode=None):
    sorties = []
    for e in [e for e in frise if e["type"] == "modèle" and not e["mineure"]][:7]:
        cout = tarif(prix.get(e.get("modele")))
        sorties.append(f'<li><strong>{escape(e["titre"])}</strong><span>{logo(e["editeur"])}{escape(e["editeur"])}, '
                       f'{date_fr(e["date"], annee=False)}{f"<br>{cout}" if cout else ""}</span></li>')
    outils, vus = [], set()
    for e in frise:
        produit = e["titre"].split(" ")[0] if e["type"] == "outil" else None
        if e["type"] == "outil" and not e["mineure"] and (e["editeur"], produit) not in vus:
            vus.add((e["editeur"], produit))
            outils.append(entree(e, prix))
    pannes = [nom for nom, s in etat.items() if s["erreur"]]
    alerte = (f'<p class="alerte"><strong>Données incomplètes.</strong> Sources en échec à la dernière collecte : '
              f'{escape(", ".join(pannes))}. Leurs dernières données connues sont affichées.</p>') if pannes else ""
    foule = "".join(robot(t, m) for t, m in (("blanc", "openai"), ("jaune", "anthropic"), ("vert", "google"), ("lilas", "mistral"),
                                              ("rose", "meta"), ("blanc", "deepseek"), ("jaune", "xai")))
    ecoute = (f'''<a class="porte rose" href="podcast.html"><h2>À écouter</h2><p>{escape(episode["titre"])}. {duree(episode["secondes"])}.</p>
<div class="troupe">{robot("jaune", "", "casque")}</div></a>''' if episode else "")
    return f"""<div class="bande plein corail heros"><div class="cadre">{alerte}<div><h1>Quelle IA pour quoi faire&nbsp;?</h1>
<p class="chapo">Les meilleurs modèles du moment, usage par usage. <a href="#podium">Voir le podium</a></p></div>
<div class="foule">{foule}</div></div></div>
{guide(classements, prix)}
{podiums(classements, prix)}
{score_et_prix(classements, prix)}
{bande("nuit", f'<h2>Ils viennent d’arriver</h2><ol class="arrivees">{"".join(sorties)}</ol><p class="legende">Prix par million de tokens, entrée / sortie.</p><p><a class="bouton" href="nouveautes.html">Toutes les nouveautés</a></p>')}
{qui_est_bon(classements)}
<div class="portes"><a class="porte vert" href="bibliotheque.html"><h2>À regarder</h2>
<p>{nb_videos} vidéos et {nb_liens} liens choisis, classés par sujet.</p>{image("lecture")}</a>{ecoute}</div>
{bande("corail", f'<div class="cote"><h2>Côté outils</h2><ol class="frise">{"".join(outils)}</ol></div>')}
{bande("corail", f'''<div class="recit"><div><h2>Un bon score peut cacher quelque chose</h2>
<p>À partir de 1770, le Turc mécanique a battu ses adversaires aux échecs. Un joueur était caché dans le meuble.</p>
<p>Les classements ont aussi leurs angles morts. Avant de choisir, regarder la marge d'erreur, la date du relevé et le prix,
puis essayer le modèle sur son propre travail.</p></div>{image("turc")}</div>''')}"""


def ancre(e):
    """Repère d'une ligne tirée de models.dev (modèle, prix, retrait), qui n'a pas de page à elle chez son éditeur."""
    return re.sub(r"[^a-z0-9]+", "-", e["id"].lower().replace("è", "e"))


def details_modele(e, prix):
    m = prix.get(e.get("modele")) if e["type"] == "modèle" else None
    faits = [f"{tarif(m)} par million de tokens" if tarif(m) else None,
             f"contexte {contexte(m)}" if contexte(m) else None,
             "poids ouverts" if m and m["poids_ouverts"] else None]
    return ", ".join(f for f in faits if f)


def entree(e, prix):
    details = details_modele(e, prix)
    if e["type"] == "modèle":
        titre = f"<strong>{escape(e['titre'])}</strong>"
    elif e["type"] == "annonce":
        titre = lien(e["lien"], e["titre"], "en")
    else:
        titre = lien(e["lien"], e["titre"])
    details = f"<small>{details}</small>" if details else ""
    repere = f' id="{ancre(e)}"' if "modele" in e else ""
    return (f'<li{repere} data-type="{escape(e["type"])}" data-editeur="{escape(e["editeur"])}"'
            f'{" data-mineure" if e["mineure"] else ""}>'
            f'<time datetime="{e["date"]}">{date_fr(e["date"], annee=False)}</time>'
            f'<div>{titre} <span class="editeur">{logo(e["editeur"])}{escape(e["editeur"])}</span>{details}</div></li>')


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
            f'<th scope="row">{logo(m.get("editeur"))}{escape(nom)} {etiquettes}</th>'
            f'<td class="n" data-tri="{-m["score"]}">{score}</td><td class="trace">{trace}</td>'
            f'<td class="n" data-tri="{connu["prix_sortie"] if cout else ""}">{cout or "<span class=absent>–</span>"}</td>'
            f'<td class="n ctx" data-tri="{-connu["contexte"] if ctx else ""}">{ctx or "<span class=absent>–</span>"}</td></tr>')
    unite = {"score IPS": "Score", "score Arena": "Score"}.get(c["unite"], "Réussite (%)")
    echelle = f"{nombre(bas, decimales)} à {nombre(haut, decimales)}"
    reste = len(modeles) - VISIBLES
    bouton = f'<button type="button" class="plus" hidden>Afficher {reste} modèles de plus</button>' if reste > 0 else ""
    tri = lambda t: f'<button type="button">{t}</button>'
    return bande("lilas", f"""<h2>{icone(ICONES_USAGES.get(c["id"], "box"))}{escape(c["titre"])}</h2>
<p>{escape(c["note"])} <span class="source">{lien(c["lien"], c["source"])}, {
        "relevé" if c["source"] == "Arena" else "dernier modèle testé sorti le" if c["source"] == "Epoch AI" else ""} {
        "du " if c["source"] == "Arena" else ""}{date_fr(c["date"])}</span></p>{f"<p>{COUT_VISUEL}</p>" if c["id"] in VISUELS else ""}
{nuage_prix(c, prix)}
<table><thead><tr><th scope="col" class="n" aria-sort="ascending">{tri("Rang")}</th><th scope="col">Modèle</th>
<th scope="col" class="n">{tri(unite)}</th><th scope="col" class="trace">{"Marge d'erreur" if marge else "Position"} <small>{echelle}</small></th>
<th scope="col" class="n">{tri("Prix")}</th><th scope="col" class="n ctx">{tri("Contexte")}</th></tr></thead>
<tbody>{"".join(lignes)}</tbody></table>{bouton}""", "classement", f' id="{c["id"]}"')


def comparatifs(classements, prix):
    menu = "".join(f'<a href="#{c["id"]}">{icone(ICONES_USAGES.get(c["id"], "box"))}{escape(c["titre"].partition(" (")[0])}</a>' for c in classements)
    return f"""{banniere("Comparatifs", "Un classement par usage, jamais de note globale : ces tests ne mesurent pas la même chose.",
                       robot("jaune", "2") + robot("blanc", "1", "couronne") + robot("rose", "3"), "lilas")}
<div class="bande plein lilas reglages"><div class="cadre"><nav class="sommaire" aria-label="Classements">{menu}</nav>
<form class="filtres" id="filtre-modeles" hidden>
<label>Chercher un modèle <input type="search" name="nom" autocomplete="off"></label>
<label class="case"><input type="checkbox" name="ouvert"> Poids ouverts seulement</label>
<output></output></form>
<p class="legende">Les {LIGNES} premiers de chaque classement. Prix en dollars par million de tokens, en entrée / en sortie,
trié sur la sortie. Un tiret : notre source, models.dev, n'a pas cette donnée, ou nomme le modèle autrement. Aucun prix n'est deviné. « Poids ouverts » : le modèle peut être téléchargé.
« À égalité » : sa marge d'erreur recouvre celle du premier.</p></div></div>
{"".join(tableau(c, prix) for c in classements)}"""


def pour_vous(frise, choix):
    """Ce qu'une annonce change pour le lecteur, en une phrase écrite et validée à la main. Hors des filtres."""
    phrases = {x["id"]: x for x in choix}
    lignes = "".join(
        f'<li><time datetime="{e["date"]}">{date_fr(e["date"], annee=False)}</time><div>'
        f'<strong>{escape(x["pour"])}</strong><p>{escape(x["phrase"])}</p>'
        f'<small>{lien(x.get("lien", e["lien"]), e["titre"], "en")} '
        f'<span class="editeur">{logo(e["editeur"])}{escape(e["editeur"])}</span></small></div></li>'
        for e in frise if (x := phrases.get(e["id"])))
    return bande("jaune", f'<div class="cote"><h2>Ce que ça change pour vous</h2>'
                          f'<ol class="frise avis">{lignes}</ol></div>', "pour-vous") if lignes else ""


def nouveautes(frise, prix, jusqua, classements=(), choix=()):
    limite = (date.fromisoformat(jusqua[:10]) - timedelta(days=JOURS)).isoformat()
    recentes = [e for e in frise if e["date"] >= limite]
    par_mois = {}
    for e in recentes:
        par_mois.setdefault(e["date"][:7], []).append(entree(e, prix))
    blocs = [bande("jaune", f'<div class="cote"><h2>{MOIS[int(m[5:]) - 1].capitalize()} {m[:4]}</h2>'
                   f'<ol class="frise">{"".join(entrees)}</ol></div>', "mois") for m, entrees in par_mois.items()]
    if not blocs:
        blocs = [bande("jaune", "<p>Aucune nouveauté.</p>")]
    libelles = {"modèle": "Modèles", "outil": "Outils", "prix": "Prix", "retrait": "Retraits", "annonce": "Annonces"}
    presents = {e["type"] for e in recentes}
    cases = "".join(
        f'<label class="case"><input type="checkbox" name="type" value="{t}"{"" if t == "annonce" else " checked"}> '
        f'<span>{l} (<span class="nombre">{sum(e["type"] == t and not e["mineure"] for e in recentes)}</span>)</span></label>'
        for t, l in libelles.items() if t in presents)
    editeurs = "".join(f"<option>{escape(x)}</option>" for x in sorted({e["editeur"] for e in recentes}, key=str.lower))
    return f"""{banniere("Nouveautés", f"Modèles, outils, prix et annonces des {JOURS} derniers jours.", robot("blanc", "", "porte-voix"), "jaune")}
{pour_vous(recentes, choix)}
{records(classements, prix)}
<div class="bande jaune reglages"><div class="cadre"><form class="filtres" id="filtre-frise" hidden>{cases}
<label class="case"><input type="checkbox" name="mineure"> Versions mineures</label>
<label>Éditeur <select name="editeur"><option value="">Tous</option>{editeurs}</select></label>
<output></output></form>
<p class="suivre">Pour être prévenu des sorties, copier l'adresse du <a href="nouveautes.xml">flux RSS</a> dans un lecteur comme Thunderbird.</p></div></div>
{"".join(blocs)}"""


def flux_nouveautes(frise, prix, jusqua, choix, base):
    """Flux RSS de ce que la page montre d'emblée : ni versions mineures, ni annonces d'éditeurs,
    sauf celles expliquées dans « Ce que ça change pour vous »."""
    limite = (date.fromisoformat(jusqua[:10]) - timedelta(days=JOURS_FLUX)).isoformat()
    phrases = {x["id"]: x["phrase"] for x in choix}
    elements = []
    for e in frise:
        if e["date"] < limite or e["mineure"] or (e["type"] == "annonce" and e["id"] not in phrases):
            continue
        if not e["lien"].startswith("https://"):
            raise ValueError(f"lien refusé : {e['lien']}")
        # models.dev n'a pas de page par modèle : on mène à la ligne de notre page, avec le prix.
        cible = f"{base}nouveautes.html#{ancre(e)}" if "modele" in e else e["lien"]
        # Le titre porte l'éditeur, sauf s'il le contient déjà (« ComfyUI v0.50.0 »).
        titre = e["titre"] if e["editeur"].lower() in e["titre"].lower() else f"{e['editeur']} : {e['titre']}"
        texte = phrases.get(e["id"]) or details_modele(e, prix)
        publie = datetime.combine(date.fromisoformat(e["date"]), time(6), timezone.utc)
        elements.append(f"""<item>
<title>{escape(titre)}</title>
{f"<description>{escape(texte)}</description>{chr(10)}" if texte else ""}<link>{escape(cible)}</link>
<guid isPermaLink="false">{escape(e["id"])}</guid>
<category>{escape(e["type"])}</category>
<pubDate>{format_datetime(publie)}</pubDate>
</item>
""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
<title>Hub IA : nouveautés</title>
<link>{escape(base)}nouveautes.html</link>
<atom:link href="{escape(base)}nouveautes.xml" rel="self" type="application/rss+xml"/>
<language>fr</language>
<description>Les sorties de modèles et d'outils d'IA, et ce que certaines annonces changent pour vous.</description>
{"".join(elements)}</channel>
</rss>
"""


NOMS_STATUTS = {"lien": "Outils et liens"}


def statut(video, rubrique, jour):
    if video["retrait"]:
        return "dépassé"
    if not video["date"]:
        return "à revérifier"
    age = (date.fromisoformat(jour[:10]) - date.fromisoformat(video["date"])).days
    return "à revérifier" if age > FRAICHEUR.get(rubrique, FRAICHEUR_DEFAUT) else "à jour"


def bloc_resume(identifiant, resume):
    if not resume:
        return ""
    points = "".join(
        f'<li>{escape(texte)} {lien(f"https://www.youtube.com/watch?v={identifiant}&t={minute * 60}s", f"{minute} min")}</li>'
        for minute, texte in resume["points"])
    attention = f'<p><strong>À savoir.</strong> {escape(resume["attention"])}</p>' if resume.get("attention") else ""
    return (f'<details><summary>Résumé</summary><p>{escape(resume["resume"])}</p>'
            f'<ul>{points}</ul>{attention}</details>')


def fiche_video(v, etat, resume, phrase=""):
    """Titre, chaîne, durée, étiquette de fraîcheur et résumé ; « phrase » : ce que la vidéo apporte à un débutant."""
    duree = f", {v['minutes']}{FINE}min" if v["minutes"] else ""
    etiquette = "" if etat == "à jour" else f' <span class="etiquette">{etat}</span>'
    return (f'<div>{lien("https://www.youtube.com/watch?v=" + v["id"], v["titre"])}'
            f'{f"<p>{escape(phrase)}</p>" if phrase else ""}'
            f'<small>{escape(v["chaine"])}{duree}{etiquette}</small>{bloc_resume(v["id"], resume)}</div>')


def par_ou_commencer(videos, config, resumes, jour):
    """Sélection numérotée pour débuter. Une vidéo retirée de la playlist n'y paraît plus."""
    connues = {v["id"]: v for v in videos if not v["retrait"]}
    choix = [(connues[x["id"]], x["phrase"]) for x in config.get("depart", []) if x["id"] in connues]
    if not choix:
        return ""
    minutes = sum(v["minutes"] or 0 for v, _ in choix)
    total = f"{minutes // 60}{FINE}h{FINE}{minutes % 60:02}" if minutes >= 60 else f"{minutes}{FINE}min"
    fiches = "".join(f'<li>{fiche_video(v, statut(v, config["videos"][v["id"]], jour), resumes.get(v["id"]), phrase)}</li>'
                     for v, phrase in choix)
    return bande("vert", f'<div class="cote"><div><h2>Par où commencer</h2>'
                         f'<p>{len(choix)} vidéos à regarder dans l\'ordre, pour débuter. Durée totale : {total}.</p></div>'
                         f'<ol class="frise etapes">{fiches}</ol></div>', "depart")


def bibliotheque(videos, config, liens, resumes, jour):
    par_rubrique = {r["id"]: [] for r in config["rubriques"]}
    for v in videos:
        par_rubrique[config["videos"][v["id"]]].append(v)
    blocs, options, comptes = [], [], {"à jour": 0, "à revérifier": 0, "dépassé": 0, "lien": len(liens)}
    for r in config["rubriques"]:
        fiches = []
        for v in par_rubrique[r["id"]]:
            etat = statut(v, r["id"], jour)
            comptes[etat] += 1
            quand = f'<time datetime="{v["date"]}">{date_fr(v["date"])}</time>' if v["date"] else "<span>Date inconnue</span>"
            resume = resumes.get(v["id"])
            mots = " ".join([v["titre"], v["chaine"], *([resume["resume"], *(t for _, t in resume["points"])] if resume else [])])
            fiches.append(
                f'<li data-statut="{etat}" data-nom="{escape(mots.lower())}">{quand}'
                f'{fiche_video(v, etat, resume)}</li>')
        favoris = [
            f'<li data-statut="lien" data-nom="{escape((x["titre"] + " " + x["description"]).lower())}"><span>{icone("link")}Lien</span>'
            f'<div>{lien(x["url"], x["titre"])}<small>{escape(x["description"])}</small></div></li>'
            for x in liens if x["rubrique"] == r["id"]]
        fiches = favoris + fiches
        if fiches:
            options.append(f'<option value="{r["id"]}">{escape(r["titre"])} ({len(fiches)})</option>')
            blocs.append(bande(
                "vert",
                f'<div class="cote"><h2>{icone(ICONES_RUBRIQUES.get(r["id"], "library"))}{escape(r["titre"])}</h2>'
                f'<ol class="frise longue">{"".join(fiches)}</ol></div>', "rubrique", f' id="{r["id"]}"'))
    cases = "".join(f'<label class="case"><input type="checkbox" name="statut" value="{s}"'
                    f'{"" if s == "dépassé" else " checked"}> {NOMS_STATUTS.get(s, s.capitalize())} ({n})</label>'
                    for s, n in comptes.items() if n)
    return f"""{banniere("Bibliothèque", "Les vidéos, outils et liens que j'ai gardés sur l'IA, classés par sujet.", robot("blanc", "", "livre"), "vert")}
{par_ou_commencer(videos, config, resumes, jour)}
<div class="bande plein vert reglages"><div class="cadre"><form class="filtres" id="filtre-biblio" hidden>
<label>Chercher <input type="search" name="nom" autocomplete="off"></label>
<label>Sujet <select name="rubrique"><option value="">Tous</option>{"".join(options)}</select></label>
{cases}<output></output></form>
<p class="legende">« À revérifier » : vidéo de plus de {FRAICHEUR_DEFAUT} jours sur un outil, ou de plus d'un an sur un sujet de fond.
Son contenu a pu changer depuis.</p></div></div>
{"".join(blocs)}"""


def duree(secondes):
    return f"{secondes // 60}{FINE}min{FINE}{secondes % 60:02}"


def page_podcast(episodes):
    blocs = []
    for i, e in enumerate(episodes):
        son = f'podcast/{e["date"]}.mp3'
        texte = "".join(f"<p>{escape(p)}</p>" for p in e["paragraphes"])
        sources = "".join(f"<li>{lien(s['url'], s['titre'])}</li>" for s in e["sources"])
        blocs.append(f"""<article class="episode" id="e-{e["date"]}">
<p class="source"><time datetime="{e["date"]}">{date_fr(e["date"])}</time>, {duree(e["secondes"])}</p>
<h2>{escape(e["titre"])}</h2>
<p>{escape(e["resume"])}</p>
<audio controls preload="{"none" if i else "metadata"}" src="{son}" aria-label="Épisode du {date_fr(e["date"])}"></audio>
<p><a href="{son}" download>Télécharger le MP3</a> <small>{nombre(e["taille"] / 1e6, 1)}{FINE}Mo</small></p>
<details><summary>Lire le texte complet</summary>{texte}</details>
<h3>Sources</h3><ul class="sources">{sources}</ul>
</article>""")
    return f"""{banniere("Podcast", "L'actualité de l'IA en quelques minutes, chaque semaine.", robot("blanc", "", "casque"), "rose")}
{bande("rose", f'''<div class="podcast"><div>{"".join(blocs)}</div>
<aside><h2>{icone("podcast")}S'abonner</h2>
<p>Copier l'adresse du <a href="podcast.xml">flux RSS</a> dans une application de podcast : les nouveaux épisodes y arrivent tout seuls.</p>
<h2>{icone("audio-lines")}Une voix de synthèse</h2>
<p>Cette voix est clonée à partir de la mienne, sur mon ordinateur. Le texte est préparé avec une IA, puis je le relis.</p></aside></div>''')}"""


def page_pc(donnees):
    """Modèles locaux mesurés sur un vrai PC (mesures.py). Tout vient du fichier de mesures : rien n'est estimé."""
    machine, modeles = donnees["machine"], sorted(donnees["modeles"], key=lambda m: -m["mots_par_seconde"])
    epreuves = {e["id"]: e for e in mesures.EPREUVES}
    notees = sum("attendu" in e for e in mesures.EPREUVES)
    go = lambda octets: f"{nombre(octets / 1e9, 1)}{FINE}Go"
    fiches, blocs = [], []
    for m in modeles:
        justes = sum(bool(e["reussie"]) for e in m["epreuves"])
        bas, haut = m.get("bornes", [m["mots_par_seconde"]] * 2)
        rythme = ("plus vite qu'on ne lit" if bas > LECTURE else "moins vite qu'on ne lit" if haut < LECTURE
                  else "à peu près le rythme de lecture")
        ecart = f"de {nombre(bas, 1)} à {nombre(haut, 1)} selon les passages, " if bas != haut else ""
        lignes = (("Vitesse", f'{nombre(m["mots_par_seconde"], 1)} mots par seconde <small>{ecart}{rythme}</small>'),
                  ("Mémoire utilisée", go(m["memoire"])), ("À télécharger", go(m["disque"])),
                  ("Réponses exactes", f"{justes} sur {notees}"))
        fiches.append(f'<li><strong>{logo(m["modele"])}{escape(m["modele"])}</strong><dl>'
                      + "".join(f"<div><dt>{t}</dt><dd>{v}</dd></div>" for t, v in lignes) + "</dl></li>")
        reponses = ""
        for e in m["epreuves"]:
            verdict = {None: "", True: "exact, ", False: "raté, "}[e["reussie"]]
            temps = nombre(e["secondes"], 0 if e["secondes"] >= 10 else 1)
            reponses += (f'<li><div>{escape(epreuves[e["id"]]["titre"])} <span class="editeur">{verdict}{temps}{FINE}s</span>'
                         f'<details><summary>Lire la réponse</summary><p class="consigne"><b>Consigne</b>{escape(epreuves[e["id"]]["invite"])}</p>'
                         f'<p class="brut"><b>Réponse</b>{escape(e["reponse"])}</p></details></div></li>')
        blocs.append(bande("ciel", f'<div class="cote"><h2>{escape(m["modele"])}</h2><ol class="frise seule">{reponses}</ol></div>'))
    processeur = re.sub(r"\(R\)|\(TM\)|\d+th Gen ", "", machine["processeur"])
    dernier = date_fr(max(m["date"] for m in modeles))
    resultats = f"""<h2>Les mesures</h2><ul class="fiches">{"".join(fiches)}</ul>
<p class="legende">On lit environ {LECTURE} mots par seconde : au-dessus, on n'attend pas la suite du texte.
Trois épreuves ont une seule bonne réponse. C'est trop peu pour classer des modèles, assez pour repérer ceux qui se trompent sur des choses simples.</p>"""
    methode = f"""<div class="cote"><h2>Comment c'est mesuré</h2><div class="methode">
<p>L'ordinateur : un portable avec un processeur {escape(processeur)}, {nombre(machine["memoire"] / 2**30)}{FINE}Go de mémoire
et pas de carte graphique dédiée. Il est réglé pour rester silencieux, donc bridé, et d'autres programmes sont ouverts.
Un PC réglé pour la vitesse ira plus vite.</p>
<p>Chaque modèle passe les mêmes épreuves {modeles[0]["passages"]} fois, avec Ollama {escape(machine["ollama"])}. La vitesse est la valeur
du milieu, relevée sur les deux textes longs. Un passage est refait si d'autres programmes
ont trop travaillé pendant ce temps, et la mesure est jetée si les passages diffèrent de plus d'un quart.
Une réponse n'est comptée exacte que si elle l'est à chaque fois. Les modèles répondent directement, sans le mode « réflexion » que certains
proposent : plus lent, il aide souvent pour les calculs. Dernière mesure : {dernier}.</p>
<p>Pour essayer chez vous, installez {lien("https://ollama.com", "Ollama")}, puis tapez
<code>ollama run {escape(modeles[0]["modele"])}</code> dans un terminal.</p></div></div>"""
    chapo = ("Des modèles gratuits, essayés sur un portable sans carte graphique dédiée. "
             "Une fois téléchargés, ils marchent sans Internet.")
    return (banniere("L'IA sur un PC ordinaire", chapo, robot("blanc", "", "casque"), "ciel")
            + bande("ciel", resultats) + "".join(blocs) + bande("ciel", methode))


def page_pratiques(themes, jour):
    """Conseils écrits à la main dans config/pratiques.json, chacun avec sa source et la date où elle a été relue."""
    sommaire = "".join(f'<a href="#{t["id"]}">{escape(t["titre"])}</a>' for t in themes)
    blocs = []
    for t in themes:
        fiches = ""
        for c in t["conseils"]:
            exemple = (f'<dl class="exemple"><div><dt>Au lieu de</dt><dd>{escape(c["avant"])}</dd></div>'
                       f'<div><dt>Essayez</dt><dd>{escape(c["apres"])}</dd></div></dl>') if "avant" in c else ""
            # Une source sans https est une page du site.
            sources = ", ".join(lien(x["url"], x["titre"]) if ":" in x["url"] else f'<a href="{escape(x["url"])}">{escape(x["titre"])}</a>'
                                for x in c["sources"])
            age = (date.fromisoformat(jour[:10]) - date.fromisoformat(c["verifie"])).days
            etiquettes = "".join(f' <span class="etiquette">{e}</span>' for e, vrai in
                                 (("avis personnel", c.get("avis")), ("à revérifier", age > FRAICHEUR_DEFAUT)) if vrai)
            fiches += (f'<li><h3>{escape(c["titre"])}</h3><p>{escape(c["pourquoi"])}</p><p class="faire"><b>À faire.</b> {escape(c["faire"])}</p>'
                       f'{exemple}<small>Source : {sources}{etiquettes}</small></li>')
        blocs.append(bande("citron", f'<div class="cote"><h2>{escape(t["titre"])}</h2><ol class="frise conseils">{fiches}</ol></div>',
                           "theme", f' id="{t["id"]}"'))
    dates = sorted(c["verifie"] for t in themes for c in t["conseils"])
    quand = f"le {date_fr(dates[0])}" if dates[0] == dates[-1] else f"entre le {date_fr(dates[0])} et le {date_fr(dates[-1])}"
    note = (f'<p class="legende">Sources relues {quand}. Au bout de {FRAICHEUR_DEFAUT} jours, un conseil est marqué « à revérifier ». '
            "« Avis personnel » : le conseil d'un vidéaste, à prendre comme tel. Les guides d'Anthropic parlent de Claude ; "
            "les conseils retenus ici ont du sens avec les autres IA, mais les réglages changent d'un outil à l'autre.</p>")
    html = (banniere("Bonnes pratiques", "Tout le monde se sert de l'IA. Quelques habitudes suffisent pour s'en servir mieux.",
                     robot("blanc", "", "coche"), "citron")
            + bande("citron", f'<nav class="sommaire" aria-label="Thèmes">{sommaire}</nav>{note}') + "".join(blocs))
    return re.sub(r"(?<=«) | (?=[»:;?!€])", "\u00a0", html)  # pas de guillemet ni de « ? » seul en début de ligne


# --- Génération --------------------------------------------------------------

def construire(racine, brouillons=False):
    """Pages et fichiers du site. Les épisodes non validés (prive/podcast) n'entrent que dans un aperçu privé."""
    donnees = racine / "donnees"
    config = stockage.lire(racine / "config/sources.json", {})
    notes = {x["id"]: x["note"] for x in config["arena"] + config["epoch"]}
    classements = [{**c, "note": notes[c["id"]]} for c in stockage.lire(donnees / "classements.json", [])]
    prix = {m["cle"]: m for m in stockage.lire(donnees / "prix.json", [])}
    frise = stockage.lire(donnees / "nouveautes.json", [])
    etat = stockage.lire(donnees / "etat.json", {})
    videos = stockage.lire(donnees / "videos.json", [])
    liens = stockage.lire(racine / "config/liens.json", [])
    resumes = stockage.lire(racine / "config/resumes.json", {})
    rubriques = stockage.lire(racine / "config/bibliotheque.json", {})
    choix = stockage.lire(racine / "config/pour-vous.json", [])
    if not (classements and prix and frise):
        raise SystemExit("Données absentes : lancer d'abord « make collecter ».")
    collecte = max(s["dernier_succes"] for s in etat.values() if s["dernier_succes"])
    dossiers = [racine / "episodes"] + ([racine / "prive/podcast"] if brouillons else [])
    episodes = podcast.lire_episodes(*dossiers)
    pages = PAGES + [PAGE_PODCAST] if episodes else PAGES
    essais = stockage.lire(donnees / "mesures.json", None)
    if essais:
        pages = pages[:3] + [PAGE_PC] + pages[3:]
    conseils = stockage.lire(racine / "config/pratiques.json", None)
    if conseils:
        i = pages.index(("bibliotheque.html", "Bibliothèque"))
        pages = pages[:i] + [PAGE_PRATIQUES] + pages[i:]
    reglages_podcast = stockage.lire(racine / "config/podcast.json", None)
    adresse = reglages_podcast["adresse"]
    supplement = {
        "podcast.html": page("podcast.html", "Podcast | Hub IA", "L'actualité de l'IA en quelques minutes, chaque semaine.",
                             page_podcast(episodes), collecte, pages, adresse),
        "podcast.xml": podcast.flux_rss(episodes, reglages_podcast),
        **{f"podcast/{e['date']}.mp3": e["son"].read_bytes() for e in episodes},
    } if episodes else {}
    if essais:
        supplement["pc.html"] = page("pc.html", "L'IA sur un PC ordinaire | Hub IA",
                                     "Des modèles d'IA gratuits mesurés sur un ordinateur portable : vitesse, mémoire et réponses.",
                                     page_pc(essais), collecte, pages, adresse)
    if conseils:
        supplement["pratiques.html"] = page("pratiques.html", "Bonnes pratiques avec l'IA | Hub IA",
                                            "Bien demander, vérifier la réponse, protéger ses données : des conseils simples, avec leur source.",
                                            page_pratiques(conseils, collecte), collecte, pages, adresse)
    return {
        "index.html": page("index.html", "Hub IA : quel modèle pour quel usage",
                           "Les meilleurs modèles d'IA par usage, leurs prix et les dernières sorties.",
                           accueil(classements, prix, frise, etat, sum(not v["retrait"] for v in videos), len(liens),
                                   episodes[0] if episodes else None), collecte, pages, adresse),
        "comparatifs.html": page("comparatifs.html", "Comparatifs des modèles | Hub IA",
                                 "Classements des modèles d'IA par usage, avec score, marge d'erreur, prix et contexte.",
                                 comparatifs(classements, prix), collecte, pages, adresse),
        "nouveautes.html": page("nouveautes.html", "Nouveautés de l'IA | Hub IA",
                                "Les sorties de modèles et d'outils d'IA, filtrables par éditeur et par type.",
                                nouveautes(frise, prix, collecte, classements, choix), collecte, pages, adresse),
        "bibliotheque.html": page("bibliotheque.html", "Bibliothèque | Hub IA",
                                  "Une sélection de vidéos et d'outils sur l'IA, classées par sujet et par fraîcheur.",
                                  bibliotheque(videos, rubriques, liens, resumes, collecte), collecte, pages, adresse),
        "nouveautes.xml": flux_nouveautes(frise, prix, collecte, choix, adresse),
        PAGE_ERREUR: page_introuvable(collecte, pages, adresse),
        "style.css": (racine / "assets/style.css").read_text(encoding="utf-8"),
        "hub.js": (racine / "assets/hub.js").read_text(encoding="utf-8"),
        "icones.svg": (racine / "assets/icones.svg").read_text(encoding="utf-8"),
        **{f"{dossier}/{f.name}": f.read_bytes()
           for dossier in ("images", "partage", "polices", "licences") for f in sorted((racine / "assets" / dossier).iterdir())
           if episodes or f.name != "podcast.png"},
        **supplement,
        ".nojekyll": "",
    }


def generer(racine, simulation, afficher=print, brouillons=False):
    sortie = racine / ("prive/apercu" if brouillons else "docs")
    for nom, contenu in construire(racine, brouillons).items():
        chemin = sortie / nom
        contenu = contenu if isinstance(contenu, bytes) else contenu.encode("utf-8")
        inchange = chemin.exists() and chemin.read_bytes() == contenu
        afficher(f"  {'inchangé' if inchange else 'modifié '}  {nom}  ({len(contenu) // 1024} Ko)")
        if not simulation and not inchange:
            stockage.ecrire_octets(chemin, contenu)
    afficher("(simulation : rien n'a été écrit)" if simulation else f"Site dans {sortie}")
    return 0
