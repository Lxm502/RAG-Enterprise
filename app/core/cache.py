"""
Redis缓存管理模块

功能特性:
1. Redis连接管理（限制256MB内存）
2. 缓存键生成策略（rag:cache:{query_hash}）
3. 缓存读写方法（30分钟过期）
4. LRU淘汰策略
5. 缓存失效机制
6. 缓存命中率统计
7. 批量操作支持
"""
from typing import Optional, Any, Dict, List, Callable
import hashlib
import json
import asyncio
from datetime import datetime
from functools import wraps
from loguru import logger

from app.config import settings


class CacheStats:
    """缓存统计信息"""
    
    def __init__(self) -> None:
        self._hits: int = 0
        self._misses: int = 0
        self._total_requests: int = 0
        self._evictions: int = 0
        self._errors: int = 0
    
    def record_hit(self) -> None:
        """记录缓存命中"""
        self._hits += 1
        self._total_requests += 1
    
    def record_miss(self) -> None:
        """记录缓存未命中"""
        self._misses += 1
        self._total_requests += 1
    
    def record_eviction(self) -> None:
        """记录缓存淘汰"""
        self._evictions += 1
    
    def record_error(self) -> None:
        """记录缓存错误"""
        self._errors += 1
    
    @property
    def hit_rate(self) -> float:
        """计算缓存命中率"""
        if self._total_requests == 0:
            return 0.0
        return self._hits / self._total_requests
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "hits": self._hits,
            "misses": self._misses,
            "total_requests": self._total_requests,
            "hit_rate": f"{self.hit_rate:.2%}",
            "evictions": self._evictions,
            "errors": self._errors
        }
    
    def reset(self) -> None:
        """重置统计信息"""
        self._hits = 0
        self._misses = 0
        self._total_requests = 0
        self._evictions = 0
        self._errors = 0


