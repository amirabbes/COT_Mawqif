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


def test_cles_langfuse_lues_dans_env(tmp_path, monkeypatch):
    from mawqif_assistant import langfuse_env
    for name in langfuse_env.NAMES:
        monkeypatch.delenv(name, raising=False)
    env = tmp_path / ".env"
    env.write_text("LANGFUSE_PUBLIC_KEY=pk-lf-x\nLANGFUSE_SECRET_KEY=sk-lf-y\nLANGFUSE_HOST=http://langfuse-web:3000\n",
                   encoding="utf-8")
    assert langfuse_env.load(env)
    import os
    assert os.environ["LANGFUSE_HOST"] == "http://localhost:3000"   # adresse Docker remplacée pour la machine
