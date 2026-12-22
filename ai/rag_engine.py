"""Local Self-Owned Document RAG Engine (PDF/TXT/MD parsing + Hybrid BM25/TF-IDF Retrieval)."""

from __future__ import annotations

import io
import math
import re
from collections import Counter
from typing import Any

from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from data import db

MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB per uploaded document
MAX_PDF_PAGES = 80
CHUNK_SIZE = 520
CHUNK_OVERLAP = 90

STOPWORDS = {
    "the", "is", "are", "was", "were", "a", "an", "and", "or", "of", "to", "in",
    "for", "on", "with", "at", "by", "from", "what", "when", "where", "how",
    "which", "who", "whom", "tell", "me", "about", "please", "can", "you", "my",
    "this", "that", "these", "those", "it", "be", "have", "has", "do", "does",
}


def _tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if len(t) >= 2 and t not in STOPWORDS]


def _chunk_text(text: str, page_num: int) -> list[dict[str, Any]]:
    clean = re.sub(r"[ \t]+", " ", text).replace("\r\n", "\n")
    clean = re.sub(r"\n{3,}", "\n\n", clean).strip()
    if not clean:
        return []

    chunks: list[dict[str, Any]] = []
    start = 0
    idx = 0
    n = len(clean)
    while start < n:
        end = min(start + CHUNK_SIZE, n)
        if end < n:
            # Prefer breaking near sentence or newline boundary
            boundary = max(clean.rfind("\n", start + 220, end), clean.rfind(". ", start + 220, end))
            if boundary > start + 180:
                end = boundary + 1
        snippet = clean[start:end].strip()
        if len(snippet) >= 25:
            chunks.append({"page_num": page_num, "chunk_index": idx, "content": snippet})
            idx += 1
        if end >= n:
            break
        start = max(end - CHUNK_OVERLAP, start + 1)
    return chunks


def extract_chunks_from_bytes(filename: str, raw_bytes: bytes) -> tuple[int, list[dict[str, Any]]]:
    """Parse PDF, TXT, MD, or CSV bytes into page-attributed text chunks."""
    if len(raw_bytes) > MAX_FILE_BYTES:
        raise ValueError("File exceeds 5 MB limit.")
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    all_chunks: list[dict[str, Any]] = []

    if ext == "pdf":
        reader = PdfReader(io.BytesIO(raw_bytes))
        pages = reader.pages[:MAX_PDF_PAGES]
        page_count = len(reader.pages)
        for page_idx, page in enumerate(pages, start=1):
            page_text = page.extract_text() or ""
            all_chunks.extend(_chunk_text(page_text, page_idx))
        if not all_chunks:
            raise ValueError("No selectable text could be extracted from this PDF.")
        return page_count, all_chunks

    if ext in ("txt", "md", "csv", "json"):
        text = raw_bytes.decode("utf-8", errors="ignore")
        all_chunks.extend(_chunk_text(text, 1))
        if not all_chunks:
            raise ValueError("Uploaded file appears to be empty.")
        return 1, all_chunks

    raise ValueError("Unsupported file type. Please upload a PDF, TXT, MD, or CSV file.")


