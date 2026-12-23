"""Prix et caractéristiques des modèles, d'après models.dev (licence MIT)."""
import json

from .noms import normaliser

SOURCE = "https://models.dev/api.json"
# models.dev range les modèles de Z.ai sous l'ancien nom de la société.
ORIGINES = {"zai": "zhipuai"}


def sans_alias(modeles):
    """Retire les autres noms d'un même modèle (même origine, même prix que le nom officiel)."""
    officiels = {m["origine"]: m for m in modeles
                 if m["origine"] and normaliser(m["nom"]) == normaliser(m["origine"].partition("/")[2])}
    gardes = []
    for m in modeles:
        officiel = officiels.get(m["origine"], m)
        meme_prix = all(m[c] == officiel[c] for c in ("prix_entree", "prix_sortie"))
        if officiel is m or not meme_prix:
            gardes.append(m)
    return [{c: v for c, v in m.items() if c != "origine"} for m in gardes]


def lire(contenu, editeurs):
    catalogue = json.loads(contenu)
    modeles = []
    for editeur, nom_editeur in editeurs.items():
        for brut in catalogue.get(editeur, {}).get("models", {}).values():
            # Certains éditeurs hébergent aussi les modèles des autres : on les écarte.
            origine = brut.get("canonical_model_id", "").partition("/")[0]
            if origine and origine != ORIGINES.get(editeur, editeur):
                continue
            if brut["id"].endswith("-latest"):
                continue
            cout, limite = brut.get("cost") or {}, brut.get("limit") or {}
            modeles.append({
                "origine": brut.get("canonical_model_id"),
                "cle": f"{editeur}/{brut['id']}", "id": brut["id"], "nom": brut["name"],
                "editeur": nom_editeur, "sortie": brut.get("release_date"),
                "prix_entree": cout.get("input"), "prix_sortie": cout.get("output"),
                "contexte": limite.get("context"), "poids_ouverts": bool(brut.get("open_weights")),
                "raisonnement": bool(brut.get("reasoning")), "statut": brut.get("status"),
                "entrees": (brut.get("modalities") or {}).get("input", []),
                "sorties": (brut.get("modalities") or {}).get("output", []),
            })
    if not modeles:
        raise ValueError("models.dev : aucun modèle trouvé")
    return sorted(sans_alias(modeles), key=lambda m: m["cle"])


def collecter(editeurs, telecharger):
    return lire(telecharger(SOURCE), editeurs)
