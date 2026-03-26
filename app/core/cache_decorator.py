"""
缓存装饰器模块

功能特性:
1. 函数结果缓存装饰器
2. 支持异步函数
3. 支持自定义缓存键生成
4. 支持TTL设置
5. 支持条件缓存
6. 支持缓存失效
"""
from typing import Optional, Any, Callable, Union
from functools import wraps
import asyncio
import hashlib
import json
from loguru import logger

from app.core.cache import get_cache_manager, RedisCacheManager


def generate_key_from_args(
    func_name: str,
    args: tuple,
    kwargs: dict,
    key_params: Optional[list] = None
) -> str:
    """
    根据函数参数生成缓存键
    
    Args:
        func_name: 函数名
        args: 位置参数
        kwargs: 关键字参数
        key_params: 参与生成键的参数名列表
    
    Returns:
        缓存键
    """
    key_parts = [func_name]
    
    # 添加位置参数
    for i, arg in enumerate(args):
        if key_params is None or f"arg{i}" in key_params:
            if isinstance(arg, (str, int, float, bool)):
                key_parts.append(str(arg))
            elif isinstance(arg, (list, dict)):
                key_parts.append(
                    hashlib.md5(
                        json.dumps(arg, sort_keys=True).encode()
                    ).hexdigest()[:16]
                )
            else:
                key_parts.append(str(hash(arg)))
    
    # 添加关键字参数
    for k, v in sorted(kwargs.items()):
        if key_params is None or k in key_params:
            if isinstance(v, (str, int, float, bool)):
                key_parts.append(f"{k}={v}")
            elif isinstance(v, (list, dict)):
                key_parts.append(
                    f"{k}={hashlib.md5(json.dumps(v, sort_keys=True).encode()).hexdigest()[:16]}"
                )
            else:
                key_parts.append(f"{k}={hash(v)}")
    
    return ":".join(key_parts)


def cached(
    ttl: int = 1800,
    key_prefix: Optional[str] = None,
    key_params: Optional[list] = None,
    condition: Optional[Callable] = None,
    skip_cache: Optional[Callable] = None
):
    """
    缓存装饰器
    
    Args:
        ttl: 缓存过期时间（秒），默认30分钟
        key_prefix: 缓存键前缀
        key_params: 参与生成缓存键的参数名列表
        condition: 条件函数，返回True时才缓存
        skip_cache: 跳过缓存函数，返回True时不使用缓存
    
    Returns:
        装饰器函数
    
    Example:
        @cached(ttl=3600, key_prefix="user")
        async def get_user(user_id: int):
            return await db.get_user(user_id)
        
        @cached(key_params=["query", "top_k"])
        async def search(query: str, top_k: int = 5):
            return await vector_search(query, top_k)
    """
    def decorator(func: Callable) -> Callable:
        # 判断是否为异步函数
        is_async = asyncio.iscoroutinefunction(func)
        
        # 生成缓存键前缀
        prefix = key_prefix or func.__name__
        
        if is_async:
            @wraps(func)
            async def async_wrapper(*args, **kwargs) -> Any:
                # 检查是否跳过缓存
                if skip_cache and skip_cache(*args, **kwargs):
                    return await func(*args, **kwargs)
                
                # 生成缓存键
                cache_key = generate_key_from_args(
                    prefix, args, kwargs, key_params
                )
                cache_manager = get_cache_manager()
                
                # 尝试从缓存获取
                cached_value = await cache_manager.get(cache_key)
                if cached_value is not None:
                    logger.debug(f"缓存命中: {cache_key}")
                    return cached_value
                
                # 执行函数
                result = await func(*args, **kwargs)
                
                # 检查是否满足缓存条件
                if condition and not condition(result):
                    return result
                
                # 写入缓存
                await cache_manager.set(cache_key, result, ttl)
                logger.debug(f"缓存写入: {cache_key}")
                
                return result
            
            return async_wrapper
        else:
            @wraps(func)
            def sync_wrapper(*args, **kwargs) -> Any:
                # 检查是否跳过缓存
                if skip_cache and skip_cache(*args, **kwargs):
                    return func(*args, **kwargs)
                
                # 生成缓存键
                cache_key = generate_key_from_args(
                    prefix, args, kwargs, key_params
                )
                cache_manager = get_cache_manager()
                
                # 尝试从缓存获取（同步方式）
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    cached_value = loop.run_until_complete(
                        cache_manager.get(cache_key)
                    )
                    if cached_value is not None:
                        logger.debug(f"缓存命中: {cache_key}")
                        return cached_value
                    
                    # 执行函数
                    result = func(*args, **kwargs)
                    
                    # 检查是否满足缓存条件
                    if condition and not condition(result):
                        return result
                    
                    # 写入缓存
                    loop.run_until_complete(
                        cache_manager.set(cache_key, result, ttl)
                    )
                    logger.debug(f"缓存写入: {cache_key}")
                    
                    return result
                finally:
                    loop.close()
            
            return sync_wrapper
    
    return decorator