class LocalRAGEngine:
    """
    Pure-local Hybrid Document Retriever combining BM25 lexical scoring,
    TF-IDF cosine similarity, and exact phrase boosts over SQLite doc_chunks.
    """

    def ingest_upload(
        self,
        filename: str,
        raw_bytes: bytes,
        scope: str = "session",
        session_id: str = "default",
    ) -> dict[str, Any]:
        safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", filename.strip()) or "document.txt"
        page_count, chunks = extract_chunks_from_bytes(safe_name, raw_bytes)
        title = safe_name.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").title()
        return db.save_document_with_chunks(
            filename=safe_name,
            scope=scope,
            session_id=session_id,
            title=title,
            page_count=page_count,
            chunks=chunks,
        )

    def search(self, query: str, session_id: str = "default", top_k: int = 3) -> list[dict[str, Any]]:
        chunks = db.get_searchable_chunks(session_id=session_id)
        if not chunks:
            return []

        q_tokens = _tokenize(query)
        if not q_tokens:
            return []

        docs_tokens = [_tokenize(c["content"]) for c in chunks]
        N = len(docs_tokens)
        avg_dl = sum(len(t) for t in docs_tokens) / max(N, 1)

        # Document frequencies for BM25
        df: Counter[str] = Counter()
        for toks in docs_tokens:
            for t in set(toks):
                df[t] += 1

        k1, b = 1.4, 0.75
        bm25_scores: list[float] = []
        for toks in docs_tokens:
            dl = len(toks)
            if dl == 0:
                bm25_scores.append(0.0)
                continue
            tf_map = Counter(toks)
            score = 0.0
            for qt in q_tokens:
                if qt not in tf_map:
                    continue
                idf = math.log(1.0 + (N - df[qt] + 0.5) / (df[qt] + 0.5))
                tf = tf_map[qt]
                denom = tf + k1 * (1.0 - b + b * (dl / max(avg_dl, 1.0)))
                score += idf * ((tf * (k1 + 1.0)) / max(denom, 1e-6))
            bm25_scores.append(score)

        max_bm25 = max(bm25_scores) if bm25_scores else 0.0
        norm_bm25 = [s / max(max_bm25, 1.0) if max_bm25 > 0 else 0.0 for s in bm25_scores]

        # TF-IDF cosine similarity across chunks
        corpus = [c["content"] for c in chunks]
        try:
            vec = TfidfVectorizer(ngram_range=(1, 2), lowercase=True, stop_words="english")
            mat = vec.fit_transform(corpus)
            q_vec = vec.transform([query])
            cos_scores = cosine_similarity(q_vec, mat)[0].tolist()
        except Exception:
            cos_scores = [0.0] * len(chunks)

        ranked: list[dict[str, Any]] = []
        q_set = set(q_tokens)
        for idx, chunk in enumerate(chunks):
            chunk_set = set(docs_tokens[idx])
            coverage = len(q_set & chunk_set) / max(len(q_set), 1)
            # Scope boost slightly prefers user's newly uploaded session PDF when relevant
            scope_bonus = 0.06 if chunk["scope"] == "session" and coverage > 0 else 0.0
            combined = 0.45 * cos_scores[idx] + 0.35 * norm_bm25[idx] + 0.20 * coverage + scope_bonus
            if combined >= 0.16 and coverage > 0:
                ranked.append(
                    {
                        "doc_id": chunk["doc_id"],
                        "filename": chunk["filename"],
                        "scope": chunk["scope"],
                        "page_num": chunk["page_num"],
                        "content": chunk["content"],
                        "score": round(min(combined, 0.99), 4),
                    }
                )

        ranked.sort(key=lambda r: r["score"], reverse=True)
        return ranked[:top_k]

    def format_grounded_answer(self, query: str, matches: list[dict[str, Any]]) -> str:
        """Synthesize a clean, readable answer directly from top document chunks."""
        if not matches:
            return ""
        q_tokens = set(_tokenize(query))
        top = matches[0]
        # Extract the most relevant sentences from top 2 chunks
        selected_lines: list[str] = []
        seen_norm: set[str] = set()
        for m in matches[:2]:
            sentences = re.split(r"(?<=[.!?])\s+|\n+", m["content"])
            scored_sents: list[tuple[int, str]] = []
            for s in sentences:
                s_clean = s.strip()
                if len(s_clean) < 18:
                    continue
                overlap = len(q_tokens & set(_tokenize(s_clean)))
                scored_sents.append((overlap, s_clean))
            scored_sents.sort(key=lambda x: x[0], reverse=True)
            for _, sent in scored_sents[:3]:
                key = sent.lower()[:60]
                if key not in seen_norm:
                    seen_norm.add(key)
                    selected_lines.append(f"• {sent}")

        bullets = "\n".join(selected_lines[:5]) if selected_lines else top["content"]
        return (
            f"**Found in {top['filename']} (Page {top['page_num']}):**\n\n"
            f"{bullets}"
        )
