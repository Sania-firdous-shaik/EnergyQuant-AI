"""Hybrid retrieval and source-constrained answer rendering."""

import os
from pathlib import Path
import re
from time import perf_counter

from app.rag.generation import INJECTION, select_excerpts, synthesize
from app.rag.vector import retrieve

ROOT = Path(__file__).resolve().parents[3] / "documentation" / "knowledge"
WORD = re.compile(r"[a-z][a-z0-9-]+", re.I)
ABSTAIN = "I cannot verify an answer from the available sources."


def corpus(uploaded=()):
    chunks, metadata = [], []
    for file in sorted(ROOT.glob("*.md")):
        title, url, body = file.read_text().split("\n", 2)
        section, retrieved = "Summary", "2026-11-28"
        for block in re.split(r"\n\s*\n", body.strip()):
            if block.startswith("Retrieved:"):
                retrieved = block.split(":", 1)[1].strip()
            elif block.startswith("## "):
                section = block[3:].strip()
            else:
                chunks.append((title, url, block.strip()))
                metadata.append((section, retrieved, False))
    for title, source, body in uploaded:
        words = body.split()
        for start in range(0, len(words), 160):
            chunks.append((title, source, " ".join(words[start:start+200])))
            metadata.append((f"Words {start + 1}–{min(start + 200, len(words))}", None, True))
    return chunks, metadata


def lexical_scores(strings, query):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity

    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    matrix = vectorizer.fit_transform(strings)
    return cosine_similarity(vectorizer.transform([query]), matrix)[0]


def extract_answer(question, uploaded=(), *, use_vectors=True, generate=False, history=(), local_only=False,
                   score=lexical_scores, reviewed_fallback=False):
    if INJECTION.search(question):
        return {"answer": ABSTAIN, "citations": [], "mode": "abstained", "claims": [],
                "diagnostics": {"retrieval_ms": 0., "total_ms": 0., "retrieved": [], "verification": "blocked_input"}}
    started = perf_counter()
    chunks, metadata = corpus(uploaded)
    if not chunks or not WORD.search(question):
        return {"answer": ABSTAIN, "citations": [], "mode": "abstained"}
    strings = [f"{title} {meta[0]} {body}" for (title, _, body), meta in zip(chunks, metadata)]
    query = re.sub(r"\b(?:provide supporting source citations|cite your sources)\b", "", question, flags=re.I)
    if history:
        context = re.sub(r"\[[^\]]*\]", "", " ".join(history[-2:]))
        query = f"{query} {query} {context}"[:1400]
    scores = score(strings, query)
    semantic = retrieve(query, [chunk for chunk, meta in zip(chunks, metadata) if not meta[2]]) if use_vectors else {}
    lexical_floor = float(os.getenv("RAG_LEXICAL_THRESHOLD", ".16"))
    strong_semantic = float(os.getenv("RAG_STRONG_SEMANTIC_THRESHOLD", ".76"))
    lexical_rank = sorted((i for i, score in enumerate(scores) if score >= lexical_floor),
                          key=lambda i: -scores[i])
    vector_rank = sorted(semantic, key=lambda i: -semantic[i])
    fused = {}
    for ranking in (lexical_rank, vector_rank):
        for rank, idx in enumerate(ranking, 1):
            fused[idx] = fused.get(idx, 0.) + 1 / (10 + rank)
    eligible = set(lexical_rank) | {i for i in vector_rank if semantic[i] >= strong_semantic}
    candidates = sorted(eligible, key=lambda i: (-fused[i], -scores[i], i))
    citations, seen = [], set()
    for idx in candidates:
        title, source, excerpt = chunks[idx]
        if INJECTION.search(excerpt) or (source, excerpt.casefold()) in seen:
            continue
        section, retrieved, private = metadata[idx]
        citations.append({"id": len(citations) + 1, "title": title, "source": source, "excerpt": excerpt,
                          "section": section, "retrieved": retrieved, "private": private,
                          "lexical_score": round(float(scores[idx]), 4),
                          "semantic_score": round(semantic[idx], 4) if idx in semantic else None})
        seen.add((source, excerpt.casefold()))
        if len(citations) >= min(5, max(1, int(os.getenv("RAG_TOP_K", "4")))):
            break
    latency = (perf_counter() - started) * 1000
    retrieved = [{"id": c["id"], "source": c["source"], "section": c["section"]} for c in citations]
    mode = "hybrid excerpts" if semantic else "retrieved excerpts"
    status, claims = "extractive", []
    if generate and citations and not local_only:
        synthesis = synthesize(question, citations, history)
        status = synthesis.status
        if status == "verified":
            claims = list(synthesis.claims)
            used = dict.fromkeys(support["id"] for claim in claims for support in claim["supports"])
            lookup = {citation["id"]: citation for citation in citations}
            positions = {old: new for new, old in enumerate(used, 1)}
            citations = [dict(lookup[old], id=positions[old]) for old in used]
            for claim in claims:
                for support in claim["supports"]:
                    support["id"] = positions[support["id"]]
            mode = "Groq verified synthesis"
        elif reviewed_fallback:
            # Retrieval relevance alone cannot authorize an answer in the public demo.
            citations = select_excerpts(question, citations, history)
            citations = [dict(c, id=index) for index, c in enumerate(citations, 1)]
            mode = "extractive fallback"
        elif status in ("insufficient_evidence", "verification_rejected"):
            citations = []
        elif status == "provider_unavailable":
            mode = "extractive fallback"
    if claims:
        answer = " ".join(claim["text"] + " " + " ".join(f"[{key}]" for key in
                          dict.fromkeys(support["id"] for support in claim["supports"])) for claim in claims)
    else:
        answer = "\n\n".join(f'{c["excerpt"]} [{c["id"]}]' for c in citations) if citations else ABSTAIN
    return {
        "answer": answer, "citations": citations, "mode": mode if citations else "abstained", "claims": claims,
        "diagnostics": {"chunks": len(chunks), "lexical_hits": len(lexical_rank),
                        "semantic_hits": len(semantic), "retrieval_ms": round(latency, 2),
                        "total_ms": round((perf_counter() - started) * 1000, 2), "retrieved": retrieved,
                        "verification": status},
    }
