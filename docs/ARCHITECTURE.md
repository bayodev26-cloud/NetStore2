# Architecture NetStore

## Responsabilités

- `frontend/` : Next.js App Router, React, TypeScript et Tailwind CSS. Il présente les données et appelle l'API.
- `backend/` : API Flask versionnée, règles métier et accès aux données.
- `backend/app/api/` : contrôleurs HTTP, validation d'entrée et réponses JSON.
- `backend/app/models/` : modèles SQLAlchemy persistants.
- `backend/app/services/` : opérations métier réutilisables, indépendantes des contrôleurs.
- `backend/app/utils/` : validation et contrôle des permissions.
- `backend/tests/` : tests automatisés.
- `docs/` : contrat API, architecture et sécurité.

## Domaine métier présent

- Utilisateurs clients et administrateurs.
- Produits et catégories textuelles.
- Réservations de stock et historique des ajustements manuels.
- Commandes et lignes de commande avec instantané du nom/prix du produit.
- Statuts de commande et de paiement séparés.
- Jeton secret de suivi de commande.
- Retours et commentaires clients.

## Parcours de commande

1. Next.js envoie le client et les identifiants/quantités des produits.
2. Flask valide les données et, si présent, le jeton d'accès du client.
3. Flask relit les prix, devises et disponibilités en base.
4. Flask réserve le stock avec une mise à jour SQL conditionnelle afin d'éviter un stock négatif.
5. Flask calcule le sous-total, les frais de livraison et le total.
6. Flask enregistre la commande et ses lignes dans la même transaction.
7. L'adaptateur manuel retourne une référence sans appeler de prestataire externe.
8. Le client reçoit une référence et un jeton de suivi aléatoire ; seul le hash du jeton est conservé en base.

## Principes

- Le navigateur n'est jamais la source de vérité pour les prix, devises, droits ou stocks.
- Les comptes publics ne peuvent pas devenir administrateurs.
- Les mots de passe sont hachés ; ils ne sont jamais renvoyés par l'API.
- Les jetons révoqués sont conservés dans une liste de blocage.
- Les produits sont désactivés plutôt que supprimés physiquement.
- Les paiements et e-mails réels sont différés.

## Limites de la première version backend

SQLite convient au développement local. Avant une forte montée en charge, évaluer PostgreSQL et Redis. Les paiements réels devront confirmer une commande uniquement après vérification cryptographique d'un webhook du prestataire. L'envoi d'e-mails devra passer par un service transactionnel. Une migration de l'ancienne base GizmoHub/NetStore n'est pas encore automatisée.
