"""
缓存模块 - 支持Redis和内存缓存

功能特性:
1. Redis缓存支持（30分钟过期）
2. 缓存键生成策略
3. 自动降级到内存缓存
4. 异步操作支持
"""
from typing import Optional, Any, Dict, List
import hashlib
import json
from datetime import timedelta
from loguru import logger

from app.config import settings


class CacheBackend:
    """缓存后端基类"""
    
    def __init__(self):
        self._cache: Dict[str, Any] = {}
        self._enabled = True
    
    def _get_key(self, key: str) -> str:
        """生成缓存键"""
        return hashlib.md5(key.encode()).hexdigest()
    
    async def get(self, key: str) -> Optional[Any]:
        """获取缓存"""
        if not self._enabled:
            return None
        
        cache_key = self._get_key(key)
        return self._cache.get(cache_key)
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """设置缓存"""
        if not self._enabled:
            return
        
        cache_key = self._get_key(key)
        self._cache[cache_key] = value
    
    async def delete(self, key: str) -> None:
        """删除缓存"""
        cache_key = self._get_key(key)
        self._cache.pop(cache_key, None)
    
    async def clear(self) -> None:
        """清空缓存"""
        self._cache.clear()
    
    async def exists(self, key: str) -> bool:
        """检查缓存是否存在"""
        cache_key = self._get_key(key)
        return cache_key in self._cache


class RedisCacheBackend(CacheBackend):
    """Redis缓存后端"""
    
    def __init__(self):
        super().__init__()
        self._redis_client = None
        self._connected = False
        self._init_redis()
    
    def _init_redis(self):
        """初始化Redis连接"""
        try:
            import redis.asyncio as redis
            
            self._redis_client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                password=settings.REDIS_PASSWORD,
                db=settings.REDIS_DB,
                decode_responses=False,
                socket_connect_timeout=5,
                socket_timeout=5
            )
            self._connected = True
            logger.info(f"Redis缓存已连接: {settings.REDIS_HOST}:{settings.REDIS_PORT}")
        except Exception as e:
            logger.warning(f"Redis连接失败，降级到内存缓存: {e}")
            self._connected = False
            self._redis_client = None
    
    async def get(self, key: str) -> Optional[Any]:
        """从Redis获取缓存"""
        if not self._enabled:
            return None
        
        cache_key = self._get_key(key)
        
        # 尝试从Redis获取
        if self._connected and self._redis_client:
            try:
                cached = await self._redis_client.get(cache_key)
                if cached:
                    return json.loads(cached)
            except Exception as e:
                logger.warning(f"Redis读取失败: {e}")
                # 降级到内存缓存
                return self._cache.get(cache_key)
        
        # 使用内存缓存
        return self._cache.get(cache_key)
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """设置Redis缓存"""
        if not self._enabled:
            return
        
        cache_key = self._get_key(key)
        ttl = ttl or settings.VECTOR_CACHE_TTL  # 默认30分钟
        
        # 同时写入Redis和内存缓存
        if self._connected and self._redis_client:
            try:
                await self._redis_client.setex(
                    cache_key,
                    ttl,
                    json.dumps(value, ensure_ascii=False)
                )
            except Exception as e:
                logger.warning(f"Redis写入失败: {e}")
        
        # 内存缓存作为备份
        self._cache[cache_key] = value
    
    async def delete(self, key: str) -> None:
        """删除Redis缓存"""
        cache_key = self._get_key(key)
        
        if self._connected and self._redis_client:
            try:
                await self._redis_client.delete(cache_key)
            except Exception as e:
                logger.warning(f"Redis删除失败: {e}")
        
        self._cache.pop(cache_key, None)
    
    async def clear(self) -> None:
        """清空缓存"""
        if self._connected and self._redis_client:
            try:
                await self._redis_client.flushdb()
            except Exception as e:
                logger.warning(f"Redis清空失败: {e}")
        
        self._cache.clear()
    
    async def exists(self, key: str) -> bool:
        """检查缓存是否存在"""
        cache_key = self._get_key(key)
        
        if self._connected and self._redis_client:
            try:
                return await self._redis_client.exists(cache_key) > 0
            except Exception as e:
                logger.warning(f"Redis检查失败: {e}")
        
        return cache_key in self._cache
    
    async def close(self):
        """关闭Redis连接"""
        if self._redis_client:
            await self._redis_client.close()


