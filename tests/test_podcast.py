"""Tests du podcast : historique des premiers et texte pour la voix."""
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from hub_ia import apercu, podcast


def classement(nom):
    return [{"id": "code", "modeles": [{"nom": nom}]}]


class Podcast(unittest.TestCase):
    def test_historique_garde_seulement_les_changements(self):
        h = podcast.noter_tetes([], classement("A"), "2026-12-01")
        self.assertEqual(h, podcast.noter_tetes(h, classement("A"), "2026-12-02"))
        h = podcast.noter_tetes(h, classement("B"), "2026-12-10")
        self.assertEqual([x["date"] for x in h], ["2026-12-01", "2026-12-10"])
        self.assertEqual(podcast.changements(h, "2026-12-05"), {"code": ("A", "B")})
        self.assertEqual(podcast.changements(h, "2026-12-10"), {})

    def test_historique_trop_court(self):
        h = podcast.noter_tetes([], classement("A"), "2026-12-10")
        self.assertIsNone(podcast.changements(h, "2026-12-05"))

    def test_texte_pour_la_voix(self):
        table = {"IA": "i a", "Hub IA": "Heub i a", "GPT": "gé pé té"}
        self.assertEqual(podcast.pour_la_voix("Hub IA : GPT-6.3, 0,21 dollar, l'IA et MEDIA.", table),
                         "Heub i a : gé pé té-6 point 3, 0 virgule 21 dollar, l'i a et MEDIA.")

    def test_plage_demandee_par_le_lecteur(self):
        for entete, attendu in [("bytes=0-", (0, 99)), ("bytes=10-19", (10, 19)), ("bytes=90-500", (90, 99)),
                                ("bytes=100-", None), ("bytes=-5", None), ("n'importe quoi", None), (None, None)]:
            self.assertEqual(apercu.plage(entete, 100), attendu, entete)

    def test_episodes_complets_et_flux(self):
        with tempfile.TemporaryDirectory() as tmp:
            dossier = Path(tmp)
            for nom in ("2026-12-16", "2026-12-23", "2026-12-30", "extrait"):
                (dossier / f"{nom}.json").write_text(json.dumps(
                    {"date": nom, "titre": "A & <b>", "resume": "R", "paragraphes": [], "sources": []}))
                if nom != "2026-12-30":  # texte sans son : pas encore un épisode
                    (dossier / f"{nom}.mp3").write_bytes(b"0" * 80_000)
            episodes = podcast.lire_episodes(dossier / "absent", dossier)
        self.assertEqual([e["date"] for e in episodes], ["2026-12-23", "2026-12-16"])
        self.assertEqual(episodes[0]["secondes"], 10)
        config = {"adresse": "https://a.test/", "titre": "T", "auteur": "X", "description": "D"}
        item = ET.fromstring(podcast.flux_rss(episodes, config)).find("channel/item")
        self.assertEqual(item.find("title").text, "A & <b>")
        self.assertEqual(item.find("pubDate").text, "Wed, 23 Dec 2026 06:00:00 +0000")
        self.assertEqual(item.find("enclosure").attrib,
                         {"url": "https://a.test/podcast/2026-12-23.mp3", "length": "80000", "type": "audio/mpeg"})


if __name__ == "__main__":
    unittest.main()
