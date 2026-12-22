"""Module V: Uncertainty Handling via Fuzzy Logic Membership, OOD Guards & Confidence Thresholds."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any

GENERIC_WORDS = {
    "a", "an", "the", "is", "am", "are", "was", "were", "be", "my", "me", "i",
    "you", "your", "not", "no", "yes", "to", "of", "in", "on", "for", "with",
    "and", "or", "good", "bad", "very", "too", "so", "please", "can", "do",
    "what", "how", "who", "when", "where", "which", "this", "that", "it",
    "today", "yesterday", "tomorrow", "really", "just", "having", "get", "got",
}

GREETING_BLOCKER_WORDS = {
    "not", "no", "bad", "sick", "unwell", "health", "fever", "pain", "ill",
    "doctor", "medical", "stress", "stressed", "problem", "issue", "help",
    "failed", "fail", "backlog", "syllabus", "exam", "fee", "fees", "route",
    "library", "hostel", "wifi", "scholarship", "internship", "leave", "attendance",
}


def normalize_text(text: str) -> str:
    """Lowercase and remove punctuation for clean token comparison."""
    return re.sub(r"[^a-z0-9\s]", " ", text.lower()).strip()


def fuzzy_membership(query: str, pattern: str) -> float:
    """
    Compute a fuzzy set membership score in [0.0, 1.0].
    Blends sequence similarity (handles typos) with content-word matching so shared
    stopwords like 'my', 'is', or 'good' alone do not inflate unrelated scores.
    """
    q_norm = normalize_text(query)
    p_norm = normalize_text(pattern)
    if not q_norm or not p_norm:
        return 0.0

    seq_score = SequenceMatcher(None, q_norm, p_norm).ratio()
    q_tokens = set(q_norm.split())
    p_tokens = set(p_norm.split())

    if q_tokens and p_tokens:
        token_scores = [
            max(SequenceMatcher(None, qt, pt).ratio() for pt in p_tokens)
            for qt in q_tokens
        ]
        avg_token_match = sum(token_scores) / len(token_scores)
    else:
        avg_token_match = 0.0

    score = 0.45 * seq_score + 0.55 * avg_token_match

    # Content-token sanity check for multi-word queries
    q_content = [t for t in q_tokens if t not in GENERIC_WORDS]
    p_content = [t for t in p_tokens if t not in GENERIC_WORDS]
    if len(q_tokens) >= 3 and q_content and p_content:
        max_content_sim = max(
            SequenceMatcher(None, qc, pc).ratio()
            for qc in q_content
            for pc in p_content
        )
        if max_content_sim < 0.65:
            score *= 0.45

    return round(score, 4)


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
    raw_query: str = "",
    intent_patterns: list[str] | None = None,
) -> dict[str, Any]:
    """
    Combine OOD-calibrated Neural Network probabilities (Module IV) with Fuzzy Logic
    membership (Module V) and apply 3-tier uncertainty thresholding.
    """
    nn_top_intent, nn_top_prob = nn_ranked[0] if nn_ranked else ("", 0.0)
    fuzzy_intent, fuzzy_score, matched_pattern = fuzzy_best

    nn_map = dict(nn_ranked)
    candidates: list[tuple[str, float]] = []
    all_tags = set(nn_map.keys()) | ({fuzzy_intent} if fuzzy_intent else set())

    for tag in all_tags:
        p_nn = nn_map.get(tag, 0.0)
        mu_fuzzy = fuzzy_score if tag == fuzzy_intent else 0.0
        combined = 0.65 * p_nn + 0.35 * mu_fuzzy
        candidates.append((tag, round(combined, 4)))

    candidates.sort(key=lambda x: x[1], reverse=True)
    chosen_intent, combined_conf = candidates[0] if candidates else ("", 0.0)

    if fuzzy_score >= 0.85 and combined_conf < 0.65:
        chosen_intent = fuzzy_intent
        combined_conf = round(max(combined_conf, 0.72), 4)

    if nn_top_prob == 0.0 and fuzzy_score < 0.68:
        combined_conf = round(fuzzy_score * 0.45, 4)

    # Content-word sanity check: prevent generic filler words ('my', 'is', 'not', 'good', 'today')
    # from making unrelated sentences pass as 'confident'
    q_tokens = set(normalize_text(raw_query).split())
    q_content = [t for t in q_tokens if t not in GENERIC_WORDS and len(t) >= 3]
    if intent_patterns and len(q_tokens) >= 4 and q_content and combined_conf >= 0.34:
        pat_tokens = {
            pt
            for p in intent_patterns
            for pt in normalize_text(p).split()
            if pt not in GENERIC_WORDS and len(pt) >= 3
        }
        if pat_tokens:
            best_content_sim = max(
                SequenceMatcher(None, qc, pt).ratio()
                for qc in q_content
                for pt in pat_tokens
            )
            if best_content_sim < 0.72 and fuzzy_score < 0.60:
                combined_conf = round(combined_conf * 0.42, 4)

    # Prevent 'greeting' / 'goodbye' from hijacking longer problem/health/academic sentences
    if chosen_intent in ("greeting", "goodbye") and len(q_tokens) >= 4:
        if (q_tokens & GREETING_BLOCKER_WORDS) or fuzzy_intent not in ("greeting", "goodbye"):
            # Pick next best non-greeting candidate if reasonably strong, else demote to unknown
            alt = next(((t, s) for t, s in candidates if t not in ("greeting", "goodbye")), ("", 0.0))
            if alt[1] >= 0.36:
                chosen_intent, combined_conf = alt
            else:
                combined_conf = round(min(combined_conf, 0.25), 4)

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
        "nn_top_intent": nn_top_intent,
        "nn_confidence": round(nn_top_prob, 4),
        "fuzzy_intent": fuzzy_intent,
        "fuzzy_score": round(fuzzy_score, 4),
        "fuzzy_matched_pattern": matched_pattern,
        "top_candidates": candidates[:3],
    }
