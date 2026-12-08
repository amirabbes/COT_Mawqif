"""Réglages lus dans les variables d'environnement (docker compose les fournit à partir du .env)."""
import os
from dataclasses import dataclass, field
from pathlib import Path


# docker compose transmet ANTHROPIC_API_KEY="" quand la clé n'est pas dans .env. Une valeur vide n'est pas une absence pour
# le SDK (il échouerait à la requête) : on la retire pour qu'il cherche ses autres identifiants ou lève CredentialsError (503).
for _name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
    if not os.environ.get(_name, "").strip():
        os.environ.pop(_name, None)


def _list(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


# Qui rédige la réponse :
#   ollama     : modèle local gratuit (par défaut llama3.2:3b), servi par Ollama sur la machine ;
#   anthropic  : Claude, payant (clé ANTHROPIC_API_KEY) ;
#   extractive : aucun modèle, les passages du règlement sont renvoyés tels quels (gratuit, partout).
# Si Ollama ne répond pas, l'assistant passe automatiquement en mode extractive.
PROVIDERS = ("ollama", "anthropic", "extractive")
_PROVIDER = os.environ.get("ASSISTANT_PROVIDER", "ollama").strip().lower()
_DEFAULT_MODEL = {"ollama": "llama3.2:3b", "anthropic": "claude-opus-5-5"}.get(_PROVIDER, "")


@dataclass(frozen=True)
class Settings:
    provider: str = _PROVIDER if _PROVIDER in PROVIDERS else "ollama"
    model: str = os.environ.get("ASSISTANT_MODEL", "").strip() or _DEFAULT_MODEL
    ollama_url: str = os.environ.get("OLLAMA_URL", "http://localhost:11434").rstrip("/")
    ollama_timeout: float = float(os.environ.get("OLLAMA_TIMEOUT", "120"))
    # Claude seulement : profondeur de réflexion (low suffit pour des questions courtes).
    effort: str = os.environ.get("ASSISTANT_EFFORT", "low")
    max_tokens: int = int(os.environ.get("ASSISTANT_MAX_TOKENS", "4000"))
    # Règlement indexé pour la recherche (RAG).
    knowledge_dir: Path = Path(os.environ.get("ASSISTANT_KNOWLEDGE_DIR", Path(__file__).resolve().parent.parent / "knowledge"))
    top_k: int = int(os.environ.get("ASSISTANT_TOP_K", "4"))
    # Backend Mawqif (lecture seule : GET /parkings).
    api_url: str = os.environ.get("MAWQIF_API_URL", "http://localhost:8081/api/v1").rstrip("/")
    # Jetons de l'IAM : même clé et même émetteur que iam-1.0.war.
    jwt_secret: str = os.environ.get("IAM_JWT_SECRET", "dev-only-change-me-iam-secret-0123456789")
    jwt_issuer: str = os.environ.get("IAM_JWT_ISSUER", "mawqif")
    auth_enabled: bool = os.environ.get("ASSISTANT_AUTH_ENABLED", "true").lower() != "false"
    # Coût maîtrisé : questions par compte et par fenêtre glissante.
    rate_limit: int = int(os.environ.get("ASSISTANT_RATE_LIMIT", "20"))
    rate_window_seconds: int = int(os.environ.get("ASSISTANT_RATE_WINDOW", "600"))
    cors_origins: list[str] = field(default_factory=lambda: _list(os.environ.get("CORS_ALLOWED_ORIGINS", "*")))


settings = Settings()
