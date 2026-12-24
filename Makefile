SHELL := /bin/sh
.DEFAULT_GOAL := help
BACKEND_DIR := backend

.PHONY: help setup setup-poetry install install-poetry dev backend frontend test check verify prod env clean

help: ## Affiche les commandes globales
	@grep -E '^[a-zA-Z0-9_.-]+:.*##' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "%-16s %s\n", $$1, $$2}'

setup: ## Installe le backend et crée la configuration de développement
	$(MAKE) -C $(BACKEND_DIR) setup

install: ## Installation recommandée avec uv
	$(MAKE) -C $(BACKEND_DIR) install-uv

setup-poetry: ## Prépare le backend avec Poetry au lieu de uv
	$(MAKE) -C $(BACKEND_DIR) setup-poetry

install-poetry: ## Installe les dépendances avec Poetry
	$(MAKE) -C $(BACKEND_DIR) install-poetry

env: ## Crée les fichiers de configuration locaux manquants
	$(MAKE) -C $(BACKEND_DIR) env

dev: ## Démarre le backend (dans ce terminal)
	$(MAKE) -C $(BACKEND_DIR) run-dev

backend: ## Alias de démarrage backend
	$(MAKE) dev

frontend: ## Démarre le frontend Next.js
	$(MAKE) -C $(BACKEND_DIR) frontend-dev

test: ## Lance les tests backend
	$(MAKE) -C $(BACKEND_DIR) test

check: ## Lance lint + tests
	$(MAKE) -C $(BACKEND_DIR) check

verify: ## Lance les vérifications étendues
	$(MAKE) -C $(BACKEND_DIR) verify

prod: ## Démarre Gunicorn en production (configuration requise)
	$(MAKE) -C $(BACKEND_DIR) run-prod

clean: ## Nettoie les caches backend
	$(MAKE) -C $(BACKEND_DIR) clean
