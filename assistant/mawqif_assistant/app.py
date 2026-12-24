"""
Service HTTP de l'assistant (compte connecté obligatoire) :
- POST /v1/ask : question sur le règlement, les tarifs, les places ;
- POST /v1/explain : explication d'une notification (automobiliste) ou d'une alerte (exploitant) ;
- POST /v1/report : rapport d'exploitation (exploitant, administrateur) ;
- GET /v1/health.
L'assistant ne fait que lire : il n'ouvre pas la barrière, ne modifie ni réservation ni compte.
Lancer en local :  uvicorn mawqif_assistant.app:app --port 8090
"""
import time
from collections import defaultdict, deque

import anthropic
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import explain as explainer, mawqif_api, report as reporter, tracing
from .auth import Caller, verify
from .config import settings
from .graph import Llm, LlmUnavailable, build_graph, make_llm
from .knowledge import Index, load_chunks
from .live import fetch_parkings

app = FastAPI(title="Assistant Mawqif", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST"],
                   allow_headers=["Authorization", "Content-Type"])

index = Index(load_chunks(settings.knowledge_dir))
_graph = None
_llm: list = []
_calls: dict[str, deque[float]] = defaultdict(deque)


class Turn(BaseModel):
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=2000)


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    # Derniers échanges affichés dans la conversation (pour les questions de suivi).
    history: list[Turn] = Field(default_factory=list, max_length=8)


class Source(BaseModel):
    n: int
    title: str


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]
    usedLiveData: bool
    # "generated" : rédigée par le modèle ; "computed" : calculée par le code (prix, causes d'un refus, salutation) ;
    # "extract" : passages du règlement (sans modèle, modèle indisponible ou réponse coupée).
    mode: str
    # Identifiant de la trace Langfuse (null si LLMOps désactivé) : eval/evaluer.py y attache son score.
    traceId: str | None = None


def graph():
    global _graph
    if _graph is None:  # créé au premier appel : le service démarre même sans clé d'API
        _graph = build_graph(settings, index, make_llm(settings), lambda: fetch_parkings(settings.api_url))
    return _graph


def llm() -> Llm | None:
    """Modèle partagé par /explain et /report ; une erreur du fournisseur devient LlmUnavailable (texte calculé)."""
    if not _llm:
        base = make_llm(settings)

        def safe(system: str, messages: list) -> tuple[str, str]:
            try:
                return base(system, messages)
            except (anthropic.AnthropicError, OSError) as e:
                raise LlmUnavailable(str(e)) from e
        _llm.append(safe if base is not None else None)
    return _llm[0]


def token_of(authorization: str | None) -> str:
    return authorization[7:].strip() if authorization and authorization.startswith("Bearer ") else ""


def caller_of(authorization: str | None) -> Caller:
    if not settings.auth_enabled:
        return Caller("anonymous", "anonymous")
    caller = verify(token_of(authorization) or None, settings.jwt_secret, settings.jwt_issuer)
    if caller is None:
        raise HTTPException(401, "Connectez-vous pour utiliser l'assistant.", headers={"WWW-Authenticate": "Bearer"})
    return caller


def check_rate(caller: Caller) -> None:
    """Refuse si le compte a déjà fait rédiger trop de réponses par le modèle dans la fenêtre glissante.
    Les comptes ADMIN ne sont pas limités (évaluation : eval/evaluer.py --user admin)."""
    if caller.is_admin:
        return
    now, calls = time.monotonic(), _calls[caller.subject]
    while calls and now - calls[0] > settings.rate_window_seconds:
        calls.popleft()
    if not calls:
        _calls.pop(caller.subject, None)
    if len(calls) >= settings.rate_limit:
        raise HTTPException(429, "Trop de questions d'affilée : réessayez dans quelques minutes.")


def record_call(caller: Caller) -> None:
    """Seules les réponses rédigées par le modèle comptent : prix calculés, salutations... ne coûtent rien."""
    now = time.monotonic()
    if len(_calls) > 500:   # purge les comptes inactifs pour borner la mémoire
        for subject, calls in list(_calls.items()):
            while calls and now - calls[0] > settings.rate_window_seconds:
                calls.popleft()
            if not calls:
                _calls.pop(subject, None)
    _calls[caller.subject].append(now)


def clean_history(turns: list[Turn]) -> list[dict[str, str]]:
    """Garde une alternance utilisateur / assistant qui commence par l'utilisateur et finit par l'assistant."""
    history = [t.model_dump() for t in turns]
    while history and history[0]["role"] != "user":
        history.pop(0)
    while history and history[-1]["role"] != "assistant":
        history.pop()
    out: list[dict[str, str]] = []
    for t in history:
        if out and out[-1]["role"] == t["role"]:
            out[-1] = t
        else:
            out.append(t)
    return out


