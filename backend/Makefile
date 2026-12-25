SHELL := /bin/sh
.DEFAULT_GOAL := help

PYTHON ?= python3
UV ?= uv
POETRY ?= poetry
APP_ENV ?= development
export APP_ENV
HOST ?= 127.0.0.1
PORT ?= 5000
GUNICORN_WORKERS ?= 2

ifeq ($(APP_ENV),production)
FLASK_DEBUG := 0
else ifeq ($(APP_ENV),testing)
FLASK_DEBUG := 0
else
FLASK_DEBUG := 1
endif

HAS_UV := $(shell command -v $(UV) >/dev/null 2>&1 && echo 1 || echo 0)
ifeq ($(HAS_UV),1)
UV_RUN = $(UV) run --extra dev
UV_CMD = $(UV) run --extra dev
UV_PROD = $(UV) run --extra production
else
UV_RUN = $(PYTHON) -m
UV_CMD = $(PYTHON) -m
UV_PROD = $(PYTHON) -m
endif
POETRY_RUN = APP_ENV=$(APP_ENV) $(POETRY) run

.PHONY: help check-tools env env-dev env-test env-prod install install-uv install-poetry \
        lock-uv lock-poetry setup setup-uv setup-poetry db-init db-revision db-upgrade \
        db-bootstrap-poetry db-downgrade seed create-admin run run-dev run-test run-prod test test-cov lint format \
        security audit check verify routes shell frontend-install frontend-dev frontend-build clean

help: ## Affiche les commandes disponibles
	@grep -E '^[a-zA-Z0-9_.-]+:.*##' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "%-20s %s\n", $$1, $$2}'

check-tools: ## Vérifie les outils de base
	@command -v $(PYTHON) >/dev/null 2>&1 || { echo "Python 3.11+ est requis"; exit 1; }
	@$(PYTHON) -c 'import sys; assert sys.version_info >= (3,11), "Python 3.11+ requis"'
	@command -v make >/dev/null 2>&1 || { echo "GNU Make est requis"; exit 1; }

# Les environnements locaux ne sont jamais écrasés.
env: ## Crée les trois fichiers .env manquants avec des secrets générés
	$(PYTHON) scripts/init_env.py

env-dev: ## Crée uniquement .env.development
	$(PYTHON) scripts/init_env.py development

env-test: ## Crée uniquement .env.testing
	$(PYTHON) scripts/init_env.py testing

env-prod: ## Crée .env.production (à vérifier avant déploiement)
	$(PYTHON) scripts/init_env.py production

install: install-uv ## Installation recommandée avec uv

install-uv: check-tools ## Installe les dépendances de développement avec uv (pip si uv est absent)
	@if [ "$(HAS_UV)" = "1" ]; then \
		$(UV) sync --extra dev; \
	else \
		echo "uv indisponible : installation avec pip"; \
		$(PYTHON) -m pip install -r requirements.txt 'pytest>=8,<10' 'pytest-cov>=5,<8'; \
	fi

install-prod: ## Installe les dépendances de production (uv)
	@if [ "$(HAS_UV)" = "1" ]; then $(UV) sync --extra production; \
	else $(PYTHON) -m pip install -r requirements.txt; fi

install-poetry: check-tools ## Alternative : installe les dépendances avec Poetry
	@command -v $(POETRY) >/dev/null 2>&1 || { echo "Installe Poetry : https://python-poetry.org/docs/"; exit 1; }
	$(POETRY) install --with dev

lock-uv: ## Génère/met à jour uv.lock
	$(UV) lock

lock-poetry: ## Génère/met à jour poetry.lock
	$(POETRY) lock

setup: setup-uv ## Prépare l'environnement complet avec uv

setup-uv: install-uv env-dev ## Installe, configure le développement et prépare la base
	$(MAKE) APP_ENV=development db-bootstrap

setup-poetry: install-poetry env-dev ## Même préparation avec Poetry
	$(MAKE) APP_ENV=development db-bootstrap-poetry

# db init est exécuté une seule fois. db migrate crée une révision à la demande.
db-init: ## Initialise Alembic si le dossier migrations n'existe pas
	@if [ -d migrations ]; then echo "migrations/ existe déjà : rien à initialiser"; \
	else $(UV_RUN) flask --app run.py db init; fi

