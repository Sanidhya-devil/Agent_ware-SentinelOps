"""Fuzzy title matching and thresholding using rapidfuzz."""

import re
from typing import Optional
from rapidfuzz import fuzz


def normalize_title(title: str) -> str:
    """Normalize paper title by lowering case, removing punctuation, and collapsing whitespace."""
    if not title:
        return ""
    # Strip non-alphanumeric characters
    cleaned = re.sub(r"[^\w\s]", " ", title.lower())
    return " ".join(cleaned.split())


def calculate_title_similarity(title_a: Optional[str], title_b: Optional[str]) -> float:
    """Compute fuzzy token-set similarity ratio normalized between 0.0 and 1.0."""
    if not title_a or not title_b:
        return 0.0

    norm_a = normalize_title(title_a)
    norm_b = normalize_title(title_b)
    if not norm_a or not norm_b:
        return 0.0

    score = fuzz.token_set_ratio(norm_a, norm_b)
    return round(score / 100.0, 3)
