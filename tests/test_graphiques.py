"""Tests des calculs de graphiques."""
import unittest

from hub_ia import graphiques, site


class Graphiques(unittest.TestCase):
    def test_un_point_par_modele_au_prix_connu(self):
        prix = {"a": {"prix_sortie": 10}, "b": {"prix_sortie": None}}
        c = {"modeles": [{"prix_cle": "a", "score": 9}, {"prix_cle": "a", "score": 7}, {"prix_cle": "b", "score": 8},
                         {"prix_cle": None, "score": 6}]}
        self.assertEqual([(p["x"], p["y"]) for p in graphiques.points_prix(c, prix)], [(10, 9)])

    def test_frontiere_ecarte_les_modeles_battus(self):
        p = [{"x": x, "y": y} for x, y in [(10, 5), (1, 3), (10, 7), (5, 3), (20, 6), (40, 9)]]
        self.assertEqual([(q["x"], q["y"]) for q in graphiques.frontiere(p)], [(1, 3), (10, 7), (40, 9)])

    def test_echelles_et_graduations(self):
        x = graphiques.echelle(1, 100, True)
        self.assertEqual([x(1), x(10), x(100)], [4, 50, 96])
        self.assertEqual(graphiques.echelle(5, 5)(5), 4)  # une seule valeur : pas de division par zéro
        self.assertEqual(graphiques.graduations(1452, 1548), [1460, 1480, 1500, 1520, 1540])
        self.assertEqual(graphiques.graduations(-0.01, 0.35), [0, 0.1, 0.2, 0.3])

    def test_escalier(self):
        self.assertEqual(graphiques.escalier([(4, 10), (50, 60)]), "M4 90H50V40H100")

    def test_rang_par_marque_dans_les_deux_sources(self):
        c = {"modeles": [{"editeur": "Google DeepMind", "rang": 2}, {"editeur": "google", "rang": 5},
                         {"editeur": "Mistral AI,Nvidia", "rang": 7}, {"editeur": "Inconnu", "rang": 1}]}
        self.assertEqual(graphiques.rangs(c, site.marque), {"google": 2, "mistral": 7})


if __name__ == "__main__":
    unittest.main()
