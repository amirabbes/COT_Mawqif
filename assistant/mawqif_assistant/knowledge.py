"""
Base de connaissances (le « R » de RAG) : le règlement est découpé par section, puis classé par BM25.

BM25 est un classement par mots-clés : pas de base vectorielle ni de seconde clé d'API, et largement suffisant
pour un règlement de quelques pages. Les accents et la casse sont ignorés (« réservation » = « reservation »).
"""
import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

# Mots trop fréquents pour aider au classement.
STOPWORDS = set("""
a au aux avec ce ces cet cette d dans de des du elle en est et il je l la le les leur lui ma mais me mes moi mon
ne nos notre nous on ou par pas pour qu que qui sa se ses si son sur ta te tes toi ton tu un une vos votre vous y
est sont etre avoir ai as avons avez ont fait faut peut peux puis-je combien quel quelle quels quelles comment
""".split())


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def stem(word: str) -> str:
    """Racine grossière du français : « gratuitement », « gratuites » et « gratuit » donnent « gratuit »."""
    for suffix in ("ement", "s", "e"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            word = word[: -len(suffix)]
    return word


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", normalize(text))
    return [stem(w) for w in words if w not in STOPWORDS and len(w) > 1]


@dataclass(frozen=True)
class Chunk:
    source: str   # fichier
    title: str    # titre de la section
    text: str
    # Mots-clés de recherche (commentaire « <!-- mots-clés : ... --> ») : indexés, jamais montrés.
    keywords: str = ""

    @property
    def label(self) -> str:
        return f"{self.source} > {self.title}"


KEYWORDS = re.compile(r"^<!--\s*mots-cl[ée]s\s*:(.*)-->\s*$", re.IGNORECASE)


def load_chunks(directory: Path) -> list[Chunk]:
    """Une section « ## Titre » = un extrait. Le titre est répété dans le texte indexé (il porte du sens)."""
    chunks: list[Chunk] = []
    for path in sorted(directory.glob("*.md")):
        title, lines, keywords = None, [], ""
        for line in path.read_text(encoding="utf-8").splitlines() + ["## "]:
            if line.startswith("## "):
                if title and any(l.strip() for l in lines):
                    chunks.append(Chunk(path.name, title, "\n".join(lines).strip(), keywords))
                title, lines, keywords = line[3:].strip(), [], ""
            elif title is not None:
                match = KEYWORDS.match(line.strip())
                if match:
                    keywords = match.group(1).strip()
                else:
                    lines.append(line)
    return chunks


class Index:
    """Index BM25 (k1 = 1,5 ; b = 0,75, les valeurs usuelles)."""

    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.k1, self.b = k1, b
        self.docs = [Counter(tokenize(c.title + " " + c.title + " " + c.keywords + " " + c.text)) for c in chunks]
        self.lengths = [sum(d.values()) for d in self.docs]
        self.avg = sum(self.lengths) / max(1, len(self.lengths))
        df = Counter(term for d in self.docs for term in d)
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, k: int = 4) -> list[tuple[Chunk, float]]:
        terms = tokenize(query)
        scored = []
        for chunk, doc, length in zip(self.chunks, self.docs, self.lengths):
            score = 0.0
            for t in terms:
                f = doc.get(t, 0)
                if f:
                    score += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * length / self.avg))
            if score > 0:
                scored.append((chunk, score))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:k]
