"""Catalogue alimenté par des API publiques gratuites, sans clé ni compte.

Sources utilisées (toutes en HTTPS, sans authentification) :
- DummyJSON       : https://dummyjson.com/docs/products
- Fake Store      : https://fakestoreapi.com/docs
- PlayStation Store (endpoint public Chihiro, non officiel)
- OpenShelf       : index statiques JSON actualisés quotidiennement (electronics, home)
- HomeGadgets.ca  : recherche publique de prix réels (TV, téléphones, électroménager)
- Arkivo + Wikimedia Commons : modèles de consoles avec prix de lancement et photos libres
- Open Exchange Rate API (open.er-api.com) : taux de change réels USD/CAD -> devise de la boutique

Aucune image, aucun prix ni aucune fiche produit n'est inventé : chaque article
conserve la trace de sa source, de son prix d'origine et du taux de change utilisé.
"""
from __future__ import annotations

import html
import json
import logging
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

from sqlalchemy import func, or_, select

from app.extensions import db
from app.models import CatalogState, Product

logger = logging.getLogger(__name__)

USER_AGENT = "NetStore2-Catalog/1.0 (+catalog sync; free public APIs)"
DEFAULT_TIMEOUT = 12.0
SYNC_TTL_HOURS = 24
DEFAULT_STOCK = 12
MAX_DESCRIPTION = 3500

FX_URL = "https://open.er-api.com/v6/latest/USD"
PS_STORE_URL = (
    "https://store.playstation.com/store/api/chihiro/00_09_000/container/US/en/999/"
    "STORE-MSF77008-ALLGAMES?size=40&start={start}&sort=release_date"
)
PS_DETAIL_URL = (
    "https://store.playstation.com/store/api/chihiro/00_09_000/container/US/en/999/{external_id}"
)

SOURCES: dict[str, dict[str, Any]] = {
    "dummyjson": {
        "name": "DummyJSON Products API",
        "url": "https://dummyjson.com/docs/products",
        "currency": "USD",
        "license": "Données de démonstration publiques",
        "api_key_required": False,
    },
    "fakestore": {
        "name": "Fake Store API",
        "url": "https://fakestoreapi.com/docs",
        "currency": "USD",
        "license": "Catalogue public de démonstration",
        "api_key_required": False,
    },
    "playstation": {
        "name": "PlayStation Store (endpoint public Chihiro, non officiel)",
        "url": "https://store.playstation.com/en-us/all-games",
        "currency": "USD",
        "license": "Fiches publiques du store (prix USD)",
        "api_key_required": False,
    },
    "openshelf": {
        "name": "OpenShelf — Electronics & Home Index",
        "url": "https://patlolla-sai-charan-reddy.github.io/openshelf/",
        "currency": "USD",
        "license": "Index public actualisé quotidiennement",
        "api_key_required": False,
    },
    "homegadgets": {
        "name": "HomeGadgets.ca Price API",
        "url": "https://www.homegadgets.ca/api",
        "currency": "CAD",
        "license": "Prix observés chez des détaillants canadiens (accès anonyme limité)",
        "api_key_required": False,
    },
    "arkivo": {
        "name": "Arkivo + Wikimedia Commons",
        "url": "https://arkivo.dev/api",
        "currency": "USD",
        "license": "Prix de lancement et caractéristiques (Arkivo), photos libres (Wikimedia)",
        "api_key_required": False,
    },
}

ALL_SOURCES = tuple(SOURCES)
DUMMYJSON_CATEGORIES = {
    "smartphones", "laptops", "tablets", "mobile-accessories",
    "mens-watches", "womens-watches", "kitchen-accessories",
    "furniture", "home-decoration",
}

# Univers affichés dans la boutique (libellés français, focaux pour la recherche).
UNIVERS = {
    "consoles": "Consoles & Jeux",
    "phones": "Téléphones",
    "tv": "Télévisions",
    "appliances": "Électroménager",
    "computers": "Informatique",
    "audio": "Audio & Montres",
    "home": "Maison & Quotidien",
    "accessories": "Accessoires",
}

DUMMY_UNIVERS = {
    "smartphones": "phones",
    "mobile-accessories": "accessories",
    "laptops": "computers",
    "tablets": "computers",
    "mens-watches": "audio",
    "womens-watches": "audio",
    "kitchen-accessories": "appliances",
    "furniture": "home",
    "home-decoration": "home",
}

# Requêtes anonymes HomeGadgets (budget : 25 consultations / jour / appelant).
# Chaque requête est filtrée par mots-clés pour écarter les résultats hors sujet.
HOME_GADGETS_QUERIES = (
    ("lg oled tv", ("lg", "tv")),
    ("samsung tv", ("samsung", "tv")),
    ("sony tv", ("sony", "tv")),
    ("iphone", ("iphone",)),
    ("samsung galaxy", ("galaxy",)),
    ("fridge", ("fridge", "refrigerator")),
    ("washing machine", ("washing machine",)),
    ("robot vacuum", ("robot vacuum",)),
    ("microwave oven", ("microwave",)),
    ("xbox headphones", ("xbox",)),
)

