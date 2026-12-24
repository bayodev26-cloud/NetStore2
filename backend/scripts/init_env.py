"""Crée les fichiers d'environnement locaux sans écraser les secrets existants."""

from pathlib import Path
import secrets
import sys

ROOT = Path(__file__).resolve().parents[1]
ENVIRONMENTS = ("development", "testing", "production")


def main() -> int:
    requested = sys.argv[1:] or list(ENVIRONMENTS)
    invalid = set(requested) - set(ENVIRONMENTS)
    if invalid:
        print(f"Environnements inconnus : {', '.join(sorted(invalid))}")
        return 2

    for name in requested:
        target = ROOT / f".env.{name}"
        example = ROOT / f".env.{name}.example"
        if target.exists():
            print(f"[conservé] {target.name} existe déjà")
            continue
        content = example.read_text(encoding="utf-8")
        if name != "testing":
            content = content.replace("CHANGE_ME_SECRET_KEY", secrets.token_urlsafe(48))
            content = content.replace("CHANGE_ME_JWT_SECRET_KEY", secrets.token_urlsafe(48))
        target.write_text(content, encoding="utf-8")
        target.chmod(0o600)
        print(f"[créé] {target.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