@app.get("/v1/health")
def health():
    return {"status": "UP", "provider": settings.provider, "model": settings.model or None,
            "sections": len(index.chunks), "tracing": tracing.ENABLED}


@app.post("/v1/ask", response_model=AskResponse)
def ask(body: AskRequest, authorization: str | None = Header(default=None)):
    caller = caller_of(authorization)
    check_rate(caller)
    try:
        with tracing.trace("question", user_id=caller.subject, tags=["question"], input=body.question) as t:
            state = graph().invoke({"question": body.question.strip(), "history": clean_history(body.history)})
            t.output({"answer": state.get("answer"), "mode": state.get("mode")})
    except (anthropic.CredentialsError, anthropic.AuthenticationError):
        raise HTTPException(503, "Assistant non configuré : clé d'API Anthropic absente ou invalide.")
    except anthropic.RateLimitError:
        raise HTTPException(429, "L'assistant est très sollicité : réessayez dans un instant.")
    except (anthropic.APIConnectionError, anthropic.APIStatusError):
        raise HTTPException(503, "L'assistant est momentanément indisponible.")
    finally:
        tracing.flush()
    if state.get("mode") == "generated":
        record_call(caller)
    chunks = [] if state.get("refused") else state.get("chunks", [])
    return AskResponse(answer=state["answer"],
                       sources=[Source(n=i, title=c.title) for i, c in enumerate(chunks, 1)],
                       usedLiveData=bool(state.get("live")),
                       mode=state.get("mode", "generated"), traceId=t.id)


class ExplainRequest(BaseModel):
    # L'un ou l'autre : une notification (automobiliste) ou une alerte (exploitant, administrateur).
    notificationId: str | None = Field(default=None, max_length=64)
    alertId: str | None = Field(default=None, max_length=64)


class ExplainResponse(BaseModel):
    explanation: str
    actions: list[str]
    sources: list[str]
    mode: str
    promptVersion: int | None
    traceId: str | None = None


class ReportRequest(BaseModel):
    parkingId: str = Field(min_length=1, max_length=64)
    hours: int = Field(default=24, ge=1, le=720)


def api_get(path: str, authorization: str | None):
    try:
        return mawqif_api.get(settings.api_url, path, token_of(authorization))
    except mawqif_api.ApiError as e:
        raise HTTPException(e.status if e.status in (401, 403, 404) else 503, str(e)) from e


@app.post("/v1/explain", response_model=ExplainResponse)
def explain(body: ExplainRequest, authorization: str | None = Header(default=None)):
    """L'incident est lu dans l'API avec le jeton de l'appelant : chacun n'obtient que ce qu'il a le droit de voir."""
    caller = caller_of(authorization)
    if bool(body.notificationId) == bool(body.alertId):
        raise HTTPException(400, "Indiquez notificationId ou alertId.")
    check_rate(caller)
    if body.alertId:
        item, audience = api_get(f"/alerts/{mawqif_api.quote(body.alertId)}", authorization), "operator"
    else:
        found = [n for n in api_get("/notifications?limit=100", authorization) if n.get("id") == body.notificationId]
        if not found:
            raise HTTPException(404, "Notification introuvable.")
        item, audience = found[0], "driver"
    try:
        with tracing.trace("explication", user_id=caller.subject, tags=[audience, item.get("type", "")],
                           input={"type": item.get("type"), "audience": audience}) as t:
            result = explainer.explain(item, audience, index, llm())
            t.output(result)
    finally:
        tracing.flush()
    if result["mode"] == "generated":
        record_call(caller)
    return ExplainResponse(**result, traceId=t.id)


@app.post("/v1/report")
def report(body: ReportRequest, authorization: str | None = Header(default=None)):
    caller = caller_of(authorization)
    if settings.auth_enabled and not caller.roles & 6:   # OPERATOR (2) ou ADMIN (4)
        raise HTTPException(403, "Rapport réservé à l'exploitant et à l'administrateur.")
    check_rate(caller)
    pid = mawqif_api.quote(body.parkingId)
    parking = api_get(f"/parkings/{pid}", authorization)
    stats = api_get(f"/parkings/{pid}/stats?hours={body.hours}", authorization)
    forecast = api_get(f"/parkings/{pid}/forecast?hours=4", authorization)
    alerts = api_get(f"/alerts?parkingId={pid}&status=open&limit={reporter.ALERT_LIMIT}", authorization)
    try:
        with tracing.trace("rapport", user_id=caller.subject, tags=["rapport"],
                           input={"parkingId": body.parkingId, "hours": body.hours}) as t:
            result = reporter.build(parking, stats, forecast, alerts, body.hours, llm())
            t.output({"synthesis": result["synthesis"], "mode": result["mode"]})
    finally:
        tracing.flush()
    if result["mode"] == "generated":
        record_call(caller)
    return {**result, "traceId": t.id}
