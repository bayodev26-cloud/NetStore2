# Contrat de l'API NetStore v1

Base locale : `http://127.0.0.1:5000/api/v1`

Toutes les réponses JSON d'erreur utilisent la forme :

```json
{"error":{"code":"VALIDATION_ERROR","message":"Explication lisible."}}
```

Les listes paginées répondent avec `data` et `meta` (`page`, `per_page`, `total`, `pages`).

## Santé

- `GET /health` : vérifie l'API et l'accès à la base de données.

## Catalogue public

- `GET /products?page=1&per_page=12&q=&category=&sort=newest` : catalogue paginé. `sort` accepte `newest`, `price_asc`, `price_desc` ou `name`.
- `GET /products/{id}` : fiche produit active.
- `GET /categories` : catégories présentes dans le catalogue actif.

Chaque produit renvoie notamment `id`, `name`, `slug`, `category`, `description`, `price`, `currency`, `compare_at_price`, `image_url`, `badge` et `stock`.

## Comptes et authentification

Les jetons sont transmis dans l'en-tête `Authorization: Bearer <token>`.

- `POST /auth/register` : inscription client. Corps : `{ "name":"...", "email":"...", "password":"...", "phone":"..." }`.
- `POST /auth/login` : connexion avec e-mail et mot de passe.
- `POST /auth/refresh` : renouvelle le jeton d'accès avec un jeton de renouvellement.
- `GET /auth/me` : profil du compte connecté.
- `POST /auth/logout` : révoque le jeton transmis.
- `POST /auth/change-password` : change le mot de passe avec `current_password` et `new_password`.
- `GET /account/orders` : commandes du client connecté.
- `GET /account/orders/{reference}` : détail d’une commande appartenant au compte connecté.
- `POST /account/orders/{reference}/cancel` : annule une commande encore annulable et restitue le stock.

Le rôle d'inscription est toujours `customer`. Seule la commande CLI `flask create-admin` crée ou promeut un administrateur.

## Commandes

- `POST /orders` : crée une commande pour un visiteur ou un client connecté.
- `GET /orders/{reference}` : lit le suivi avec l'en-tête `X-Order-Tracking-Token` renvoyé une seule fois lors de la création.

Exemple de création :

```json
{
  "customer": {
    "name": "Client Exemple",
    "email": "client@example.com",
    "phone": "70000000",
    "address": "Rue Exemple",
    "city": "Bamako",
    "country": "Mali"
  },
  "items": [
    {"product_id": 1, "quantity": 2}
  ]
}
```

Le client n'envoie pas de prix. Le serveur relit chaque produit, vérifie son statut et son stock, réserve la quantité dans la transaction et calcule les montants à partir de la base de données. Les doublons d'identifiant sont fusionnés. Les stocks sont restaurés lors d'une annulation autorisée.

Le jeton de suivi est un secret : le client doit le conserver. Il ne doit pas être placé dans une URL ou un journal public.

## Administration

Toutes les routes `/admin/*` exigent un jeton d'accès appartenant à un compte `admin`.

- `GET /admin/dashboard` : indicateurs globaux.
- `GET /admin/products?include_inactive=true` : produits, y compris les produits désactivés.
- `POST /admin/products` : crée un produit.
- `PATCH /admin/products/{id}` : modifie un produit (le stock se modifie uniquement via l’endpoint d’ajustement).
- `DELETE /admin/products/{id}` : désactive le produit (suppression logique).
- `POST /admin/products/{id}/stock-adjustments` : ajuste le stock et conserve un historique (`delta`, `reason`).
- `GET /admin/inventory-adjustments` : historique des 100 derniers ajustements manuels.
- `GET /admin/orders?page=1&per_page=20&status=` : commandes avec données client.
- `PATCH /admin/orders/{reference}` : modifie `payment_status` et/ou `status` selon les transitions autorisées.
- `GET /admin/feedback` : retours clients.

Pour créer un produit, envoyer au minimum `name`, `category` et `price`. `slug` est facultatif et est alors dérivé du nom. Les autres champs (`description`, `compare_at_price`, `currency`, `image_url`, `stock`) sont validés côté serveur.

### Workflow de commande actuel

Le mode de paiement est manuel et ne confirme aucune transaction. Pour tester le workflow métier, un administrateur peut d'abord marquer une commande comme payée (`{"payment_status":"paid"}`), puis la confirmer (`{"status":"confirmed"}`). Les transitions suivantes sont `processing`, `shipped`, puis `delivered`. Une commande payée doit être marquée `refunded` avant annulation. Cette mise à jour manuelle est un outil de développement, pas une preuve de paiement pour la production.

## Retours

- `POST /feedback` : enregistre un retour dans les champs `design`, `security`, `suggestions` et un e-mail facultatif.

## Limites et comportement

- Limites de requêtes configurées sur inscription, connexion, commandes et retours.
- Les montants sont stockés en `NUMERIC` et sérialisés en chaînes décimales à deux chiffres.
- La boutique utilise une seule devise configurée par `STORE_CURRENCY` (XOF par défaut). Les produits administrés doivent utiliser cette devise.
- Les frais de livraison sont calculés côté serveur via `SHIPPING_FEE`.
- Les intégrations réelles de paiement et d'e-mail ne sont pas actives.