# Correspondances vérifiées : slug Arkivo -> (titre Wikipedia, fichier Commons explicite).
# Un fichier Commons explicite est utilisé lorsque la vignette Wikipedia est un logo.
ARKIVO_CONSOLES = {
    "sony-playstation-5": ("PlayStation 5", None),
    "sony-playstation-5-pro": ("PlayStation 5 Pro", None),
    "sony-playstation-5-slim": ("PlayStation 5 Slim", None),
    "microsoft-xbox-series-x-1tb-2020": ("Xbox Series X and Series S", "Xbox Series X mit Controller (transparent background).png"),
    "microsoft-xbox-series-s-512gb": ("Xbox Series X and Series S", "Xbox Series S with controller (transparent background).png"),
    "microsoft-xbox-one-x": ("Xbox One X", None),
    "sony-playstation-4-pro": ("PlayStation 4 Pro", None),
    "sony-playstation-4-2013": ("PlayStation 4", None),
    "nintendo-switch": (None, "Nintendo-Switch-Console-Docked-wJoyConRB.jpg"),
    "nintendo-switch-oled": (None, "Nintendo-Switch-Console-Docked-wJoyConRB.jpg"),
    "nintendo-switch-2": (None, "Nintendo Switch 2 in Handheld Mode.png"),
    "valve-steam-deck-oled": ("Steam Deck", None),
    "asus-rog-ally-z1-extreme": ("ROG Ally", None),
    "analogue-pocket": ("Analogue Pocket", None),
    "atari-2600-plus": ("Atari 2600+", None),
    "sony-playstation-portal": ("PlayStation Portal", None),
}

# Expansion FR -> EN pour la recherche : l'interface est en français,
# les métadonnées des API publiques sont en anglais (inspiré de NetStore1).
SEARCH_SYNONYMS: dict[str, tuple[str, ...]] = {
    "console": ("console", "playstation", "ps5", "ps4", "xbox", "nintendo", "switch", "steam", "gaming"),
    "consoles": ("console", "playstation", "ps5", "ps4", "xbox", "nintendo", "switch", "gaming"),
    "jeu": ("game", "gaming"),
    "jeux": ("game", "games", "gaming"),
    "ps5": ("ps5",),
    "ps4": ("ps4",),
    "xbox": ("xbox", "microsoft"),
    "nintendo": ("nintendo", "switch"),
    "switch": ("switch", "nintendo"),
    "telephone": ("phone", "smartphone", "iphone", "galaxy"),
    "telephones": ("phone", "smartphone", "iphone", "galaxy"),
    "smartphone": ("smartphone", "phone", "iphone", "galaxy"),
    "iphone": ("iphone", "phone", "smartphone"),
    "television": ("tv", "television", "oled", "qled", "uhd"),
    "televisions": ("tv", "television", "oled", "qled", "uhd"),
    "tele": ("tv", "television", "oled", "qled", "uhd"),
    "tv": ("tv", "television", "oled", "qled", "uhd"),
    "ecran": ("screen", "monitor", "display", "tv", "oled"),
    "electromenager": ("appliance", "fridge", "refrigerator", "washer", "vacuum", "microwave", "oven", "dishwasher"),
    "appareil": ("appliance", "vacuum", "fridge", "washer", "microwave"),
    "appareils": ("appliance", "vacuum", "fridge", "washer", "microwave"),
    "quotidien": ("everyday", "kitchen", "appliance", "vacuum", "fridge", "washer", "microwave", "oven", "coffee"),
    "frigo": ("fridge", "refrigerator"),
    "refrigerateur": ("fridge", "refrigerator"),
    "lavelinge": ("washer", "washing machine", "laundry"),
    "aspirateur": ("vacuum", "robot vacuum", "cordless"),
    "microondes": ("microwave", "oven"),
    "four": ("oven", "range", "air fryer"),
    "ordinateur": ("laptop", "computer", "notebook", "macbook"),
    "ordinateurs": ("laptop", "computer", "notebook"),
    "portable": ("laptop", "notebook", "macbook", "handheld"),
    "tablette": ("tablet", "ipad", "galaxy tab"),
    "montre": ("watch", "smartwatch", "timepiece"),
    "ecouteur": ("earbuds", "earphone", "headphones", "airpods"),
    "casque": ("headphones", "headset", "earphones"),
    "enceinte": ("speaker", "soundbar", "audio"),
    "clavier": ("keyboard",),
    "souris": ("mouse",),
    "accessoire": ("accessory", "accessories", "case", "charger", "cable", "controller"),
    "manette": ("controller", "gamepad", "joy-con"),
    "cuisine": ("kitchen", "microwave", "oven", "cookware", "appliance"),
    "maison": ("home", "furniture", "decoration", "vacuum", "appliance"),
}


