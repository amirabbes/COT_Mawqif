import pytest

from mawqif_vision.suivi import ENTREE, SORTIE, Lecture, Suivi

P = "123 TUN 4567"


def boite(x=100, y=100, w=120, h=30):
    return (x, y, x + w, y + h)


def passer(suivi, lectures_par_image, dt=0.1, t0=0.0):
    """Envoie une suite d'images ; renvoie tous les événements."""
    evts = []
    for i, lectures in enumerate(lectures_par_image):
        evts += suivi.maj(lectures, t0 + i * dt)
    return evts


def test_publie_apres_trois_lectures_identiques():
    s = Suivi(votes_min=3)
    evts = passer(s, [[Lecture(boite(), P, 0.9)]] * 2)
    assert evts == []
    evts = s.maj([Lecture(boite(), P, 0.9)], 0.3)
    assert len(evts) == 1
    e = evts[0]
    assert (e.type, e.plaque, e.votes) == (ENTREE, P, 3)
    assert e.confiance == pytest.approx(0.9)


def test_une_seule_publication_par_voiture():
    s = Suivi(votes_min=3)
    evts = passer(s, [[Lecture(boite(), P, 0.9)]] * 20)
    assert len(evts) == 1


def test_lectures_divergentes_attendent_la_majorite():
    s = Suivi(votes_min=3, part_min=0.6)
    lectures = [P, "123 TUN 4561", P, "123 TUN 4561", P]  # 3 sur 5 = 0,6
    evts = passer(s, [[Lecture(boite(), x, 0.9)] for x in lectures])
    assert [e.plaque for e in evts] == [P]
    s = Suivi(votes_min=3, part_min=0.7)
    assert passer(s, [[Lecture(boite(), x, 0.9)] for x in lectures]) == []


def test_illisible_et_peu_sur_ne_votent_pas():
    s = Suivi(votes_min=3, confiance_min=0.5)
    images = [[Lecture(boite(), None, 0.9)], [Lecture(boite(), P, 0.3)], [Lecture(boite(), P, 0.9)],
              [Lecture(boite(), P, 0.8)], [Lecture(boite(), None, 0.0)]]
    assert passer(s, images) == []
    assert s.maj([Lecture(boite(), P, 0.7)], 1.0)[0].plaque == P


def test_deux_voitures_dans_l_image():
    s = Suivi(votes_min=2)
    autre = "55 TUN 5173"
    images = [[Lecture(boite(x=50), P, 0.9), Lecture(boite(x=600), autre, 0.9)]] * 2
    assert sorted(e.plaque for e in passer(s, images)) == sorted([P, autre])


def test_meme_plaque_pas_republiee_avant_le_delai():
    s = Suivi(votes_min=2, perdue_apres_s=0.5, delai_meme_plaque_s=60)
    assert len(passer(s, [[Lecture(boite(), P, 0.9)]] * 2)) == 1
    s.maj([], 5.0)  # piste perdue (voiture cachée)
    assert s.pistes == []
    assert passer(s, [[Lecture(boite(), P, 0.9)]] * 3, t0=6.0) == []  # même voiture retrouvée
    assert len(passer(s, [[Lecture(boite(), P, 0.9)]] * 2, t0=120.0)) == 1  # plus tard : nouveau passage


def test_voiture_suivante_au_meme_endroit_sans_pause():
    """La voiture suivante arrive au même endroit avant que la piste soit perdue : nouvelle piste, nouveau passage."""
    s = Suivi(votes_min=3)
    autre = "138 TUN 9497"
    images = [[Lecture(boite(), P, 0.9)]] * 4 + [[Lecture(boite(), autre, 0.9)]] * 3
    evts = passer(s, images, dt=0.1)
    assert [e.plaque for e in evts] == [P, autre]
    assert evts[1].confiance == pytest.approx(0.9)
    assert evts[0].piste != evts[1].piste


def test_lecture_fausse_isolee_ne_coupe_pas_la_piste():
    s = Suivi(votes_min=3)
    images = [[Lecture(boite(), P, 0.9)]] * 3 + [[Lecture(boite(), "123 TUN 4561", 0.9)]] * 2 + [[Lecture(boite(), P, 0.9)]] * 5
    assert [e.plaque for e in passer(s, images)] == [P]


def test_sens_fixe_sortie():
    s = Suivi(votes_min=2, sens="sortie")
    assert passer(s, [[Lecture(boite(), P, 0.9)]] * 2)[0].type == SORTIE


@pytest.mark.parametrize("axe, pas, attendu", [("y+", 20, ENTREE), ("y+", -20, SORTIE),
                                               ("x-", -40, ENTREE), ("x+", -40, SORTIE)])
def test_sens_auto_selon_le_deplacement(axe, pas, attendu):
    s = Suivi(votes_min=2, sens="auto", axe=axe)
    images = []
    for i in range(6):
        d = i * pas
        images.append([Lecture(boite(x=300 + (d if axe[0] == "x" else 0), y=300 + (d if axe[0] == "y" else 0)), P, 0.9)])
    evts = passer(s, images)
    assert [e.type for e in evts] == [attendu]


def test_sens_auto_attend_que_la_voiture_bouge():
    s = Suivi(votes_min=2, sens="auto", axe="y+")
    assert passer(s, [[Lecture(boite(), P, 0.9)]] * 5) == []  # immobile : sens inconnu


def test_parametres_invalides():
    with pytest.raises(ValueError):
        Suivi(sens="gauche")
    with pytest.raises(ValueError):
        Suivi(axe="z+")
