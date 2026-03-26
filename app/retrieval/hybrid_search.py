from typing import List, Dict, Any, Optional, Tuple
import asyncio
from loguru import logger
from collections import defaultdict

from app.config import settings
from app.core.vectorstore import get_vectorstore
from app.core.keyword_search import get_keyword_searcher
from app.core.embedding import get_embedding_model


class HybridSearcher:
    def __init__(
        self,
        vector_top_k: int = 20,
        keyword_top_k: int = 20,
        rrf_k: int = 60
    ):
        self.vectorstore = get_vectorstore()
        self.keyword_searcher = get_keyword_searcher()
        self.embedding_model = get_embedding_model()
        
        self.vector_top_k = vector_top_k
        self.keyword_top_k = keyword_top_k
        self.rrf_k = rrf_k
        
        if len(self.keyword_searcher.index) == 0:
            self.keyword_searcher.rebuild_from_vectorstore(self.vectorstore)
    
    async def search(
        self,
        query: str,
        top_k: int = 20,
        filter_conditions: Optional[Dict] = None,
        mode: str = "hybrid"
    ) -> List[Dict[str, Any]]:
        try:
            if mode == "vector":
                return await self._search_vector_only(query, top_k, filter_conditions)
            elif mode == "bm25":
                return await self._search_bm25_only(query, top_k)
            else:
                return await self._search_hybrid(query, top_k, filter_conditions)
        except Exception as e:
            logger.error(f"检索失败: {e}")
            return []
    
    async def _search_vector_only(
        self,
        query: str,
        top_k: int,
        filter_conditions: Optional[Dict]
    ) -> List[Dict[str, Any]]:
        logger.info(f"📐 向量检索模式: query={query}, top_k={top_k}")
        query_embedding = self.embedding_model.encode_single(query)
        vector_results = await self._vector_search(
            query_embedding.tolist(),
            top_k=top_k,
            filter_conditions=filter_conditions
        )
        logger.info(f"📐 向量检索返回 {len(vector_results)} 条结果")
        for doc in vector_results:
            doc["final_score"] = doc.get("vector_score", 0)
        return vector_results
    
    async def _search_bm25_only(
        self,
        query: str,
        top_k: int
    ) -> List[Dict[str, Any]]:
        logger.info(f"📖 BM25检索模式: query={query}, top_k={top_k}")
        keyword_results = await asyncio.to_thread(
            self._keyword_search,
            query,
            top_k=top_k
        )
        logger.info(f"📖 BM25检索返回 {len(keyword_results)} 条结果")
        for doc in keyword_results:
            doc["final_score"] = doc.get("bm25_score", 0)
        return keyword_results
    
    async def _search_hybrid(
        self,
        query: str,
        top_k: int,
        filter_conditions: Optional[Dict]
    ) -> List[Dict[str, Any]]:
        query_embedding = self.embedding_model.encode_single(query)
        
        vector_task = self._vector_search(
            query_embedding.tolist(),
            top_k=self.vector_top_k,
            filter_conditions=filter_conditions
        )
        
        keyword_task = asyncio.to_thread(
            self._keyword_search,
            query,
            top_k=self.keyword_top_k
        )
        
        vector_results, keyword_results = await asyncio.gather(
            vector_task,
            keyword_task,
            return_exceptions=True
        )
        
        if isinstance(vector_results, Exception):
            logger.error(f"向量检索失败: {vector_results}")
            vector_results = []
        
        if isinstance(keyword_results, Exception):
            logger.error(f"关键词检索失败: {keyword_results}")
            keyword_results = []
        
        fused_results = self._rrf_fusion(
            vector_results,
            keyword_results,
            top_k=top_k
        )
        
        for doc in fused_results:
            doc["final_score"] = doc.get("rrf_score", 0)
        
        return fused_results
    
    async def _vector_search(
        self,
        query_embedding: List[float],
        top_k: int = 20,
        filter_conditions: Optional[Dict] = None
    ) -> List[Dict[str, Any]]:
        try:
            results = await self.vectorstore.search(
                query_vector=query_embedding,
                top_k=top_k,
                filter_conditions=filter_conditions
            )
            
            formatted = []
            for r in results:
                formatted.append({
                    "id": r["id"],
                    "content": r["payload"].get("content", ""),
                    "vector_score": r["score"],
                    "source": r["payload"].get("source"),
                    "parent_id": r["payload"].get("parent_id"),
                    "parent_content": r["payload"].get("parent_content"),
                    "metadata": r["payload"].get("metadata", {})
                })
            
            return formatted
        except Exception as e:
            logger.error(f"向量检索失败: {e}")
            return []
    
    def _keyword_search(
        self,
        query: str,
        top_k: int = 20
    ) -> List[Dict[str, Any]]:
        try:
            return self.keyword_searcher.search(query, top_k=top_k)
        except Exception as e:
            logger.error(f"关键词检索失败: {e}")
            return []
    
    def _rrf_fusion(
        self,
        vector_results: List[Dict[str, Any]],
        keyword_results: List[Dict[str, Any]],
        top_k: int = 20
    ) -> List[Dict[str, Any]]:
        scores = defaultdict(float)
        doc_map = {}
        
        for rank, doc in enumerate(vector_results):
            doc_id = doc.get("id")
            if doc_id:
                scores[doc_id] += 1 / (self.rrf_k + rank + 1)
                doc_map[doc_id] = doc
                doc_map[doc_id]["vector_rank"] = rank + 1
                if "vector_score" not in doc_map[doc_id]:
                    doc_map[doc_id]["vector_score"] = 0
        
        for rank, doc in enumerate(keyword_results):
            doc_id = doc.get("id")
            if doc_id:
                scores[doc_id] += 1 / (self.rrf_k + rank + 1)
                if doc_id not in doc_map:
                    doc_map[doc_id] = doc
                doc_map[doc_id]["keyword_rank"] = rank + 1
                doc_map[doc_id]["bm25_score"] = doc.get("bm25_score", 0)
                if "vector_score" not in doc_map[doc_id]:
                    doc_map[doc_id]["vector_score"] = 0
        
        sorted_ids = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
        
        results = []
        for doc_id, rrf_score in sorted_ids:
            doc = doc_map[doc_id].copy()
            doc["rrf_score"] = rrf_score
            results.append(doc)
        
        return results
    
    def index_documents(self, documents: List[Dict[str, Any]]):
        self.keyword_searcher.index_documents(documents)
        logger.info(f"索引 {len(documents)} 个文档到混合检索器")


_hybrid_searcher: Optional[HybridSearcher] = None


def get_hybrid_searcher() -> HybridSearcher:
    global _hybrid_searcher
    if _hybrid_searcher is None:
        _hybrid_searcher = HybridSearcher()
    return _hybrid_searcher
