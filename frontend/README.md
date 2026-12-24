# NetStore Frontend

Frontend e-commerce NetStore construit avec Next.js App Router, React, TypeScript et Tailwind CSS v4.

## Prérequis
- Node.js 20.9 ou supérieur
- npm
- API Flask NetStore démarrée sur `http://127.0.0.1:5000`

## Installation

```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

Ouvrir http://localhost:3000.

## Configuration API

Dans `.env.local` :

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:5000/api/v1
```

L'interface utilise le contrat de `../docs/API.md` : `GET /products`, `GET /products/:id`, `GET /categories`, `POST /orders`.

## Pages livrées
- `/` : accueil et sélection de produits
- `/boutique` : catalogue, recherche et filtres par catégorie
- `/produit/[id]` : fiche produit
- `/panier` : panier persistant dans le navigateur
- `/commande` : formulaire de commande relié au backend
- `/commande/confirmation` : confirmation de création de commande

## Sécurité et limites actuelles
- Les prix affichés dans le navigateur sont indicatifs. Le backend recalcule les montants et vérifie les stocks.
- Les données de carte ne sont jamais collectées par ce frontend.
- La page commande redirige vers `payment.checkout_url` si le fournisseur en renvoie une. Le fournisseur manuel actuel n'effectue pas de paiement réel.
- Le suivi public d’une commande exige un jeton secret renvoyé lors de sa création.
- Les endpoints backend d’authentification, de compte client et d’administration existent ; leurs écrans Next.js restent à construire.
