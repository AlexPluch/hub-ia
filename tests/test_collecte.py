"""Tests hors ligne : aucune requête réseau, les réponses des sources sont simulées."""
import gzip
import io
import json
import shutil
import tempfile
import threading
import unittest
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from hub_ia import classements, cli, nouveautes, prix, reseau, stockage
from hub_ia.noms import index_prix, normaliser, rapprocher

RACINE = Path(__file__).resolve().parents[1]
MAINTENANT = datetime(2026, 12, 23, 8, 0, tzinfo=timezone.utc)
RSS = b"""<?xml version="1.0"?><rss><channel><item><title><![CDATA[Un  titre]]></title>
<link>https://exemple.test/a</link><pubDate>Tue, 22 Dec 2026 23:30:00 -0500</pubDate></item>
<item><title>Lien douteux</title><link>javascript:alert(1)</link>
<pubDate>Tue, 22 Dec 2026 10:00:00 GMT</pubDate></item></channel></rss>"""
ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>v2.1.3</title>
<updated>2026-12-22T10:00:00Z</updated><link href="https://github.com/x/y/releases/v2.1.3"/></entry></feed>"""
NOTES = b"# Notes\n\n### December 22, 2026\n\n* un\n* deux\n\n### December 1st, 2026\n\n* trois\n"


def catalogue(entree=4):
    modele = {"id": "claude-opus-5-5", "name": "Claude Opus 5.5", "release_date": "2026-09-22",
              "cost": {"input": entree, "output": 20}, "limit": {"context": 1000000},
              "canonical_model_id": "anthropic/claude-opus-5-5"}
    heberge = {**modele, "id": "glm-9", "canonical_model_id": "zai/glm-9"}
    alias = {**modele, "id": "claude-opus-latest"}
    return json.dumps({"anthropic": {"models": {"a": modele, "b": heberge, "c": alias}}}).encode()


def arena():
    ligne = {"model_name": "Claude Opus 5.5 (Max)", "organization": "anthropic", "license": "Proprietary",
             "rating": 1500.26, "rating_lower": 1490, "rating_upper": 1510, "vote_count": 10.0,
             "rank": 1.0, "category": "overall", "leaderboard_publish_date": "2026-12-20"}
    return json.dumps({"rows": [{"row": ligne}]}).encode()


def epoch(fichiers):
    csv = ("Model version,mean_score,stderr,Release date,Organization\n"
           "gpt-5-2025-08-07_low,0.5,0.01,2025-08-07,OpenAI\n"
           "gpt-5-2025-08-07_high,0.7,0.01,2025-08-07,OpenAI\nvide_high,,,2025-01-01,X\n")
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        for f in fichiers:
            z.writestr(f, csv)
    return tampon.getvalue()


class Noms(unittest.TestCase):
    def test_normaliser(self):
        self.assertEqual(normaliser("Claude Opus 5.5 (Max)"), "claude-opus-5-5")
        self.assertEqual(normaliser("claude-opus-5-5_max"), "claude-opus-5-5")

    def test_nom_ambigu_exclu(self):
        modeles = [{"id": f"r-{p}", "nom": "R", "cle": f"c/r-{p}", "prix_entree": p, "prix_sortie": p}
                   for p in (1, 2)]
        self.assertNotIn("r", index_prix(modeles))
        self.assertNotEqual(normaliser("Command R"), normaliser("Command R+"))
        self.assertEqual(normaliser("Gemini 3 Pro (Grounding)"), "gemini-3-pro-grounding")

    def test_ne_devine_pas(self):
        index = index_prix([{"id": "gpt-6", "nom": "GPT-6", "cle": "openai/gpt-6"}])
        self.assertEqual(rapprocher("gpt-6-2026-01-02_high", index, {}), "openai/gpt-6")
        self.assertIsNone(rapprocher("GPT-6 Mini", index, {}))
        self.assertEqual(rapprocher("GPT-6 Mini", index, {"GPT-6 Mini": "x"}), "x")


class Lecture(unittest.TestCase):
    def test_flux_rss(self):
        lus = nouveautes.lire_flux(RSS, {"editeur": "E", "type": "annonce", "url": "u"})
        self.assertEqual(len(lus), 1, "un lien non https doit être écarté")
        self.assertEqual((lus[0]["titre"], lus[0]["date"]), ("Un titre", "2026-12-23"))

    def test_flux_atom(self):
        e, = nouveautes.lire_flux(ATOM, {"editeur": "E", "type": "outil", "produit": "Outil", "url": "u"})
        self.assertEqual((e["titre"], e["mineure"]), ("Outil v2.1.3", True))

    def test_flux_avec_entites_refuse(self):
        with self.assertRaises(ValueError):
            nouveautes.lire_flux(b'<!DOCTYPE x [<!ENTITY a "b">]><rss/>', {"url": "u"})

    def test_etiquette_mobile_ecartee(self):
        flux = {"editeur": "E", "type": "outil", "produit": "Outil", "url": "u"}
        self.assertEqual(nouveautes.lire_flux(ATOM.replace(b"v2.1.3</title>", b"stable</title>"), flux), [])

    def test_gzip(self):
        self.assertEqual(reseau.decompresser(gzip.compress(RSS), "u"), RSS)
        with self.assertRaises(reseau.ErreurReseau):
            reseau.decompresser(gzip.compress(b"0" * (reseau.TAILLE_MAX + 1)), "u")

    def test_versions(self):
        for version, mineure in [("v2.1.0", False), ("n8n@2.0.1", True), ("0.5.0-alpha.2", True),
                                 ("v1.0.0-rc1", True), ("v3.0", False)]:
            self.assertEqual(nouveautes.est_mineure(version), mineure, version)

    def test_notes_anthropic(self):
        lues = nouveautes.lire_notes_anthropic(NOTES, "https://x.test/n.md")
        self.assertEqual([e["date"] for e in lues], ["2026-12-22", "2026-12-01"])
        self.assertIn("2 changements", lues[0]["titre"])

    def test_prix_ecarte_alias_et_modeles_heberges(self):
        self.assertEqual([m["id"] for m in prix.lire(catalogue(), {"anthropic": "Anthropic"})],
                         ["claude-opus-5-5"])

    def test_alias_de_meme_origine(self):
        m = lambda nom, p: {"nom": nom, "origine": "d/ds-v4.1", "prix_entree": p, "prix_sortie": p}
        gardes = prix.sans_alias([m("DS V4", 1), m("DS V4.1", 1), m("DS rapide", 9)])
        self.assertEqual([x["nom"] for x in gardes], ["DS V4.1", "DS rapide"])

    def test_epoch_garde_le_meilleur(self):
        with zipfile.ZipFile(io.BytesIO(epoch(["t.csv"]))) as z:
            c = classements.lire_epoch(z, {"id": "t", "titre": "T", "fichier": "t.csv"})
        self.assertEqual([(m["nom"], m["score"], m["effort"]) for m in c["modeles"]],
                         [("gpt-5-2025-08-07", 70.0, "high")])
        self.assertEqual((c["modeles"][0]["bas"], c["modeles"][0]["haut"]), (68.0, 72.0))

    def test_http_refuse(self):
        with self.assertRaises(reseau.ErreurReseau):
            reseau.telecharger("http://exemple.test")


class Frise(unittest.TestCase):
    def test_changement_de_prix(self):
        avant = prix.lire(catalogue(5), {"anthropic": "Anthropic"})
        apres = prix.lire(catalogue(4), {"anthropic": "Anthropic"})
        types = [e["type"] for e in nouveautes.depuis_prix(avant, apres, "2026-12-23")]
        self.assertEqual(types, ["modèle", "prix"])

    def test_fusion(self):
        e = lambda i, d: {"id": i, "date": d}
        frise = nouveautes.fusionner([e("vieux", "2020-01-01")],
                                     [e("a", "2026-12-20"), e("a", "2026-12-20"),
                                      e("ancien", "2025-01-01"), e("futur", "2027-01-01")], "2026-12-23")
        self.assertEqual([x["id"] for x in frise], ["a", "vieux"])

    def test_adresse_repetee_garde_la_plus_recente(self):
        double = [{"id": "a", "date": "2026-10-27"}, {"id": "a", "date": "2025-06-26"}]
        for depart in ([], [{"id": "a", "date": "2025-06-26"}]):
            frise = nouveautes.fusionner(depart, double, "2026-12-23")
            self.assertEqual(frise, [{"id": "a", "date": "2026-10-27"}])

    def test_perte_de_volume(self):
        with self.assertRaises(ValueError):
            stockage.verifier_volume("x", 100, 10)


class Controles(unittest.TestCase):
    def setUp(self):
        self.avant = [self.classement("a", "2026-12-20", 100), self.classement("b", "2026-12-20", 100)]

    def classement(self, identifiant, date, lignes, source="Arena"):
        return {"id": identifiant, "date": date, "source": source, "modeles": [{}] * lignes}

    def refuse(self, apres, motif, avant=None):
        with self.assertRaisesRegex(ValueError, motif):
            stockage.verifier_classements(avant or self.avant, apres)

    def test_collecte_normale_acceptee(self):
        stockage.verifier_classements(self.avant, [self.classement("a", "2026-12-20", 60),
                                                   self.classement("b", "2026-12-24", 100),
                                                   self.classement("nouveau", "2026-12-24", 5)])
        stockage.verifier_classements([], self.avant)

    def test_classement_disparu_refuse(self):
        self.refuse([self.classement("a", "2026-12-24", 100)], "b : classement disparu")

    def test_classement_vide_de_moitie_refuse(self):
        self.refuse([self.classement("a", "2026-12-24", 49), self.avant[1]], "a : 49 éléments au lieu de 100")

    def test_classement_plus_ancien_refuse(self):
        self.refuse([self.classement("a", "2026-12-19", 100), self.avant[1]], "a : daté du 2026-12-19")

    def test_date_epoch_non_controlee(self):
        """Sa date est celle du dernier modèle testé : le retrait d'un modèle peut la faire reculer."""
        avant = [self.classement("e", "2026-12-20", 100, "Epoch AI")]
        stockage.verifier_classements(avant, [self.classement("e", "2026-12-01", 99, "Epoch AI")])

    def test_arena_en_panne_n_insiste_pas(self):
        appels, ensemble = [], threading.Barrier(4)

        def panne(url):
            appels.append(url)
            ensemble.wait(5)
            raise reseau.ErreurReseau("panne simulée")
        usages = [{"id": str(i), "config": "text", "categorie": "x"} for i in range(11)]
        with self.assertRaisesRegex(reseau.ErreurReseau, "panne simulée"):
            classements.collecter_arena(usages, panne)
        self.assertEqual(len(appels), 4, "seules les demandes déjà parties vont au bout")


