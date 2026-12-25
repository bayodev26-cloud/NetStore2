"""Initialisation du catalogue à partir des sources publiques gratuites.

Aucun produit, prix ni image n'est codé en dur : `seed_products()` délègue à
`sync_catalog()` (DummyJSON, Fake Store, PlayStation Store, OpenShelf,
HomeGadgets.ca, Arkivo + Wikimedia Commons).
"""
from __future__ import annotations

import logging

from app.catalog import CatalogError, sync_catalog

logger = logging.getLogger(__name__)


def seed_products(force: bool = False) -> bool:
    """Synchronise le catalogue ; renvoie False si les sources sont injoignables."""
    try:
        result = sync_catalog(force=force)
    except CatalogError as exc:
        logger.warning("Catalogue non synchronisé : %s", exc)
        return False
    return result["status"] != "skipped"