class QueryCache:
    """查询缓存"""
    
    def __init__(self, backend: Optional[CacheBackend] = None):
        self.backend = backend or CacheBackend()
    
    def _make_key(self, query: str, top_k: int, use_rerank: bool) -> str:
        """生成查询缓存键"""
        # 使用查询文本、top_k和是否重排序作为键
        key_parts = [
            "query",
            hashlib.md5(query.encode()).hexdigest()[:16],
            str(top_k),
            str(use_rerank)
        ]
        return ":".join(key_parts)
    
    async def get(
        self,
        query: str,
        top_k: int = 5,
        use_rerank: bool = True
    ) -> Optional[Any]:
        """获取查询缓存"""
        key = self._make_key(query, top_k, use_rerank)
        return await self.backend.get(key)
    
    async def set(
        self,
        query: str,
        top_k: int,
        use_rerank: bool,
        results: Any,
        ttl: int = 1800  # 30分钟
    ) -> None:
        """设置查询缓存"""
        key = self._make_key(query, top_k, use_rerank)
        await self.backend.set(key, results, ttl)


class EmbeddingCache:
    """Embedding缓存"""
    
    def __init__(self, backend: Optional[CacheBackend] = None):
        self.backend = backend or CacheBackend()
    
    def _make_key(self, text: str) -> str:
        """生成Embedding缓存键"""
        # 使用文本的MD5哈希作为键
        text_hash = hashlib.md5(text.encode()).hexdigest()
        return f"embedding:{text_hash}"
    
    async def get(self, text: str) -> Optional[Any]:
        """获取Embedding缓存"""
        key = self._make_key(text)
        return await self.backend.get(key)
    
    async def set(self, text: str, embedding: Any, ttl: int = 86400) -> None:
        """设置Embedding缓存（默认24小时）"""
        key = self._make_key(text)
        await self.backend.set(key, embedding, ttl)
    
    async def batch_get(self, texts: List[str]) -> Dict[str, Optional[Any]]:
        """批量获取Embedding缓存"""
        results = {}
        for text in texts:
            results[text] = await self.get(text)
        return results
    
    async def batch_set(self, text_embedding_pairs: List[tuple], ttl: int = 86400) -> None:
        """批量设置Embedding缓存"""
        for text, embedding in text_embedding_pairs:
            await self.set(text, embedding, ttl)


class VectorSearchCache:
    """向量检索缓存"""
    
    def __init__(self, backend: Optional[CacheBackend] = None):
        self.backend = backend or CacheBackend()
    
    def _make_key(
        self,
        query_vector: List[float],
        top_k: int,
        score_threshold: Optional[float] = None,
        filter_conditions: Optional[Dict] = None
    ) -> str:
        """生成向量检索缓存键"""
        # 将向量转换为字符串（只取前10个和后10个元素）
        vector_str = f"[{','.join(map(str, query_vector[:10]))}...{','.join(map(str, query_vector[-10:]))}]"
        
        # 构建缓存键
        key_parts = [
            "vector_search",
            hashlib.md5(vector_str.encode()).hexdigest()[:16],
            str(top_k),
            str(score_threshold or ""),
            json.dumps(filter_conditions, sort_keys=True) if filter_conditions else ""
        ]
        
        return ":".join(key_parts)
    
    async def get(
        self,
        query_vector: List[float],
        top_k: int = 10,
        score_threshold: Optional[float] = None,
        filter_conditions: Optional[Dict] = None
    ) -> Optional[List[Dict]]:
        """获取向量检索缓存"""
        key = self._make_key(query_vector, top_k, score_threshold, filter_conditions)
        return await self.backend.get(key)
    
    async def set(
        self,
        query_vector: List[float],
        results: List[Dict],
        top_k: int = 10,
        score_threshold: Optional[float] = None,
        filter_conditions: Optional[Dict] = None,
        ttl: int = 1800  # 30分钟
    ) -> None:
        """设置向量检索缓存"""
        key = self._make_key(query_vector, top_k, score_threshold, filter_conditions)
        await self.backend.set(key, results, ttl)


# 单例实例
_cache_backend: Optional[CacheBackend] = None
_query_cache: Optional[QueryCache] = None
_embedding_cache: Optional[EmbeddingCache] = None
_vector_search_cache: Optional[VectorSearchCache] = None


def get_cache_backend() -> CacheBackend:
    """获取缓存后端实例"""
    global _cache_backend
    if _cache_backend is None:
        # 优先使用Redis，失败则降级到内存缓存
        if settings.VECTOR_CACHE_ENABLED:
            _cache_backend = RedisCacheBackend()
        else:
            _cache_backend = CacheBackend()
    return _cache_backend


def get_query_cache() -> QueryCache:
    """获取查询缓存实例"""
    global _query_cache
    if _query_cache is None:
        _query_cache = QueryCache(get_cache_backend())
    return _query_cache


def get_embedding_cache() -> EmbeddingCache:
    """获取Embedding缓存实例"""
    global _embedding_cache
    if _embedding_cache is None:
        _embedding_cache = EmbeddingCache(get_cache_backend())
    return _embedding_cache


def get_vector_search_cache() -> VectorSearchCache:
    """获取向量检索缓存实例"""
    global _vector_search_cache
    if _vector_search_cache is None:
        _vector_search_cache = VectorSearchCache(get_cache_backend())
    return _vector_search_cache
