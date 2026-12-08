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


class Trace:
    """Trace en cours : identifiant (renvoyé au client pour l'évaluation) et sortie à enregistrer."""

    def __init__(self) -> None:
        self.id: str | None = None
        self._span: Any = None

    def output(self, value: Any) -> None:
        if self._span is not None:
            _safe(lambda: self._span.update(output=value))


@contextlib.contextmanager
def trace(name: str, user_id: str | None = None, tags: list[str] | None = None,
          input: Any = None) -> Iterator[Trace]:
    """Regroupe une requête en UNE trace nommée (span racine : étapes du graphe, appels au modèle et scores dessous),
    rattachée au compte par son identifiant opaque de l'IAM, jamais par son nom."""
    current = Trace()
    if not ENABLED:
        yield current
        return
    stack = contextlib.ExitStack()
    try:
        from langfuse import propagate_attributes
        stack.enter_context(propagate_attributes(trace_name=name, user_id=user_id, tags=[t for t in tags or [] if t]))
        current._span = stack.enter_context(get_client().start_as_current_observation(name=name, as_type="agent",
                                                                                        input=input))
        current.id = get_client().get_current_trace_id()
    except Exception as e:  # noqa: BLE001
        LOG.warning("Langfuse : %s", e)
    try:
        yield current
    finally:
        with contextlib.suppress(Exception):
            stack.close()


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