class CatalogError(RuntimeError):
    """Erreur de récupération ou de normalisation d'une source externe."""


def fetch_json(url: str, timeout: float = DEFAULT_TIMEOUT) -> Any:
    if not url.startswith("https://"):
        raise CatalogError("Seules les URL HTTPS sont autorisées pour les sources externes.")
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise CatalogError(f"Impossible de charger {url} : {exc}") from exc


def fetch_image_url(url: str, timeout: float = DEFAULT_TIMEOUT) -> str:
    """Vérifie qu'une URL d'image est joignable (évite les liens morts)."""
    if not url.startswith("https://"):
        return ""
    try:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="HEAD")
        with urllib.request.urlopen(request, timeout=timeout) as response:
            content_type = response.headers.get("Content-Type", "")
            return url if content_type.startswith("image/") else ""
    except (urllib.error.URLError, TimeoutError, OSError):
        return ""


def _text(value: Any, max_len: int = 160) -> str:
    return "" if value is None else str(value).strip()[:max_len]


def _decimal(value: Any, maximum: Decimal = Decimal("99999999.99")) -> Decimal:
    try:
        number = Decimal(str(value))
        if not number.is_finite():
            return Decimal("0.00")
        return min(max(number, Decimal("0.00")), maximum).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError):
        return Decimal("0.00")


def _int(value: Any, default: int = 0, maximum: int = 9999) -> int:
    try:
        return max(0, min(int(value), maximum))
    except (TypeError, ValueError, OverflowError):
        return default


def _image_url(value: Any) -> str:
    url = _text(value, 500)
    return url if url.startswith(("https://", "http://")) else ""


def _plain(value: Any) -> str:
    normalized = unicodedata.normalize("NFKD", _text(value, 500))
    return "".join(ch for ch in normalized if not unicodedata.combining(ch)).lower()


def _slug(source: str, external_id: Any, name: str) -> str:
    raw = _plain(f"{source} {external_id} {name}")
    slug = re.sub(r"[^a-z0-9]+", "-", raw).strip("-")[:130]
    return slug or f"{source}-{_int(external_id, 0, 99999999)}"


def _clean_html(raw: Any) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", _text(raw, MAX_DESCRIPTION * 2)))
    return re.sub(r"\s+", " ", text).strip()[:MAX_DESCRIPTION]


def _univers_from_text(text: str, default: str = "home") -> str:
    value = _plain(text)
    if any(k in value for k in ("console", "playstation", "ps5", "ps4", "xbox", "nintendo", "switch", "game", "gaming", "controller", "handheld")):
        return "consoles"
    if any(k in value for k in ("smartphone", "iphone", "galaxy", "phone", "mobile")):
        return "phones"
    if any(k in value for k in ("tv", "television", "oled", "qled", "smart tv")):
        return "tv"
    if any(k in value for k in ("fridge", "refrigerator", "washer", "washing machine", "vacuum", "microwave", "oven", "appliance", "kitchen", "dishwasher", "air fryer")):
        return "appliances"
    if any(k in value for k in ("laptop", "computer", "notebook", "macbook", "monitor", "ssd", "tablet", "ipad", "desktop")):
        return "computers"
    if any(k in value for k in ("headphone", "earbud", "airpods", "speaker", "soundbar", "watch", "audio")):
        return "audio"
    return default


# Termes FR/EN associés à chaque univers : permet à « consoles de jeux » ou
# « appareils du quotidien » de trouver tous les articles de l'univers visé.
CATEGORY_TERMS: dict[str, tuple[str, ...]] = {
    UNIVERS["consoles"]: ("console", "consoles", "jeu", "jeux", "game", "games", "gaming"),
    UNIVERS["phones"]: ("telephone", "telephones", "phone", "smartphone", "mobile"),
    UNIVERS["tv"]: ("tv", "television", "televisions", "oled", "qled", "uhd"),
    UNIVERS["appliances"]: ("electromenager", "appareil", "appareils", "appliance", "quotidien",
                            "fridge", "washer", "vacuum", "microwave", "oven"),
    UNIVERS["computers"]: ("ordinateur", "ordinateurs", "computer", "laptop", "informatique"),
    UNIVERS["audio"]: ("audio", "casque", "montre", "headphones", "watch"),
    UNIVERS["home"]: ("maison", "quotidien", "appareils", "appliance", "home", "kitchen"),
    UNIVERS["accessories"]: ("accessoire", "accessoires", "accessory", "accessories"),
}

# Alias de modèles : « ps5 » doit trouver « Sony PlayStation 5 » et non tous
# les jeux PS5/PS4, sans élargir abusivement la recherche.
PHRASE_ALIASES: dict[str, tuple[str, ...]] = {
    "playstation 5": ("ps5", "sony", "console"),
    "playstation 4": ("ps4", "sony", "console"),
    "xbox series x": ("xbox", "console", "microsoft"),
    "xbox series s": ("xbox", "console", "microsoft"),
    "nintendo switch": ("switch", "nintendo", "console"),
    "steam deck": ("steam", "deck", "handheld", "console"),
    "rog ally": ("rog", "ally", "handheld", "console"),
    "robot vacuum": ("aspirateur", "vacuum"),
}


