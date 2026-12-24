# NetStore Backend API

Le backend expose l'API REST Flask. Le `Makefile` automatise installation, configuration, migrations, tests et démarrage.

## Démarrage recommandé

Depuis la racine du dépôt :

```bash
make setup
make seed       # facultatif
make dev
```

Ou directement depuis `backend/` :

```bash
make setup
make run-dev
```

## Gestionnaires de dépendances

- Recommandé : `uv sync --extra dev` (ou `make install-uv`).
- Alternative : `poetry install --with dev` (ou `make install-poetry`).
- Production : `make install-prod` ajoute Gunicorn, psycopg et Redis.

Ne lancez pas uv et Poetry dans le même environnement virtuel. Les dépendances principales et les extras sont déclarés dans `pyproject.toml`.

## Environnements

`APP_ENV` choisit la configuration chargée :

- `development` : `.env.development`, SQLite, debug local.
- `testing` : `.env.testing` si présent, sinon valeurs sûres intégrées, SQLite mémoire.
- `production` : `.env.production`, debug désactivé, secrets longs, PostgreSQL et Redis recommandés.

`make env` crée les trois fichiers locaux manquants sans écraser les existants. Ne commitez jamais les fichiers `.env.*` réels.

Exemples explicites :

```bash
APP_ENV=testing uv run pytest -q
APP_ENV=development uv run flask --app run.py routes
APP_ENV=production uv run gunicorn --workers 2 --bind 0.0.0.0:5000 run:app
```

## Migrations

`make setup` lance `db init` uniquement si `migrations/` n'existe pas, génère la migration initiale si aucune révision n'existe, puis applique `db upgrade`. Pour les changements ultérieurs de modèles :

```bash
make db-revision MESSAGE="description"
make db-upgrade
```

Une migration générée doit être relue avant d'être appliquée en production.

## Vérifications

```bash
make test
make test-cov
make lint
make security
make audit
make verify
```

Les tests tournent sous `APP_ENV=testing` et utilisent leurs propres bases temporaires. `audit` nécessite un accès au registre de paquets.
