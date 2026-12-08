"""
Clés Langfuse pour les scripts lancés sur la machine (publication des prompts, évaluation) : variables
d'environnement, sinon le fichier .env à la racine du projet. L'adresse interne au réseau Docker
(http://langfuse-web:3000) est remplacée par http://localhost:3000.
"""
import os
from pathlib import Path

ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"
NAMES = ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_HOST")


def load(env_file: Path = ROOT_ENV) -> bool:
    """Complète os.environ ; vrai si les deux clés sont disponibles."""
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            name, sep, value = line.strip().partition("=")
            if sep and name in NAMES and value and not os.environ.get(name):
                os.environ[name] = value
    if "langfuse-web" in os.environ.get("LANGFUSE_HOST", ""):
        os.environ["LANGFUSE_HOST"] = "http://localhost:3000"
    return bool(os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY"))
