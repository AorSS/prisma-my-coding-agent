"""Zero-Dependency Pure-Python BM25 Ranking Engine (supports English words + Thai/Unicode character n-grams)."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Callable

_WORD_RE = re.compile(r"[a-zA-Z0-9_]+")
_NON_ASCII_RE = re.compile(r"[^\x00-\x7F]+")


def tokenize_multilingual(text: str) -> list[str]:
    """Tokenize mixed English + Thai/CJK text without any external NLP library."""
    low = (text or "").lower()
    tokens: list[str] = _WORD_RE.findall(low)
    # Add overlapping 3-char n-grams for non-ASCII scripts (Thai, CJK, etc.) so space-less queries match accurately
    for chunk in _NON_ASCII_RE.findall(low):
        clean = chunk.strip()
        if len(clean) <= 3:
            if clean:
                tokens.append(clean)
        else:
            for i in range(len(clean) - 2):
                tokens.append(clean[i : i + 3])
    return tokens


def rank_bm25(
    query: str,
    items: list[Any],
    text_fn: Callable[[Any], str],
    limit: int = 15,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[tuple[float, Any]]:
    """Return top `limit` (score, item) pairs ranked by Okapi BM25 relevance."""
    q_tokens = tokenize_multilingual(query)
    if not q_tokens or not items:
        return []

    doc_tokens: list[list[str]] = [tokenize_multilingual(text_fn(it)) for it in items]
    n_docs = len(doc_tokens)
    avg_dl = sum(len(d) for d in doc_tokens) / max(1, n_docs)

    df: Counter[str] = Counter()
    for d in doc_tokens:
        for tok in set(d):
            df[tok] += 1

    q_unique = list(dict.fromkeys(q_tokens))
    scored: list[tuple[float, Any]] = []
    q_low = query.strip().lower()

    for idx, (item, d) in enumerate(zip(items, doc_tokens)):
        if not d:
            continue
        tf = Counter(d)
        dl = len(d)
        score = 0.0
        for tok in q_unique:
            f = tf.get(tok, 0)
            if f == 0:
                continue
            idf = math.log((n_docs - df[tok] + 0.5) / (df[tok] + 0.5) + 1.0)
            score += idf * ((f * (k1 + 1.0)) / (f + k1 * (1.0 - b + b * dl / max(1.0, avg_dl))))
        # Small exact-phrase bonus
        if q_low and q_low in text_fn(item).lower():
            score += 2.0
        if score > 0.0:
            scored.append((score, item))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return scored[: max(1, limit)]
