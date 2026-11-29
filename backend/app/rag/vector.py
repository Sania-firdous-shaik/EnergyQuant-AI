"""Optional vector search. Returned IDs are resolved against the local corpus."""

from functools import lru_cache
import hashlib
import logging
import os
from threading import Lock
from time import monotonic
from uuid import NAMESPACE_URL, uuid5

import httpx

LOG = logging.getLogger(__name__)
INDEX_LOCK = Lock()
INDEXED = {}



@lru_cache(maxsize=1)
def embedder(model):
    from fastembed import TextEmbedding

    return TextEmbedding(model_name=model, threads=1)


@lru_cache(maxsize=8)
def document_vectors(model, strings):
    return [vector.tolist() for vector in embedder(model).passage_embed(strings)]


def retrieve(question, chunks):
    url = os.getenv("QDRANT_URL")
    if not url:
        return {}
    model = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
    collection = "energyquant_" + hashlib.sha256(model.encode()).hexdigest()[:12]
    endpoint = f"{url.rstrip('/')}/collections/{collection}"
    headers = {"api-key": os.environ["QDRANT_API_KEY"]} if os.getenv("QDRANT_API_KEY") else {}
    try:
        query = next(embedder(model).query_embed(question)).tolist()
        # Only identifiers and embeddings are sent to Qdrant. Verification uses local source text.
        titles = tuple(f"{title}\n{body}" for title, _, body in chunks)
        ids = [str(uuid5(NAMESPACE_URL, repr(chunk))) for chunk in chunks]
        positions = {key: i for i, key in enumerate(ids)}
        fingerprint = (endpoint, tuple(ids))
        with httpx.Client(headers=headers, timeout=8) as client:
            with INDEX_LOCK:
                now = monotonic()
                if now - INDEXED.get(fingerprint, -600.) >= 60:
                    status = client.get(endpoint)
                    if status.status_code == 404:
                        created = client.put(endpoint, json={"vectors": {"size": len(query), "distance": "Cosine"}})
                        if created.status_code != 409:
                            created.raise_for_status()
                    else:
                        status.raise_for_status()
                    vectors = document_vectors(model, titles)
                    for offset in range(0, len(ids), 128):
                        batch = [{"id": key, "vector": vector} for key, vector in
                                 zip(ids[offset:offset+128], vectors[offset:offset+128])]
                        client.put(f"{endpoint}/points", params={"wait": "true"}, json={"points": batch}).raise_for_status()
                    INDEXED.clear()
                    INDEXED[fingerprint] = now
            matches = client.post(f"{endpoint}/points/query", json={
                "query": query, "limit": min(30, max(1, int(os.getenv("RAG_VECTOR_LIMIT", "12")))),
                "score_threshold": float(os.getenv("RAG_VECTOR_THRESHOLD", ".65")),
                "filter": {"must": [{"has_id": ids}]}, "with_payload": False,
            })
            matches.raise_for_status()
            return {positions[item["id"]]: float(item["score"]) for item in matches.json()["result"]["points"]
                    if item["id"] in positions}
    except (ImportError, httpx.HTTPError, RuntimeError, ValueError, OSError, LookupError):
        LOG.warning("Vector retrieval unavailable, using lexical evidence.")
        return {}
