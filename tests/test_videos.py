"""Tests de l'import de playlist : yt-dlp est simulé."""
import json
import tempfile
import unittest
from pathlib import Path

from hub_ia import reseau, videos

A, B, C, PRIVEE = "aaaaaaaaaaa", "bbbbbbbbbbb", "ccccccccccc", "ppppppppppp"


class Import(unittest.TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.racine = Path(dossier.name)
        self.ecrire("prive/reglages.json", {"playlist": "PL"})
        self.ecrire("prive/videos-masquees.json", {C: "hors sujet"})
        self.ecrire("config/bibliotheque.json", {"videos": {A: "code"}})
        self.playlist, self.appels = [A, B, C], []

    def ecrire(self, chemin, donnees):
        fichier = self.racine / chemin
        fichier.parent.mkdir(exist_ok=True)
        fichier.write_text(json.dumps(donnees))

    def lire(self, chemin):
        return json.loads((self.racine / chemin).read_text())

    def lancer(self, arguments):
        self.appels.append(arguments)
        if "-J" in arguments:
            entrees = [{"id": i, "title": f"Titre  {i}", "channel": "Chaîne"} for i in self.playlist]
            return json.dumps({"entries": entrees + [{"id": PRIVEE, "title": "[Private video]", "channel": None}]})
        return "\n".join(json.dumps({"id": a[-11:], "upload_date": "20261201", "duration": 610})
                         for a in arguments if "watch?v=" in a)

    def oembed(self, url):
        if B in url:
            raise reseau.ErreurReseau("panne simulée")
        return b'{"title": "Titre d\\u2019origine"}'

    def importer(self, simulation=False, jour="2026-12-23", **options):
        return videos.importer(self.racine, simulation, jour, self.lancer, lambda *_: None, self.oembed, **options)

    def test_seules_les_videos_classees_sont_publiees(self):
        self.importer()
        publiee, = self.lire("donnees/videos.json")
        self.assertEqual((publiee["id"], publiee["date"], publiee["minutes"]), (A, "2026-12-01", 10))
        self.assertEqual([v["id"] for v in self.lire("prive/videos-a-classer.json")], [B])
        self.assertNotIn(C, (self.racine / "donnees/videos.json").read_text())

    def test_titre_d_origine_conserve(self):
        self.importer()
        self.importer()
        self.assertEqual(self.lire("donnees/videos.json")[0]["titre"], "Titre d\u2019origine")
        self.assertEqual(self.lire("prive/videos-a-classer.json")[0]["titre"], f"Titre {B}", "repli sur la playlist")

    def test_simulation(self):
        self.importer(simulation=True)
        self.assertFalse((self.racine / "donnees").exists())
        self.assertEqual(len(self.appels), 1, "la simulation ne demande pas les détails")

    def test_details_demandes_une_seule_fois(self):
        self.importer()
        self.appels.clear()
        self.importer()
        self.assertEqual(len(self.appels), 1)

    def test_retrait_conserve_puis_retour(self):
        self.importer()
        self.playlist = [B, C]
        self.importer(jour="2026-12-24")
        self.importer(jour="2026-12-25")
        self.assertEqual(self.lire("donnees/videos.json")[0]["retrait"], "2026-12-24")
        self.playlist = [A, B]
        self.importer(jour="2026-12-26")
        self.assertIsNone(self.lire("donnees/videos.json")[0]["retrait"])

    def test_playlist_videe_refusee(self):
        self.ecrire("prive/videos-masquees.json", {})
        self.importer()
        self.playlist = [A]
        with self.assertRaises(ValueError):
            self.importer()

    def test_baisse_acceptee_sur_demande(self):
        self.ecrire("prive/videos-masquees.json", {})
        self.importer()
        self.playlist = [B]
        self.importer(jour="2026-12-25", accepter_baisse=True)
        self.assertEqual(self.lire("donnees/videos.json")[0]["retrait"], "2026-12-25")
        self.playlist = []
        with self.assertRaises(ValueError, msg="une playlist vide reste refusée"):
            self.importer(accepter_baisse=True)


if __name__ == "__main__":
    unittest.main()
