import logging
from typing import Protocol

import numpy as np
from app.services import kb_store

logger = logging.getLogger(__name__)


class RetrievalStrategy(Protocol):
    def retrieve(self, query, cfg, top_k) -> list[dict] | None: ...


class RetrieverRegistry:
    def __init__(self):
        self._strategies = {}

    def register(self, name: str, strategy: RetrievalStrategy):
        self._strategies[name] = strategy

    def get(self, name):
        return self._strategies.get(name)

    def list_names(self):
        return list(self._strategies)


class VectorCosine:
    def retrieve(self, query, cfg, top_k):
        from app.services.knowledge_base import _ensure_vector_chunks
        """Vector retrieval; returns None when the strategy cannot run (caller falls back)."""
        try:
            from app.services import embedding_service
        except Exception:
            return None
        if not embedding_service.is_ready():
            return None

        _ensure_vector_chunks(cfg)
        chunks = kb_store.get_chunks_with_vectors(model=kb_store.EMBEDDING_MODEL_NAME)
        chunks = [c for c in chunks if c["vector"] is not None]
        if not chunks:
            return None

        try:
            query_vec = embedding_service.encode_to_np([query])[0]
        except Exception as exc:
            logger.warning("Query embedding failed, falling back to token-overlap: %s", exc)
            return None

        matrix = np.stack([c["vector"] for c in chunks])
        scores = matrix @ query_vec  # unit vectors -> dot product == cosine similarity
        order = np.argsort(-scores)[:top_k]
        results = []
        for idx in order:
            c = chunks[int(idx)]
            results.append({
                "id": c["id"],
                "documentId": c["documentId"],
                "documentName": c["documentName"],
                "category": c["category"],
                "content": c["content"],
                "score": float(scores[int(idx)]),
            })
        return results


class TokenOverlap:
    def retrieve(self, query, cfg, top_k):
        from app.services.knowledge_base import tokenize, chunk_text, score_chunk
        query_tokens = tokenize(query)
        chunks = []
        for document in kb_store.list_documents():
            doc_content = document.get("content", "")
            for index, chunk in enumerate(chunk_text(doc_content, cfg.chunkSize, cfg.chunkOverlap)):
                chunks.append({
                    "id": f"{document['id']}#{index}",
                    "documentId": document["id"],
                    "documentName": document["name"],
                    "category": document.get("category", ""),
                    "content": chunk,
                    "score": score_chunk(chunk, query_tokens),
                })
        return (
            sorted(
                [c for c in chunks if c["score"] > 0],
                key=lambda x: x["score"],
                reverse=True,
            )[:top_k]
        )


class HybridRrf:
    def retrieve(self, query, cfg, top_k):
        lexical = registry.get('token-overlap').retrieve(query, cfg, top_k)
        vectors = registry.get('vector-cosine').retrieve(query, cfg, top_k)
        if not vectors:
            return lexical
        merged = {}
        for ranking in (lexical, vectors):
            for rank, item in enumerate(ranking, 1):
                hit = merged.setdefault(item['id'], {**item, 'score': 0.0})
                hit['score'] += 1 / (60 + rank)
        return sorted(merged.values(), key=lambda hit: -hit['score'])[:top_k]


registry = RetrieverRegistry()
registry.register('token-overlap', TokenOverlap())
registry.register('vector-cosine', VectorCosine())
registry.register('hybrid-rrf', HybridRrf())
