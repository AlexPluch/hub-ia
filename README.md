# Hub IA

Quel modèle d'IA pour quel usage, à quel prix, et qu'est-ce qui vient de sortir ? Ce site statique en français réunit 14 classements, les prix, les nouveautés, une bibliothèque de vidéos, un podcast hebdomadaire, des bonnes pratiques sourcées et des modèles locaux mesurés sur un portable ordinaire.

**Site : https://alexpluch.github.io/hub-ia/**

![Page d'accueil : « Quelle IA pour quoi faire ? » et sept robots aux logos des éditeurs](captures/accueil.webp)

| Podcast | Comparatifs, en sombre |
|---|---|
| ![Page Podcast avec un robot au casque](captures/podcast.webp) | ![Classement avec marges d'erreur et prix](captures/comparatifs-sombre.webp) |

## Architecture

```mermaid
flowchart LR
  subgraph sources ["Sources publiques"]
    A["Arena<br>Epoch AI"]
    B["models.dev"]
    C["Flux des éditeurs"]
    D["Playlist YouTube"]
  end
  subgraph poste ["Mon ordinateur"]
    E["make collecter<br>make videos"] --> F[("donnees/ (JSON)")]
    F --> G["make site"] --> H["docs/"]
    V["Podcast<br>voix de synthèse locale"] --> G
  end
  subgraph gh ["GitHub"]
    I["Tests et<br>docs/ à jour ?"] --> J{"Approbation<br>manuelle"} --> K["GitHub Pages"]
  end
  A & B & C & D --> E
  H -- "git push" --> I
```

Il n'y a ni serveur, ni base de données, ni clé d'API. Les données sont des fichiers JSON versionnés : `git log donnees/` montre ce qui a changé d'une collecte à l'autre.

## Choix techniques

| Choix | Raison |
|---|---|
| Python, bibliothèque standard seulement | Rien à installer pour collecter et générer, pas de dépendance à mettre à jour. Seul l'import de la playlist utilise `yt-dlp`. |
| Sources indépendantes | Une source en panne garde ses anciennes données, et l'accueil le signale. |
| Garde-fou sur le volume | Une source qui perd d'un coup plus de la moitié de ses données est refusée. |
| Écriture atomique | Un fichier est remplacé d'un bloc : jamais de JSON à moitié écrit. |
| `--dry-run` sur les commandes qui écrivent | Voir le résultat avant de l'appliquer. |
| Mesures locales surveillées | `python3 -m hub_ia mesurer` refait un passage si d'autres programmes ont trop occupé le processeur, et jette un résultat trop variable. |
| Prix inconnu plutôt que deviné | Un nom de modèle ambigu reste sans prix. |
| Graphiques en HTML et CSS, calculés à la génération | Pas de bibliothèque à charger, texte lisible sur téléphone, contenu présent sans JavaScript. |
| CSP stricte, aucun appel à un tiers | Images, icônes et police sont servies par le site. Pas de cookie ni de mesure d'audience. |

## Intégration et déploiement continus

Le workflow [`site.yml`](.github/workflows/site.yml) s'exécute à chaque push :

1. **Contrôle :** tests hors ligne, puis régénération du site. Le job échoue si `docs/` ne correspond pas aux données et au code.
2. **Accord :** la publication attend une approbation manuelle. Un nouvel envoi remplace la demande en attente.
3. **Mise en ligne :** [`publier.yml`](.github/workflows/publier.yml) refait les pages avec les données les plus récentes, les contrôle, puis les publie. Il refuse si autre chose que les données a changé depuis l'accord.

Le workflow [`collecte.yml`](.github/workflows/collecte.yml), lancé chaque matin, met à jour les classements, les prix et les nouveautés. Un second passage, l'après-midi, sert de secours : il s'arrête aussitôt si toutes les sources ont déjà réussi dans la journée. Il publie sans approbation, mais seulement si rien d'autre n'a changé depuis la version en ligne (règle testée dans `tests/test_publication.py`). Une source en panne ou suspecte garde ses anciennes données, et le workflow est marqué en échec.

Les actions sont épinglées par empreinte et chaque job reçoit seulement les droits nécessaires.

## Essayer en local

Il faut Python 3.12 ou plus récent, et `make`.

```bash
make test       # tests, sans réseau
make simuler    # collecte complète sans rien écrire
make site       # génère docs/
make apercu     # http://127.0.0.1:8770/
```

## Organisation

| Dossier | Contenu |
|---|---|
| `src/hub_ia/` | Collecte, rapprochement des noms, génération des pages et du flux RSS |
| `config/` | Sources suivies, rubriques, liens et résumés |
| `donnees/` | Résultat des collectes |
| `episodes/` | Épisodes du podcast validés : texte et MP3 |
| `docs/` | Site généré, à ne pas modifier à la main |

## Usage de l'IA

Le code et les textes sont écrits avec l'aide de Claude Code. Le podcast utilise une voix de synthèse clonée à partir de la mienne, avec [Chatterbox](https://github.com/resemble-ai/chatterbox) en local, et l'annonce au début de l'épisode.

## Sources et licences

- Code : [licence MIT](LICENSE). Elle ne couvre ni les épisodes du podcast ni la voix (`episodes/`, `docs/podcast/`), dont tous les droits sont réservés, ni les éléments de tiers ci-dessous.
- Classements : [Arena](https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset) et [Epoch AI](https://epoch.ai/benchmarks), sous licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.fr), sélectionnés et mis en forme.
- Prix et caractéristiques : [models.dev](https://models.dev), sous licence MIT.
- Icônes [Lucide](https://lucide.dev) (ISC), logos [Lobe Icons](https://github.com/lobehub/lobe-icons) (MIT), police [Schibsted Grotesk](https://github.com/schibsted/schibsted-grotesk) (OFL) : textes dans `assets/licences/`. Les logos restent des marques de leurs propriétaires.
- Gravures du domaine public, créditées en bas de chaque page.
