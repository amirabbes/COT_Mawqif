"""
Publie les prompts de prompts/ dans Langfuse (gestion des versions de prompts, LLMOps).

    python scripts/publier_prompts.py            # depuis assistant/, Langfuse démarré (profil llmops)

Pour chaque prompt : si le texte diffère de la version d'étiquette « production » dans Langfuse, une nouvelle version
est créée avec cette étiquette (Langfuse numérote lui-même les versions ; le message de version rappelle la version
et l'empreinte locales de prompts/versions.json). Sinon rien n'est publié. L'assistant lit ensuite la version
« production » (cache de 60 s) : un prompt peut être corrigé ou remis à une version antérieure depuis l'interface de
Langfuse, sans redéployer.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mawqif_assistant import langfuse_env, prompts  # noqa: E402


def main() -> int:
    if not langfuse_env.load():
        print("Clés Langfuse absentes (LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY) : voir .env.example.")
        return 1
    from langfuse import get_client
    client = get_client()
    if not client.auth_check():
        print("Langfuse refuse les clés ou ne répond pas.")
        return 1
    for name, entry in prompts.registry().items():
        local = prompts.local(name)
        try:
            current = client.get_prompt(name, label="production", cache_ttl_seconds=0)
            same = current.prompt == local.text
        except Exception:  # noqa: BLE001 - prompt pas encore publié
            current, same = None, False
        if same:
            print(f"{name:18} inchangé (Langfuse v{current.version})")
            continue
        created = client.create_prompt(name=name, prompt=local.text, labels=["production"],
                                       tags=["mawqif"], type="text",
                                       commit_message=f"local v{entry['version']} sha256 {entry['sha256'][:12]} : {entry['usage']}")
        print(f"{name:18} publié : Langfuse v{created.version} (local v{entry['version']})")
    client.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