def _search_terms(record: dict[str, Any]) -> str:
    """Jetons indexés du produit (mots entiers), avec alias FR/EN ciblés."""
    parts = [record.get("name"), record.get("category"), record.get("extra_terms"),
             str(record.get("description") or "")[:600]]
    blob = _plain(" ".join(str(p or "") for p in parts))
    tokens = set(search_tokens(blob))
    singles = {t[:-1] for t in tokens if t.endswith("s") and len(t) > 3}
    tokens.update(singles)
    tokens.update(CATEGORY_TERMS.get(record.get("category", ""), ()))
    for phrase, aliases in PHRASE_ALIASES.items():
        if phrase in blob:
            tokens.update(aliases)
    return " " + " ".join(sorted(t for t in tokens if len(t) >= 2))[:4000] + " "


STOPWORDS = {"de", "du", "des", "le", "la", "les", "et", "un", "une", "au", "aux", "d", "l", "pour", "avec"}


def search_tokens(search: str) -> list[str]:
    """Découpe une recherche en jetons alphanumériques sans accents (hors mots vides)."""
    return [token[:50] for token in re.split(r"[^a-z0-9]+", _plain(search)) if token and token not in STOPWORDS][:6]


def expand_token(token: str) -> tuple[str, ...]:
    """Renvoie le jeton et ses équivalents FR/EN, découpés en mots simples."""
    alternatives = {token}
    for key in (token, token[:-1] if token.endswith("s") and len(token) > 3 else ""):
        if key in SEARCH_SYNONYMS:
            for phrase in SEARCH_SYNONYMS[key]:
                alternatives.update(word for word in re.split(r"[^a-z0-9]+", phrase) if len(word) >= 2)
    return tuple(sorted(alt for alt in alternatives if len(alt) >= 2))


def filter_products(query, search: str):
    """Filtre une requête SQLAlchemy : tous les jetons doivent correspondre, avec expansion FR/EN."""
    tokens = search_tokens(search)
    if not tokens:
        return query
    for token in tokens:
        alternatives = expand_token(token)
        clauses = [
            Product.name.icontains(alt, autoescape=True)
            for alt in alternatives
        ]
        # Correspondance sur mots entiers dans les jetons indexés, pour éviter
        # que « tv » ne trouve « active » ou « deux ».
        clauses += [
            Product.search_terms.icontains(f" {alt} ", autoescape=True)
            for alt in alternatives
        ]
        query = query.where(or_(*clauses))
    return query


def fetch_fx_rates(timeout: float = DEFAULT_TIMEOUT) -> dict[str, Any]:
    """Taux de change réels publiés par open.er-api.com (base USD, sans clé)."""
    data = fetch_json(FX_URL, timeout)
    rates = data.get("rates") if isinstance(data, dict) else None
    if not isinstance(rates, dict) or "XOF" not in rates or "CAD" not in rates:
        raise CatalogError("Réponse de change inattendue (XOF/CAD absents).")
    return {
        "base": "USD",
        "usd_to_xof": _decimal(rates["XOF"], Decimal("9999999.999999")),
        "cad_to_xof": _decimal(Decimal(str(rates["XOF"])) / Decimal(str(rates["CAD"])), Decimal("9999999.999999")),
        "updated_at": _text(data.get("time_last_update_utc"), 80),
        "source_url": FX_URL,
    }


def _convert(source: str, amount: Decimal, fx: dict[str, Any], store_currency: str) -> tuple[Decimal, Decimal]:
    """Convertit un prix source vers la devise de la boutique avec le taux réel."""
    if store_currency == "USD":
        return amount, Decimal("1.000000")
    if store_currency == "XOF":
        rate = fx["usd_to_xof"] if SOURCES[source]["currency"] == "USD" else fx["cad_to_xof"]
    elif SOURCES[source]["currency"] == store_currency:
        rate = Decimal("1.000000")
    else:
        raise CatalogError(f"Conversion non prise en charge : {SOURCES[source]['currency']} -> {store_currency}")
    return (amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), rate


