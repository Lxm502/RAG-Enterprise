from typing import List, Dict, Any, Optional
from loguru import logger

from app.config import settings


class DocumentScorer:
    def __init__(
        self,
        alpha: float = 0.3,
        beta: float = 0.3,
        gamma: float = 0.4
    ):
        self.alpha = alpha
        self.beta = beta
        self.gamma = gamma
    
    def _normalize(self, value: Optional[float], min_val: float = 0.0, max_val: float = 1.0) -> float:
        if value is None:
            return 0.0
        if max_val == min_val:
            return 0.5
        normalized = (value - min_val) / (max_val - min_val)
        return max(0.0, min(1.0, normalized))
    
    def score(self, doc: Dict[str, Any]) -> float:
        vector_score = doc.get("vector_score", 0)
        bm25_score = doc.get("bm25_score", 0)
        rerank_score = doc.get("rerank_score", 0)
        
        if vector_score == 0 and bm25_score > 0:
            return bm25_score / 30.0
        
        vector_norm = self._normalize(vector_score)
        bm25_norm = self._normalize(bm25_score, min_val=0, max_val=30)
        rerank_norm = rerank_score
        
        final_score = (
            self.alpha * vector_norm +
            self.beta * bm25_norm +
            self.gamma * rerank_norm
        )
        
        return final_score
    
    def score_documents(
        self,
        documents: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        for doc in documents:
            doc["final_score"] = self.score(doc)
        return documents
    
    def filter_and_rank(
        self,
        documents: List[Dict[str, Any]],
        threshold: float = 0.5,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        logger.info(f"🎯 评分过滤: 输入 {len(documents)} 条文档, 阈值={threshold}")
        scored_docs = self.score_documents(documents)
        
        for i, doc in enumerate(scored_docs):
            logger.info(f"  文档 {i+1}: final_score={doc.get('final_score', 0):.4f}, "
                       f"vector_score={doc.get('vector_score', 0):.4f}, "
                       f"bm25_score={doc.get('bm25_score', 0):.4f}, "
                       f"rerank_score={doc.get('rerank_score', 0):.4f}")
        
        filtered = [d for d in scored_docs if d.get("final_score", 0) >= threshold]
        logger.info(f"🎯 过滤后剩余 {len(filtered)} 条文档")
        
        sorted_docs = sorted(
            filtered,
            key=lambda x: x.get("final_score", 0),
            reverse=True
        )
        
        result = sorted_docs[:top_k]
        logger.info(f"🎯 最终返回 {len(result)} 条文档")
        return result
    
    def get_score_breakdown(self, doc: Dict[str, Any]) -> Dict[str, float]:
        vector_score = doc.get("vector_score", 0)
        bm25_score = doc.get("bm25_score", 0)
        rerank_score = doc.get("rerank_score", 0)
        
        vector_norm = self._normalize(vector_score)
        bm25_norm = self._normalize(bm25_score, min_val=0, max_val=30)
        
        return {
            "vector_score_raw": vector_score,
            "vector_score_normalized": vector_norm,
            "vector_contribution": self.alpha * vector_norm,
            "bm25_score_raw": bm25_score,
            "bm25_score_normalized": bm25_norm,
            "bm25_contribution": self.beta * bm25_norm,
            "rerank_score_raw": rerank_score,
            "rerank_contribution": self.gamma * rerank_score,
            "final_score": self.score(doc)
        }


_scorer: Optional[DocumentScorer] = None


def get_scorer() -> DocumentScorer:
    global _scorer
    if _scorer is None:
        _scorer = DocumentScorer()
    return _scorer
