.PHONY: test simuler collecter
export PYTHONPATH := src

test:        ## Tests hors ligne
	python3 -m unittest discover -s tests

simuler:     ## Collecte sans rien écrire
	python3 -m hub_ia collecter --dry-run

collecter:   ## Collecte et écriture dans donnees/
	python3 -m hub_ia collecter
