"""Suivi des plaques d'une image à l'autre, vote et sens de passage.

Une lecture isolée peut être fausse (flou, reflet, plaque de biais). On suit donc chaque plaque dans la vidéo
(une « piste ») et on ne publie qu'une fois la même lecture obtenue plusieurs fois : au moins `votes_min` lectures
identiques, qui font au moins `part_min` des lectures valides de la piste. Une piste ne publie qu'un événement, et
une même plaque n'est pas republiée avant `delai_meme_plaque_s` (voiture arrêtée devant la barrière, piste perdue
puis retrouvée).

Sens : `entree` ou `sortie` pour une caméra par voie (cas habituel) ; `auto` pour une caméra qui voit les deux
sens : le déplacement de la plaque le long de `axe` donne le sens (`y+` : vers le bas de l'image = entrée).
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

Boite = tuple[int, int, int, int]  # x1, y1, x2, y2 en pixels

ENTREE, SORTIE = "vehicle_entered", "vehicle_exited"


@dataclass
class Lecture:
    boite: Boite
    plaque: str | None  # déjà au format « 123 TUN 4567 », None si illisible
    confiance: float = 0.0


@dataclass
class Evenement:
    type: str  # vehicle_entered | vehicle_exited
    plaque: str
    piste: int
    votes: int
    confiance: float  # moyenne des lectures retenues


@dataclass
class Piste:
    id: int
    boite: Boite
    depart: tuple[float, float]
    vu_a: float
    votes: Counter = field(default_factory=Counter)
    confiances: Counter = field(default_factory=Counter)  # somme des confiances par plaque
    lectures: int = 0  # lectures valides (au format tunisien)
    publiee: str | None = None  # type de l'événement publié
    plaque_publiee: str | None = None
    autres: Counter = field(default_factory=Counter)  # après publication : lectures d'une autre plaque
    autres_conf: Counter = field(default_factory=Counter)

    @property
    def centre(self) -> tuple[float, float]:
        return _centre(self.boite)

    def meilleure(self) -> tuple[str | None, int]:
        if not self.votes:
            return None, 0
        return self.votes.most_common(1)[0]


def _centre(b: Boite) -> tuple[float, float]:
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def _iou(a: Boite, b: Boite) -> float:
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def _proches(a: Boite, b: Boite) -> bool:
    """Même plaque dans deux images voisines : boîtes qui se recouvrent, ou centres à moins d'une largeur."""
    if _iou(a, b) >= 0.2:
        return True
    (ax, ay), (bx, by) = _centre(a), _centre(b)
    largeur = max(a[2] - a[0], b[2] - b[0])
    return abs(ax - bx) <= largeur and abs(ay - by) <= largeur


class Suivi:
    def __init__(self, votes_min: int = 3, part_min: float = 0.6, confiance_min: float = 0.5,
                 perdue_apres_s: float = 0.7, delai_meme_plaque_s: float = 60.0,
                 sens: str = "entree", axe: str = "y+"):
        if sens not in ("entree", "sortie", "auto"):
            raise ValueError("sens : entree, sortie ou auto")
        if axe not in ("x+", "x-", "y+", "y-"):
            raise ValueError("axe : x+, x-, y+ ou y-")
        self.votes_min, self.part_min, self.confiance_min = votes_min, part_min, confiance_min
        self.perdue_apres_s, self.delai = perdue_apres_s, delai_meme_plaque_s
        self.sens, self.axe = sens, axe
        self.pistes: list[Piste] = []
        self._dernier: dict[str, float] = {}  # plaque -> instant de la dernière publication
        self._prochain_id = 1

    def maj(self, lectures: list[Lecture], t: float) -> list[Evenement]:
        """Ajoute les lectures d'une image (instant t, en secondes) ; renvoie les événements à publier."""
        self.pistes = [p for p in self.pistes if t - p.vu_a <= self.perdue_apres_s]  # pistes perdues
        libres = list(self.pistes)
        for lec in lectures:
            piste = next((p for p in libres if _proches(p.boite, lec.boite)), None)
            if piste is None:
                piste = self._nouvelle(lec.boite, t)
            else:
                libres.remove(piste)
            piste.boite, piste.vu_a = lec.boite, t
            if not lec.plaque or lec.confiance < self.confiance_min:
                continue
            if piste.publiee and lec.plaque != piste.plaque_publiee:
                # Piste déjà publiée qui lit maintenant une autre plaque, plusieurs fois : une autre voiture a pris
                # la place de la première (même endroit de l'image). Nouvelle piste pour cette voiture.
                piste.autres[lec.plaque] += 1
                piste.autres_conf[lec.plaque] += lec.confiance
                if piste.autres[lec.plaque] >= self.votes_min:
                    self.pistes.remove(piste)
                    nouvelle = self._nouvelle(lec.boite, t)
                    nouvelle.votes[lec.plaque] = nouvelle.lectures = piste.autres[lec.plaque]
                    nouvelle.confiances[lec.plaque] = piste.autres_conf[lec.plaque]
                continue
            piste.votes[lec.plaque] += 1
            piste.confiances[lec.plaque] += lec.confiance
            piste.lectures += 1

        return [e for p in self.pistes if (e := self._decider(p, t))]

    def _nouvelle(self, boite: Boite, t: float) -> Piste:
        piste = Piste(self._prochain_id, boite, _centre(boite), t)
        self._prochain_id += 1
        self.pistes.append(piste)
        return piste

    def _decider(self, p: Piste, t: float) -> Evenement | None:
        if p.publiee:
            return None
        plaque, n = p.meilleure()
        if plaque is None or n < self.votes_min or n / p.lectures < self.part_min:
            return None
        type_ = self._sens(p)
        if type_ is None:
            return None  # sens encore inconnu : on attend que la plaque bouge
        p.publiee, p.plaque_publiee = type_, plaque
        avant = self._dernier.get(plaque)
        if avant is not None and t - avant < self.delai:
            return None  # même voiture, déjà publiée
        self._dernier[plaque] = t
        return Evenement(type_, plaque, p.id, n, p.confiances[plaque] / n)

    def _sens(self, p: Piste) -> str | None:
        if self.sens == "entree":
            return ENTREE
        if self.sens == "sortie":
            return SORTIE
        (x0, y0), (x1, y1) = p.depart, p.centre
        d = (x1 - x0) if self.axe[0] == "x" else (y1 - y0)
        if self.axe[1] == "-":
            d = -d
        largeur = p.boite[2] - p.boite[0]
        if abs(d) < 0.5 * largeur:
            return None
        return ENTREE if d > 0 else SORTIE
