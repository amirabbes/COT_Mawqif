"""
Prompts versionnés (LLMOps). Chaque prompt est un fichier de prompts/ ; prompts/versions.json donne son numéro de
version et l'empreinte SHA-256 de son texte. Modifier un prompt sans changer de version fait échouer les tests
(tests/test_prompts.py) : chaque changement est donc tracé, et on peut revenir à une version stable.

Avec Langfuse actif, le prompt est lu dans Langfuse (étiquette « production », mise en cache 60 s) : on peut changer
de version ou revenir en arrière depuis l'interface Langfuse sans redéployer. Le fichier local sert de repli si
Langfuse ne répond pas. scripts/publier_prompts.py envoie les fichiers locaux dans Langfuse.
"""
import hashlib
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import tracing

DIRECTORY = Path(__file__).resolve().parent.parent / "prompts"
LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class Prompt:
    name: str
    version: int
    text: str
    source: str             # "local" ou "langfuse"
    client: Any = None      # objet prompt de Langfuse, pour relier chaque génération à sa version


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def registry() -> dict[str, dict]:
    return json.loads((DIRECTORY / "versions.json").read_text(encoding="utf-8"))


def local(name: str) -> Prompt:
    text = (DIRECTORY / f"{name}.txt").read_text(encoding="utf-8")
    return Prompt(name, int(registry()[name]["version"]), text, "local")


def get(name: str) -> Prompt:
    fallback = local(name)
    if not tracing.ENABLED:
        return fallback
    try:
        client = tracing.get_client().get_prompt(name, label="production", fallback=fallback.text,
                                                 cache_ttl_seconds=60, fetch_timeout_seconds=3, max_retries=1)
        if getattr(client, "is_fallback", False):
            return fallback
        return Prompt(name, int(client.version), client.prompt, "langfuse", client)
    except Exception as e:  # noqa: BLE001 - Langfuse indisponible : on garde le prompt local
        LOG.warning("Prompt %s lu en local (Langfuse : %s)", name, e)
        return fallback
