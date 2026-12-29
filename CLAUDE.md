# hub-ia

Hub de connaissance sur l'IA : comparatifs, nouveautés et bibliothèque de ressources. Site statique, Python stdlib uniquement.

## Commandes
- `make test` : tests hors ligne (aucune requête réseau).
- `make simuler` : collecte complète sans rien écrire (`--dry-run`).
- `make collecter` : collecte et écriture dans `donnees/`. Code 1 si une source a échoué ; ses anciennes données sont conservées.
- `make videos` : importe la playlist YouTube avec `yt-dlp`, en lecture seule (`python3 -m hub_ia videos --dry-run` pour simuler). Baisse de plus de moitié refusée ; après un tri voulu : `python3 -m hub_ia videos --accepter-baisse`.
- `make site` : génère `docs/` à partir de `donnees/` et `assets/` (`python3 -m hub_ia site --dry-run` pour simuler).
- `make partage` : redessine les images des liens partagés dans `assets/partage/` (Chrome et ffmpeg), seulement si un robot, un titre ou une couleur change.
- `make faits` : podcast, faits des 7 derniers jours. `python3 -m hub_ia voix <episode.json> <sortie.json>` prépare le texte pour la voix (`--dry-run` pour simuler).
- `python3 -m hub_ia mesurer <modèle>` : mesure un modèle déjà installé dans Ollama (`--dry-run` : contrôle seulement). Refuse s'il reste trop peu de mémoire, refait un passage si d'autres programmes ont trop travaillé, n'écrit rien si les passages diffèrent trop. Lancer PC au calme. Résultat dans `donnees/mesures.json`, publié seulement avec l'accord d'Alexandre (absent de `DONNEES`).
- `make brouillon` : aperçu privé avec les épisodes de podcast non validés, dans `prive/apercu/`, sur http://127.0.0.1:8771/.
- `make apercu` : site en local sur http://127.0.0.1:8770/.

## Structure
- `config/sources.json` : classements, éditeurs et flux suivis. Ajouter une source ici, pas dans le code.
- `config/correspondances.json` : nom de modèle dans un classement → clé de `prix.json`, seulement quand le lien est certain.
- `config/bibliotheque.json` : rubriques, et rubrique de chaque vidéo. Une vidéo sans rubrique n'est pas publiée. `depart` : sélection « Par où commencer », dans l'ordre, validée par Alexandre (résumé obligatoire).
- `config/liens.json` : outils et liens validés par Alexandre. `config/resumes.json` : résumé de vidéo, points `[minute, texte]`, note « À savoir ». Jamais de transcription publiée.
- `config/pour-vous.json` : « Ce que ça change pour vous » (Nouveautés). Par annonce : `id` de `nouveautes.json`, `pour`, `phrase`, `lien` facultatif. Écrit avec nos mots après lecture de la source, validé par Alexandre ; disparaît avec l'annonce.
- `config/pratiques.json` : page « Bonnes pratiques » (`page_pratiques()`), au menu dès que ce fichier existe. Par conseil : `titre`, `pourquoi`, `faire`, `avant` et `apres` facultatifs (exemple à copier), `sources` (https, ou page du site), `verifie` (date de relecture de la source, « à revérifier » après 90 jours), `avis` si le conseil ne repose que sur une vidéo. Écrit avec nos mots, pour un public non technicien, seulement d'après une source réellement lue ; validé par Alexandre.
- `config/prononciation.json` : nom → écriture phonétique pour la voix. `donnees/tetes.json` : historique des premiers de classement.
- `prive/` (hors Git) : `reglages.json` (playlist), `videos-a-classer.json` (nouveautés à valider), `videos-masquees.json` (exclues, avec la raison).
- `src/hub_ia/` : `reseau` (HTTPS), `classements` (Arena, Epoch AI), `prix` (models.dev), `nouveautes` (frise), `videos` (playlist), `noms` (rapprochement), `podcast` (épisodes, flux RSS), `apercu` (serveur local), `partage` (images des liens partagés), `mesures` (modèles locaux, par Ollama), `graphiques` (calculs des graphiques), `site` (pages HTML et graphiques), `stockage` (écriture atomique), `cli`.
- `config/podcast.json` : adresse publique, titre et description du flux RSS. `episodes/` : épisodes validés, `AAAA-MM-JJ.json` et `.mp3`. Sans épisode, ni page Podcast ni flux.
- `systemd/` : ancienne collecte quotidienne sur le PC, remplacée par `collecte.yml`. Ne pas activer les deux : les données se contrediraient. Elle écrit seulement dans `donnees/` : ni commit, ni push, ni site.
- `.github/workflows/site.yml` : tests, contrôle que `docs/` est à jour, puis mise en ligne après approbation (`publier.yml`). `collecte.yml` (chaque jour à 4 h 17 UTC, souvent plus tard, et 13 h 17 en secours, sans effet si toutes les sources ont déjà réussi ce jour-là ; à la main, simulation par défaut) : collecte, commit et mise en ligne sans approbation, si seules les données ont changé (`DONNEES` dans `publication.py`). `git pull` avant de travailler : GitHub ajoute un commit de données par jour. Lancer `make site` avant chaque commit. `captures/` : images du README.
- `donnees/` et `docs/` : générés, à ne pas modifier à la main. Styles, script, icônes, images, police et licences : `assets/`.

