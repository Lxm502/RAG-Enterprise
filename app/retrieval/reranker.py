from typing import List, Dict, Any, Optional
from loguru import logger

from app.config import settings
from app.core.reranker import get_reranker


class RetrievalReranker:
    def __init__(self):
        self.reranker = get_reranker()
        self.top_k = settings.RERANK_TOP_K
    
    def rerank(
        self,
        query: str,
        documents: List[Dict[str, Any]],
        top_k: Optional[int] = None,
        content_key: str = "content"
    ) -> List[Dict[str, Any]]:
        if not documents:
            return []
        
        contents = [doc.get(content_key, "") for doc in documents]
        
        scored_indices = self.reranker.rerank(query, contents, top_k)
        
        reranked = []
        for idx, score in scored_indices:
            doc = documents[idx].copy()
            doc["rerank_score"] = score
            reranked.append(doc)
        
        return reranked
    
    def rerank_with_threshold(
        self,
        query: str,
        documents: List[Dict[str, Any]],
        threshold: float = 0.5,
        top_k: Optional[int] = None,
        content_key: str = "content"
    ) -> List[Dict[str, Any]]:
        if not documents:
            return []
        
        contents = [doc.get(content_key, "") for doc in documents]
        
        scored_indices = self.reranker.rerank(query, contents, top_k=len(documents))
        
        filtered = []
        for idx, score in scored_indices:
            if score >= threshold:
                doc = documents[idx].copy()
                doc["rerank_score"] = score
                filtered.append(doc)
        
        if top_k:
            return filtered[:top_k]
        
        return filtered


_retrieval_reranker: Optional[RetrievalReranker] = None


def get_retrieval_reranker() -> RetrievalReranker:
    global _retrieval_reranker
    if _retrieval_reranker is None:
        _retrieval_reranker = RetrievalReranker()
    return _retrieval_reranker
