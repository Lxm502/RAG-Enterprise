"""
JWT工具类

提供JWT令牌的生成、验证和黑名单管理功能。
使用PyJWT库实现，支持access_token和refresh_token。

安全警告：
- 内存黑名单在多进程环境下不安全，生产环境应使用Redis
- 请确保JWT_SECRET_KEY在生产环境中使用安全的随机密钥
"""
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import jwt
from loguru import logger

from app.config import settings


class TokenExpiredError(Exception):
    """令牌已过期异常"""
    pass


class TokenInvalidError(Exception):
    """令牌无效异常"""
    pass


class TokenBlacklistedError(Exception):
    """令牌已加入黑名单异常"""
    pass


class TokenBlacklist:
    """
    令牌黑名单管理类
    
    用于管理已失效的令牌（如用户登出时）。
    
    安全警告：
    - 内存存储在多进程环境下不安全（如Gunicorn多worker模式）
    - 生产环境强烈建议使用Redis实现
    - 可通过设置 USE_REDIS_FOR_AUTH=True 启用Redis支持
    """
    
    def __init__(self, use_redis: bool = False):
        """
        初始化黑名单管理器
        
        Args:
            use_redis: 是否使用Redis存储（生产环境推荐）
        """
        self._use_redis = use_redis
        self._redis_client = None
        
        if use_redis:
            try:
                import redis
                self._redis_client = redis.Redis(
                    host=settings.REDIS_HOST,
                    port=settings.REDIS_PORT,
                    password=settings.REDIS_PASSWORD,
                    db=settings.REDIS_DB,
                    decode_responses=True
                )
                # 测试连接
                self._redis_client.ping()
                logger.info("JWT黑名单已启用Redis存储")
            except Exception as e:
                logger.error(f"Redis连接失败，回退到内存存储: {e}")
                self._use_redis = False
                self._redis_client = None
        
        if not self._use_redis:
            # 内存存储黑名单（生产环境应使用Redis）
            # 格式: {jti: expire_time}
            self._blacklist: Dict[str, datetime] = {}
            logger.warning(
                "警告: JWT黑名单使用内存存储，多进程环境下不安全！"
                "生产环境请设置 USE_REDIS_FOR_AUTH=True 并配置Redis。"
            )
    
    def add(self, jti: str, expires_at: datetime) -> None:
        """
        将令牌加入黑名单
        
        Args:
            jti: 令牌唯一标识
            expires_at: 令牌过期时间
        """
        if self._use_redis and self._redis_client:
            # Redis存储：使用TTL自动过期
            ttl = int((expires_at - datetime.utcnow()).total_seconds())
            if ttl > 0:
                key = f"jwt:blacklist:{jti}"
                self._redis_client.setex(key, ttl, "1")
                logger.debug(f"令牌已加入Redis黑名单: {jti[:8]}...")
        else:
            # 内存存储
            self._blacklist[jti] = expires_at
            logger.debug(f"令牌已加入内存黑名单: {jti[:8]}...")
            
            # 清理过期的黑名单条目
            self._cleanup_expired()
    
    def is_blacklisted(self, jti: str) -> bool:
        """
        检查令牌是否在黑名单中
        
        Args:
            jti: 令牌唯一标识
            
        Returns:
            是否在黑名单中
        """
        if self._use_redis and self._redis_client:
            # Redis存储
            key = f"jwt:blacklist:{jti}"
            return bool(self._redis_client.exists(key))
        else:
            # 内存存储
            if jti in self._blacklist:
                # 检查是否已过期
                if self._blacklist[jti] > datetime.utcnow():
                    return True
                else:
                    # 已过期，从黑名单中移除
                    del self._blacklist[jti]
            return False
    
    def _cleanup_expired(self) -> None:
        """清理已过期的黑名单条目"""
        now = datetime.utcnow()
        expired_jtis = [
            jti for jti, expire_time in self._blacklist.items()
            if expire_time <= now
        ]
        for jti in expired_jtis:
            del self._blacklist[jti]
        
        if expired_jtis:
            logger.debug(f"清理了 {len(expired_jtis)} 个过期的黑名单条目")
    
    def clear_all(self) -> None:
        """清空黑名单"""
        if self._use_redis and self._redis_client:
            # Redis存储：删除所有黑名单键
            keys = self._redis_client.keys("jwt:blacklist:*")
            if keys:
                self._redis_client.delete(*keys)
            logger.info("Redis黑名单已清空")
        else:
            # 内存存储
            self._blacklist.clear()
            logger.info("内存黑名单已清空")


