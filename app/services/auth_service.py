"""
认证服务类

提供用户认证相关的业务逻辑，包括：
- 用户注册
- 用户登录
- 令牌刷新
- 登出
- 登录失败次数限制

安全警告：
- 内存登录尝试管理器在多进程环境下不安全，生产环境应使用Redis
"""
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Tuple
import asyncio
import hashlib
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from loguru import logger

from app.database.dao import UserDAO
from app.database.models import User, PasswordHistory
from app.models.permission import PermissionLevel
from app.models.schemas import (
    UserCreate,
    UserResponse,
    UserLogin,
    UserLoginResponse,
)
from app.core.security import SecurityUtils, PasswordStrengthError
from app.core.jwt import (
    JWTUtils,
    TokenExpiredError,
    TokenInvalidError,
    TokenBlacklistedError,
)
from app.config import settings


# 密码历史记录保留数量
PASSWORD_HISTORY_COUNT = 5


class AuthenticationError(Exception):
    """认证错误基类"""
    pass


class UserAlreadyExistsError(AuthenticationError):
    """用户已存在异常"""
    pass


class InvalidCredentialsError(AuthenticationError):
    """凭证无效异常"""
    pass


class AccountLockedError(AuthenticationError):
    """账户锁定异常"""
    pass


class AccountInactiveError(AuthenticationError):
    """账户未激活异常"""
    pass


class PasswordReuseError(AuthenticationError):
    """密码重复使用异常"""
    pass


class TokenRefreshRateLimitError(AuthenticationError):
    """令牌刷新频率限制异常"""
    pass


