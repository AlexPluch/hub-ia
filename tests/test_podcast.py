"""Tests du podcast : historique des premiers et texte pour la voix."""
import unittest

from hub_ia import podcast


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


if __name__ == "__main__":
    unittest.main()
