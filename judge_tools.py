# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "sentence-transformers",
#   "rapidfuzz",
# ]
# ///
"""Similarity metrics (Levenshtein and multilingual cosine) for translation evaluation."""

import argparse
import json
import sys
from functools import lru_cache
from pathlib import Path

from rapidfuzz.distance import Levenshtein
from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


@lru_cache(maxsize=1)
def _get_model() -> SentenceTransformer:
    return SentenceTransformer(MODEL_NAME)


def levenshtein_sim(a: str, b: str) -> float:
    """Normalized Levenshtein similarity: 1 - distance / max(len(a), len(b))."""
    max_len = max(len(a), len(b))
    if max_len == 0:
        return 1.0
    return 1.0 - Levenshtein.distance(a, b) / max_len


def cosine_sim(a: str, b: str) -> float:
    """Cosine similarity via dot product of normalized multilingual embeddings."""
    emb = _get_model().encode(
        [a, b],
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return float(emb[0] @ emb[1])


def evaluate(a: str, b: str) -> dict[str, float]:
    """Compute levenshtein_sim, cosine_sim, and cosine_dist for two texts."""
    lev = levenshtein_sim(a, b)
    cos = cosine_sim(a, b)
    return {
        "levenshtein_sim": round(lev, 6),
        "cosine_sim": round(cos, 6),
        "cosine_dist": round(1.0 - cos, 6),
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description="Compute Levenshtein and cosine similarity between two UTF-8 files."
    )
    parser.add_argument("file_a", type=Path, help="First UTF-8 text file")
    parser.add_argument("file_b", type=Path, help="Second UTF-8 text file")
    args = parser.parse_args()

    text_a = args.file_a.read_text(encoding="utf-8").strip()
    text_b = args.file_b.read_text(encoding="utf-8").strip()
    print(json.dumps(evaluate(text_a, text_b), indent=2))


if __name__ == "__main__":
    main()
