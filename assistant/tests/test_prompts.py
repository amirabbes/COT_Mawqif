from mawqif_assistant import prompts


def test_chaque_prompt_versionne_correspond_au_fichier():
    """Modifier un prompt sans incrémenter sa version dans prompts/versions.json fait échouer ce test."""
    for name, entry in prompts.registry().items():
        p = prompts.local(name)
        assert prompts.sha256(p.text) == entry["sha256"], f"{name} modifié : incrémenter sa version et son sha256"
        assert p.version == entry["version"]


def test_sans_langfuse_le_prompt_local_est_utilise():
    p = prompts.get("assistant-qa")
    assert p.source == "local" and p.text.startswith("Tu es")