db-bootstrap: ## Initialise Alembic si nécessaire, crée le schéma initial puis applique les migrations
	@if [ ! -d migrations ]; then $(UV_RUN) flask --app run.py db init; fi
	@if [ -z "`find migrations/versions -maxdepth 1 -name '*.py' -print -quit 2>/dev/null`" ]; then $(UV_RUN) flask --app run.py db migrate -m "initial schema"; fi
	$(UV_RUN) flask --app run.py db upgrade

db-bootstrap-poetry: ## Même initialisation avec Poetry
	@if [ ! -d migrations ]; then $(POETRY_RUN) flask --app run.py db init; fi
	@if [ -z "`find migrations/versions -maxdepth 1 -name '*.py' -print -quit 2>/dev/null`" ]; then $(POETRY_RUN) flask --app run.py db migrate -m "initial schema"; fi
	$(POETRY_RUN) flask --app run.py db upgrade

db-revision: ## Génère une révision Alembic (MESSAGE requis)
	@test -n "$(MESSAGE)" || { echo 'Usage: make db-revision MESSAGE="description"'; exit 2; }
	$(UV_RUN) flask --app run.py db migrate -m "$(MESSAGE)"

db-upgrade: ## Applique les migrations existantes
	$(UV_RUN) flask --app run.py db upgrade

db-upgrade-poetry: ## Applique les migrations avec Poetry
	$(POETRY_RUN) flask --app run.py db upgrade

db-downgrade: ## Annule la dernière migration (DESTRUCTIF selon la migration)
	$(UV_RUN) flask --app run.py db downgrade

seed: ## Synchronise le catalogue depuis les API publiques gratuites (SEED_FORCE=1 pour forcer)
	$(UV_RUN) flask --app run.py seed$(if $(filter 1,$(SEED_FORCE)), --force,)

create-admin: ## Crée/promouvoit un administrateur de façon interactive
	$(UV_RUN) flask --app run.py create-admin

run: run-dev ## Alias du serveur de développement

run-dev: env-dev ## Lance Flask en développement
	APP_ENV=development $(UV_RUN) flask --app run.py run --host $(HOST) --port $(PORT) --debug

run-test: ## Lance le serveur avec la configuration testing (usage local seulement)
	APP_ENV=testing $(UV_RUN) flask --app run.py run --host 127.0.0.1 --port 5001

run-prod: install-prod ## Installe les extras production et lance Gunicorn
	@test -f .env.production || { echo "Exécute make env-prod puis vérifie .env.production"; exit 1; }
	APP_ENV=production $(UV_PROD) gunicorn --workers $(GUNICORN_WORKERS) --bind 0.0.0.0:$(PORT) --access-logfile - --error-logfile - run:app

test: ## Lance les tests en configuration isolée
	APP_ENV=testing $(UV_RUN) pytest -q

test-cov: ## Lance les tests avec couverture
	APP_ENV=testing $(UV_RUN) pytest --cov=app --cov-report=term-missing

lint: ## Vérifie la syntaxe Python et Ruff
	$(PYTHON) -m compileall -q app run.py scripts
	@if command -v ruff >/dev/null 2>&1; then $(UV_CMD) ruff check app tests run.py scripts; else echo "ruff indisponible : vérification syntaxique uniquement"; fi

format: ## Formate le code Python
	$(UV_CMD) ruff format app tests run.py scripts

security: ## Analyse statique Bandit
	$(UV_CMD) bandit -q -r app

audit: ## Vérifie les dépendances connues vulnérables
	$(UV_CMD) pip-audit

check: lint test ## Vérifications rapides (lint + tests)

verify: check security ## Vérification complète locale

routes: ## Affiche les routes Flask
	$(UV_RUN) flask --app run.py routes

shell: ## Ouvre le shell Flask
	$(UV_RUN) flask --app run.py shell

frontend-install: ## Installe les dépendances Next.js
	cd ../frontend && npm install

frontend-dev: ## Lance Next.js
	cd ../frontend && npm run dev

frontend-build: ## Compile Next.js pour la production
	cd ../frontend && npm run build

clean: ## Supprime caches et artefacts locaux (pas les bases de données)
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	find . -type f \( -name '*.pyc' -o -name '.coverage' \) -delete
	@echo "Caches supprimés. Les bases de données et migrations sont conservées."
