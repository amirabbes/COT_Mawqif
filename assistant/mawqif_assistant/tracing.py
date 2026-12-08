"""
LLMOps avec Langfuse : traces de chaque question (étapes du graphe, appels au modèle, jetons consommés), version du
prompt utilisée par chaque génération, scores (contrôles automatiques, évaluation eval/evaluer.py).

Actif seulement si LANGFUSE_PUBLIC_KEY et LANGFUSE_SECRET_KEY sont définies (LANGFUSE_HOST pour une instance
auto-hébergée : voir docker-compose, profil « llmops »). Sinon toutes les fonctions ne font rien.
"""
import contextlib
import contextvars
import logging
import os
from typing import Any, Callable, Iterator

ENABLED = bool(os.environ.get("LANGFUSE_PUBLIC_KEY") and os.environ.get("LANGFUSE_SECRET_KEY"))
LOG = logging.getLogger(__name__)

if ENABLED:
    from langfuse import get_client, observe
else:
    get_client = None  # type: ignore[assignment]

    def observe(func: Callable | None = None, **_: Any):  # type: ignore[no-redef]
        if func is not None:
            return func
        return lambda f: f

# Prompt utilisé par l'appel au modèle en cours (posé par le graphe, lu par record_generation).
_current_prompt: contextvars.ContextVar[Any] = contextvars.ContextVar("prompt", default=None)


@contextlib.contextmanager
def using_prompt(prompt: Any) -> Iterator[None]:
    token = _current_prompt.set(prompt)
    try:
        yield
    finally:
        _current_prompt.reset(token)


def _safe(action: Callable[[], Any]) -> None:
    """Langfuse ne doit jamais faire échouer une réponse."""
    if not ENABLED:
        return
    try:
        action()
    except Exception as e:  # noqa: BLE001
        LOG.warning("Langfuse : %s", e)


def record_generation(**fields: Any) -> None:
    """Complète l'observation « generation » en cours (modèle, jetons, version du prompt...)."""
    prompt = _current_prompt.get()
    if prompt is not None:
        fields.setdefault("metadata", {})
        fields["metadata"] = {**fields["metadata"], "prompt": prompt.name, "prompt_version": prompt.version,
                              "prompt_source": prompt.source}
        if prompt.client is not None:
            fields["prompt"] = prompt.client
    _safe(lambda: get_client().update_current_generation(**fields))


@contextlib.contextmanager
def trace(name: str, user_id: str | None = None, tags: list[str] | None = None) -> Iterator[None]:
    """Regroupe une requête en une trace nommée, rattachée au compte (identifiant opaque de l'IAM, jamais le nom)."""
    if not ENABLED:
        yield
        return
    try:
        from langfuse import propagate_attributes
        manager = propagate_attributes(trace_name=name, user_id=user_id, tags=tags)
        manager.__enter__()
    except Exception as e:  # noqa: BLE001
        LOG.warning("Langfuse : %s", e)
        yield
        return
    try:
        yield
    finally:
        with contextlib.suppress(Exception):
            manager.__exit__(None, None, None)


def score(name: str, value: float | str, comment: str | None = None) -> None:
    """Score de la trace en cours (ex. « reponse_controlee » = 0 si un contrôle a remplacé la réponse du modèle)."""
    _safe(lambda: get_client().score_current_trace(name=name, value=value, comment=comment))


def current_trace_id() -> str | None:
    if not ENABLED:
        return None
    try:
        return get_client().get_current_trace_id()
    except Exception:  # noqa: BLE001
        return None


def flush() -> None:
    _safe(lambda: get_client().flush())
