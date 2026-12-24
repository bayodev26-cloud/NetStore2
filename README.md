# NetStore

NetStore est une boutique en ligne composée de deux applications séparées :

- `frontend/` : Next.js, React, TypeScript et Tailwind CSS.
- `backend/` : API REST Flask + SQLAlchemy.

Le backend est le centre de confiance : il valide les comptes, produits, stocks, commandes et montants. Le navigateur ne décide jamais du prix final.

## Démarrage rapide (Linux / Termux)

Prérequis : Python 3.11+, `make`, `uv` et Node.js/npm si vous lancez le frontend. Sur Termux : `pkg update && pkg install python make`, puis `python -m pip install uv`. Poetry est facultatif : installez-le séparément si vous préférez ce gestionnaire.

Depuis la racine du projet :

```bash
make setup       # installe le backend avec uv, crée .env.development et initialise la DB
make seed        # facultatif : ajoute les produits de démonstration
make dev         # démarre l'API Flask sur http://127.0.0.1:5000
```

Dans un second terminal :

```bash
make frontend   # démarre Next.js sur http://localhost:3000
```

Pour l'administrateur, lancer `make -C backend create-admin` et suivre les invites. Le compte administrateur n'est jamais créé depuis l'inscription publique.

## Makefile

Le Makefile racine délègue les opérations Python au `backend/Makefile`. Pour voir toutes les commandes :

```bash
make help
make -C backend help
```

Commandes principales :

| Commande | Action |
|---|---|
| `make setup` | Installation uv + environnement dev + migration initiale |
| `make dev` | Lance Flask en développement |
| `make frontend` | Lance Next.js |
| `make test` | Tests sous configuration testing |
| `make check` | Ruff + tests |
| `make verify` | Ruff + tests + Bandit |
| `make -C backend test-cov` | Tests avec couverture |
| `make -C backend seed` | Données de démonstration |
| `make -C backend create-admin` | Création interactive d'un administrateur |
| `make -C backend run-prod` | Installation des extras prod et lancement Gunicorn |

uv est le gestionnaire recommandé. Poetry est une alternative : `make setup-poetry`. Ne mélangez pas les environnements virtuels uv et Poetry. Le fichier `pyproject.toml` est la source des dépendances ; les fichiers lock doivent être générés et commités avec le gestionnaire choisi (`make -C backend lock-uv` ou `lock-poetry`).

## Environnements isolés

Le backend reconnaît `APP_ENV=development`, `APP_ENV=testing` et `APP_ENV=production`.

| Environnement | Configuration | Base par défaut | Particularités |
|---|---|---|---|
| Développement | `.env.development` | SQLite locale | Debug activé, CORS local, rate limit mémoire |
| Tests | `.env.testing` ou valeurs intégrées | SQLite mémoire | `TESTING=True`, données isolées, rate limit mémoire |
| Production | `.env.production` | PostgreSQL recommandé | Debug désactivé, cookies sécurisés, Redis requis pour le rate limit |

Créer les fichiers locaux sans écraser ceux qui existent :

```bash
make -C backend env       # crée les fichiers manquants pour les 3 environnements
make -C backend env-dev   # développement uniquement
make -C backend env-test  # testing uniquement
make -C backend env-prod  # production uniquement
```

Les secrets des fichiers locaux sont générés automatiquement. Ils ne sont pas versionnés. Pour la production, vérifier obligatoirement les domaines CORS, l'URL PostgreSQL, Redis, les secrets et le TLS du reverse proxy avant le lancement. `make -C backend run-prod` installe les extras Gunicorn/PostgreSQL/Redis et démarre Gunicorn ; il ne remplace pas le déploiement d'une infrastructure sécurisée.

### Migrations

`make setup` initialise Alembic, crée une migration initiale si aucune n'existe, puis l'applique. Ensuite, lorsqu'un modèle SQLAlchemy change :

```bash
make -C backend db-revision MESSAGE="add product brand"
make -C backend db-upgrade
```

Ne supprimez pas `migrations/` une fois que la base contient des données. Les migrations sont versionnées et doivent être commitées.

### Tests

```bash
make test
make -C backend test-cov
make check
make verify
```

Les tests utilisent `APP_ENV=testing` et ne doivent jamais se connecter à la base de production. `verify` exécute Ruff, pytest et Bandit. `audit` vérifie les dépendances avec pip-audit (accès au registre requis).

## Frontend

```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

Le frontend utilise `NEXT_PUBLIC_API_URL=http://127.0.0.1:5000/api/v1` par défaut. Pour un autre appareil du réseau local, utiliser l'adresse IP de l'hôte Flask et ajouter cette origine à `FRONTEND_ORIGINS`.

## Paiements et emails

Les paiements externes et l'envoi d'e-mails restent désactivés à ce stade. L'adaptateur `manual` n'encaisse rien. Les intégrations seront ajoutées après validation du socle métier.
