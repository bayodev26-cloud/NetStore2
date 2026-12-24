# Frontend NetStore — intégration

Le frontend Next.js consomme uniquement l'API Flask `/api/v1`. Configurer `NEXT_PUBLIC_API_URL` dans `frontend/.env.local`.

| Écran | API utilisée |
|---|---|
| Accueil / boutique | `GET /products` |
| Filtres catégories | `GET /categories` |
| Détail produit | `GET /products/{id}` |
| Création commande | `POST /orders` |
| Authentification (future UI) | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout` |
| Espace client (future UI) | `GET /auth/me`, `GET /account/orders` |
| Administration (future UI) | `GET /admin/dashboard`, `/admin/products`, `/admin/orders` |

Le panier est conservé dans `localStorage`. Les prix et stocks ne sont jamais considérés comme autoritaires côté client. Le backend reste la source de vérité.