def _record(
    *,
    source: str,
    external_id: Any,
    name: str,
    category: str,
    description: str,
    price: Decimal,
    image_url: str,
    fx: dict[str, Any],
    store_currency: str,
    source_url: str = "",
    old_price: Decimal | None = None,
    badge: str | None = None,
    stock: int = DEFAULT_STOCK,
    extra_terms: str = "",
) -> dict[str, Any] | None:
    name = _text(name, 120)
    if not name or price <= 0 or not image_url:
        return None
    converted, rate = _convert(source, price, fx, store_currency)
    if converted <= 0:
        return None
    old_converted = None
    if old_price and old_price > price:
        old_converted, _ = _convert(source, old_price, fx, store_currency)
    record = {
        "name": name,
        "slug": _slug(source, external_id, name),
        "category": category,
        "description": _text(description, MAX_DESCRIPTION),
        "price": converted,
        "currency": store_currency,
        "compare_at_price": old_converted,
        "image_url": _image_url(image_url),
        "badge": _text(badge, 40) or None,
        "stock": _int(stock, default=DEFAULT_STOCK),
        "is_active": True,
        "source": source,
        "source_url": _image_url(source_url) or SOURCES[source]["url"],
        "source_price": price,
        "source_currency": SOURCES[source]["currency"],
        "fx_rate": rate,
        "search_terms": "",
    }
    record["search_terms"] = _search_terms({**record, "category": category + " " + extra_terms})
    return record


# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------

def fetch_dummyjson(fx: dict[str, Any], currency: str, timeout: float = DEFAULT_TIMEOUT) -> list[dict[str, Any]]:
    categories = fetch_json("https://dummyjson.com/products/categories", timeout)
    names = {
        str(entry.get("slug")): _text(entry.get("name"), 80)
        for entry in categories if isinstance(entry, dict) and entry.get("slug")
    } if isinstance(categories, list) else {}
    records: list[dict[str, Any]] = []
    skip, page_size = 0, 100
    while True:
        data = fetch_json(
            f"https://dummyjson.com/products?limit={page_size}&skip={skip}", timeout
        )
        if not isinstance(data, dict) or not isinstance(data.get("products"), list):
            raise CatalogError("Réponse inattendue de DummyJSON.")
        batch = data["products"]
        if not batch:
            break
        for item in batch:
            if not isinstance(item, dict) or not item.get("id") or not item.get("title"):
                continue
            slug = _text(item.get("category"), 80).lower()
            if slug not in DUMMYJSON_CATEGORIES:
                continue
            images = item.get("images") if isinstance(item.get("images"), list) else []
            gallery = [_image_url(url) for url in [item.get("thumbnail"), *images]]
            image = next((url for url in gallery if url), "")
            discount = float(_decimal(item.get("discountPercentage"), Decimal("90")))
            price = _decimal(item.get("price"))
            old_price = price / (Decimal("1") - Decimal(str(discount)) / Decimal("100")) if 10 <= discount < 90 else None
            rating = _decimal(item.get("rating"), Decimal("5.00"))
            meta = item.get("meta") if isinstance(item.get("meta"), dict) else {}
            desc = _text(item.get("description"), MAX_DESCRIPTION)
            warranty = _text(meta.get("warrantyInformation"), 160)
            if warranty:
                desc = f"{desc}\nGarantie : {warranty}."
            univers = UNIVERS[DUMMY_UNIVERS[slug]]
            record = _record(
                source="dummyjson", external_id=item["id"], name=item["title"],
                category=univers, description=desc, price=price,
                old_price=old_price.quantize(Decimal("0.01")) if old_price else None,
                badge=f"-{int(round(discount))}%" if discount >= 10 else ("TOP" if rating >= Decimal("4.5") else None),
                stock=_int(item.get("stock")), image_url=image, fx=fx, store_currency=currency,
                source_url=f"https://dummyjson.com/products/{item['id']}",
                extra_terms=f"{names.get(slug, slug)} {_text(item.get('brand'))} {_text(item.get('sku'))} "
                            + " ".join(str(t) for t in (item.get("tags") or []) if isinstance(t, str)),
            )
            if record:
                records.append(record)
        skip += len(batch)
        if skip >= _int(data.get("total"), default=skip, maximum=100000):
            break
    return records


def fetch_fakestore(fx: dict[str, Any], currency: str, timeout: float = DEFAULT_TIMEOUT) -> list[dict[str, Any]]:
    data = fetch_json("https://fakestoreapi.com/products", timeout)
    if not isinstance(data, list):
        raise CatalogError("Réponse inattendue de Fake Store API.")
    records = []
    for item in data:
        if not isinstance(item, dict) or _text(item.get("category"), 40).lower() != "electronics":
            continue
        rating = item.get("rating") if isinstance(item.get("rating"), dict) else {}
        desc = _text(item.get("description"), MAX_DESCRIPTION)
        rate = _decimal(rating.get("rate"), Decimal("5.00"))
        count = _int(rating.get("count"), maximum=100000)
        if rate or count:
            desc = f"{desc}\nNote source : {rate}/5 ({count} avis)."
        title = _text(item.get("title"), 120)
        univers = "consoles" if _univers_from_text(title) == "consoles" else "computers"
        record = _record(
            source="fakestore", external_id=item.get("id"), name=title,
            category=UNIVERS[univers], description=desc, price=_decimal(item.get("price")),
            badge="TOP" if rate >= Decimal("4.5") else None, image_url=_image_url(item.get("image")),
            fx=fx, store_currency=currency,
            source_url=f"https://fakestoreapi.com/products/{item.get('id')}",
            extra_terms="electronics informatique moniteur disque dur",
        )
        if record:
            records.append(record)
    return records


