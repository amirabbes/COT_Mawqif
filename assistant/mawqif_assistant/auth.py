"""
Vérification des jetons d'accès émis par le service IAM (JWT HS256, voir JwtService.java).
Mêmes contrôles que le backend : en-tête exact (refuse alg=none), signature, émetteur, type "access", expiration.
"""
import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass

_HEADER = base64.urlsafe_b64encode(b'{"alg":"HS256","typ":"JWT"}').rstrip(b"=").decode()


@dataclass(frozen=True)
class Caller:
    subject: str
    username: str
    # Masque de rôles de l'IAM (Role.java) : DRIVER = 1, OPERATOR = 2, ADMIN = 4.
    roles: int = 0

    @property
    def is_admin(self) -> bool:
        return bool(self.roles & 4)


def _b64decode(part: str) -> bytes:
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


def verify(token: str | None, secret: str, issuer: str, now: float | None = None) -> Caller | None:
    """Retourne l'appelant si le jeton est valide, sinon None (sans dire pourquoi)."""
    try:
        if not token:
            return None
        parts = token.split(".")
        if len(parts) != 3 or parts[0] != _HEADER:
            return None
        expected = hmac.new(secret.encode(), f"{parts[0]}.{parts[1]}".encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64decode(parts[2])):
            return None
        claims = json.loads(_b64decode(parts[1]))
        if claims.get("iss") != issuer or claims.get("typ") != "access":
            return None
        if int(claims["exp"]) <= (now if now is not None else time.time()):
            return None
        return Caller(str(claims["sub"]), str(claims.get("preferred_username", "")), int(claims.get("roles", 0)))
    except (ValueError, KeyError, TypeError):
        return None
