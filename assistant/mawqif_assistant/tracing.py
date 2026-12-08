"""
LLMOps avec Langfuse, facultatif : actif seulement si LANGFUSE_PUBLIC_KEY et LANGFUSE_SECRET_KEY sont définies
(et LANGFUSE_HOST pour une instance auto-hébergée). Sinon les décorateurs ne font rien.
"""
import os
from typing import Any, Callable

ENABLED = bool(os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY"))

if ENABLED:
    from langfuse import get_client, observe
else:
    get_client = None  # type: ignore[assignment]

    def observe(func: Callable | None = None, **_: Any):  # type: ignore[no-redef]
        if func is not None:
            return func
        return lambda f: f


def record_generation(**fields: Any) -> None:
    """Complète l'observation « generation » en cours (modèle, jetons consommés...)."""
    if ENABLED:
        get_client().update_current_generation(**fields)


def flush() -> None:
    if ENABLED:
        get_client().flush()
