from typing import List, Dict, Any, Optional
from loguru import logger

from app.config import settings


class SmallToBigRetriever:
    def __init__(
        self,
        child_chunk_size: int = 200,
        parent_chunk_size: int = 1000
    ):
        self.child_chunk_size = child_chunk_size
        self.parent_chunk_size = parent_chunk_size
    
    def retrieve(
        self,
        child_results: List[Dict[str, Any]],
        return_parent: bool = True
    ) -> List[Dict[str, Any]]:
        if not return_parent:
            return child_results
        
        parent_map = {}
        seen_parents = set()
        direct_results = []
        
        for child in child_results:
            parent_id = child.get("parent_id")
            parent_content = child.get("parent_content")
            
            if parent_id and parent_id not in seen_parents:
                parent_doc = {
                    "id": parent_id,
                    "content": parent_content if parent_content else child.get("content", ""),
                    "child_match": child.get("content", ""),
                    "child_id": child.get("id"),
                    "source": child.get("source"),
                    "vector_score": child.get("vector_score", 0),
                    "bm25_score": child.get("bm25_score", 0),
                    "rrf_score": child.get("rrf_score", 0),
                    "rerank_score": child.get("rerank_score", 0),
                    "metadata": child.get("metadata", {})
                }
                parent_map[parent_id] = parent_doc
                seen_parents.add(parent_id)
            elif not parent_id:
                direct_results.append(child)
        
        results = list(parent_map.values()) + direct_results
        results.sort(
            key=lambda x: x.get("rrf_score", 0) or x.get("vector_score", 0) or 0,
            reverse=True
        )
        
        return results
    
    def retrieve_with_context(
        self,
        child_results: List[Dict[str, Any]],
        context_window: int = 1
    ) -> List[Dict[str, Any]]:
        results = self.retrieve(child_results, return_parent=True)
        
        for doc in results:
            if "child_match" in doc:
                doc["matched_segment"] = doc["child_match"]
                doc["full_context"] = doc["content"]
        
        return results


_small_to_big_retriever: Optional[SmallToBigRetriever] = None


def get_small_to_big_retriever() -> SmallToBigRetriever:
    global _small_to_big_retriever
    if _small_to_big_retriever is None:
        _small_to_big_retriever = SmallToBigRetriever()
    return _small_to_big_retriever