class LoginAttemptManager:
    """
    登录尝试管理器
    
    管理用户登录失败次数，实现账户锁定功能。
    
    安全警告：
    - 内存存储在多进程环境下不安全（如Gunicorn多worker模式）
    - 生产环境强烈建议使用Redis实现
    - 可通过设置 USE_REDIS_FOR_AUTH=True 启用Redis支持
    """
    
    def __init__(self, use_redis: bool = False):
        """
        初始化登录尝试管理器
        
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
                logger.info("登录尝试管理器已启用Redis存储")
            except Exception as e:
                logger.error(f"Redis连接失败，回退到内存存储: {e}")
                self._use_redis = False
                self._redis_client = None
        
        if not self._use_redis:
            import os
            # 生产环境强制使用Redis
            if os.getenv("DEBUG", "true").lower() == "false":
                raise ValueError("生产环境必须使用Redis存储登录尝试记录！")
            # 开发环境仍可使用内存存储
            # 格式: {username: {"count": int, "locked_until": datetime}}
            self._attempts: Dict[str, Dict[str, Any]] = {}
            logger.warning(
                "警告: 登录尝试管理器使用内存存储，多进程环境下不安全！"
                "生产环境请设置 USE_REDIS_FOR_AUTH=True 并配置Redis。"
            )
    
    def record_failed_attempt(self, username: str) -> Tuple[int, bool]:
        """
        记录登录失败尝试
        
        Args:
            username: 用户名
            
        Returns:
            (当前失败次数, 是否被锁定)
        """
        now = datetime.utcnow()
        
        if self._use_redis and self._redis_client:
            # Redis存储
            key = f"auth:login_attempts:{username}"
            lock_key = f"auth:login_lock:{username}"
            
            # 检查是否已锁定
            if self._redis_client.exists(lock_key):
                return settings.MAX_LOGIN_ATTEMPTS, True
            
            # 增加失败次数
            count = self._redis_client.incr(key)
            self._redis_client.expire(key, settings.LOGIN_LOCKOUT_MINUTES * 60)
            
            # 检查是否需要锁定
            is_locked = False
            if count >= settings.MAX_LOGIN_ATTEMPTS:
                self._redis_client.setex(
                    lock_key,
                    settings.LOGIN_LOCKOUT_MINUTES * 60,
                    "1"
                )
                is_locked = True
                logger.warning(
                    f"用户 {username} 登录失败次数达到 {count} 次，"
                    f"已锁定 {settings.LOGIN_LOCKOUT_MINUTES} 分钟"
                )
            
            return count, is_locked
        else:
            # 内存存储
            # 获取或初始化记录
            record = self._attempts.get(username, {"count": 0, "locked_until": None})
            
            # 如果锁定已过期，重置计数
            if record["locked_until"] and record["locked_until"] <= now:
                record = {"count": 0, "locked_until": None}
            
            # 增加失败次数
            record["count"] += 1
            
            # 检查是否需要锁定
            is_locked = False
            if record["count"] >= settings.MAX_LOGIN_ATTEMPTS:
                record["locked_until"] = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
                is_locked = True
                logger.warning(
                    f"用户 {username} 登录失败次数达到 {record['count']} 次，"
                    f"已锁定至 {record['locked_until']}"
                )
            
            self._attempts[username] = record
            return record["count"], is_locked
    
    def is_locked(self, username: str) -> bool:
        """
        检查账户是否被锁定
        
        Args:
            username: 用户名
            
        Returns:
            是否被锁定
        """
        if self._use_redis and self._redis_client:
            # Redis存储
            lock_key = f"auth:login_lock:{username}"
            return bool(self._redis_client.exists(lock_key))
        else:
            # 内存存储
            record = self._attempts.get(username)
            if not record:
                return False
            
            locked_until = record.get("locked_until")
            if not locked_until:
                return False
            
            # 检查锁定是否已过期
            if locked_until > datetime.utcnow():
                return True
            else:
                # 锁定已过期，清除记录
                del self._attempts[username]
                return False
    
    def get_remaining_attempts(self, username: str) -> int:
        """
        获取剩余尝试次数
        
        Args:
            username: 用户名
            
        Returns:
            剩余尝试次数
        """
        if self._use_redis and self._redis_client:
            # Redis存储
            key = f"auth:login_attempts:{username}"
            count = self._redis_client.get(key)
            if count is None:
                return settings.MAX_LOGIN_ATTEMPTS
            return max(0, settings.MAX_LOGIN_ATTEMPTS - int(count))
        else:
            # 内存存储
            record = self._attempts.get(username)
            if not record:
                return settings.MAX_LOGIN_ATTEMPTS
            
            # 如果锁定已过期，重置
            if record.get("locked_until") and record["locked_until"] <= datetime.utcnow():
                return settings.MAX_LOGIN_ATTEMPTS
            
            return max(0, settings.MAX_LOGIN_ATTEMPTS - record.get("count", 0))
    
    def reset_attempts(self, username: str) -> None:
        """
        重置登录尝试次数（登录成功后调用）
        
        Args:
            username: 用户名
        """
        if self._use_redis and self._redis_client:
            # Redis存储
            key = f"auth:login_attempts:{username}"
            lock_key = f"auth:login_lock:{username}"
            self._redis_client.delete(key, lock_key)
            logger.debug(f"已重置用户 {username} 的Redis登录尝试记录")
        else:
            # 内存存储
            if username in self._attempts:
                del self._attempts[username]
                logger.debug(f"已重置用户 {username} 的内存登录尝试记录")
    
    def get_lockout_remaining_time(self, username: str) -> Optional[int]:
        """
        获取锁定剩余时间（分钟）
        
        Args:
            username: 用户名
            
        Returns:
            剩余分钟数，如果未锁定则返回None
        """
        if self._use_redis and self._redis_client:
            # Redis存储
            lock_key = f"auth:login_lock:{username}"
            ttl = self._redis_client.ttl(lock_key)
            if ttl > 0:
                return (ttl // 60) + 1  # 向上取整
            return None
        else:
            # 内存存储
            record = self._attempts.get(username)
            if not record or not record.get("locked_until"):
                return None
            
            remaining = record["locked_until"] - datetime.utcnow()
            if remaining.total_seconds() <= 0:
                return None
            
            return int(remaining.total_seconds() / 60) + 1


# 全局登录尝试管理器实例（根据配置选择存储方式）
_login_attempt_manager = LoginAttemptManager(use_redis=settings.USE_REDIS_FOR_AUTH)


# 令牌刷新频率限制管理器
class TokenRefreshRateLimiter:
    """
    令牌刷新频率限制器
    
    防止令牌刷新接口被滥用。
    """
    
    def __init__(self, use_redis: bool = False):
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
                self._redis_client.ping()
            except Exception:
                self._use_redis = False
                self._redis_client = None
        
        if not self._use_redis:
            # 内存存储：{user_id: last_refresh_time}
            self._last_refresh: Dict[int, datetime] = {}
    
    def check_and_update(self, user_id: int) -> bool:
        """
        检查是否允许刷新，并更新最后刷新时间
        
        Args:
            user_id: 用户ID
            
        Returns:
            是否允许刷新
        """
        now = datetime.utcnow()
        min_interval = timedelta(seconds=settings.TOKEN_REFRESH_MIN_INTERVAL)
        
        if self._use_redis and self._redis_client:
            key = f"auth:token_refresh:{user_id}"
            last_refresh = self._redis_client.get(key)
            if last_refresh:
                last_time = datetime.fromisoformat(last_refresh)
                if now - last_time < min_interval:
                    return False
            self._redis_client.setex(
                key,
                settings.TOKEN_REFRESH_MIN_INTERVAL * 2,
                now.isoformat()
            )
            return True
        else:
            last_time = self._last_refresh.get(user_id)
            if last_time and now - last_time < min_interval:
                return False
            self._last_refresh[user_id] = now
            return True


# 全局令牌刷新频率限制器
_token_refresh_limiter = TokenRefreshRateLimiter(use_redis=settings.USE_REDIS_FOR_AUTH)


class AuthService:
    """
    认证服务类
    
    提供用户认证相关的业务逻辑。
    """
    
    def __init__(self, session: AsyncSession):
        """
        初始化认证服务
        
        Args:
            session: 数据库会话
        """
        self.session = session
        self.user_dao = UserDAO(session)
    
    async def register(
        self,
        user_data: UserCreate,
    ) -> User:
        """
        用户注册
        
        Args:
            user_data: 用户注册数据
            
        Returns:
            创建的用户对象
            
        Raises:
            UserAlreadyExistsError: 用户名或邮箱已存在
            PasswordStrengthError: 密码强度不足
        """
        # 检查用户名是否已存在
        existing_user = await self.user_dao.get_by_username(user_data.username)
        if existing_user:
            raise UserAlreadyExistsError(f"用户名 '{user_data.username}' 已存在")
        
        # 检查邮箱是否已存在
        existing_email = await self.user_dao.get_by_email(user_data.email)
        if existing_email:
            raise UserAlreadyExistsError(f"邮箱 '{user_data.email}' 已被注册")
        
        # 验证密码强度
        SecurityUtils.check_password_strength(user_data.password)
        
        # 检查是否为常见弱密码
        if SecurityUtils.is_password_common(user_data.password):
            raise PasswordStrengthError(
                "密码过于简单",
                ["请使用更复杂的密码，避免使用常见密码"]
            )
        
        # 创建用户
        password_hash = SecurityUtils.hash_password(user_data.password)
        
        user = User(
            username=user_data.username,
            email=user_data.email,
            password_hash=password_hash,
            full_name=user_data.full_name,
            department=user_data.department,
            permission_level=user_data.permission_level,
            is_active=True,
            is_superuser=False,
        )
        
        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user)
        
        logger.info(f"用户注册成功: {user.username} (ID: {user.id})")
        return user
    
    async def login(
        self,
        login_data: UserLogin,
    ) -> Tuple[User, str, str]:
        """
        用户登录
        
        Args:
            login_data: 登录数据
            
        Returns:
            (用户对象, access_token, refresh_token)
            
        Raises:
            AccountLockedError: 账户被锁定
            InvalidCredentialsError: 凭证无效
            AccountInactiveError: 账户未激活
        """
        username = login_data.username
        
        # 检查账户是否被锁定
        if _login_attempt_manager.is_locked(username):
            remaining_time = _login_attempt_manager.get_lockout_remaining_time(username)
            raise AccountLockedError(
                f"账户已被锁定，请在 {remaining_time} 分钟后重试"
            )
        
        # 查找用户
        user = await self.user_dao.get_by_username(username)
        
        # 统一的错误消息，防止用户名枚举攻击
        GENERIC_ERROR_MSG = "用户名或密码错误"
        
        # 验证用户是否存在
        if not user:
            # 记录失败尝试（即使不存在用户，也记录以防止用户名枚举）
            _login_attempt_manager.record_failed_attempt(username)
            # 添加随机延迟，防止通过响应时间判断用户是否存在
            await asyncio.sleep(0.1 + (hashlib.md5(username.encode()).hexdigest()[0] == '0') * 0.2)
            raise InvalidCredentialsError(GENERIC_ERROR_MSG)
        
        # 验证密码
        if not SecurityUtils.verify_password(login_data.password, user.password_hash):
            # 记录失败尝试
            failed_count, is_locked = _login_attempt_manager.record_failed_attempt(username)
            
            if is_locked:
                raise AccountLockedError(
                    f"登录失败次数过多，账户已被锁定 {settings.LOGIN_LOCKOUT_MINUTES} 分钟"
                )
            else:
                # 添加随机延迟，防止通过响应时间判断密码是否正确
                await asyncio.sleep(0.1 + (failed_count % 2) * 0.1)
                raise InvalidCredentialsError(GENERIC_ERROR_MSG)
        
        # 检查账户是否激活
        if not user.is_active:
            raise AccountInactiveError("账户未激活，请联系管理员")
        
        # 登录成功，重置失败尝试次数
        _login_attempt_manager.reset_attempts(username)
        
        # 更新最后登录时间
        await self.user_dao.update_last_login(user.id)
        await self.session.commit()
        
        # 生成令牌
        access_token = JWTUtils.create_access_token(
            user_id=user.id,
            username=user.username,
            permission_level=user.permission_level.value,
        )
        
        refresh_token = JWTUtils.create_refresh_token(user_id=user.id)
        
        logger.info(f"用户登录成功: {user.username} (ID: {user.id})")
        
        return user, access_token, refresh_token
    
    async def refresh_tokens(
        self,
        refresh_token: str,
    ) -> Tuple[str, str]:
        """
        刷新令牌
        
        Args:
            refresh_token: 刷新令牌
            
        Returns:
            (新的access_token, 新的refresh_token)
            
        Raises:
            TokenExpiredError: 令牌已过期
            TokenInvalidError: 令牌无效
            TokenBlacklistedError: 令牌已在黑名单中
            AccountInactiveError: 账户未激活
            TokenRefreshRateLimitError: 刷新频率过高
        """
        # 验证刷新令牌
        payload = JWTUtils.verify_refresh_token(refresh_token)
        
        # 获取用户ID
        user_id = int(payload.get("sub"))
        
        # 检查刷新频率限制
        if not _token_refresh_limiter.check_and_update(user_id):
            raise TokenRefreshRateLimitError(
                f"令牌刷新过于频繁，请等待 {settings.TOKEN_REFRESH_MIN_INTERVAL} 秒后再试"
            )
        
        # 查询用户
        user = await self.user_dao.get_by_id(user_id)
        if not user:
            raise TokenInvalidError("用户不存在")
        
        # 检查账户是否激活
        if not user.is_active:
            raise AccountInactiveError("账户未激活，请联系管理员")
        
        # 将旧的刷新令牌加入黑名单
        JWTUtils.revoke_token(refresh_token)
        
        # 生成新的令牌
        new_access_token = JWTUtils.create_access_token(
            user_id=user.id,
            username=user.username,
            permission_level=user.permission_level.value,
        )
        
        new_refresh_token = JWTUtils.create_refresh_token(user_id=user.id)
        
        logger.info(f"令牌刷新成功: user_id={user.id}")
        
        return new_access_token, new_refresh_token
    
    async def logout(
        self,
        access_token: str,
        refresh_token: Optional[str] = None,
    ) -> bool:
        """
        用户登出
        
        Args:
            access_token: 访问令牌
            refresh_token: 刷新令牌（可选）
            
        Returns:
            是否成功登出
        """
        # 撤销访问令牌
        access_revoked = JWTUtils.revoke_token(access_token)
        
        # 撤销刷新令牌（如果提供）
        refresh_revoked = False
        if refresh_token:
            refresh_revoked = JWTUtils.revoke_token(refresh_token)
        
        if access_revoked or refresh_revoked:
            logger.info("用户登出成功")
            return True
        
        return False
    
    async def validate_access_token(
        self,
        access_token: str,
    ) -> User:
        """
        验证访问令牌并返回用户对象
        
        Args:
            access_token: 访问令牌
            
        Returns:
            用户对象
            
        Raises:
            TokenExpiredError: 令牌已过期
            TokenInvalidError: 令牌无效
            TokenBlacklistedError: 令牌已在黑名单中
            AccountInactiveError: 账户未激活
        """
        # 验证令牌
        payload = JWTUtils.verify_access_token(access_token)
        
        # 获取用户ID
        user_id = int(payload.get("sub"))
        
        # 查询用户
        user = await self.user_dao.get_by_id(user_id)
        if not user:
            raise TokenInvalidError("用户不存在")
        
        # 检查账户是否激活
        if not user.is_active:
            raise AccountInactiveError("账户未激活")
        
        return user
    
    async def change_password(
        self,
        user_id: int,
        old_password: str,
        new_password: str,
    ) -> bool:
        """
        修改密码
        
        Args:
            user_id: 用户ID
            old_password: 旧密码
            new_password: 新密码
            
        Returns:
            是否成功修改
            
        Raises:
            InvalidCredentialsError: 旧密码错误
            PasswordStrengthError: 新密码强度不足
            PasswordReuseError: 新密码与旧密码相同或与历史密码重复
        """
        # 查询用户
        user = await self.user_dao.get_by_id(user_id)
        if not user:
            raise InvalidCredentialsError("用户不存在")
        
        # 验证旧密码
        if not SecurityUtils.verify_password(old_password, user.password_hash):
            raise InvalidCredentialsError("旧密码错误")
        
        # 检查新密码是否与当前密码相同
        if SecurityUtils.verify_password(new_password, user.password_hash):
            raise PasswordReuseError(
                "新密码不能与当前密码相同"
            )
        
        # 验证新密码强度
        SecurityUtils.check_password_strength(new_password)
        
        # 检查是否为常见弱密码
        if SecurityUtils.is_password_common(new_password):
            raise PasswordStrengthError(
                "密码过于简单",
                ["请使用更复杂的密码，避免使用常见密码"]
            )
        
        # 检查密码历史记录
        await self._check_password_history(user_id, new_password)
        
        # 将当前密码加入历史记录
        await self._add_password_history(user_id, user.password_hash)
        
        # 更新密码
        new_password_hash = SecurityUtils.hash_password(new_password)
        user.password_hash = new_password_hash
        user.updated_at = datetime.utcnow()
        user.password_changed_at = datetime.utcnow()
        
        await self.session.flush()
        
        logger.info(f"用户 {user.username} 修改密码成功")
        
        return True
    
    async def _check_password_history(self, user_id: int, new_password: str) -> None:
        """
        检查密码是否在历史记录中
        
        Args:
            user_id: 用户ID
            new_password: 新密码
            
        Raises:
            PasswordReuseError: 密码在历史记录中
        """
        # 查询最近的密码历史记录
        stmt = (
            select(PasswordHistory)
            .where(PasswordHistory.user_id == user_id)
            .order_by(PasswordHistory.created_at.desc())
            .limit(PASSWORD_HISTORY_COUNT)
        )
        result = await self.session.execute(stmt)
        history_records = result.scalars().all()
        
        # 检查新密码是否与历史密码相同
        for record in history_records:
            if SecurityUtils.verify_password(new_password, record.password_hash):
                raise PasswordReuseError(
                    f"新密码不能与最近 {PASSWORD_HISTORY_COUNT} 次使用的密码相同"
                )
    
    async def _add_password_history(self, user_id: int, password_hash: str) -> None:
        """
        添加密码到历史记录
        
        Args:
            user_id: 用户ID
            password_hash: 密码哈希
        """
        # 添加新记录
        history = PasswordHistory(
            user_id=user_id,
            password_hash=password_hash,
        )
        self.session.add(history)
        
        # 清理过旧的历史记录（只保留最近的N条）
        stmt = (
            select(PasswordHistory.id)
            .where(PasswordHistory.user_id == user_id)
            .order_by(PasswordHistory.created_at.desc())
            .offset(PASSWORD_HISTORY_COUNT)
        )
        result = await self.session.execute(stmt)
        old_ids = [row[0] for row in result.fetchall()]
        
        if old_ids:
            delete_stmt = delete(PasswordHistory).where(PasswordHistory.id.in_(old_ids))
            await self.session.execute(delete_stmt)
    
    async def get_current_user(
        self,
        user_id: int,
    ) -> Optional[User]:
        """
        获取当前用户
        
        Args:
            user_id: 用户ID
            
        Returns:
            用户对象，如果不存在则返回None
        """
        return await self.user_dao.get_by_id(user_id)


# 导出
__all__ = [
    "AuthService",
    "AuthenticationError",
    "UserAlreadyExistsError",
    "InvalidCredentialsError",
    "AccountLockedError",
    "AccountInactiveError",
    "PasswordReuseError",
    "TokenRefreshRateLimitError",
    "LoginAttemptManager",
    "TokenRefreshRateLimiter",
    "_login_attempt_manager",
    "_token_refresh_limiter",
]