# 全局黑名单实例（根据配置选择存储方式）
_token_blacklist = TokenBlacklist(use_redis=settings.USE_REDIS_FOR_AUTH)


class JWTUtils:
    """
    JWT工具类
    
    提供令牌生成、验证和黑名单管理功能。
    """
    
    # 令牌类型
    TOKEN_TYPE_ACCESS = "access"
    TOKEN_TYPE_REFRESH = "refresh"
    
    @classmethod
    def create_access_token(
        cls,
        user_id: int,
        username: str,
        permission_level: str,
        expires_delta: Optional[timedelta] = None,
        additional_claims: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        创建访问令牌
        
        Args:
            user_id: 用户ID
            username: 用户名
            permission_level: 权限级别
            expires_delta: 过期时间增量，None则使用默认值
            additional_claims: 额外的声明
            
        Returns:
            JWT访问令牌
        """
        if expires_delta is None:
            expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        
        now = datetime.utcnow()
        expire = now + expires_delta
        
        # 生成唯一标识
        jti = cls._generate_jti(user_id, cls.TOKEN_TYPE_ACCESS, now)
        
        # 构建payload
        payload = {
            "sub": str(user_id),  # subject: 用户ID
            "username": username,
            "permission_level": permission_level,
            "type": cls.TOKEN_TYPE_ACCESS,
            "jti": jti,  # JWT ID: 唯一标识
            "iat": now,  # issued at: 签发时间
            "exp": expire,  # expiration: 过期时间
            "iss": settings.JWT_ISSUER,  # issuer: 签发者
            "aud": settings.JWT_AUDIENCE,  # audience: 受众
        }
        
        # 添加额外声明
        if additional_claims:
            payload.update(additional_claims)
        
        token = jwt.encode(
            payload,
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM
        )
        
        logger.debug(f"创建访问令牌: user_id={user_id}, expires_at={expire}")
        return token
    
    @classmethod
    def create_refresh_token(
        cls,
        user_id: int,
        expires_delta: Optional[timedelta] = None,
    ) -> str:
        """
        创建刷新令牌
        
        Args:
            user_id: 用户ID
            expires_delta: 过期时间增量，None则使用默认值
            
        Returns:
            JWT刷新令牌
        """
        if expires_delta is None:
            expires_delta = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        
        now = datetime.utcnow()
        expire = now + expires_delta
        
        # 生成唯一标识
        jti = cls._generate_jti(user_id, cls.TOKEN_TYPE_REFRESH, now)
        
        # 构建payload
        payload = {
            "sub": str(user_id),
            "type": cls.TOKEN_TYPE_REFRESH,
            "jti": jti,
            "iat": now,
            "exp": expire,
            "iss": settings.JWT_ISSUER,  # issuer: 签发者
            "aud": settings.JWT_AUDIENCE,  # audience: 受众
        }
        
        token = jwt.encode(
            payload,
            settings.JWT_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM
        )
        
        logger.debug(f"创建刷新令牌: user_id={user_id}, expires_at={expire}")
        return token
    
    @classmethod
    def decode_token(cls, token: str) -> Dict[str, Any]:
        """
        解码并验证令牌
        
        Args:
            token: JWT令牌
            
        Returns:
            解码后的payload
            
        Raises:
            TokenExpiredError: 令牌已过期
            TokenInvalidError: 令牌无效
            TokenBlacklistedError: 令牌已在黑名单中
        """
        try:
            payload = jwt.decode(
                token,
                settings.JWT_SECRET_KEY,
                algorithms=[settings.JWT_ALGORITHM],
                issuer=settings.JWT_ISSUER,
                audience=settings.JWT_AUDIENCE,
                options={
                    "verify_iss": True,  # 验证签发者
                    "verify_aud": True,  # 验证受众
                    "require": ["exp", "iat", "iss", "aud", "jti"],  # 必须包含的声明
                }
            )
            
            # 检查黑名单
            jti = payload.get("jti")
            if jti and _token_blacklist.is_blacklisted(jti):
                logger.warning(f"令牌已在黑名单中: {jti[:8]}...")
                raise TokenBlacklistedError("令牌已失效，请重新登录")
            
            return payload
            
        except jwt.ExpiredSignatureError:
            logger.warning("令牌已过期")
            raise TokenExpiredError("令牌已过期，请刷新令牌或重新登录")
        except jwt.InvalidIssuerError:
            logger.warning("令牌签发者无效")
            raise TokenInvalidError("令牌签发者无效")
        except jwt.InvalidAudienceError:
            logger.warning("令牌受众无效")
            raise TokenInvalidError("令牌受众无效")
        except jwt.MissingRequiredClaimError as e:
            logger.warning(f"令牌缺少必要声明: {e}")
            raise TokenInvalidError(f"令牌缺少必要声明: {str(e)}")
        except jwt.InvalidTokenError as e:
            logger.warning(f"令牌无效: {e}")
            raise TokenInvalidError(f"令牌无效: {str(e)}")
    
    @classmethod
    def verify_access_token(cls, token: str) -> Dict[str, Any]:
        """
        验证访问令牌
        
        Args:
            token: JWT访问令牌
            
        Returns:
            解码后的payload
            
        Raises:
            TokenExpiredError: 令牌已过期
            TokenInvalidError: 令牌无效或类型不正确
            TokenBlacklistedError: 令牌已在黑名单中
        """
        payload = cls.decode_token(token)
        
        # 验证令牌类型
        if payload.get("type") != cls.TOKEN_TYPE_ACCESS:
            raise TokenInvalidError("令牌类型不正确，需要访问令牌")
        
        return payload
    
    @classmethod
    def verify_refresh_token(cls, token: str) -> Dict[str, Any]:
        """
        验证刷新令牌
        
        Args:
            token: JWT刷新令牌
            
        Returns:
            解码后的payload
            
        Raises:
            TokenExpiredError: 令牌已过期
            TokenInvalidError: 令牌无效或类型不正确
            TokenBlacklistedError: 令牌已在黑名单中
        """
        payload = cls.decode_token(token)
        
        # 验证令牌类型
        if payload.get("type") != cls.TOKEN_TYPE_REFRESH:
            raise TokenInvalidError("令牌类型不正确，需要刷新令牌")
        
        return payload
    
    @classmethod
    def revoke_token(cls, token: str) -> bool:
        """
        撤销令牌（加入黑名单）
        
        Args:
            token: JWT令牌
            
        Returns:
            是否成功撤销
        """
        try:
            payload = cls.decode_token(token)
            jti = payload.get("jti")
            exp = payload.get("exp")
            
            if jti and exp:
                expires_at = datetime.utcfromtimestamp(exp)
                _token_blacklist.add(jti, expires_at)
                logger.info(f"令牌已撤销: {jti[:8]}...")
                return True
            
            return False
            
        except (TokenExpiredError, TokenInvalidError):
            # 令牌已过期或无效，无需撤销
            return False
    
    @classmethod
    def revoke_all_user_tokens(cls, user_id: int) -> None:
        """
        撤销用户的所有令牌
        
        注意：当前实现无法主动撤销所有令牌，
        在生产环境中应使用Redis存储用户令牌版本号。
        
        Args:
            user_id: 用户ID
        """
        logger.warning(
            f"请求撤销用户 {user_id} 的所有令牌，"
            "但当前实现不支持主动撤销。建议在生产环境中使用令牌版本号机制。"
        )
    
    @classmethod
    def get_token_expiry(cls, token: str) -> Optional[datetime]:
        """
        获取令牌过期时间
        
        Args:
            token: JWT令牌
            
        Returns:
            过期时间，如果令牌无效则返回None
        """
        try:
            payload = cls.decode_token(token)
            exp = payload.get("exp")
            if exp:
                return datetime.utcfromtimestamp(exp)
        except (TokenExpiredError, TokenInvalidError):
            pass
        return None
    
    @classmethod
    def get_user_id_from_token(cls, token: str) -> Optional[int]:
        """
        从令牌中获取用户ID
        
        Args:
            token: JWT令牌
            
        Returns:
            用户ID，如果令牌无效则返回None
        """
        try:
            payload = cls.decode_token(token)
            sub = payload.get("sub")
            return int(sub) if sub else None
        except (TokenExpiredError, TokenInvalidError, ValueError):
            return None
    
    @staticmethod
    def _generate_jti(user_id: int, token_type: str, timestamp: datetime) -> str:
        """
        生成令牌唯一标识
        
        Args:
            user_id: 用户ID
            token_type: 令牌类型
            timestamp: 时间戳
            
        Returns:
            唯一标识字符串
        """
        import uuid
        return f"{user_id}_{token_type}_{timestamp.timestamp()}_{uuid.uuid4().hex[:8]}"


# 导出
__all__ = [
    "JWTUtils",
    "TokenExpiredError",
    "TokenInvalidError",
    "TokenBlacklistedError",
    "TokenBlacklist",
    "_token_blacklist",
]
