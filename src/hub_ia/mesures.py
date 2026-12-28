"""Mesure d'un modèle local avec Ollama : vitesse, mémoire et réponses aux mêmes épreuves, sur ce PC."""
import json
import os
import re
import statistics
import time
import urllib.request
from pathlib import Path

ADRESSE = "http://127.0.0.1:11434"  # Ollama, sur cette machine seulement
OCCUPATION = 0.25  # part du processeur prise par les autres programmes, au-delà de laquelle la vitesse ne veut rien dire
ECART = 1.25  # rapport maximal entre le passage le plus rapide et le plus lent
ESSAIS = 40  # attentes et passages gâchés tolérés avant d'abandonner
SERVICE = Path("/sys/fs/cgroup/system.slice/ollama.service/cpu.stat")  # temps de processeur d'Ollama, compté à part par systemd
RESERVE = 2e9  # mémoire laissée aux autres programmes, en octets
REGLAGES = {"temperature": 0, "seed": 1, "num_ctx": 4096, "num_predict": 500}
TEXTE = ("La médiathèque du quartier rouvre mardi 12 mai après six mois de travaux. Le toit a été isolé, ce qui doit réduire la "
         "facture de chauffage d'un tiers. La salle de lecture gagne vingt places, et un ascenseur dessert enfin l'étage. Les "
         "horaires changent : la médiathèque ouvrira désormais le dimanche matin, mais fermera le lundi. L'inscription reste "
         "gratuite pour les moins de 26 ans et passe de 10 à 12 euros par an pour les autres.")
# « attendu » : ce que la réponse doit contenir. Sans lui, la réponse est montrée, pas notée.
EPREUVES = [
    {"id": "calcul", "titre": "Calculer une monnaie", "attendu": [r"(?<!\d)8(?![\d,.]*\d)"],
     "invite": "Un billet de cinéma coûte 14 euros. J'en achète 3 et je paie avec un billet de 50 euros. "
               "Combien me rend-on ? Réponds seulement par le montant."},
    {"id": "facture", "titre": "Retrouver une date et un montant", "attendu": [r"15/04/2026", r"148[,.]90"],
     "invite": "« Bonjour, votre facture du 3 mars 2026 s'élève à 148,90 euros. Merci de la régler avant le 15 avril. » "
               "Donne seulement la date limite, au format JJ/MM/AAAA, puis le montant."},
    {"id": "accords", "titre": "Corriger une phrase", "attendu": [r"Les photos que j['’]ai prises hier sont très belles"],
     "invite": "Corrige les fautes, sans rien expliquer : « Les photos que j'ai pris hier son très belle. »"},
    {"id": "resume", "titre": "Résumer un texte",
     "invite": f"Résume ce texte en trois points courts, en français.\n\n{TEXTE}"},
    {"id": "courriel", "titre": "Écrire un courriel",
     "invite": "Écris un courriel poli et court à mon propriétaire : le chauffe-eau est en panne depuis deux jours, "
               "et je voudrais qu'un réparateur passe cette semaine."},
]


