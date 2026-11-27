"""Module V: Uncertainty Handling via Fuzzy Logic Membership & Confidence Thresholds."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any


def normalize_text(text: str) -> str:
    """Lowercase and remove punctuation for clean token comparison."""
    return re.sub(r"[^a-z0-9\s]", " ", text.lower()).strip()


def fuzzy_membership(query: str, pattern: str) -> float:
    """
    Compute a fuzzy set membership score in [0.0, 1.0].
    Blends sequence similarity (handles typos) with token Jaccard overlap.
    """
    q_norm = normalize_text(query)
    p_norm = normalize_text(pattern)
    if not q_norm or not p_norm:
        return 0.0

    seq_score = SequenceMatcher(None, q_norm, p_norm).ratio()
    q_tokens = set(q_norm.split())
    p_tokens = set(p_norm.split())

    # Also compute best per-token fuzzy match so single typos like 'fess' -> 'fees' still score well
    if q_tokens and p_tokens:
        token_scores = [
            max(SequenceMatcher(None, qt, pt).ratio() for pt in p_tokens)
            for qt in q_tokens
        ]
        avg_token_match = sum(token_scores) / len(token_scores)
    else:
        avg_token_match = 0.0

    return round(0.45 * seq_score + 0.55 * avg_token_match, 4)


def best_fuzzy_intent(query: str, intents: list[dict[str, Any]]) -> tuple[str, float, str]:
    """Find the intent whose training pattern has the highest fuzzy membership score."""
    best_tag = ""
    best_score = 0.0
    best_pattern = ""

    for intent in intents:
        tag = intent["tag"]
        for pattern in intent.get("patterns", []):
            score = fuzzy_membership(query, pattern)
            if score > best_score:
                best_score = score
                best_tag = tag
                best_pattern = pattern

    return best_tag, best_score, best_pattern


def decide_with_uncertainty(
    nn_ranked: list[tuple[str, float]],
    fuzzy_best: tuple[str, float, str],
) -> dict[str, Any]:
    """
    Combine Neural Network posterior probabilities (Module IV) with Fuzzy Logic
    membership (Module V) and apply 3-tier uncertainty thresholding.
    """
    nn_top_intent, nn_top_prob = nn_ranked[0] if nn_ranked else ("", 0.0)
    fuzzy_intent, fuzzy_score, matched_pattern = fuzzy_best

    # Build combined confidence across candidate intents
    nn_map = dict(nn_ranked)
    candidates: list[tuple[str, float]] = []
    all_tags = set(nn_map.keys()) | ({fuzzy_intent} if fuzzy_intent else set())

    for tag in all_tags:
        p_nn = nn_map.get(tag, 0.0)
        mu_fuzzy = fuzzy_score if tag == fuzzy_intent else 0.0
        # Weighted belief fusion (NN carries primary semantic weight; fuzzy rescues typos)
        combined = 0.65 * p_nn + 0.35 * mu_fuzzy
        candidates.append((tag, round(combined, 4)))

    candidates.sort(key=lambda x: x[1], reverse=True)
    chosen_intent, combined_conf = candidates[0] if candidates else ("", 0.0)

    # Strong exact/near-exact fuzzy rescue when NN is uncertain on short typo queries
    if fuzzy_score >= 0.85 and combined_conf < 0.65:
        chosen_intent = fuzzy_intent
        combined_conf = round(max(combined_conf, 0.72), 4)

    # If the Neural Network saw zero vocabulary tokens AND fuzzy match is weak, mark unknown
    if nn_top_prob == 0.0 and fuzzy_score < 0.68:
        combined_conf = round(fuzzy_score * 0.45, 4)

    if combined_conf >= 0.58:
        tier = "confident"
    elif combined_conf >= 0.34:
        tier = "ambiguous"
    else:
        tier = "unknown"

    return {
        "chosen_intent": chosen_intent,
        "confidence": combined_conf,
        "decision_tier": tier,
        "top_candidates": candidates[:3],
        "nn_top_intent": nn_top_intent,
        "nn_confidence": round(nn_top_prob, 4),
        "fuzzy_intent": fuzzy_intent,
        "fuzzy_score": round(fuzzy_score, 4),
        "fuzzy_matched_pattern": matched_pattern,
    }
