"""Tests de la mesure des modèles locaux, avec un faux Ollama."""
import json
import tempfile
import unittest
from pathlib import Path

from hub_ia import mesures


class Mesures(unittest.TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.fichier = Path(dossier.name) / "mesures.json"
        self.appels = []
        self.autres = []  # part prise par les autres programmes, relevé après relevé ; 10 % ensuite
        self.temps = [0.0, 0.0, 0.0]
        self.durees = []

    def ollama(self, chemin, corps=None):
        self.appels.append((chemin, corps))
        if chemin == "/api/tags":
            return {"models": [{"name": "m:1", "size": 1e9, "details": {"parameter_size": "1B", "quantization_level": "Q4"}}]}
        if chemin == "/api/ps":
            return {"models": [{"name": "m:1", "size": 2e9}]}
        if chemin == "/api/version":
            return {"version": "1.0"}
        return {"response": "un deux trois quatre", "eval_duration": self.durees.pop(0) if self.durees else 5e8, "total_duration": 3e9, "load_duration": 1e9}

    def releve(self):
        """Un relevé sur deux termine un intervalle : c'est là que la part des autres compte."""
        self.pair = not getattr(self, "pair", False)
        if not self.pair:
            part = self.autres.pop(0) if self.autres else 0.1
            self.temps = [self.temps[0] + 100, self.temps[1] + 60 + 100 * part, self.temps[2] + 60]
        return tuple(self.temps)

    def mesurer(self, modele="m:1", simulation=False, disponible=9e9):
        return mesures.mesurer(modele, self.fichier, simulation, "2026-12-28", appel=self.ollama,
                               disponible=disponible, releve=self.releve,
                               dormir=lambda _: None, afficher=lambda _: None)

    def test_reponses_exactes(self):
        epreuves = {e["id"]: e for e in mesures.EPREUVES}
        for ident, texte, attendu in (
                ("calcul", "8 euros", True), ("calcul", "50 - 42 = 8 €.", True), ("calcul", "48", False),
                ("calcul", "8,50 €", False), ("calcul", "18", False), ("facture", "15/04/2026, 148,90 €", True),
                ("facture", "15/04/2026\n148.90 Euros", True), ("facture", "03/03/2026, 148,90 €", False), ("resume", "x", None),
                ("accords", "Les photos que j’ai prises hier sont très belles.", True),
                ("accords", "Les photos que j'ai pris hier sont très belles.", False)):
            self.assertIs(mesures.reussie(epreuves[ident], texte), attendu, (ident, texte))

    def test_simulation_ne_lance_ni_n_ecrit_rien(self):
        self.assertEqual(self.mesurer(simulation=True), 0)
        self.assertEqual([c for c, _ in self.appels], ["/api/tags"])
        self.assertFalse(self.fichier.exists())

    def test_refus_sans_memoire_ou_sans_modele(self):
        for options in ({"disponible": 3e9}, {"modele": "inconnu"}):
            with self.assertRaises(SystemExit):
                self.mesurer(**options)
        self.assertNotIn("/api/generate", [c for c, _ in self.appels])

    def test_mesure_ecrite_une_seule_fois_puis_memoire_rendue(self):
        self.mesurer()
        self.mesurer()
        modele, = json.loads(self.fichier.read_text())["modeles"]
        self.assertEqual((modele["mots_par_seconde"], modele["memoire"]), (8.0, 2e9))
        self.assertEqual([e["reussie"] for e in modele["epreuves"]], [False, False, False, None, None])
        self.assertEqual([c for ch, c in self.appels if ch == "/api/generate"][-1], {"model": "m:1", "keep_alive": 0})

    def test_part_des_autres_sans_ollama(self):
        self.assertAlmostEqual(mesures.part_des_autres((0, 0, 0), (100, 70, 60)), 0.1)
        self.assertEqual(mesures.part_des_autres((0, 0, 0), (100, 60, 61)), 0, "les deux compteurs ne sont pas relevés au même instant")

    def test_passage_gache_refait(self):
        """Calme au départ, puis un autre programme travaille pendant le premier passage."""
        self.autres = [0.1, 0.6]
        self.mesurer()
        epreuves = [c for ch, c in self.appels if ch == "/api/generate" and "prompt" in c and c["prompt"] != "Bonjour"]
        self.assertEqual(len(epreuves), 4 * len(mesures.EPREUVES))
        self.assertEqual(json.loads(self.fichier.read_text())["modeles"][0]["occupation"], 0.1)

    def test_abandon_si_le_pc_reste_occupe(self):
        self.autres = [0.6] * 200
        with self.assertRaises(SystemExit):
            self.mesurer()
        self.assertFalse(self.fichier.exists())

    def test_passages_trop_differents_refuses(self):
        """Six réponses par passage, « Bonjour » compris : le deuxième passage est deux fois plus lent."""
        self.durees = [5e8] * 6 + [1e9] * 6
        with self.assertRaises(SystemExit):
            self.mesurer()
        self.assertFalse(self.fichier.exists())

    def test_bornes_et_erreur_dans_un_seul_passage(self):
        texte = lambda d: {"response": "a b c d", "eval_duration": d, "total_duration": d}
        note = lambda t: {"response": t, "eval_duration": 1e9, "total_duration": 1e9}
        resultat = mesures.bilan([mesures.EPREUVES[0], mesures.EPREUVES[3]],
                                 [[note("8"), texte(2e9)], [note("9"), texte(1.8e9)], [note("8"), texte(2e9)]])
        self.assertFalse(resultat["epreuves"][0]["reussie"])
        self.assertEqual((resultat["mots_par_seconde"], resultat["bornes"], resultat["stable"]), (2.0, [2.0, 2.2], True))


if __name__ == "__main__":
    unittest.main()
