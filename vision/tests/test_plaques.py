import pytest

from mawqif_vision import plaques


@pytest.mark.parametrize("ocr, attendu", [
    ("123T4567", "123 TUN 4567"),
    ("10T10", "10 TUN 10"),
    ("9T248", "9 TUN 248"),
    ("173T43", "173 TUN 43"),
    ("123T4567_", "123 TUN 4567"),  # caractère de remplissage du modèle
    (" 123t4567 ", "123 TUN 4567"),
])
def test_lecture_tunisienne(ocr, attendu):
    assert plaques.depuis_ocr(ocr) == attendu


@pytest.mark.parametrize("ocr", [
    None, "", "1234567",          # mot تونس non lu : on ne sait pas où couper
    "1234T567",                   # série de 4 chiffres
    "123T45678",                  # numéro de 5 chiffres
    "023T4567", "123T0456",       # zéro en tête
    "123J4567", "AB123CD",        # autre format (plaque étrangère, RS...)
    "123TT4567",
])
def test_lecture_refusee(ocr):
    assert plaques.depuis_ocr(ocr) is None


def test_aller_retour():
    assert plaques.vers_ocr("123 TUN 4567") == "123T4567"
    assert plaques.depuis_ocr(plaques.vers_ocr("88 TUN 3685")) == "88 TUN 3685"
    with pytest.raises(ValueError):
        plaques.vers_ocr("123-TU-4567")


def test_est_valide():
    assert plaques.est_valide("123 TUN 4567")
    assert not plaques.est_valide("123TUN4567")
    assert not plaques.est_valide(None)