def appeler(chemin, corps=None, delai=600):
    requete = urllib.request.Request(ADRESSE + chemin, json.dumps(corps).encode() if corps else None,
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(requete, timeout=delai) as reponse:
        return json.load(reponse)


def memoire(cle):
    return int(re.search(rf"^{cle}:\s+(\d+) kB", Path("/proc/meminfo").read_text(), re.M)[1]) * 1024


def compteurs():
    """Secondes de processeur depuis le démarrage : (total, utilisé, utilisé par Ollama)."""
    temps = [int(x) / os.sysconf("SC_CLK_TCK") for x in Path("/proc/stat").read_text().splitlines()[0].split()[1:9]]
    total = sum(temps)
    ollama = int(re.search(r"usage_usec (\d+)", SERVICE.read_text())[1]) / 1e6
    return total, total - temps[3] - temps[4], ollama  # moins le repos et l'attente du disque


def part_des_autres(avant, apres):
    """Part du processeur prise par les autres programmes entre deux relevés, de 0 à 1."""
    total, utilise, ollama = (b - a for a, b in zip(avant, apres))
    return max(0.0, (utilise - ollama) / total)


def reussie(epreuve, texte):
    """None si l'épreuve n'est pas notée."""
    return all(re.search(m, texte) for m in epreuve["attendu"]) if "attendu" in epreuve else None


def vitesse(epreuves, reponses):
    """Mots par seconde d'un passage. Les réponses d'un mot ne disent rien de la vitesse : seulement les textes."""
    longues = [r for e, r in zip(epreuves, reponses) if "attendu" not in e]
    return sum(len(r["response"].split()) for r in longues) / sum(r["eval_duration"] / 1e9 for r in longues)


def bilan(epreuves, passages):
    """Un passage : une réponse par épreuve. Une épreuve notée n'est réussie que si tous les passages le sont."""
    vitesses = [vitesse(epreuves, p) for p in passages]
    resultats = []
    for epreuve, reponses in zip(epreuves, zip(*passages)):
        notes = [reussie(epreuve, r["response"]) for r in reponses]
        resultats.append({"id": epreuve["id"], "reponse": reponses[0]["response"].strip(),
                          "variantes": len({r["response"].strip() for r in reponses}),
                          "reussie": None if notes[0] is None else all(notes),
                          "secondes": round(statistics.median(r["total_duration"] - r.get("load_duration", 0) for r in reponses) / 1e9, 1)})
    return {"mots_par_seconde": round(statistics.median(vitesses), 1), "bornes": [round(min(vitesses), 1), round(max(vitesses), 1)],
            "stable": max(vitesses) <= ECART * min(vitesses), "epreuves": resultats}


def mesurer(modele, fichier, simulation, jour, passages=3, appel=appeler, disponible=None, releve=compteurs, dormir=time.sleep, afficher=print):
    from . import stockage
    installes = {m["name"]: m for m in appel("/api/tags")["models"]}
    if modele not in installes:
        raise SystemExit(f"{modele} n'est pas installé. Installés : {', '.join(sorted(installes))}")
    infos, libre = installes[modele], disponible if disponible is not None else memoire("MemAvailable")
    besoin = infos["size"] * 1.2 + RESERVE
    afficher(f"{modele} : {infos['size'] / 1e9:.1f} Go, mémoire libre {libre / 1e9:.1f} Go, nécessaire {besoin / 1e9:.1f} Go")
    if libre < besoin:
        raise SystemExit("Pas assez de mémoire libre : fermer des programmes, puis relancer.")
    def autres(secondes=5):
        avant = releve()
        dormir(secondes)
        return part_des_autres(avant, releve())
    if simulation:
        afficher(f"  autres programmes : {autres():.0%} du processeur (limite {OCCUPATION:.0%})")
        afficher(f"(simulation : {len(EPREUVES)} épreuves, {passages} passages, rien n'a été lancé ni écrit)")
        return 0
    def demander(invite, garder="10m"):
        return appel("/api/generate", {"model": modele, "prompt": invite, "stream": False, "think": False,
                                       "options": REGLAGES, "keep_alive": garder})
    gardes, charges, reste = [], [], ESSAIS
    try:
        while len(gardes) < passages:
            if not reste:
                raise SystemExit("PC trop occupé : la vitesse mesurée serait fausse. Rien n'est écrit, relancer au calme.")
            if autres() > OCCUPATION:
                reste -= 1
                dormir(25)
                continue
            # Rechargé à chaque passage : sinon Ollama garde les consignes et répond plus vite que chez le lecteur.
            appel("/api/generate", {"model": modele, "keep_alive": 0})
            chargement = demander("Bonjour")["load_duration"] / 1e9
            memoire_prise = next(m["size"] for m in appel("/api/ps")["models"] if m["name"] == modele)
            avant = releve()
            reponses = [demander(e["invite"]) for e in EPREUVES]
            part = part_des_autres(avant, releve())
            bon = part <= OCCUPATION
            afficher(f"  {vitesse(EPREUVES, reponses):.1f} mots par seconde, autres programmes {part:.0%} : "
                     + (f"passage {len(gardes) + 1} sur {passages}" if bon else "refusé, à refaire"))
            if bon:
                gardes.append(reponses)
                charges.append(part)
            else:
                reste -= 1
    finally:
        appel("/api/generate", {"model": modele, "keep_alive": 0})  # rend la mémoire tout de suite
    calcul = bilan(EPREUVES, gardes)
    if not calcul.pop("stable"):
        raise SystemExit(f"Passages trop différents ({calcul['bornes'][0]} à {calcul['bornes'][1]} mots par seconde) : rien n'est écrit.")
    resultat = {"modele": modele, "date": jour, "disque": infos["size"], "memoire": memoire_prise,
                "parametres": infos["details"]["parameter_size"], "precision": infos["details"]["quantization_level"],
                "chargement": round(chargement, 1), "occupation": round(max(charges), 2), "passages": passages, **calcul}
    tout = stockage.lire(fichier, {"modeles": []})
    tout["machine"] = {"processeur": re.search(r"model name\s*:\s*(.+)", Path("/proc/cpuinfo").read_text())[1],
                       "coeurs": os.cpu_count(), "memoire": memoire("MemTotal"), "ollama": appel("/api/version")["version"]}
    tout["modeles"] = [m for m in tout["modeles"] if m["modele"] != modele] + [resultat]
    stockage.ecrire(fichier, tout)
    notes = [e["reussie"] for e in resultat["epreuves"] if e["reussie"] is not None]
    afficher(f"  {resultat['mots_par_seconde']} mots par seconde, {memoire_prise / 1e9:.1f} Go de mémoire, {sum(notes)} réponse(s) exacte(s) sur {len(notes)}")
    return 0
