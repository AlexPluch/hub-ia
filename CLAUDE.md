# hub-ia

Hub de connaissance sur l'IA : comparatifs, nouveautés et bibliothèque de ressources. Site statique, Python stdlib uniquement.

## Commandes
- `make test` : tests hors ligne (aucune requête réseau).
- `make simuler` : collecte complète sans rien écrire (`--dry-run`).
- `make collecter` : collecte et écriture dans `donnees/`. Code 1 si une source a échoué ; ses anciennes données sont conservées.

## Structure
- `config/sources.json` : classements, éditeurs et flux suivis. Ajouter une source ici, pas dans le code.
- `config/correspondances.json` : nom de modèle dans un classement → clé de `prix.json`, seulement quand le lien est certain.
- `src/hub_ia/` : `reseau` (HTTPS), `classements` (Arena, Epoch AI), `prix` (models.dev), `nouveautes` (frise), `noms` (rapprochement), `stockage` (écriture atomique), `cli`.
- `donnees/` : JSON générés, à ne pas modifier à la main.

## Règles
- Toujours simuler avant de collecter pour de vrai. Toute correction de lecture vient avec un test.
- Ne jamais deviner un prix : un nom non reconnu ou ambigu reste sans prix.
- Afficher la source et la date de chaque classement (CC-BY 4.0 : Arena, Epoch AI ; MIT : models.dev).
- Nouveautés : titre et lien seulement, jamais le texte des éditeurs.

## Interdits
- Pas de collecte depuis OpenRouter (conditions d'utilisation) ni de publication des données d'Artificial Analysis (offre gratuite : usage interne).
- Fichiers `*_external.csv` d'Epoch AI : vérifier la licence d'origine avant usage.
- Rien de privé ni de Digitiz hors de `prive/`. Ne jamais pousser ni publier sans accord.
- Jamais de secret dans un fichier. Ne pas lire les fichiers `.env*`.

## Suivi
- `About.md` (hors Git) : état, décisions et leur raison.