def fetch_playstation(fx: dict[str, Any], currency: str, timeout: float = DEFAULT_TIMEOUT, limit: int = 30) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for start in (9800, 9900, 0):
        try:
            data = fetch_json(PS_STORE_URL.format(start=start), timeout)
        except CatalogError as exc:
            logger.warning("Page PlayStation indisponible (start=%s) : %s", start, exc)
            continue
        if not isinstance(data, dict) or not isinstance(data.get("links"), list):
            continue
        for entry in data["links"]:
            if len(records) >= limit:
                return records
            if not isinstance(entry, dict):
                continue
            sku = entry.get("default_sku") if isinstance(entry.get("default_sku"), dict) else {}
            cents = _int(sku.get("price"), maximum=10000000)
            if cents <= 0:
                continue
            external_id = _text(entry.get("id"), 80)
            name = _text(entry.get("name"), 120)
            if not external_id or not name or external_id in seen:
                continue
            images = [
                _image_url(img.get("url"))
                for img in (entry.get("images") or [])
                if isinstance(img, dict)
            ]
            image = next((url for url in images if url), "")
            if not image:
                continue
            seen.add(external_id)
            platforms = [p for p in (entry.get("playable_platform") or []) if isinstance(p, str)]
            detail = None
            try:
                detail = fetch_json(PS_DETAIL_URL.format(external_id=external_id), timeout)
            except CatalogError:
                pass
            if isinstance(detail, dict):
                name = _text(detail.get("name"), 120) or name
                desc = _clean_html(detail.get("long_desc") or entry.get("long_desc"))
                platforms = detail.get("playable_platform") or platforms
                provider = _text(detail.get("provider_name"), 120)
            else:
                desc = _clean_html(entry.get("long_desc"))
                provider = _text(entry.get("provider_name"), 120)
            badge = next((p for p in platforms if p in {"PS5", "PS4"}), "PS5")
            record = _record(
                source="playstation", external_id=external_id, name=name,
                category=UNIVERS["consoles"], description=desc,
                price=(Decimal(cents) / Decimal("100")).quantize(Decimal("0.01")),
                badge=badge, image_url=image, fx=fx, store_currency=currency,
                source_url=f"https://store.playstation.com/en-us/product/{external_id}",
                extra_terms=f"jeu video playstation {provider} " + " ".join(str(p) for p in platforms[:6]),
            )
            if record:
                records.append(record)
    return records


def fetch_openshelf(fx: dict[str, Any], currency: str, timeout: float = DEFAULT_TIMEOUT, limit_per_category: int = 90) -> list[dict[str, Any]]:
    priority = ("console", "xbox", "playstation", "ps5", "tv", "phone", "iphone", "galaxy",
                "vacuum", "fridge", "washer", "microwave", "oven", "monitor", "laptop",
                "speaker", "headphone", "watch", "tablet", "controller", "keyboard")
    records: list[dict[str, Any]] = []
    for category in ("electronics", "home"):
        url = f"https://patlolla-sai-charan-reddy.github.io/openshelf/data/{category}.json"
        try:
            data = fetch_json(url, timeout)
        except CatalogError as exc:
            logger.warning("Index OpenShelf indisponible (%s) : %s", category, exc)
            continue
        if not isinstance(data, list):
            continue
        candidates = []
        for index, item in enumerate(data):
            if not isinstance(item, dict):
                continue
            title = _text(item.get("title"), 120)
            image = _image_url(item.get("image"))
            price = _decimal(item.get("price"))
            if not title or not image or price <= 0:
                continue
            keywords = item.get("keywords") if isinstance(item.get("keywords"), list) else []
            terms = " ".join(str(k) for k in keywords if isinstance(k, str))
            blob = _plain(f"{title} {terms} {category}")
            if any(bad in blob for bad in ("jacket", "shirt", "dress", "sneaker", "lip", "serum", "perfume")):
                continue
            score = sum(2 for word in priority if word in blob)
            candidates.append((-score, index, item, terms))
        candidates.sort(key=lambda row: (row[0], row[1]))
        for _, index, item, terms in candidates[:limit_per_category]:
            title = _text(item.get("title"), 120)
            blob = f"{title} {terms} {category}"
            univers = _univers_from_text(blob, default="home")
            desc = f"{title} — {_text(item.get('brand')) or _text(item.get('merchant'))}. "
            desc += "Fiche et prix publiés par le détaillant via l'index OpenShelf."
            record = _record(
                source="openshelf", external_id=f"{category}-{index}", name=title,
                category=UNIVERS[univers], description=desc, price=_decimal(item.get("price")),
                image_url=_image_url(item.get("image")), fx=fx, store_currency=currency,
                source_url=_image_url(item.get("url")),
                extra_terms=f"{_text(item.get('brand'))} {_text(item.get('merchant'))} {terms}",
            )
            if record:
                records.append(record)
    return records


