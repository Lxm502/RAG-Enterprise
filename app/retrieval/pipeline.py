from typing import List, Dict, Any, Optional
import asyncio
import time
import hashlib
import json
from loguru import logger

from app.config import settings
from app.retrieval.hybrid_search import HybridSearcher, get_hybrid_searcher
from app.retrieval.small_to_big import SmallToBigRetriever, get_small_to_big_retriever
from app.retrieval.reranker import RetrievalReranker, get_retrieval_reranker
from app.retrieval.scorer import DocumentScorer, get_scorer


class RetrievalPipeline:
    def __init__(
        self,
        vector_top_k: int = 30,
        keyword_top_k: int = 30,
        fusion_top_k: int = 20,
        rerank_top_k: int = 15,
        final_top_k: int = 5,
        score_threshold: float = 0.0,
        use_rerank: bool = False,
        use_small_to_big: bool = True
    ):
        self.hybrid_searcher = get_hybrid_searcher()
        self.small_to_big = get_small_to_big_retriever()
        self.reranker = get_retrieval_reranker()
        self.scorer = get_scorer()
        
        self.vector_top_k = vector_top_k
        self.keyword_top_k = keyword_top_k
        self.fusion_top_k = fusion_top_k
        self.rerank_top_k = rerank_top_k
        self.final_top_k = final_top_k
        self.score_threshold = score_threshold
        self.use_rerank = use_rerank
        self.use_small_to_big = use_small_to_big
        
        self._cache_enabled = settings.VECTOR_CACHE_ENABLED
        self._query_cache: Dict[str, Dict[str, Any]] = {}
        self._cache_max_size = 500
        self._cache_ttl = settings.VECTOR_CACHE_TTL
    
    def _get_cache_key(
        self,
        query: str,
        top_k: int,
        use_rerank: bool,
        score_threshold: float,
        mode: Optional[List[str]],
        filter_conditions: Optional[Dict]
    ) -> str:
        key_data = {
            "query": query,
            "top_k": top_k,
            "use_rerank": use_rerank,
            "score_threshold": score_threshold,
            "mode": sorted(mode) if mode else None,
            "filter": filter_conditions
        }
        key_string = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_string.encode('utf-8')).hexdigest()
    
    def _get_from_cache(self, cache_key: str) -> Optional[Dict[str, Any]]:
        if not self._cache_enabled:
            return None
        
        cached = self._query_cache.get(cache_key)
        if cached is None:
            return None
        
        if time.time() - cached.get("timestamp", 0) > self._cache_ttl:
            del self._query_cache[cache_key]
            return None
        
        logger.debug(f"查询结果缓存命中: {cache_key[:8]}")
        return cached.get("result")
    
    def _set_to_cache(self, cache_key: str, result: Dict[str, Any]):
        if not self._cache_enabled:
            return
        
        if len(self._query_cache) >= self._cache_max_size:
            keys_to_remove = list(self._query_cache.keys())[:self._cache_max_size // 4]
            for key in keys_to_remove:
                del self._query_cache[key]
        
        self._query_cache[cache_key] = {
            "result": result,
            "timestamp": time.time()
        }
        logger.debug(f"查询结果已缓存: {cache_key[:8]}")
    
    async def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        use_rerank: Optional[bool] = None,
        score_threshold: Optional[float] = None,
        mode: Optional[List[str]] = None,
        filter_conditions: Optional[Dict] = None
    ) -> Dict[str, Any]:
        start_time = time.time()
        timings = {}
        
        top_k = top_k or self.final_top_k
        use_rerank = use_rerank if use_rerank is not None else self.use_rerank
        score_threshold = score_threshold or self.score_threshold
        
        if not mode:
            mode = ["hybrid"]
        
        cache_key = self._get_cache_key(
            query, top_k, use_rerank, score_threshold, mode, filter_conditions
        )
        cached_result = self._get_from_cache(cache_key)
        if cached_result is not None and cached_result.get("total_documents", 0) > 0:
            cached_result["timings"]["cache_hit"] = True
            cached_result["timings"]["total_ms"] = (time.time() - start_time) * 1000
            return cached_result
        
        if cached_result is not None and cached_result.get("total_documents", 0) == 0:
            logger.debug("缓存结果为空，跳过缓存重新检索")
        
        actual_mode = "hybrid"
        if "hybrid" in mode:
            actual_mode = "hybrid"
        elif "vector" in mode and "bm25" not in mode:
            actual_mode = "vector"
        elif "bm25" in mode and "vector" not in mode:
            actual_mode = "bm25"
        
        try:
            hybrid_start = time.time()
            hybrid_results = await self.hybrid_searcher.search(
                query=query,
                top_k=self.fusion_top_k,
                mode=actual_mode,
                filter_conditions=filter_conditions
            )
            timings["hybrid_search_ms"] = (time.time() - hybrid_start) * 1000
            logger.info(f"🔍 混合检索返回 {len(hybrid_results)} 条结果")
        except Exception as e:
            logger.warning(f"混合检索失败，返回空结果: {e}")
            hybrid_results = []
            timings["hybrid_search_ms"] = 0
        
        if self.use_small_to_big and hybrid_results:
            s2b_start = time.time()
            results = self.small_to_big.retrieve(hybrid_results)
            timings["small_to_big_ms"] = (time.time() - s2b_start) * 1000
        else:
            results = hybrid_results
            timings["small_to_big_ms"] = 0
        
        if use_rerank and results:
            try:
                rerank_start = time.time()
                results = self.reranker.rerank(
                    query=query,
                    documents=results,
                    top_k=self.rerank_top_k
                )
                timings["rerank_ms"] = (time.time() - rerank_start) * 1000
            except Exception as e:
                logger.warning(f"Reranker 失败，跳过重排序: {e}")
                timings["rerank_ms"] = 0
        else:
            timings["rerank_ms"] = 0
        
        score_start = time.time()
        results = self.scorer.filter_and_rank(
            documents=results,
            threshold=score_threshold,
            top_k=top_k
        )
        timings["scoring_ms"] = (time.time() - score_start) * 1000
        
        total_time = (time.time() - start_time) * 1000
        timings["total_ms"] = total_time
        timings["cache_hit"] = False
        
        result = {
            "results": results,
            "timings": timings,
            "query": query,
            "total_documents": len(results)
        }
        
        self._set_to_cache(cache_key, result)
        
        return result
    
    async def retrieve_simple(
        self,
        query: str,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        result = await self.retrieve(
            query=query,
            top_k=top_k,
            use_rerank=False
        )
        return result["results"]
    
    def get_performance_stats(self, timings: Dict[str, float]) -> str:
        lines = ["检索性能统计:"]
        for stage, ms in timings.items():
            lines.append(f"  - {stage}: {ms:.2f}ms")
        return "\n".join(lines)


_pipeline: Optional[RetrievalPipeline] = None


def get_pipeline() -> RetrievalPipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = RetrievalPipeline()
    return _pipeline
