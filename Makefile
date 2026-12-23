.PHONY: test simuler collecter site apercu
export PYTHONPATH := src

test:        ## Tests hors ligne
	python3 -m unittest discover -s tests

simuler:     ## Collecte sans rien écrire
	python3 -m hub_ia collecter --dry-run

collecter:   ## Collecte et écriture dans donnees/
	python3 -m hub_ia collecter

site:        ## Génère les pages dans docs/
	python3 -m hub_ia site

apercu:      ## Site en local : http://127.0.0.1:8770/
	python3 -m http.server 8770 --bind 127.0.0.1 --directory docs
