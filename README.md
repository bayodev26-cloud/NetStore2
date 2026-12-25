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

## Authentification

Le frontend gère une session JWT (`/connexion`, `/inscription`, `/compte`) via `AuthProvider` (`frontend/src/components/auth-provider.tsx`), persistée dans `localStorage` et validée au chargement par `GET /api/v1/auth/me`. Le jeton est ajouté automatiquement à tous les appels API.

**Un seul compte par personne, informations saisies une seule fois :**
- À l'inscription (`/inscription`), le client renseigne nom, e-mail, mot de passe, pays, téléphone, adresse et ville. Un compte déjà connecté ne peut pas créer un second compte (`409`), et un e-mail existant est refusé (`409`).
- Sur `/commande`, **aucun formulaire client** : la commande utilise automatiquement le profil enregistré (`POST /api/v1/orders` est authentifié et ignore toute donnée client envoyée par le navigateur). Le client peut corriger son profil à tout moment dans `/compte` (`PATCH /api/v1/auth/me`).
- Un compte **administrateur** ne peut ni voir le formulaire de commande ni passer commande (`403 ADMIN_CANNOT_ORDER`) ; il ne s'authentifie qu'une fois pour accéder à `/admin`.

Le bouton **« Admin »** de l'en-tête et la page `/admin` ne sont affichés que si `user.role === "admin"` ; un compte client redirigé vers `/admin` voit un message d'accès refusé, et l'API vérifie aussi le rôle (`@admin_required`).

## Paiements et emails

Les paiements externes (PayPal, etc.) et l'envoi d'e-mails restent désactivés à ce stade. L'adaptateur `manual` n'encaisse rien : la commande est créée en `pending_payment` puis validée manuellement par un administrateur.

### Guide du propriétaire (références de commande)

1. Le client reçoit une référence `NS-…` sur la page de confirmation et l'envoie par WhatsApp avec le montant, son nom et sa ville.
2. Se connecter via `/connexion` avec le compte administrateur créé via `make admin` (`admin@example.com` / `AdminNetstore2026!` en local), puis ouvrir **`/admin`** (le bouton « Admin » apparaît alors dans l'en-tête uniquement pour ce compte).
3. Rechercher la référence `NS-…` : la fiche affiche le client (téléphone, adresse, pays), les articles, les quantités et le total.
4. Après réception du paiement sur WhatsApp, cliquer sur **« ✓ Paiement reçu (WhatsApp) »**, puis **« Confirmer la commande »**, **« Passer en préparation »**, **« Marquer expédiée »**, **« Marquer livrée »**. Si le paiement n'arrive pas, utiliser **« Annuler la commande »** (le stock est automatiquement restitué).
5. L'API équivalente est `GET /api/v1/admin/orders/<référence>` puis `PATCH /api/v1/admin/orders/<référence>` avec `{"payment_status": "paid"}` et/ou `{"status": "confirmed"}`.

La confirmation se fait via **WhatsApp** : renseigner `WHATSAPP_COUNTRY_CODE` (indicatif du pays, ex. `223` pour le Mali) et `WHATSAPP_NUMBER` dans `backend/.env.development`. Un numéro numérique est normalisé en format international (`89099561` → `+22389099561`) ; une valeur non numérique (actuellement `oooooo` en development) est conservée telle quelle. L'API renvoie `payment.status = "awaiting_whatsapp"`, `payment.whatsapp_number` et un `payment.checkout_url` (`https://wa.me/<numéro>?text=...`) contenant la référence et le montant préremplis. La page de confirmation propose le bouton pour ouvrir la conversation, et le numéro est affiché dans le pied de page (`NEXT_PUBLIC_WHATSAPP_NUMBER` côté frontend). Sans numéro configuré, `checkout_url` est `null` et la confirmation reste manuelle.
