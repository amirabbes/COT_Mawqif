"""
Lecture de l'API Mawqif AVEC le jeton de l'appelant : c'est le backend qui décide de ce que chacun peut voir
(un automobiliste ne lit que ses notifications, seul l'exploitant lit les alertes et les KPI). L'assistant
n'a aucun droit propre et ne fait que des GET.
"""
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def get(api_url: str, path: str, token: str, timeout: float = 5.0) -> Any:
    request = urllib.request.Request(f"{api_url}{path}", headers={"Authorization": f"Bearer {token}",
                                                                 "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        raise ApiError(e.code, "accès refusé" if e.code in (401, 403) else "introuvable" if e.code == 404
                       else f"erreur {e.code} de l'API") from e
    except (OSError, ValueError) as e:
        raise ApiError(503, "API Mawqif injoignable") from e


def quote(value: str) -> str:
    return urllib.parse.quote(value, safe="")