class RedisCacheManager:
    """Redis缓存管理器"""
    
    # 缓存键前缀
    CACHE_PREFIX = "rag:cache"
    
    # 默认TTL（30分钟）
    DEFAULT_TTL = 1800
    
    # Redis内存限制（256MB）
    MAX_MEMORY = "256mb"
    
    def __init__(self) -> None:
        self._redis_client: Optional[Any] = None
        self._connected: bool = False
        self._stats = CacheStats()
        self._local_cache: Dict[str, Any] = {}  # 本地缓存作为降级方案
        self._init_redis()
    
    def _init_redis(self) -> None:
        """初始化Redis连接"""
        try:
            import redis.asyncio as redis
            
            # 构建Redis连接URL
            if settings.REDIS_PASSWORD:
                url = (
                    f"redis://:{settings.REDIS_PASSWORD}@"
                    f"{settings.REDIS_HOST}:{settings.REDIS_PORT}/"
                    f"{settings.REDIS_DB}"
                )
            else:
                url = (
                    f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/"
                    f"{settings.REDIS_DB}"
                )
            
            self._redis_client = redis.from_url(
                url,
                encoding="utf-8",
                decode_responses=False,
                socket_connect_timeout=5,
                socket_timeout=5,
                retry_on_timeout=True
            )
            self._connected = True
            logger.info(
                f"Redis缓存管理器初始化成功: "
                f"{settings.REDIS_HOST}:{settings.REDIS_PORT}"
            )
        except ImportError:
            logger.warning("redis-py库未安装，将使用内存缓存")
            self._connected = False
            self._redis_client = None
        except Exception as e:
            logger.warning(f"Redis连接失败，降级到内存缓存: {e}")
            self._connected = False
            self._redis_client = None
    
    async def _ensure_connection(self) -> bool:
        """确保Redis连接可用"""
        if not self._connected or not self._redis_client:
            return False
        
        try:
            await self._redis_client.ping()
            return True
        except Exception as e:
            logger.warning(f"Redis连接检查失败: {e}")
            self._connected = False
            return False
    
    async def configure_redis(self) -> bool:
        """配置Redis参数（内存限制和淘汰策略）"""
        if not await self._ensure_connection():
            return False
        
        try:
            # 设置最大内存为256MB
            await self._redis_client.config_set("maxmemory", self.MAX_MEMORY)
            
            # 设置淘汰策略为LRU
            await self._redis_client.config_set(
                "maxmemory-policy", 
                "allkeys-lru"
            )
            
            logger.info(
                f"Redis配置成功: 最大内存={self.MAX_MEMORY}, "
                f"淘汰策略=allkeys-lru"
            )
            return True
        except Exception as e:
            logger.warning(f"Redis配置失败: {e}")
            return False
    
    def generate_cache_key(self, *args: Any, **kwargs: Any) -> str:
        """
        生成缓存键
        
        格式: rag:cache:{query_hash}
        
        Args:
            *args: 位置参数
            **kwargs: 关键字参数
        
        Returns:
            缓存键字符串
        """
        # 将参数序列化为字符串
        key_parts = []
        
        for arg in args:
            if isinstance(arg, (str, int, float, bool)):
                key_parts.append(str(arg))
            else:
                key_parts.append(json.dumps(arg, sort_keys=True))
        
        for k, v in sorted(kwargs.items()):
            if isinstance(v, (str, int, float, bool)):
                key_parts.append(f"{k}={v}")
            else:
                key_parts.append(f"{k}={json.dumps(v, sort_keys=True)}")
        
        # 生成哈希
        key_str = ":".join(key_parts)
        key_hash = hashlib.sha256(key_str.encode()).hexdigest()[:32]
        
        return f"{self.CACHE_PREFIX}:{key_hash}"
    
    async def get(
        self, 
        key: str,
        default: Optional[Any] = None
    ) -> Optional[Any]:
        """
        获取缓存值
        
        Args:
            key: 缓存键
            default: 默认值
        
        Returns:
            缓存值或默认值
        """
        # 尝试从Redis获取
        if await self._ensure_connection():
            try:
                cached = await self._redis_client.get(key)
                if cached is not None:
                    self._stats.record_hit()
                    return json.loads(cached)
            except Exception as e:
                logger.warning(f"Redis读取失败: {e}")
                self._stats.record_error()
        
        # 尝试从本地缓存获取
        if key in self._local_cache:
            self._stats.record_hit()
            return self._local_cache[key]
        
        self._stats.record_miss()
        return default
    
    async def set(
        self, 
        key: str, 
        value: Any, 
        ttl: Optional[int] = None
    ) -> bool:
        """
        设置缓存值
        
        Args:
            key: 缓存键
            value: 缓存值
            ttl: 过期时间（秒），默认30分钟
        
        Returns:
            是否设置成功
        """
        ttl = ttl or self.DEFAULT_TTL
        
        # 写入Redis
        if await self._ensure_connection():
            try:
                await self._redis_client.setex(
                    key,
                    ttl,
                    json.dumps(value, ensure_ascii=False)
                )
            except Exception as e:
                logger.warning(f"Redis写入失败: {e}")
                self._stats.record_error()
        
        # 同时写入本地缓存
        self._local_cache[key] = value
        
        return True
    
    async def delete(self, key: str) -> bool:
        """
        删除缓存
        
        Args:
            key: 缓存键
        
        Returns:
            是否删除成功
        """
        # 从Redis删除
        if await self._ensure_connection():
            try:
                await self._redis_client.delete(key)
            except Exception as e:
                logger.warning(f"Redis删除失败: {e}")
                self._stats.record_error()
        
        # 从本地缓存删除
        self._local_cache.pop(key, None)
        
        return True
    
    async def exists(self, key: str) -> bool:
        """
        检查缓存是否存在
        
        Args:
            key: 缓存键
        
        Returns:
            是否存在
        """
        # 检查Redis
        if await self._ensure_connection():
            try:
                result = await self._redis_client.exists(key)
                return result > 0
            except Exception as e:
                logger.warning(f"Redis检查失败: {e}")
                self._stats.record_error()
        
        # 检查本地缓存
        return key in self._local_cache
    
    async def mget(self, keys: List[str]) -> Dict[str, Optional[Any]]:
        """
        批量获取缓存
        
        Args:
            keys: 缓存键列表
        
        Returns:
            键值对字典
        """
        results = {}
        
        if await self._ensure_connection():
            try:
                values = await self._redis_client.mget(keys)
                for key, value in zip(keys, values):
                    if value is not None:
                        results[key] = json.loads(value)
                        self._stats.record_hit()
                    else:
                        results[key] = None
                        self._stats.record_miss()
            except Exception as e:
                logger.warning(f"Redis批量读取失败: {e}")
                self._stats.record_error()
                # 降级到逐个获取
                for key in keys:
                    results[key] = await self.get(key)
        else:
            # 从本地缓存获取
            for key in keys:
                if key in self._local_cache:
                    results[key] = self._local_cache[key]
                    self._stats.record_hit()
                else:
                    results[key] = None
                    self._stats.record_miss()
        
        return results
    
    async def mset(
        self, 
        items: Dict[str, Any], 
        ttl: Optional[int] = None
    ) -> bool:
        """
        批量设置缓存
        
        Args:
            items: 键值对字典
            ttl: 过期时间（秒）
        
        Returns:
            是否设置成功
        """
        ttl = ttl or self.DEFAULT_TTL
        
        if await self._ensure_connection():
            try:
                # 使用pipeline批量写入
                async with self._redis_client.pipeline() as pipe:
                    for key, value in items.items():
                        pipe.setex(
                            key, 
                            ttl, 
                            json.dumps(value, ensure_ascii=False)
                        )
                    await pipe.execute()
            except Exception as e:
                logger.warning(f"Redis批量写入失败: {e}")
                self._stats.record_error()
                # 降级到逐个写入
                for key, value in items.items():
                    await self.set(key, value, ttl)
        else:
            # 写入本地缓存
            for key, value in items.items():
                self._local_cache[key] = value
        
        return True
    
    async def clear_pattern(self, pattern: str) -> int:
        """
        清除匹配模式的所有缓存
        
        Args:
            pattern: 匹配模式（如 "rag:cache:*"）
        
        Returns:
            清除的缓存数量
        """
        count = 0
        
        if await self._ensure_connection():
            try:
                # 扫描匹配的键
                cursor = 0
                while True:
                    cursor, keys = await self._redis_client.scan(
                        cursor, 
                        match=pattern, 
                        count=100
                    )
                    if keys:
                        await self._redis_client.delete(*keys)
                        count += len(keys)
                        self._stats.record_eviction()
                    if cursor == 0:
                        break
            except Exception as e:
                logger.warning(f"Redis批量清除失败: {e}")
                self._stats.record_error()
        
        # 清除本地缓存
        keys_to_delete = [
            k for k in self._local_cache.keys() 
            if pattern.replace("*", "") in k
        ]
        for key in keys_to_delete:
            self._local_cache.pop(key, None)
            count += 1
        
        return count
    
    async def invalidate(
        self, 
        keys: Optional[List[str]] = None,
        pattern: Optional[str] = None
    ) -> int:
        """
        缓存失效机制
        
        Args:
            keys: 要失效的缓存键列表
            pattern: 要失效的缓存模式
        
        Returns:
            失效的缓存数量
        """
        count = 0
        
        if keys:
            for key in keys:
                if await self.delete(key):
                    count += 1
        
        if pattern:
            count += await self.clear_pattern(pattern)
        
        return count
    
    async def get_stats(self) -> Dict[str, Any]:
        """
        获取缓存统计信息
        
        Returns:
            统计信息字典
        """
        stats = self._stats.to_dict()
        
        # 添加Redis信息
        if await self._ensure_connection():
            try:
                info = await self._redis_client.info("memory")
                stats["redis_used_memory"] = info.get("used_memory_human", "N/A")
                stats["redis_max_memory"] = info.get("maxmemory_human", "N/A")
                
                info_stats = await self._redis_client.info("stats")
                stats["redis_keyspace_hits"] = info_stats.get("keyspace_hits", 0)
                stats["redis_keyspace_misses"] = info_stats.get("keyspace_misses", 0)
                stats["redis_evicted_keys"] = info_stats.get("evicted_keys", 0)
            except Exception as e:
                logger.warning(f"获取Redis信息失败: {e}")
        
        # 添加本地缓存信息
        stats["local_cache_size"] = len(self._local_cache)
        stats["connected"] = self._connected
        
        return stats
    
    async def reset_stats(self) -> None:
        """重置统计信息"""
        self._stats.reset()
    
    async def close(self) -> None:
        """关闭Redis连接"""
        if self._redis_client:
            try:
                await self._redis_client.close()
                logger.info("Redis连接已关闭")
            except Exception as e:
                logger.warning(f"关闭Redis连接失败: {e}")
    
    async def health_check(self) -> Dict[str, Any]:
        """
        健康检查
        
        Returns:
            健康状态字典
        """
        result = {
            "status": "healthy",
            "redis_connected": False,
            "local_cache_size": len(self._local_cache),
            "timestamp": datetime.now().isoformat()
        }
        
        if await self._ensure_connection():
            result["redis_connected"] = True
            try:
                # 测试读写
                test_key = f"{self.CACHE_PREFIX}:health_check"
                await self.set(test_key, {"test": True}, ttl=10)
                value = await self.get(test_key)
                await self.delete(test_key)
                
                if value and value.get("test"):
                    result["redis_read_write"] = "ok"
                else:
                    result["status"] = "degraded"
                    result["redis_read_write"] = "failed"
            except Exception as e:
                result["status"] = "unhealthy"
                result["error"] = str(e)
        else:
            result["status"] = "degraded"
            result["message"] = "使用本地内存缓存"
        
        return result


# 单例实例
_cache_manager: Optional[RedisCacheManager] = None


def get_cache_manager() -> RedisCacheManager:
    """获取缓存管理器实例"""
    global _cache_manager
    if _cache_manager is None:
        _cache_manager = RedisCacheManager()
    return _cache_manager


async def init_cache() -> RedisCacheManager:
    """初始化缓存管理器"""
    manager = get_cache_manager()
    await manager.configure_redis()
    return manager


async def close_cache() -> None:
    """关闭缓存管理器"""
    global _cache_manager
    if _cache_manager:
        await _cache_manager.close()
        _cache_manager = None
