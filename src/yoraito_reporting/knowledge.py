"""Retrieval over the app's own documentation, for the AI assistant (a small, local RAG).

The documentation is a handful of Markdown files in ``knowledge/``. Each ``##`` section is one chunk. For a question we rank the
chunks with BM25 (a keyword scorer: rare words count more, long chunks do not win just by being long) and hand the best few to
the model as "APP KNOWLEDGE", so a "how do I upload a budget?" answer comes from what the app really has instead of from memory.

Why no embeddings or vector database: the whole guide is a few dozen short chunks, so keyword ranking is accurate enough, runs
offline, costs nothing, is deterministic (the same question always retrieves the same chunks, which makes it testable) and adds no
dependency. If the guide grows to hundreds of pages, replace :func:`retrieve` with an embedding search; the callers do not change.

This module only reads files from the package folder; it never reads the user's data.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

FOLDER = Path(__file__).with_name("knowledge")
K1, B = 1.5, 0.75                    # standard BM25 constants
MIN_SCORE = 1.2                      # below this nothing in the guide is really about the question
MIN_KNOWN = 0.6                      # at least this share of the question's words must occur somewhere in the guide
KEEP_RATIO = 0.5                    # drop chunks scoring far below the best one

# page id (the URL hash in the app) -> the words that name that page, used to prefer the guide section for the page on screen
PAGE_WORDS = {"overview": "overview", "score": "scorecard", "pl": "P&L budget vs actual favourable adverse", "analysis": "analysis run-rate",
              "bs": "balance sheet", "cf": "cash flow", "fx": "revenue FX exchange rate", "checks": "checks sign-off gate",
              "reports": "reports download export", "review": "review sign-off approve submit", "data": "data upload"}

_STOP = frozenset("""a an and are as at be been but by can could did do does for from had has have how i if in into is it its me my of on or
our please should so than that the their them then there these they this to up us was we were what when where which who why will with
would you your about any app tell show give need want get make use using mean means explain say says""".split())


@dataclass(frozen=True)
class Chunk:
    source: str          # file name, e.g. "data-and-uploads.md"
    title: str           # the "##" heading
    text: str            # heading + body, what the model sees


def stem(word: str) -> str:
    """A very light stemmer so upload / uploads / uploaded / uploading and approve / approved / approval-ish forms meet."""
    if len(word) > 3 and word.endswith("ies"):
        word = word[:-3] + "y"
    elif len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        word = word[:-1]
    for suffix in ("ing", "ed"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            word = word[: -len(suffix)]
            break
    if len(word) > 3 and word.endswith("e"):
        word = word[:-1]
    return word


def tokens(text: str) -> list[str]:
    return [stem(w) for w in re.findall(r"[a-z0-9&]+", text.lower()) if w not in _STOP and len(w) > 1]


@lru_cache(maxsize=4)
def _load(folder: Path) -> tuple[tuple[Chunk, ...], dict[str, float], float, tuple[Counter, ...]]:
    chunks: list[Chunk] = []
    for path in sorted(folder.glob("*.md")):
        body = path.read_text(encoding="utf-8")
        for part in re.split(r"(?m)^## ", body)[1:]:                # [0] is the file's own "# title" line
            title, _, rest = part.partition("\n")
            chunks.append(Chunk(path.name, title.strip(), f"{title.strip()}\n{rest.strip()}"))
    counts = tuple(Counter(tokens(c.title) * 3 + tokens(c.text)) for c in chunks)      # the title counts three times as much
    doc_freq: Counter = Counter()
    for c in counts:
        doc_freq.update(c.keys())
    n = len(chunks) or 1
    idf = {w: math.log(1 + (n - df + 0.5) / (df + 0.5)) for w, df in doc_freq.items()}
    avg = (sum(sum(c.values()) for c in counts) / n) or 1.0
    return tuple(chunks), idf, avg, counts


def chunks(folder: Path | None = None) -> tuple[Chunk, ...]:
    return _load(Path(folder or FOLDER))[0]


def retrieve(question: str, *, page: str = "", previous: str = "", k: int = 3, max_chars: int = 4500,
             folder: Path | None = None) -> list[Chunk]:
    """The best ``k`` sections of the guide for a question. ``previous`` is the person's earlier question (so a follow-up like
    "and how do I fix it?" still finds the right section) and ``page`` is the page on screen; both count for less than the question."""
    all_chunks, idf, avg, counts = _load(Path(folder or FOLDER))
    asked = Counter(tokens(question))
    for w in tokens(previous):
        asked[w] += 0.4
    if not asked or not all_chunks:
        return []
    if sum(1 for w in asked if w in idf) < MIN_KNOWN * len(asked):       # "capital of France": the guide does not know most of these words
        return []
    pages = Counter({w: 0.3 for w in tokens(PAGE_WORDS.get(page, ""))})   # the page on screen only breaks ties; it never pulls a section in alone

    def score(tf: Counter, length: int, weights: Counter) -> float:
        return sum(wt * idf.get(w, 0.0) * tf[w] * (K1 + 1) / (tf[w] + K1 * (1 - B + B * length / avg)) for w, wt in weights.items() if w in tf)

    scored = []
    for chunk, tf in zip(all_chunks, counts):
        length = sum(tf.values())
        about_it = score(tf, length, asked)
        if about_it > 0:
            scored.append((about_it + score(tf, length, pages), about_it, chunk))
    scored.sort(key=lambda s: -s[0])
    if not scored or max(s[1] for s in scored) < MIN_SCORE:
        return []
    best = scored[0][0]
    out, used = [], 0
    for total, _, chunk in scored[:k]:
        if total < best * KEEP_RATIO or (out and used + len(chunk.text) > max_chars):
            continue
        out.append(chunk)
        used += len(chunk.text)
    return out


def render(found: list[Chunk]) -> str:
    """The text block handed to the model."""
    return "\n\n".join(f"[{c.source} > {c.title}]\n{c.text}" for c in found)
