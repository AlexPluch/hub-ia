"""Tests du générateur de pages, sur des données fabriquées."""
import json
import re
import shutil
import struct
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from hub_ia import site

RACINE = Path(__file__).resolve().parents[1]
PIEGE = "<script>alert(1)</script>"


def modele(rang, nom, score, cle=None, licence="Proprietary"):
    return {"rang": rang, "nom": nom, "editeur": "e", "licence": licence, "score": score,
            "bas": score - 5, "haut": score + 5, "votes": 1, "prix_cle": cle}


def tarifs(cle, entree, sortie):
    return {"cle": cle, "id": cle, "nom": cle.upper(), "editeur": "E", "sortie": "2026-12-01",
            "prix_entree": entree, "prix_sortie": sortie, "contexte": 1048576, "poids_ouverts": False,
            "raisonnement": True, "statut": None, "entrees": [], "sorties": []}

EPREUVES = [{"id": "calcul", "reponse": PIEGE, "reussie": False, "secondes": 1.2},
            {"id": "resume", "reponse": PIEGE, "reussie": None, "secondes": 12.0}]
MESURES = {"machine": {"processeur": "P", "coeurs": 4, "memoire": 2**35, "ollama": "1"},
           "modeles": [{"modele": n, "date": "2026-12-28", "disque": 2e9, "memoire": 3e9, "mots_par_seconde": v, "bornes": [v, v + 0.4],
                        "passages": 3, "epreuves": EPREUVES} for n, v in (("lent", 2), ("moyen", 3.8), ("rapide", 9))]}


class Formats(unittest.TestCase):
    def test_nombres_et_dates(self):
        self.assertEqual(site.nombre(1547.46, 1), "1\u202f547,5")
        self.assertEqual(site.date_fr("2026-12-01"), "1er décembre 2026")
        self.assertEqual(site.tarif(tarifs("a", 0.042, 2.5)), "0,042\u00a0/\u00a02,50\u202f$")
        self.assertEqual([site.montant(v) for v in (4, 0.105, 0.1)], ["4", "0,105", "0,10"])
        self.assertIsNone(site.tarif(tarifs("a", 0, 0)), "un prix nul n'est pas un vrai prix")
        self.assertEqual(site.contexte(tarifs("a", 1, 1)), "1\u202fM")
        self.assertEqual(site.contexte({"contexte": 262144}), "262\u202fk")

    def test_lien_non_https_refuse(self):
        with self.assertRaises(ValueError):
            site.lien("javascript:alert(1)", "x")


class Derives(unittest.TestCase):
    def setUp(self):
        self.c = {"modeles": [modele(1, "A", 100, "a"), modele(2, "B", 92, "b"), modele(3, "C", 80, "c")]}
        self.prix = {"a": tarifs("a", 5, 20), "b": tarifs("b", 1, 4), "c": tarifs("c", 0, 0)}

    def test_ex_aequo(self):
        self.assertEqual([m["nom"] for m in site.ex_aequo(self.c)], ["B"])

    def test_sans_marge_pas_d_ex_aequo(self):
        for m in self.c["modeles"]:
            del m["bas"], m["haut"]
        self.assertIsNone(site.ex_aequo(self.c))

    def test_moins_cher_ignore_les_prix_inconnus(self):
        self.assertEqual(site.moins_cher(self.c, self.prix)["nom"], "B")
        self.assertIsNone(site.moins_cher(self.c, {}))

    def noms(self, budget, libre=False):
        conseils, ecarte = site.conseiller(self.c, self.prix, budget, libre)
        return [m["nom"] for m, _ in conseils], ecarte and ecarte["nom"]

    def test_guide_meilleur_et_moins_cher(self):
        self.assertEqual(self.noms("meilleur"), (["A", "B"], None), "B n'est pas départagé, C est trop loin")
        self.assertEqual(self.noms("eco"), (["B"], None))
        self.prix["b"]["prix_sortie"] = None
        self.assertEqual(self.noms("eco"), (["A"], None), "un prix inconnu n'est jamais conseillé comme moins cher")

    def test_guide_ecarte_un_modele_retire(self):
        self.prix["a"]["statut"] = "deprecated"
        self.assertEqual(self.noms("meilleur"), (["B"], "A"))

    def test_guide_moins_cher_reste_dans_les_dix_premiers(self):
        """Un modèle retiré ne fait pas entrer le onzième, même moins cher."""
        self.c["modeles"] = [modele(i, f"M{i}", 100, "a" if i == 1 else "b" if i == 11 else "d") for i in range(1, 12)]
        self.prix["a"]["statut"], self.prix["d"] = "deprecated", tarifs("d", 5, 30)
        self.assertEqual(self.noms("eco"), (["M2"], None))

    def test_guide_un_seul_reglage_par_modele(self):
        self.c["modeles"][0]["nom"], self.c["modeles"][1]["nom"] = "A (Max)", "A (High)"
        self.assertEqual(self.noms("meilleur"), (["A (Max)"], None))

    def test_guide_modeles_telechargeables(self):
        self.assertEqual(self.noms("meilleur", libre=True), ([], None))
        self.c["modeles"][2]["licence"] = "MIT"
        self.assertEqual(self.noms("meilleur", libre=True), (["C"], None))
        self.assertEqual(self.noms("eco", libre=True), ([], None), "prix nul : inconnu")


