"""Prix calculé par le code : même règle que le backend (AccessRules.fee)."""
from mawqif_assistant.tarif import duration_minutes, fee, price_fact


def test_durees_lues_dans_la_question():
    assert duration_minutes("Combien coûte 2 heures ?") == 120
    assert duration_minutes("combien pour 1h30") == 90
    assert duration_minutes("1 heure et 10 minutes") == 70
    assert duration_minutes("45 min") == 45
    assert duration_minutes("deux heures") == 120
    assert duration_minutes("une demi-heure") == 30
    assert duration_minutes("Reste-t-il des places ?") is None


def test_meme_regle_que_le_backend():
    assert fee(15) == 0           # 15 premières minutes gratuites
    assert fee(16) == 2           # puis heure commencée
    assert fee(60) == 2
    assert fee(61) == 4
    assert fee(180) == 6


def test_question_de_suivi_et_question_sans_prix():
    history = [{"role": "user", "content": "Combien coûte 2 heures ?"}, {"role": "assistant", "content": "4 dinars"}]
    assert "6 dinars" in price_fact("et pour 3 heures ?", history)
    assert price_fact("je reste 3 heures, il y a des places ?", []) is None
    assert "gratuit" in price_fact("10 minutes c'est gratuit ?", [])
