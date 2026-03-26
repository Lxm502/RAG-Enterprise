"""
向量存储模块 - 优化版Qdrant向量存储

功能特性:
1. 支持内存模式和持久化模式
2. 创建文档向量集合（1024维度，cosine距离）
3. 向量索引优化（HNSW配置）
4. 向量检索性能监控
5. Redis缓存支持
"""
from typing import List, Dict, Any, Optional
import uuid
import time
from pathlib import Path
from dataclasses import dataclass, field
from loguru import logger
from qdrant_client import QdrantClient
from qdrant_client.http import models
from qdrant_client.http.models import (
    Distance, VectorParams, PointStruct, 
    HnswConfigDiff, OptimizersConfigDiff
)

from app.config import settings


@dataclass
class PerformanceMetrics:
    """性能监控指标"""
    total_queries: int = 0
    total_insertions: int = 0
    total_query_time: float = 0.0
    total_insertion_time: float = 0.0
    cache_hits: int = 0
    cache_misses: int = 0
    
    def avg_query_time(self) -> float:
        """平均查询时间"""
        return self.total_query_time / self.total_queries if self.total_queries > 0 else 0.0
    
    def avg_insertion_time(self) -> float:
        """平均插入时间"""
        return self.total_insertion_time / self.total_insertions if self.total_insertions > 0 else 0.0
    
    def cache_hit_rate(self) -> float:
        """缓存命中率"""
        total = self.cache_hits + self.cache_misses
        return self.cache_hits / total if total > 0 else 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "total_queries": self.total_queries,
            "total_insertions": self.total_insertions,
            "avg_query_time_ms": round(self.avg_query_time() * 1000, 2),
            "avg_insertion_time_ms": round(self.avg_insertion_time() * 1000, 2),
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "cache_hit_rate": f"{self.cache_hit_rate():.2%}"
        }