class Pages(unittest.TestCase):
    def setUp(self):
        self.racine = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.racine)
        for dossier in ("config", "assets"):
            shutil.copytree(RACINE / dossier, self.racine / dossier)
        config = json.loads((self.racine / "config/sources.json").read_text())
        self.ecrire("classements.json", [
            {"id": x["id"], "titre": x["titre"], "source": "Arena", "lien": "https://a.test", "unite": "score Arena",
             "date": "2026-12-20", "modeles": [modele(1, PIEGE, 100, "a"), modele(2, "Libre", 98, None, "MIT")]}
            for x in config["arena"]])
        self.ecrire("prix.json", [tarifs("a", 5, 20)])
        self.ecrire("nouveautes.json", [
            {"id": "1", "date": "2026-12-20", "type": "annonce", "editeur": PIEGE, "titre": PIEGE,
             "lien": "https://a.test", "mineure": False},
            {"id": "2", "date": "2026-01-01", "type": "annonce", "editeur": "E", "titre": "trop ancien",
             "lien": "https://a.test", "mineure": False}])
        self.ecrire("videos.json", [{"id": "aaaaaaaaaaa", "titre": PIEGE, "chaine": PIEGE, "date": "2026-12-01",
                                     "minutes": 10, "ajout": "2026-12-23", "retrait": None}])
        (self.racine / "config/bibliotheque.json").write_text(json.dumps(
            {"rubriques": [{"id": "code", "titre": "Code"}], "videos": {"aaaaaaaaaaa": "code"},
             "depart": [{"id": "aaaaaaaaaaa", "phrase": "Pour débuter " + PIEGE}]}))
        (self.racine / "config/resumes.json").write_text(json.dumps(
            {"aaaaaaaaaaa": {"resume": PIEGE, "points": [[2, "Point clé " + PIEGE]], "attention": PIEGE}}))
        (self.racine / "config/liens.json").write_text(json.dumps(
            [{"rubrique": "code", "titre": PIEGE, "url": "https://a.test", "description": PIEGE}]))
        (self.racine / "config/pour-vous.json").write_text(json.dumps(
            [{"id": "1", "pour": "Utile " + PIEGE, "phrase": "Ça change tout " + PIEGE},
             {"id": "2", "pour": "Périmé", "phrase": "Phrase périmée"}]))
        self.etat = {"arena": {"dernier_succes": "2026-12-23T08:00:00+00:00", "erreur": None}}
        self.ecrire("etat.json", self.etat)

    def ecrire(self, nom, donnees):
        (self.racine / "donnees").mkdir(exist_ok=True)
        (self.racine / "donnees" / nom).write_text(json.dumps(donnees))

    def test_contenu_externe_echappe(self):
        for nom, texte in site.construire(self.racine).items():
            if isinstance(texte, str):  # images et polices : octets, sans texte externe
                self.assertNotIn(PIEGE.lower(), texte.lower(), nom)

    def test_statut_des_videos(self):
        v = lambda jour, retrait=None: {"date": jour, "retrait": retrait}
        for video, rubrique, attendu in [
                (v("2026-12-01"), "code", "à jour"), (v("2026-06-01"), "code", "à revérifier"),
                (v("2026-06-01"), "fondamentaux", "à jour"), (v(None), "code", "à revérifier"),
                (v("2026-12-01", "2026-12-20"), "code", "dépassé")]:
            self.assertEqual(site.statut(video, rubrique, "2026-12-23"), attendu)

    def test_resume_renvoie_au_bon_moment(self):
        texte = site.construire(self.racine)["bibliotheque.html"]
        self.assertIn("Point clé", texte)
        self.assertIn("watch?v=aaaaaaaaaaa&amp;t=120s", texte)

    def test_par_ou_commencer(self):
        """La sélection précède les filtres, et une vidéo retirée de la playlist en disparaît."""
        texte = site.construire(self.racine)["bibliotheque.html"]
        self.assertLess(texte.index("Pour débuter"), texte.index('id="filtre-biblio"'))
        videos = json.loads((self.racine / "donnees/videos.json").read_text())
        self.ecrire("videos.json", [{**videos[0], "retrait": "2026-12-20"}])
        self.assertNotIn("Par où commencer", site.construire(self.racine)["bibliotheque.html"])

    def test_icones_images_et_licences_presentes(self):
        pages = site.construire(self.racine)
        html = "".join(t for nom, t in pages.items() if nom.endswith(".html"))
        connues = set(re.findall(r'<symbol id="([^"]+)"', pages["icones.svg"]))
        cites = {*re.findall(r'icones\.svg#([^"]+)"', html), *site.ICONES_USAGES.values(),
                 *site.ICONES_RUBRIQUES.values(), *("m-" + m for m in site.MARQUES.values())}
        self.assertLessEqual(cites, connues)
        self.assertNotRegex(pages["icones.svg"], r"(?i)<script|\son\w+=|href=")
        for nom in site.IMAGES:
            self.assertIn(f"images/{nom}.webp", pages)
        self.assertEqual(3, sum(nom.startswith("licences/") for nom in pages))

    def test_apercu_des_liens_partages(self):
        """Chaque page annonce sa propre image, à une adresse complète, et cette image est publiée à la bonne taille."""
        (self.racine / "episodes").mkdir()
        (self.racine / "episodes/2026-12-23.json").write_text(json.dumps(
            {"date": "2026-12-23", "titre": "T", "resume": "R", "paragraphes": ["P"], "sources": []}))
        (self.racine / "episodes/2026-12-23.mp3").write_bytes(b"son")
        self.ecrire("mesures.json", MESURES)
        pages = site.construire(self.racine)
        for nom in set(site.COULEURS):
            base, fichier = re.search(r'property="og:image" content="(https://.+/)(partage/[^"]+)"', pages[nom]).groups()
            self.assertEqual(fichier, f"partage/{nom.removesuffix('.html')}.png")
            self.assertIn(f'href="{base}{"" if nom == "index.html" else nom}"', pages[nom])
            self.assertEqual(pages[fichier][:4], b"\x89PNG")
            self.assertEqual(struct.unpack(">II", pages[fichier][16:24]), (1200, 630))
            self.assertLess(len(pages[fichier]), 300_000)  # au-delà, WhatsApp peut ignorer l'image

    def test_flux_nouveautes(self):
        def e(ident, **k):
            return {"id": ident, "date": "2026-12-20", "type": "outil", "editeur": "Éditeur", "titre": ident,
                    "lien": "https://a.test/?a=1&b=2", "mineure": False, **k}
        frise = [e("outil"), e("Éditeur v2"), e("mineur", mineure=True), e("annonce tue", type="annonce"),
                 e("annonce dite", type="annonce"), e("vieux", date="2026-11-01"), e(PIEGE),
                 e("modèle:e/a:2026-12-20", titre="modele", type="modèle", modele="a")]
        def flux(f):
            return site.flux_nouveautes(f, {"a": tarifs("a", 1, 4)}, "2026-12-27T00:00:00", [{"id": "annonce dite", "phrase": "Ça change."}], "https://h.test/")
        items = ET.fromstring(flux(frise)).findall("channel/item")
        self.assertEqual([i.findtext("title") for i in items],
                         ["Éditeur : outil", "Éditeur v2", "Éditeur : annonce dite", f"Éditeur : {PIEGE}", "Éditeur : modele"])
        self.assertEqual([i.findtext("description") for i in items][2], "Ça change.")
        self.assertIn("par million de tokens", items[-1].findtext("description"))
        self.assertEqual(items[0].findtext("link"), "https://a.test/?a=1&b=2")
        self.assertEqual(items[-1].findtext("link"), "https://h.test/nouveautes.html#modele-e-a-2026-12-20")
        self.assertEqual(items[0].findtext("pubDate"), "Sun, 20 Dec 2026 06:00:00 +0000")
        with self.assertRaises(ValueError):
            flux([e("x", lien="javascript:alert(1)")])
        pages = site.construire(self.racine)
        ET.fromstring(pages["nouveautes.xml"])
        self.assertIn('href="nouveautes.xml"', pages["index.html"])

    def test_page_pc(self):
        sans = site.construire(self.racine)
        self.assertNotIn("pc.html", sans)
        self.assertNotIn("pc.html", sans["index.html"])
        self.ecrire("mesures.json", MESURES)
        pages = site.construire(self.racine)
        self.assertIn('href="pc.html"', pages["index.html"])
        html = pages["pc.html"]
        self.assertNotIn(PIEGE, html)
        self.assertLess(html.index("rapide</strong>"), html.index("lent</strong>"))
        self.assertIn("moins vite qu'on ne lit", html)
        self.assertIn("de 2,0 à 2,4 selon les passages, moins", html)
        self.assertIn("de 3,8 à 4,2 selon les passages, à peu près le rythme de lecture", html)
        self.assertIn("plus vite qu'on ne lit", html)
        self.assertIn("0 sur 3", html)

    def test_page_pratiques(self):
        fichier = self.racine / "config/pratiques.json"
        def conseil(titre, verifie, **k):
            return {"titre": titre, "pourquoi": PIEGE, "faire": PIEGE, "sources": [{"titre": PIEGE, "url": "https://a.test"}], "verifie": verifie, **k}
        # Données collectées le 23 décembre 2026 : 90 jours avant, c'est le 24 septembre.
        fichier.write_text(json.dumps([{"id": "t", "titre": PIEGE, "conseils": [
            conseil("limite", "2026-09-24", avant=PIEGE, apres=PIEGE), conseil("vieux", "2026-09-23"), conseil("video", "2026-12-20", avis=True)]}]))
        pages = site.construire(self.racine)
        html = pages["pratiques.html"]
        self.assertNotIn(PIEGE, html)
        fiches = dict(re.findall(r"<li><h3>(\w+)</h3>(.*?)</li>", html, re.S))
        self.assertEqual([n for n, f in fiches.items() if "à revérifier" in f], ["vieux"])
        self.assertEqual([n for n, f in fiches.items() if "avis personnel" in f], ["video"])
        self.assertEqual([n for n, f in fiches.items() if "Au lieu de" in f], ["limite"])
        self.assertIn('href="pratiques.html"', pages["index.html"])
        fichier.unlink()
        sans = site.construire(self.racine)
        self.assertNotIn("pratiques.html", sans)
        self.assertNotIn("pratiques.html", sans["index.html"])

    def test_conseils_publies(self):
        """Chaque conseil a une source lisible ; une source interne ou un repère mène à une vraie page."""
        self.ecrire("mesures.json", MESURES)
        pages = site.construire(self.racine)
        themes = json.loads((RACINE / "config/pratiques.json").read_text())
        for t in themes:
            self.assertIn(f'id="{t["id"]}"', pages["pratiques.html"])
            for c in t["conseils"]:
                self.assertTrue(c["sources"], c["titre"])
                self.assertEqual("avant" in c, "apres" in c, c["titre"])
                for x in c["sources"]:
                    self.assertTrue(x["url"].startswith("https://") or x["url"] in pages, x["url"])

    def test_page_introuvable(self):
        """Affichée à n'importe quelle profondeur : chaque lien part de la racine du site et mène à un fichier publié."""
        pages = site.construire(self.racine)
        liens = re.findall(r'(?:href|src)="([^"]*)"', pages["404.html"])
        internes = [x for x in liens if not x.startswith(("https:", "data:", "#"))]
        self.assertIn("/hub-ia/style.css", internes)
        for x in internes:
            self.assertTrue(x.startswith("/hub-ia/"), x)
            self.assertIn(x.removeprefix("/hub-ia/").partition("#")[0], pages)
        self.assertIn('content="noindex"', pages["404.html"])
        self.assertNotIn("canonical", pages["404.html"])
        self.assertLessEqual({f for f, _ in site.PAGES + [site.PAGE_PODCAST]}, set(site.DESCRIPTIONS))

    def test_podcast_non_valide_reste_prive(self):
        prive = self.racine / "prive/podcast"
        prive.mkdir(parents=True)
        (prive / "2026-12-23.json").write_text(json.dumps(
            {"date": "2026-12-23", "titre": PIEGE, "resume": PIEGE, "paragraphes": [PIEGE],
             "sources": [{"titre": PIEGE, "url": "https://a.test"}]}))
        (prive / "2026-12-23.mp3").write_bytes(b"son")
        public = site.construire(self.racine)
        self.assertFalse([n for n in public if "podcast" in n])
        self.assertNotIn("podcast", public["index.html"])
        apercu = site.construire(self.racine, brouillons=True)
        self.assertEqual(apercu["podcast/2026-12-23.mp3"], b"son")
        self.assertIn('href="podcast.html"', apercu["index.html"])
        for nom in ("podcast.html", "podcast.xml"):
            self.assertNotIn(PIEGE, apercu[nom])
        site.generer(self.racine, False, lambda _: None, brouillons=True)
        self.assertFalse((self.racine / "docs").exists())
        (self.racine / "episodes").mkdir()
        for f in prive.iterdir():
            shutil.copy(f, self.racine / "episodes")
        self.assertIn("podcast.xml", site.construire(self.racine))

    def test_podium(self):
        accueil = site.construire(self.racine)["index.html"]
        premier = accueil[accueil.index('<li class="m1">'):accueil.index("</li>", accueil.index('<li class="m1">'))]
        self.assertIn("5\u00a0/\u00a020", premier)
        self.assertIn("Prix par million de tokens, entrée / sortie", accueil)
        self.assertNotIn("à égalité", premier)
        self.assertLess(accueil.index('<li class="m2">'), accueil.index('<li class="m1">'))
        self.assertIn("Prix non connu", accueil, "un prix inconnu est dit, jamais deviné")
        self.assertNotIn('<li class="m3">', accueil, "deux modèles : pas de troisième marche")

    def test_prix_manquant_explique(self):
        """L'unité n'est citée que si un prix est affiché ; un prix absent est expliqué, avec un mot de plus pour les visuels."""
        tarifs_connus = {"a": tarifs("a", 5, 20)}
        c = lambda i, *cles: {"id": i, "modeles": [modele(n + 1, "M", 100 - n, cle) for n, cle in enumerate(cles)]}
        self.assertEqual("Prix par million de tokens, entrée / sortie.", site.note_prix(c("maths", "a", "a", "a", None), tarifs_connus))
        mixte = site.note_prix(c("maths", "a", None), tarifs_connus)
        self.assertIn("par million de tokens, entrée", mixte)
        self.assertIn("«\u00a0Prix non connu\u00a0»", mixte)
        self.assertNotIn(site.COUT_VISUEL, mixte)
        visuel = site.note_prix(c("image", None, None), tarifs_connus)
        self.assertNotIn("entrée / sortie", visuel)
        self.assertIn(site.COUT_VISUEL, visuel)
        ids = {x["id"] for x in json.loads((RACINE / "config/sources.json").read_text())["arena"]}
        self.assertLessEqual(site.VISUELS, ids)

    def test_robots_decoratifs_et_sans_script_en_ligne(self):
        for nom, html in site.construire(self.racine).items():
            if nom.endswith(".html"):
                self.assertEqual(html.count('class="robot"'), html.count('class="robot" viewBox="-170 -570 340 580" aria-hidden="true"'))
                self.assertNotRegex(html, r"<script(?![^>]*src=)")

    def test_logo(self):
        self.assertIn("#m-google", site.logo("Google DeepMind"))
        self.assertEqual("", site.logo("Inconnu"))
        self.assertEqual("", site.logo(None))

    def test_config_reelle_coherente(self):
        lire = lambda nom: json.loads((RACINE / "config" / nom).read_text())
        config, resumes = lire("bibliotheque.json"), lire("resumes.json")
        rubriques = {r["id"] for r in config["rubriques"]}
        self.assertLessEqual(set(config["videos"].values()), rubriques)
        self.assertLessEqual({x["rubrique"] for x in lire("liens.json")}, rubriques)
        self.assertLessEqual(set(resumes), set(config["videos"]))
        depart = [x["id"] for x in config["depart"]]
        self.assertEqual(len(depart), len(set(depart)))
        self.assertLessEqual(set(depart), set(resumes))
        choix = [x["id"] for x in lire("pour-vous.json")]
        self.assertEqual(len(choix), len(set(choix)))
        self.assertLessEqual(set(choix), {e["id"] for e in json.loads((RACINE / "donnees/nouveautes.json").read_text())})
        presentes = {v["id"] for v in json.loads((RACINE / "donnees/videos.json").read_text()) if not v["retrait"]}
        self.assertLessEqual(set(depart), presentes, "vidéo de « Par où commencer » absente ou retirée de la playlist")

    def test_compteurs_sans_versions_mineures(self):
        """Le nombre annoncé à côté d'un filtre est celui des lignes affichées au chargement."""
        base = {"date": "2026-12-20", "type": "outil", "editeur": "E", "lien": "https://x.test"}
        frise = [{**base, "id": "a", "titre": "O 1.0.0", "mineure": False},
                 {**base, "id": "b", "titre": "O 1.1.0-rc1", "mineure": True}]
        self.assertIn('Outils (<span class="nombre">1</span>)', site.nouveautes(frise, [], "2026-12-23"))

    def test_guide_repond_a_chaque_choix(self):
        """Une réponse, et une seule, par combinaison ; pas de budget pour les images et les vidéos."""
        texte = site.construire(self.racine)["index.html"]
        choix = re.findall(r'data-choix="([^"]+)"', texte)
        self.assertEqual(len(choix), len(set(choix)))
        self.assertEqual(set(choix), {f"{u} {b} {l}" for u in site.USAGES_GUIDE for l in ("tous", "libre")
                                      for b in (("meilleur",) if u in site.VISUELS else ("meilleur", "eco"))})

    def test_ce_que_ca_change(self):
        """Les phrases précèdent les filtres et disparaissent avec leur annonce ; sans phrase, pas de bloc."""
        texte = site.construire(self.racine)["nouveautes.html"]
        self.assertLess(texte.index("Ça change tout"), texte.index('id="filtre-frise"'))
        self.assertNotIn("Phrase périmée", texte)
        self.assertEqual(site.pour_vous([], [{"id": "1", "pour": "", "phrase": ""}]), "")

    def test_nouveautes_anciennes_masquees(self):
        self.assertNotIn("trop ancien", site.construire(self.racine)["nouveautes.html"])

    def test_panne_affichee(self):
        self.assertNotIn("Données incomplètes", site.construire(self.racine)["index.html"])
        self.ecrire("etat.json", {**self.etat, "epoch": {"dernier_succes": None, "erreur": "panne"}})
        self.assertIn("Données incomplètes", site.construire(self.racine)["index.html"])

    def test_simulation_puis_generation_stable(self):
        muet = lambda *_: None
        site.generer(self.racine, True, muet)
        self.assertFalse((self.racine / "docs").exists())
        site.generer(self.racine, False, muet)
        sorties = []
        site.generer(self.racine, True, sorties.append)
        self.assertFalse([s for s in sorties if "modifié" in s])


if __name__ == "__main__":
    unittest.main()
