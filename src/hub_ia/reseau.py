"""Téléchargement HTTPS avec délai, nouvelles tentatives et taille maximale."""
import time
import urllib.error
import urllib.request
import zlib

AGENT = "hub-ia/0.1"
TAILLE_MAX = 30 * 1024 * 1024


class ErreurReseau(Exception):
    pass


def decompresser(contenu, url):
    """Certains serveurs répondent en gzip sans qu'on le demande. Taille limitée là aussi."""
    if not contenu.startswith(b"\x1f\x8b"):
        return contenu
    decodeur = zlib.decompressobj(wbits=31)
    try:
        clair = decodeur.decompress(contenu, TAILLE_MAX)
    except zlib.error as erreur:
        raise ErreurReseau(f"gzip illisible : {url}") from erreur
    if decodeur.unconsumed_tail or not decodeur.eof:
        raise ErreurReseau(f"gzip incomplet ou trop volumineux : {url}")
    return clair


def telecharger(url, essais=3, delai=30, pause=2):
    if not url.startswith("https://"):
        raise ErreurReseau(f"adresse refusée (https obligatoire) : {url}")
    requete = urllib.request.Request(url, headers={"User-Agent": AGENT})
    for essai in range(1, essais + 1):
        try:
            with urllib.request.urlopen(requete, timeout=delai) as reponse:
                contenu = reponse.read(TAILLE_MAX + 1)
            if len(contenu) > TAILLE_MAX:
                raise ErreurReseau(f"réponse trop volumineuse : {url}")
            return decompresser(contenu, url)
        except (OSError, urllib.error.URLError) as erreur:
            # Une erreur 4xx (hors 429) ne se corrige pas en réessayant.
            code = getattr(erreur, "code", None)
            definitive = code is not None and 400 <= code < 500 and code != 429
            if definitive or essai == essais:
                raise ErreurReseau(f"{url} : {erreur}") from erreur
            time.sleep(pause * essai)