class VectorStore:
    """优化版向量存储"""
    
    def __init__(self):
        self.client = self._create_client()
        self.collection_name = settings.QDRANT_COLLECTION
        self.metrics = PerformanceMetrics()
        self._cache = None
        self._cache_enabled = settings.VECTOR_CACHE_ENABLED
        self._cache_ttl = settings.VECTOR_CACHE_TTL
        
        self._ensure_collection()
        logger.info(f"初始化向量数据库: {self.collection_name}")
        
        if self._cache_enabled:
            self._init_cache()
    
    def _build_filter(self, filter_conditions: Dict) -> models.Filter:
        """
        构建Qdrant过滤条件
        
        支持的格式:
        - { "must": [ ... ] }
        - { "should": [ ... ] }
        - { "key": "value" } (简单键值对)
        
        每个条件项格式:
        - { "key": "field_name", "match": { "value": "field_value" } }
        """
        if "must" in filter_conditions:
            return models.Filter(
                must=self._build_conditions(filter_conditions["must"])
            )
        elif "should" in filter_conditions:
            return models.Filter(
                should=self._build_conditions(filter_conditions["should"])
            )
        else:
            return models.Filter(
                must=[
                    models.FieldCondition(
                        key=k,
                        match=models.MatchValue(value=v)
                    )
                    for k, v in filter_conditions.items()
                ]
            )
    
    def _build_conditions(self, conditions: List[Dict]) -> List[models.Condition]:
        """构建条件列表"""
        result = []
        for cond in conditions:
            if "key" in cond and "match" in cond:
                result.append(
                    models.FieldCondition(
                        key=cond["key"],
                        match=models.MatchValue(value=cond["match"]["value"])
                    )
                )
            elif "must" in cond:
                result.append(
                    models.Filter(
                        must=self._build_conditions(cond["must"])
                    )
                )
            elif "should" in cond:
                result.append(
                    models.Filter(
                        should=self._build_conditions(cond["should"])
                    )
                )
        return result
    
    def _create_client(self) -> QdrantClient:
        """创建Qdrant客户端"""
        host = settings.QDRANT_HOST
        
        # 内存模式
        if host == ":memory:" or not host:
            logger.info("使用内存模式Qdrant（数据不持久化）")
            return QdrantClient(":memory:")
        
        # 本地文件模式
        if host.startswith("./") or host.startswith("/") or host.startswith("C:"):
            path = Path(host)
            path.mkdir(parents=True, exist_ok=True)
            logger.info(f"使用本地文件模式Qdrant: {path}")
            return QdrantClient(path=str(path))
        
        # 远程服务器模式
        logger.info(f"连接远程Qdrant服务器: {host}:{settings.QDRANT_PORT}")
        return QdrantClient(
            host=host,
            port=settings.QDRANT_PORT,
            api_key=settings.QDRANT_API_KEY,
            timeout=settings.QDRANT_TIMEOUT,
            grpc_port=settings.QDRANT_GRPC_PORT,
            prefer_grpc=settings.QDRANT_PREFER_GRPC
        )
    
    def _ensure_collection(self):
        """确保集合存在，配置优化的索引参数"""
        try:
            collections = self.client.get_collections().collections
            collection_names = [c.name for c in collections]
            
            if self.collection_name not in collection_names:
                # 创建集合，配置HNSW索引优化参数
                self.client.create_collection(
                    collection_name=self.collection_name,
                    vectors_config=VectorParams(
                        size=1024,  # BGE-M3向量维度
                        distance=Distance.COSINE
                    ),
                    # HNSW索引配置优化
                    hnsw_config=HnswConfigDiff(
                        m=16,  # 每个节点的连接数，增加可提高召回率
                        ef_construct=100,  # 构建索引时的搜索范围，增加可提高索引质量
                        full_scan_threshold=10000,  # 全量扫描阈值
                        max_indexing_threads=0,  # 0表示自动
                        on_disk=False,  # 内存中构建索引
                        payload_m=16  # payload索引的连接数
                    ),
                    # 优化器配置
                    optimizers_config=OptimizersConfigDiff(
                        indexing_threshold=10000,  # 索引阈值
                        memmap_threshold=20000,  # 内存映射阈值
                        max_segment_size=100000,  # 最大段大小
                        max_optimization_threads=1  # 优化线程数
                    )
                )
                logger.info(f"创建向量集合: {self.collection_name} (HNSW优化配置)")
            else:
                logger.info(f"向量集合已存在: {self.collection_name}")
                
        except Exception as e:
            logger.error(f"创建集合失败: {e}")
            raise
    
    def _init_cache(self):
        """初始化Redis缓存"""
        try:
            import redis.asyncio as redis
            self._redis_client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                password=settings.REDIS_PASSWORD,
                db=settings.REDIS_DB,
                decode_responses=False
            )
            logger.info("Redis缓存已启用")
        except Exception as e:
            logger.warning(f"Redis缓存初始化失败，使用内存缓存: {e}")
            self._cache_enabled = False
            self._redis_client = None
    
    def _generate_cache_key(self, query_vector: List[float], top_k: int, 
                           score_threshold: Optional[float] = None,
                           filter_conditions: Optional[Dict] = None) -> str:
        """生成缓存键"""
        import hashlib
        import json
        
        # 使用完整向量的哈希值生成缓存键
        vector_hash = hashlib.md5(str(query_vector).encode()).hexdigest()
        
        # 构建缓存键
        key_parts = [
            "vector_search",
            self.collection_name,
            vector_hash,
            str(top_k),
            str(score_threshold or ""),
            json.dumps(filter_conditions, sort_keys=True) if filter_conditions else ""
        ]
        
        key_string = ":".join(key_parts)
        return f"rag:vector:{hashlib.md5(key_string.encode()).hexdigest()}"
    
    async def _get_from_cache(self, cache_key: str) -> Optional[List[Dict]]:
        """从缓存获取结果"""
        if not self._cache_enabled or not self._redis_client:
            return None
        
        try:
            cached = await self._redis_client.get(cache_key)
            if cached:
                import json
                self.metrics.cache_hits += 1
                return json.loads(cached)
        except Exception as e:
            logger.warning(f"缓存读取失败: {e}")
        
        self.metrics.cache_misses += 1
        return None
    
    async def _set_to_cache(self, cache_key: str, results: List[Dict]):
        """设置缓存"""
        if not self._cache_enabled or not self._redis_client:
            return
        
        try:
            import json
            await self._redis_client.setex(
                cache_key,
                self._cache_ttl,
                json.dumps(results, ensure_ascii=False)
            )
        except Exception as e:
            logger.warning(f"缓存写入失败: {e}")
    
    def upsert_vectors(
        self,
        vectors: List[List[float]],
        payloads: List[Dict[str, Any]],
        ids: Optional[List[str]] = None
    ) -> List[str]:
        """
        批量插入或更新向量
        
        Args:
            vectors: 向量列表
            payloads: payload列表
            ids: ID列表（可选）
        
        Returns:
            插入的ID列表
        """
        start_time = time.time()
        
        if ids is None:
            ids = [str(uuid.uuid4()) for _ in vectors]
        
        # 批量构建点
        points = [
            PointStruct(
                id=idx,
                vector=vector,
                payload=payload
            )
            for idx, (vector, payload) in enumerate(zip(vectors, payloads))
        ]
        
        # 批量插入
        self.client.upsert(
            collection_name=self.collection_name,
            points=points,
            wait=True  # 等待索引完成
        )
        
        # 更新性能指标
        elapsed = time.time() - start_time
        self.metrics.total_insertions += len(vectors)
        self.metrics.total_insertion_time += elapsed
        
        logger.debug(f"插入 {len(vectors)} 个向量，耗时 {elapsed*1000:.2f}ms")
        
        return ids
    
    async def search(
        self,
        query_vector: List[float],
        top_k: int = 10,
        score_threshold: Optional[float] = None,
        filter_conditions: Optional[Dict] = None,
        use_cache: bool = True
    ) -> List[Dict[str, Any]]:
        """
        向量检索（带缓存和性能监控）
        
        Args:
            query_vector: 查询向量
            top_k: 返回结果数量
            score_threshold: 分数阈值
            filter_conditions: 过滤条件
            use_cache: 是否使用缓存
        
        Returns:
            检索结果列表
        """
        start_time = time.time()
        
        # 尝试从缓存获取
        if use_cache and self._cache_enabled:
            cache_key = self._generate_cache_key(query_vector, top_k, score_threshold, filter_conditions)
            cached_result = await self._get_from_cache(cache_key)
            if cached_result is not None and len(cached_result) > 0:
                logger.debug(f"从缓存获取向量检索结果")
                return cached_result
            
            if cached_result is not None and len(cached_result) == 0:
                logger.debug("缓存结果为空，跳过缓存重新检索")
        
        # 构建过滤条件
        query_filter = None
        if filter_conditions:
            query_filter = self._build_filter(filter_conditions)
        
        # 执行查询
        response = self.client.query_points(
            collection_name=self.collection_name,
            query=query_vector,
            limit=top_k,
            score_threshold=score_threshold,
            query_filter=query_filter
        )
        
        # 构建结果
        results = [
            {
                "id": str(result.id),
                "score": result.score,
                "payload": result.payload
            }
            for result in response.points
        ]
        
        # 更新性能指标
        elapsed = time.time() - start_time
        self.metrics.total_queries += 1
        self.metrics.total_query_time += elapsed
        
        logger.debug(f"向量检索返回 {len(results)} 个结果，耗时 {elapsed*1000:.2f}ms")
        
        # 写入缓存
        if use_cache and self._cache_enabled:
            await self._set_to_cache(cache_key, results)
        
        return results
    
    async def batch_search(
        self,
        query_vectors: List[List[float]],
        top_k: int = 10
    ) -> List[List[Dict[str, Any]]]:
        """
        批量向量检索
        
        Args:
            query_vectors: 查询向量列表
            top_k: 每个查询返回的结果数量
        
        Returns:
            检索结果列表的列表
        """
        start_time = time.time()
        results = []
        
        for query_vector in query_vectors:
            search_results = await self.search(query_vector, top_k, use_cache=False)
            results.append(search_results)
        
        elapsed = time.time() - start_time
        logger.debug(f"批量检索 {len(query_vectors)} 个向量，耗时 {elapsed*1000:.2f}ms")
        
        return results
    
    def get_documents_by_source(self, source: str) -> List[Dict[str, Any]]:
        """根据来源获取文档"""
        try:
            results = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="source",
                            match=models.MatchValue(value=source)
                        )
                    ]
                ),
                limit=100
            )
            
            return [
                {
                    "id": str(point.id),
                    "payload": point.payload
                }
                for point in results[0]
            ]
        except Exception as e:
            logger.error(f"查询文档失败: {e}")
            return []
    
    def list_documents(self) -> List[Dict[str, Any]]:
        """列出所有文档"""
        try:
            results = self.client.scroll(
                collection_name=self.collection_name,
                limit=1000
            )
            
            documents = {}
            for point in results[0]:
                payload = point.payload or {}
                source = payload.get("source", "")
                document_id = payload.get("document_id", "")
                
                if document_id and document_id not in documents:
                    documents[document_id] = {
                        "id": document_id,
                        "filename": source,
                        "chunk_count": 0,
                        "created_at": payload.get("metadata", {}).get("created_at", "")
                    }
                
                if document_id:
                    documents[document_id]["chunk_count"] += 1
            
            return list(documents.values())
        except Exception as e:
            logger.error(f"列出文档失败: {e}")
            return []
    
    def delete_by_document_id(self, document_id: str):
        """根据文档ID删除向量"""
        self.client.delete(
            collection_name=self.collection_name,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="document_id",
                            match=models.MatchValue(value=document_id)
                        )
                    ]
                )
            )
        )
        logger.info(f"删除文档向量: {document_id}")
    
    def delete_collection(self):
        """删除集合"""
        self.client.delete_collection(self.collection_name)
        logger.info(f"删除向量集合: {self.collection_name}")
    
    def get_collection_info(self) -> Dict[str, Any]:
        """获取集合信息"""
        info = self.client.get_collection(self.collection_name)
        result = {
            "points_count": info.points_count,
            "status": info.status.value,
            "optimizer_status": info.optimizer_status.value,
            "segments_count": info.segments_count,
            "config": {
                "hnsw_config": {
                    "m": info.config.hnsw_config.m,
                    "ef_construct": info.config.hnsw_config.ef_construct
                }
            }
        }
        if hasattr(info, 'vectors_count'):
            result["vectors_count"] = info.vectors_count
        return result
    
    def get_metrics(self) -> Dict[str, Any]:
        """获取性能指标"""
        return self.metrics.to_dict()
    
    def optimize_index(self):
        """优化索引"""
        try:
            self.client.update_collection(
                collection_name=self.collection_name,
                optimizer_config=OptimizersConfigDiff(
                    indexing_threshold=10000
                )
            )
            logger.info("索引优化已触发")
        except Exception as e:
            logger.error(f"索引优化失败: {e}")


# 单例模式
_vectorstore: Optional[VectorStore] = None


def get_vectorstore() -> VectorStore:
    """获取向量存储实例"""
    global _vectorstore
    if _vectorstore is None:
        _vectorstore = VectorStore()
    return _vectorstore