## Règles
- Toujours simuler avant de collecter pour de vrai. Toute correction de lecture vient avec un test.
- Ne jamais deviner un prix : un nom non reconnu ou ambigu reste sans prix.
- Afficher la source et la date de chaque classement (CC-BY 4.0 : Arena, Epoch AI ; MIT : models.dev).
- Nouveautés : titre et lien seulement, jamais le texte des éditeurs.
- `nouveautes.xml` (`flux_nouveautes()`) : flux RSS des 30 derniers jours, ce que la page montre d'emblée. Ni versions mineures, ni annonces d'éditeurs, sauf celles de `config/pour-vous.json`. Une ligne venue de models.dev mène à son repère dans `nouveautes.html` (`ancre()`).
- « Sur un PC » (`page_pc()`, `mesures.py`) : affichée dès que `donnees/mesures.json` existe. Seulement des mesures faites ici, jamais d'estimation.
- Images : domaine public seulement, déclarées dans `IMAGES` (`site.py`) avec crédit et page d'origine. Icône ou logo : symbole de `assets/icones.svg`.
- Tout texte externe passe par `escape()`, tout lien par `lien()` (https obligatoire).
- Design : une seule couleur par page (`COULEURS`), pleine en haut puis par touches sur fond clair (`bande()`), robots (`robot()`) décoratifs, donc `aria-hidden`. Pas de script en ligne (CSP) : animation dans `hub.js`, rien ne bouge avec `prefers-reduced-motion`.
- `404.html` : affichée à n'importe quelle profondeur, donc liens depuis la racine (`page_introuvable()`), jamais relatifs. L'aperçu local la sert aussi.
- « Trouver mon IA » (accueil) : règles dans `conseiller()`, réponses toutes calculées en Python, `hub.js` montre seulement la bonne. Usages dans `USAGES_GUIDE`. Jamais de modèle en cours de retrait ni de prix deviné.
- Graphiques : éléments HTML placés en %, sans bibliothèque. Toute valeur montrée au survol existe aussi en texte (liste ou tableau).
- Vérifier une modification de page sur ordinateur et à 375 px de large, en clair et en sombre.

## Interdits
- Ne jamais copier un épisode de `prive/podcast/` vers `episodes/` sans accord d'Alexandre : c'est sa voix, et tout ce qui est dans `episodes/` part dans Git.
- Pas de collecte depuis OpenRouter (conditions d'utilisation) ni de publication des données d'Artificial Analysis (offre gratuite : usage interne).
- Fichiers `*_external.csv` d'Epoch AI : vérifier la licence d'origine avant usage.
- Rien de privé ni de professionnel hors de `prive/`. Ne jamais pousser ni publier sans accord.
- Jamais de secret dans un fichier. Ne pas lire les fichiers `.env*`.

## Suivi
- `About.md` (hors Git) : état, décisions et leur raison.
