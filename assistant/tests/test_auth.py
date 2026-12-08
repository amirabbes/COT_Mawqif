import base64
import hashlib
import hmac
import json

from mawqif_assistant.auth import verify

SECRET = "test-secret-0123456789-0123456789"


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def token(claims: dict, secret: str = SECRET, header: bytes = b'{"alg":"HS256","typ":"JWT"}') -> str:
    unsigned = f"{b64(header)}.{b64(json.dumps(claims).encode())}"
    sig = hmac.new(secret.encode(), unsigned.encode(), hashlib.sha256).digest()
    return f"{unsigned}.{b64(sig)}"


CLAIMS = {"iss": "mawqif", "sub": "u1", "preferred_username": "driver", "typ": "access", "exp": 2_000}


def test_valid_token():
    caller = verify(token(CLAIMS), SECRET, "mawqif", now=1_000)
    assert caller and caller.username == "driver"


def test_rejects_bad_signature_expiry_type_issuer_and_alg():
    assert verify(token(CLAIMS, secret="other-secret-0123456789-012345"), SECRET, "mawqif", now=1_000) is None
    assert verify(token(CLAIMS), SECRET, "mawqif", now=3_000) is None
    assert verify(token({**CLAIMS, "typ": "refresh"}), SECRET, "mawqif", now=1_000) is None
    assert verify(token({**CLAIMS, "iss": "evil"}), SECRET, "mawqif", now=1_000) is None
    assert verify(token(CLAIMS, header=b'{"alg":"none","typ":"JWT"}'), SECRET, "mawqif", now=1_000) is None
    assert verify("not.a.token", SECRET, "mawqif") is None
    assert verify(None, SECRET, "mawqif") is None