class ChaineComplete(unittest.TestCase):
    def setUp(self):
        self.racine = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.racine)
        shutil.copytree(RACINE / "config", self.racine / "config")
        self.panne = None

    def telecharger(self, url):
        if self.panne and self.panne in url:
            raise reseau.ErreurReseau("panne simulée")
        if "datasets-server" in url:
            return arena()
        if "epoch.ai" in url:
            config = json.loads((self.racine / "config/sources.json").read_text())
            return epoch([t["fichier"] for t in config["epoch"]])
        if "models.dev" in url:
            return catalogue()
        if url.endswith(".md"):
            return NOTES
        return ATOM if "github.com" in url else RSS

    def lancer(self, simulation=False):
        return cli.collecter(self.racine, simulation, self.telecharger, MAINTENANT, lambda *_: None)

    def lire(self, nom):
        return json.loads((self.racine / "donnees" / nom).read_text())

    def test_simulation_n_ecrit_rien(self):
        self.assertEqual(self.lancer(simulation=True), 0)
        self.assertFalse((self.racine / "donnees").exists())

    def test_prix_relie_et_relance_stable(self):
        self.assertEqual(self.lancer(), 0)
        self.assertEqual(self.lire("classements.json")[0]["modeles"][0]["prix_cle"], "anthropic/claude-opus-5-5")
        avant = self.lire("nouveautes.json")
        self.lancer()
        self.assertEqual(avant, self.lire("nouveautes.json"))

    def test_panne_garde_les_anciennes_donnees(self):
        self.lancer()
        avant = self.lire("classements.json")
        self.panne = "datasets-server"
        self.assertEqual(self.lancer(), 1)
        self.assertEqual(avant, self.lire("classements.json"))
        etat = self.lire("etat.json")["arena"]
        self.assertIsNotNone(etat["dernier_succes"])
        self.assertIn("panne", etat["erreur"])

    def test_source_suspecte_refusee_sans_bloquer_les_autres(self):
        self.lancer()
        classes = self.lire("classements.json")
        for c in classes:
            if c["source"] == "Arena":
                c["date"] = "2026-12-22"  # la source simulée est datée du 20 : elle semble reculer
        stockage.ecrire(self.racine / "donnees/classements.json", classes)
        self.assertEqual(self.lancer(), 1)
        self.assertEqual(classes, self.lire("classements.json"))
        etat = self.lire("etat.json")
        self.assertIn("daté du 2026-12-20", etat["arena"]["erreur"])
        self.assertIsNone(etat["epoch"]["erreur"])


if __name__ == "__main__":
    unittest.main()
