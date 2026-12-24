.PHONY: test simuler collecter videos site apercu brouillon faits
export PYTHONPATH := src

test:        ## Tests hors ligne
	python3 -m unittest discover -s tests

simuler:     ## Collecte sans rien écrire
	python3 -m hub_ia collecter --dry-run

collecter:   ## Collecte et écriture dans donnees/
	python3 -m hub_ia collecter

videos:      ## Importe la playlist YouTube (lecture seule)
	python3 -m hub_ia videos

site:        ## Génère les pages dans docs/
	python3 -m hub_ia site

faits:       ## Podcast : faits des 7 derniers jours
	python3 -m hub_ia faits

apercu:      ## Site en local : http://127.0.0.1:8770/
	python3 -m hub_ia apercu

brouillon:   ## Aperçu privé, podcast non validé compris : http://127.0.0.1:8771/
	python3 -m hub_ia site --brouillons
	python3 -m hub_ia apercu --brouillons
