import re
from email_validator import EmailNotValidError, validate_email


def normalize_email(value: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 254:
        raise ValueError("Adresse e-mail invalide.")
    try:
        result = validate_email(value.strip(), check_deliverability=False)
        return result.normalized.lower()
    except EmailNotValidError as exc:
        raise ValueError("Adresse e-mail invalide.") from exc


def clean_text(value, field: str, max_length: int, *, required=True) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"Le champ {field} doit être du texte.")
    cleaned = value.strip()
    if required and not cleaned:
        raise ValueError(f"Le champ {field} est obligatoire.")
    if len(cleaned) > max_length:
        raise ValueError(f"Le champ {field} dépasse {max_length} caractères.")
    return cleaned


def validate_password(password: str) -> None:
    if not isinstance(password, str) or len(password) < 10 or len(password) > 128:
        raise ValueError("Le mot de passe doit contenir entre 10 et 128 caractères.")
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        raise ValueError("Le mot de passe doit contenir au moins une lettre et un chiffre.")
