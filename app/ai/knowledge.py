"""Search the company knowledge base (app/knowledge/*.md) so specialists answer with Contoso's
real procedures instead of generic advice.

Each `## ` section is one entry. Ranking is BM25, a standard keyword-relevance formula: fast,
free (no AI calls), and predictable. A minimum score keeps unrelated articles out of the prompt.
"""
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"
MIN_SCORE = 6.0         # below this, an entry isn't really about the question
SECOND_MIN_SCORE = 9.0  # a second entry must be clearly relevant on its own...
RELATIVE_CUTOFF = 0.6   # ...and score at least 60% of the best one
K1, B = 1.4, 0.75  # standard BM25 tuning

_WORD = re.compile(r"[a-z0-9]+")
# Common words, contractions (apostrophes are removed first), and generic help-desk words that say
# nothing about *which* problem it is ("it still doesn't work").
_STOP = set("""a an and are as at be but by can do does for from has have how i if in into is it its
me my no not of on or our so than that the their them then there these this to too up us was we what
when where which who will with you your yours im ive id youre isnt arent doesnt dont didnt wont cant
couldnt wasnt werent hasnt havent still just also again now any some something anything get got getting
work works working worked fix fixed help please thanks thank need tried try trying problem issue
same keep keeps one""".split())  # noqa: SIM905 (readable as prose)


@dataclass(frozen=True)
class Article:
    title: str
    body: str
    source: str  # file name, for tracing which entry was used
    keywords: str = ""


def terms(text: str) -> list[str]:
    text = re.sub(r"['\u2019]", "", text.lower())  # "doesn't" -> "doesnt", a stopword
    words = [w for w in _WORD.findall(text) if w not in _STOP and len(w) > 1]
    return [w[:-1] if len(w) > 4 and w.endswith("s") else w for w in words]  # light plural folding


@lru_cache(maxsize=1)
def _index():
    articles = []
    for path in sorted(KNOWLEDGE_DIR.glob("*.md")):
        if path.name == "README.md":
            continue
        for chunk in path.read_text(encoding="utf-8").split("\n## ")[1:]:
            title, _, rest = chunk.partition("\n")
            keywords, _, body = rest.partition("\n") if rest.startswith("Keywords:") else ("", "", rest)
            articles.append(Article(title.strip(), body.strip(), path.name, keywords.removeprefix("Keywords:")))
    # Titles and keywords describe what an entry is *about*, so they count three times as much as the body.
    docs = [Counter(terms(" ".join([a.title, a.keywords] * 3 + [a.body]))) for a in articles]
    df = Counter(term for doc in docs for term in doc)
    avg_len = sum(sum(d.values()) for d in docs) / max(len(docs), 1)
    return articles, docs, df, avg_len


def search(query: str, limit: int = 2) -> list[Article]:
    """The most relevant entries for `query`, best first (possibly none)."""
    articles, docs, df, avg_len = _index()
    n = len(articles)
    scored = []
    for article, doc in zip(articles, docs, strict=True):
        length = sum(doc.values())
        score = 0.0
        for term in set(terms(query)):
            if term in doc:
                idf = math.log(1 + (n - df[term] + 0.5) / (df[term] + 0.5))
                tf = doc[term]
                score += idf * tf * (K1 + 1) / (tf + K1 * (1 - B + B * length / avg_len))
        if score >= MIN_SCORE:
            scored.append((score, article))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    if not scored:
        return []
    best = scored[0][0]
    return [scored[0][1]] + [article for score, article in scored[1:limit]
                             if score >= max(SECOND_MIN_SCORE, best * RELATIVE_CUTOFF)]


def as_context(articles: list[Article]) -> str:
    return "\n\n".join(f"[{a.title}]\n{a.body}" for a in articles)
