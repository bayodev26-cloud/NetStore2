# Sécurité et précautions

- Ne jamais commiter `.env`, une base de données réelle ou un secret.
- Utiliser des secrets longs et distincts pour Flask et les JWT.
- Garder les jetons dans `Authorization: Bearer` ; ne pas les mettre dans les URL.
- Le jeton de suivi de commande est retourné seulement à la création ; conserver le côté client sans le journaliser.
- Les endpoints d'administration exigent un rôle serveur `admin`.
- L'API publique d'inscription force le rôle `customer`.
- Les mots de passe doivent faire au moins 10 caractères et contenir une lettre et un chiffre.
- Les prix et stocks sont recalculés/vérifiés côté serveur.
- Le stockage `memory://` pour Flask-Limiter ne partage pas les compteurs entre plusieurs processus. Utiliser Redis en production.
- Utiliser HTTPS, PostgreSQL, des sauvegardes et un serveur WSGI configuré avant publication.
- Ajouter une vérification de signature et d'idempotence pour tout webhook de paiement réel.
- Les changements manuels de statut de paiement sont réservés aux tests ; ils ne prouvent pas qu'un paiement a été encaissé.
- Le mode `PAYMENT_PROVIDER=manual` ne déclenche aucun débit.
