"""Tests de la règle « données seulement », dans un vrai dépôt Git temporaire."""
import subprocess
import tempfile
import unittest
from pathlib import Path

from hub_ia import publication


class Publication(unittest.TestCase):
    def setUp(self):
        dossier = tempfile.TemporaryDirectory()
        self.addCleanup(dossier.cleanup)
        self.racine = Path(dossier.name)
        self.git("init", "-q")
        self.depart = self.enregistrer({"donnees/prix.json": "1", "docs/index.html": "1", "src/a.py": "1"})

    def git(self, *arguments):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t.test", "-c", "commit.gpgsign=false", *arguments],
                              cwd=self.racine, check=True, capture_output=True, text=True).stdout.strip()

    def enregistrer(self, fichiers):
        for nom, texte in fichiers.items():
            (self.racine / nom).parent.mkdir(parents=True, exist_ok=True)
            (self.racine / nom).write_text(texte)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")
        return self.git("rev-parse", "HEAD")

    def attente(self, reference=None):
        return publication.a_approuver(publication.changements(self.racine, reference or self.depart))

    def test_donnees_et_pages_passent(self):
        self.enregistrer({"donnees/prix.json": "2", "donnees/etat.json": "2", "docs/index.html": "2"})
        self.assertEqual(self.attente(), [])

    def test_tout_le_reste_attend(self):
        self.enregistrer({"donnees/prix.json": "2", "donnees/videos.json": "2", "src/a.py": "2", "config/résumés.json": "2",
                          "episodes/x.mp3": "2", ".github/workflows/x.yml": "2", "donnees/autre.json": "2"})
        self.assertEqual(self.attente(), [".github/workflows/x.yml", "config/résumés.json", "donnees/autre.json",
                                          "donnees/videos.json", "episodes/x.mp3", "src/a.py"])

    def test_code_non_approuve_puis_donnees(self):
        """Le piège : un design poussé sans accord ne doit pas partir avec les données du matin."""
        self.enregistrer({"src/a.py": "nouveau design"})
        self.enregistrer({"donnees/prix.json": "2"})
        self.assertEqual(self.attente(), ["src/a.py"])

    def test_fichier_deplace_ou_supprime(self):
        self.git("mv", "src/a.py", "docs/a.py")
        self.git("commit", "-q", "-m", "x")
        self.assertEqual(self.attente(), ["src/a.py"])

    def test_reference_inconnue_refusee(self):
        for reference in ("0" * 40, "", "--output=x"):
            with self.assertRaises(subprocess.CalledProcessError):
                self.attente(reference) if reference else publication.changements(self.racine, "")

    def test_deja_collecte(self):
        """Le passage de secours ne s'arrête que si toutes les sources ont réussi le jour même."""
        ok, hier = ({"dernier_succes": f"2026-12-{j}T11:12:06+00:00", "erreur": None} for j in (28, 27))
        panne = {**ok, "erreur": "502"}
        jamais = {"dernier_succes": None, "erreur": None}
        self.assertTrue(publication.deja_collecte({"a": ok, "b": ok}, "2026-12-28"))
        for etat in ({}, {"a": ok, "b": hier}, {"a": ok, "b": panne}, {"a": ok, "b": jamais}):
            self.assertFalse(publication.deja_collecte(etat, "2026-12-28"), etat)


if __name__ == "__main__":
    unittest.main()
