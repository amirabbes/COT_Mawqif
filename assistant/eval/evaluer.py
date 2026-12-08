"""
Évaluation de l'assistant sur un jeu de questions (eval/cas.json) : chaque réponse doit contenir certains mots et
ne pas en contenir d'autres. Appelle le service réel (modèle compris) : à lancer avant/après chaque changement
du règlement, du graphe ou du modèle, pour vérifier qu'on n'a rien cassé.

    python eval/evaluer.py                       # service local http://localhost:8090, compte admin (non limité)
    python eval/evaluer.py --url http://... --user admin --password admin12345

« {libres} » dans un cas est remplacé par le nombre de places libres actuel (lu sur l'API).

LLMOps : si Langfuse est configuré (clés dans .env, service lancé avec le profil llmops), chaque réponse porte
l'identifiant de sa trace ; le script y attache le score « eval_mots_cles » (1 réussi, 0 échoué, avec le motif),
filtrable dans Langfuse par version du prompt et du modèle. --sans-langfuse pour ne rien envoyer.
"""
import argparse
import json
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower().replace(" ", " ").replace(" ", " "))
    return "".join(c for c in text if not unicodedata.combining(c))


def post(url: str, body: dict, token: str | None = None) -> dict:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, json.dumps(body).encode("utf-8"), headers)
    with urllib.request.urlopen(request, timeout=180) as response:
        return json.load(response)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8090/v1")
    parser.add_argument("--api", default="http://localhost:8081/api/v1")
    parser.add_argument("--iam", default="http://localhost:8081/iam/v1")
    parser.add_argument("--user", default="admin")
    parser.add_argument("--password", default="admin12345")
    parser.add_argument("--cas", default=str(Path(__file__).with_name("cas.json")))
    parser.add_argument("--sortie", help="fichier où écrire le détail (UTF-8)")
    parser.add_argument("--sans-langfuse", action="store_true", help="ne pas envoyer les scores à Langfuse")
    args = parser.parse_args()

    langfuse = None
    if not args.sans_langfuse:
        from mawqif_assistant import langfuse_env
        if langfuse_env.load():
            from langfuse import get_client
            langfuse = get_client()

    token = post(f"{args.iam}/auth/token", {"grant_type": "password", "client_id": "admin-app",
                                            "username": args.user, "password": args.password})["access_token"]
    with urllib.request.urlopen(f"{args.api}/parkings", timeout=10) as response:
        free = sum(max(p.get("freeSlots", 0), 0) for p in json.load(response))
    health = json.load(urllib.request.urlopen(f"{args.url}/health", timeout=10))

    cases = json.loads(Path(args.cas).read_text(encoding="utf-8"))
    lines, passed, total_time, scored = [], 0, 0.0, 0
    for case in cases:
        start = time.monotonic()
        try:
            r = post(f"{args.url}/ask", {"question": case["question"]}, token)
            answer, mode, trace_id = r["answer"], r["mode"], r.get("traceId")
        except urllib.error.HTTPError as e:
            answer, mode, trace_id = f"HTTP {e.code}", "erreur", None
        elapsed = time.monotonic() - start
        total_time += elapsed
        must = [w.replace("{libres}", str(free)) for w in case.get("contient", [])]
        missing = [w for w in must if norm(w) not in norm(answer)]
        forbidden = [w for w in case.get("exclut", []) if norm(w) in norm(answer)]
        ok = not missing and not forbidden and mode != "erreur"
        passed += ok
        if langfuse is not None and trace_id:
            langfuse.create_score(name="eval_mots_cles", value=1 if ok else 0, trace_id=trace_id, data_type="NUMERIC",
                                  comment=None if ok else (f"manque {missing} " if missing else "") +
                                  (f"interdit {forbidden}" if forbidden else ""))
            scored += 1
        status = "OK " if ok else "ÉCHEC"
        detail = (f" manque {missing}" if missing else "") + (f" interdit {forbidden}" if forbidden else "")
        lines.append(f"{status} [{mode:9}] {elapsed:4.1f}s  {case['question']}{detail}")
        if not ok:
            lines.append("      → " + answer.replace("\n", "\n        "))

    summary = (f"\nScore : {passed}/{len(cases)} ({100 * passed / len(cases):.0f} %) — modèle {health.get('provider')}"
               f" {health.get('model')} — {total_time / len(cases):.1f} s par question en moyenne")
    if langfuse is not None:
        langfuse.flush()
        summary += f"\nLangfuse : {scored} score(s) « eval_mots_cles » envoyés"
    report = "\n".join(lines) + summary
    if args.sortie:
        Path(args.sortie).write_text(report, encoding="utf-8")
    sys.stdout.buffer.write((report + "\n").encode("utf-8"))
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