def cache_result(
    key: Union[str, Callable],
    ttl: int = 1800
):
    """
    简化的缓存装饰器，使用固定的缓存键
    
    Args:
        key: 缓存键或生成缓存键的函数
        ttl: 缓存过期时间（秒）
    
    Returns:
        装饰器函数
    
    Example:
        @cache_result("config:settings", ttl=3600)
        async def get_settings():
            return await load_settings()
        
        @cache_result(lambda: f"user:{get_current_user_id()}")
        async def get_user_profile():
            return await load_profile()
    """
    def decorator(func: Callable) -> Callable:
        is_async = asyncio.iscoroutinefunction(func)
        
        if is_async:
            @wraps(func)
            async def async_wrapper(*args, **kwargs) -> Any:
                # 生成缓存键
                if callable(key):
                    cache_key = key()
                else:
                    cache_key = key
                
                cache_manager = get_cache_manager()
                
                # 尝试从缓存获取
                cached_value = await cache_manager.get(cache_key)
                if cached_value is not None:
                    return cached_value
                
                # 执行函数
                result = await func(*args, **kwargs)
                
                # 写入缓存
                await cache_manager.set(cache_key, result, ttl)
                
                return result
            
            return async_wrapper
        else:
            @wraps(func)
            def sync_wrapper(*args, **kwargs) -> Any:
                # 生成缓存键
                if callable(key):
                    cache_key = key()
                else:
                    cache_key = key
                
                cache_manager = get_cache_manager()
                
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    # 尝试从缓存获取
                    cached_value = loop.run_until_complete(
                        cache_manager.get(cache_key)
                    )
                    if cached_value is not None:
                        return cached_value
                    
                    # 执行函数
                    result = func(*args, **kwargs)
                    
                    # 写入缓存
                    loop.run_until_complete(
                        cache_manager.set(cache_key, result, ttl)
                    )
                    
                    return result
                finally:
                    loop.close()
            
            return sync_wrapper
    
    return decorator


def invalidate_cache(
    keys: Optional[list] = None,
    pattern: Optional[str] = None
):
    """
    缓存失效装饰器
    
    Args:
        keys: 要失效的缓存键列表
        pattern: 要失效的缓存模式
    
    Returns:
        装饰器函数
    
    Example:
        @invalidate_cache(pattern="user:*")
        async def update_user(user_id: int, data: dict):
            return await db.update_user(user_id, data)
    """
    def decorator(func: Callable) -> Callable:
        is_async = asyncio.iscoroutinefunction(func)
        
        if is_async:
            @wraps(func)
            async def async_wrapper(*args, **kwargs) -> Any:
                # 执行函数
                result = await func(*args, **kwargs)
                
                # 使缓存失效
                cache_manager = get_cache_manager()
                count = await cache_manager.invalidate(keys, pattern)
                logger.debug(f"缓存失效: {count} 个键")
                
                return result
            
            return async_wrapper
        else:
            @wraps(func)
            def sync_wrapper(*args, **kwargs) -> Any:
                # 执行函数
                result = func(*args, **kwargs)
                
                # 使缓存失效
                cache_manager = get_cache_manager()
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    count = loop.run_until_complete(
                        cache_manager.invalidate(keys, pattern)
                    )
                    logger.debug(f"缓存失效: {count} 个键")
                finally:
                    loop.close()
                
                return result
            
            return sync_wrapper
    
    return decorator


class CacheContext:
    """
    缓存上下文管理器
    
    用于临时修改缓存行为
    
    Example:
        async with CacheContext(ttl=60) as cache:
            await cache.set("key", "value")
    """
    
    def __init__(
        self,
        ttl: Optional[int] = None,
        enabled: bool = True
    ):
        self.ttl = ttl
        self.enabled = enabled
        self.cache_manager: Optional[RedisCacheManager] = None
    
    async def __aenter__(self) -> 'CacheContext':
        self.cache_manager = get_cache_manager()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        pass
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None):
        """设置缓存"""
        if not self.enabled:
            return
        ttl = ttl or self.ttl or 1800
        await self.cache_manager.set(key, value, ttl)
    
    async def get(self, key: str, default: Optional[Any] = None):
        """获取缓存"""
        if not self.enabled:
            return default
        return await self.cache_manager.get(key, default)


def cache_method(
    ttl: int = 1800,
    key_prefix: Optional[str] = None
):
    """
    方法缓存装饰器（自动处理self参数）
    
    Args:
        ttl: 缓存过期时间（秒）
        key_prefix: 缓存键前缀
    
    Returns:
        装饰器函数
    
    Example:
        class UserService:
            @cache_method(ttl=3600)
            async def get_user(self, user_id: int):
                return await self.db.get_user(user_id)
    """
    def decorator(func: Callable) -> Callable:
        is_async = asyncio.iscoroutinefunction(func)
        prefix = key_prefix or func.__name__
        
        if is_async:
            @wraps(func)
            async def async_wrapper(self, *args, **kwargs) -> Any:
                # 生成缓存键（包含类名）
                class_name = self.__class__.__name__
                cache_key = generate_key_from_args(
                    f"{class_name}:{prefix}", args, kwargs
                )
                
                cache_manager = get_cache_manager()
                
                # 尝试从缓存获取
                cached_value = await cache_manager.get(cache_key)
                if cached_value is not None:
                    return cached_value
                
                # 执行方法
                result = await func(self, *args, **kwargs)
                
                # 写入缓存
                await cache_manager.set(cache_key, result, ttl)
                
                return result
            
            return async_wrapper
        else:
            @wraps(func)
            def sync_wrapper(self, *args, **kwargs) -> Any:
                # 生成缓存键（包含类名）
                class_name = self.__class__.__name__
                cache_key = generate_key_from_args(
                    f"{class_name}:{prefix}", args, kwargs
                )
                
                cache_manager = get_cache_manager()
                
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    # 尝试从缓存获取
                    cached_value = loop.run_until_complete(
                        cache_manager.get(cache_key)
                    )
                    if cached_value is not None:
                        return cached_value
                    
                    # 执行方法
                    result = func(self, *args, **kwargs)
                    
                    # 写入缓存
                    loop.run_until_complete(
                        cache_manager.set(cache_key, result, ttl)
                    )
                    
                    return result
                finally:
                    loop.close()
            
            return sync_wrapper
    
    return decorator