def fetch_homegadgets(fx: dict[str, Any], currency: str, timeout: float = DEFAULT_TIMEOUT) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    seen: set[str] = set()
    for query, required in HOME_GADGETS_QUERIES:
        url = "https://www.homegadgets.ca/public/v1/search?q=" + urllib.parse.quote(query) + "&limit=5"
        try:
            data = fetch_json(url, timeout)
        except CatalogError as exc:
            logger.warning("Recherche HomeGadgets indisponible (%s) : %s", query, exc)
            continue
        for item in (data.get("results") or []) if isinstance(data, dict) else []:
            if not isinstance(item, dict):
                continue
            name = _text(item.get("name"), 120)
            if not any(word in _plain(name) for word in required):
                continue
            product_id = _text(item.get("product_id"), 80) or _text(item.get("mpn"), 80)
            if not product_id or product_id in seen:
                continue
            price = _decimal(item.get("best_price_cad"))
            image = _image_url(item.get("image_url"))
            if price <= 0 or not image:
                continue
            seen.add(product_id)
            category = _text(item.get("category"), 40)
            appliance = _text(item.get("appliance_category"), 40)
            univers = _univers_from_text(f"{name} {category} {appliance}", default="appliances")
            brand = _text(item.get("brand"), 80)
            retailer_count = _int(item.get("retailer_count"), maximum=1000)
            desc = f"{brand} {name}. Prix le plus bas observé chez {retailer_count or 1} détaillant(s) "
            desc += "au Canada (CAD), publié par HomeGadgets.ca."
            record = _record(
                source="homegadgets", external_id=product_id, name=name,
                category=UNIVERS[univers], description=desc, price=price, image_url=image,
                fx=fx, store_currency=currency,
                source_url=_image_url(item.get("pdp")),
                extra_terms=f"{brand} {category} {appliance} {_text(item.get('mpn'))}",
            )
            if record:
                records.append(record)
    return records


def _wikipedia_image(title: str | None, commons_file: str | None, timeout: float) -> tuple[str, str]:
    """Renvoie (image HTTPS, extrait) depuis Wikimedia, en écartant les logos."""
    if commons_file:
        url = "https://commons.wikimedia.org/wiki/Special:FilePath/" + urllib.parse.quote(commons_file) + "?width=500"
        checked = fetch_image_url(url, timeout)
        return (checked, "")
    if not title:
        return ("", "")
    url = "https://en.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(title.replace(" ", "_"))
    try:
        data = fetch_json(url, timeout)
    except CatalogError:
        return ("", "")
    if not isinstance(data, dict):
        return ("", "")
    thumb = (data.get("thumbnail") or {}).get("source") if isinstance(data.get("thumbnail"), dict) else ""
    if not isinstance(thumb, str) or ".svg" in thumb.lower() or "logo" in thumb.lower():
        return ("", "")
    return (_image_url(thumb), _text(data.get("extract"), 600))


def fetch_arkivo(fx: dict[str, Any], currency: str, timeout: float = DEFAULT_TIMEOUT) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for slug, (wiki_title, commons_file) in ARKIVO_CONSOLES.items():
        try:
            detail = fetch_json(f"https://arkivo.dev/v1/products/{slug}", timeout)
        except CatalogError as exc:
            logger.warning("Fiche Arkivo indisponible (%s) : %s", slug, exc)
            continue
        data = detail.get("data") if isinstance(detail, dict) else None
        if not isinstance(data, dict):
            continue
        specs = data.get("specs") if isinstance(data.get("specs"), dict) else {}
        price = _decimal(specs.get("launch_price_usd"))
        if price <= 0:
            continue
        image, extract = _wikipedia_image(wiki_title, commons_file, timeout)
        if not image:
            continue
        brand = _text(data.get("brand"), 80)
        name = f"{brand} {_text(data.get('name'), 100)}".strip()
        pieces = []
        if extract:
            pieces.append(extract)
        pieces.append(f"Prix de lancement officiel (USD) et caractéristiques publiés par Arkivo ({_text(data.get('release_date'), 40)}).")
        highlights = [
            f"{key.replace('_', ' ')} : {value}"
            for key, value in specs.items()
            if key in {"platform", "storage_gb", "screen_size_in", "native_resolution", "cpu", "gpu", "soc", "warranty_years"}
            and value not in (None, "", [], {})
        ]
        if highlights:
            pieces.append("; ".join(str(h)[:120] for h in highlights[:4]) + ".")
        record = _record(
            source="arkivo", external_id=slug, name=name,
            category=UNIVERS["consoles"], description="\n".join(pieces),
            price=price, image_url=image, fx=fx, store_currency=currency,
            source_url=_image_url(data.get("url")), badge="CONSOLE",
            extra_terms=f"console jeu video {brand} {_text(data.get('type'))} "
                        + " ".join(str(x) for x in (specs.get("model_numbers") or [])[:3]),
        )
        if record:
            records.append(record)
    return records


