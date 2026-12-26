"""Serveur d'aperçu local. Comme http.server, plus les requêtes partielles (Range) :
sans elles, le navigateur ne peut pas avancer dans un fichier audio. GitHub Pages les gère déjà.
Comme lui aussi, une adresse inconnue affiche 404.html, dont les liens partent de /hub-ia/."""
import io
import re
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def plage(entete, taille):
    """« bytes=100- » → (100, dernier octet). None si l'en-tête est absent, inutilisable ou hors du fichier."""
    trouve = re.fullmatch(r"bytes=(\d+)-(\d*)", entete or "")
    if not trouve:
        return None
    debut, fin = int(trouve[1]), min(int(trouve[2] or taille - 1), taille - 1)
    return (debut, fin) if debut <= fin else None


class Serveur(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        return super().translate_path(path.removeprefix("/hub-ia"))

    def send_error(self, code, message=None, explain=None):
        page = Path(self.directory) / "404.html"
        if code != 404 or not page.is_file():
            return super().send_error(code, message, explain)
        octets = page.read_bytes()
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(octets)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(octets)

    def send_head(self):
        fichier = Path(self.translate_path(self.path))
        morceau = plage(self.headers.get("Range"), fichier.stat().st_size) if fichier.is_file() else None
        if not morceau:
            return super().send_head()
        debut, fin = morceau
        with fichier.open("rb") as f:
            f.seek(debut)
            octets = f.read(fin - debut + 1)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(fichier)))
        self.send_header("Content-Range", f"bytes {debut}-{fin}/{fichier.stat().st_size}")
        self.send_header("Content-Length", str(len(octets)))
        self.end_headers()
        return io.BytesIO(octets)

    def end_headers(self):
        self.send_header("Accept-Ranges", "bytes")
        super().end_headers()


def servir(dossier, port):
    print(f"http://127.0.0.1:{port}/  ({dossier})", flush=True)
    ThreadingHTTPServer(("127.0.0.1", port), partial(Serveur, directory=str(dossier))).serve_forever()