FETCHERS = {
    "dummyjson": fetch_dummyjson,
    "fakestore": fetch_fakestore,
    "playstation": fetch_playstation,
    "openshelf": fetch_openshelf,
    "homegadgets": fetch_homegadgets,
    "arkivo": fetch_arkivo,
}


def sync_catalog(
    sources: tuple[str, ...] | list[str] | None = None,
    *,
    force: bool = False,
    timeout: float = DEFAULT_TIMEOUT,
) -> dict[str, Any]:
    """Synchronise les produits depuis les API gratuites vers la base locale.

    Les produits ajoutés manuellement par l'administrateur ne sont jamais supprimés.
    Si aucune source ne répond, CatalogError est levée et la base reste intacte.
    """
    from flask import current_app

    sources = tuple(sources) if sources else ALL_SOURCES
    unknown = set(sources) - set(FETCHERS)
    if unknown:
        raise CatalogError(f"Sources inconnues : {', '.join(sorted(unknown))}")

    state = db.session.get(CatalogState, 1)
    currency = current_app.config.get("STORE_CURRENCY", "XOF")
    now = datetime.now(timezone.utc)
    if (
        not force
        and state is not None
        and state.last_synced_at is not None
        and (now - state.last_synced_at) < timedelta(hours=SYNC_TTL_HOURS)
        and db.session.scalar(select(Product.id).limit(1)) is not None
    ):
        return {
            "status": "skipped",
            "synced_at": state.last_synced_at.isoformat(),
            "sources": list(sources),
            "errors": {},
            "imported": 0,
            "total_in_db": db.session.scalar(select(func.count(Product.id))),
        }

    try:
        fx = fetch_fx_rates(timeout)
        fx["store_currency"] = currency
    except CatalogError as exc:
        if currency != "USD":
            raise CatalogError(f"Taux de change indisponible : {exc}") from exc
        fx = {"base": "USD", "usd_to_xof": Decimal("1"), "cad_to_xof": Decimal("1"),
              "updated_at": None, "source_url": FX_URL, "store_currency": "USD"}

    fetched: list[dict[str, Any]] = []
    succeeded: list[str] = []
    errors: dict[str, str] = {}
    for source in sources:
        try:
            items = FETCHERS[source](fx=fx, currency=currency, timeout=timeout)
            fetched.extend(items)
            succeeded.append(source)
            logger.info("Catalogue %s : %d produits", source, len(items))
        except CatalogError as exc:
            logger.warning("Source %s indisponible : %s", source, exc)
            errors[source] = str(exc)

    if not succeeded:
        raise CatalogError("Aucune source gratuite n'est disponible : " + "; ".join(errors.values()))

    by_slug = {item["slug"]: item for item in fetched if item["name"] and item["price"] > 0}
    existing = {p.slug: p for p in db.session.scalars(select(Product).where(Product.slug.in_(by_slug))).all()}
    for slug, record in by_slug.items():
        product = existing.get(slug)
        if product is None:
            db.session.add(Product(**record))
        else:
            for key, value in record.items():
                setattr(product, key, value)

    # Retire uniquement les produits obsolètes des sources ayant répondu,
    # ainsi que les anciens produits de démonstration à image SVG locale.
    if len(sources) == len(ALL_SOURCES):
        imported_sources = {item["source"] for item in by_slug.values()}
        for product in db.session.scalars(select(Product).where(Product.source.in_(succeeded))).all():
            if product.source in imported_sources and product.slug not in by_slug:
                db.session.delete(product)
        for product in db.session.scalars(select(Product).where(Product.image_url.like("/products/%"))).all():
            db.session.delete(product)

    db.session.flush()
    state = state or CatalogState(id=1)
    state.last_synced_at = now
    state.status = "ok" if not errors else "partial"
    state.sources_json = json.dumps(
        [
            {
                "id": source,
                "name": SOURCES[source]["name"],
                "url": SOURCES[source]["url"],
                "currency": SOURCES[source]["currency"],
                "license": SOURCES[source]["license"],
                "count": sum(1 for item in fetched if item["source"] == source),
                "status": "ok" if source in succeeded else "error",
                "error": errors.get(source),
            }
            for source in sources
        ],
        ensure_ascii=False,
    )
    state.fx_json = json.dumps({
        key: str(value) if isinstance(value, Decimal) else value
        for key, value in fx.items()
    }, ensure_ascii=False)
    db.session.add(state)
    db.session.commit()

    return {
        "status": state.status,
        "synced_at": state.last_synced_at.isoformat(),
        "sources": succeeded,
        "errors": errors,
        "imported": len(by_slug),
        "total_in_db": db.session.scalar(select(func.count(Product.id))),
    }
