"""
认证中间件模块

提供基于JWT的用户认证功能，包括：
- Token验证
- 用户身份提取
- 权限级别检查
"""
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.database.models import User
from app.database.dao import UserDAO
from app.api.deps import get_db
from app.core.jwt import JWTUtils, TokenExpiredError, TokenInvalidError, TokenBlacklistedError
from app.models.permission import PermissionLevel, Permission


# HTTP Bearer认证方案
security = HTTPBearer(auto_error=False)


class AuthError(HTTPException):
    """认证错误基类"""
    
    def __init__(
        self,
        detail: str,
        status_code: int = status.HTTP_401_UNAUTHORIZED,
        headers: Optional[dict] = None,
    ):
        if headers is None:
            headers = {"WWW-Authenticate": "Bearer"}
        super().__init__(status_code=status_code, detail=detail, headers=headers)


class PermissionDeniedError(HTTPException):
    """权限不足错误"""
    
    def __init__(self, detail: str = "权限不足"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail
        )


async def verify_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> dict:
    """
    验证JWT令牌
    
    Args:
        credentials: HTTP Bearer认证凭据
        
    Returns:
        解码后的令牌payload
        
    Raises:
        AuthError: 令牌无效、过期或在黑名单中
    """
    if credentials is None:
        raise AuthError(
            detail="未提供认证令牌，请先登录",
            status_code=status.HTTP_401_UNAUTHORIZED
        )
    
    token = credentials.credentials
    
    try:
        payload = JWTUtils.verify_access_token(token)
        logger.debug(
            f"令牌验证成功: user_id={payload.get('sub')}, "
            f"username={payload.get('username')}, "
            f"level={payload.get('permission_level')}"
        )
        return payload
        
    except TokenExpiredError:
        logger.warning("令牌已过期")
        raise AuthError(
            detail="令牌已过期，请刷新令牌或重新登录",
            status_code=status.HTTP_401_UNAUTHORIZED
        )
    except TokenBlacklistedError:
        logger.warning("令牌已在黑名单中")
        raise AuthError(
            detail="令牌已失效，请重新登录",
            status_code=status.HTTP_401_UNAUTHORIZED
        )
    except TokenInvalidError as e:
        logger.warning(f"令牌无效: {e}")
        raise AuthError(
            detail=f"令牌无效: {str(e)}",
            status_code=status.HTTP_401_UNAUTHORIZED
        )


async def get_current_user(
    payload: dict = Depends(verify_token),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    获取当前用户
    
    Args:
        payload: JWT令牌payload
        db: 数据库会话
        
    Returns:
        当前用户对象
        
    Raises:
        AuthError: 用户不存在或未激活
    """
    user_id = payload.get("sub")
    if not user_id:
        raise AuthError(detail="令牌中缺少用户标识")
    
    try:
        user_id_int = int(user_id)
    except (ValueError, TypeError):
        raise AuthError(detail="用户标识格式错误")
    
    user_dao = UserDAO(db)
    user = await user_dao.get_by_id(user_id_int)
    
    if not user:
        raise AuthError(
            detail="用户不存在",
            status_code=status.HTTP_401_UNAUTHORIZED
        )
    
    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    获取当前激活用户
    
    Args:
        current_user: 当前用户
        
    Returns:
        当前激活用户对象
        
    Raises:
        AuthError: 用户未激活
    """
    if not current_user.is_active:
        raise AuthError(
            detail="账户未激活，请联系管理员",
            status_code=status.HTTP_403_FORBIDDEN
        )
    
    logger.debug(
        f"用户认证成功: {current_user.username} "
        f"(ID: {current_user.id}, Level: {current_user.permission_level.value})"
    )
    
    return current_user


def get_optional_user():
    """
    获取可选用户（不强制要求认证）
    
    用于某些接口既支持匿名访问，又支持认证用户访问的场景。
    
    Returns:
        用户对象或None
    """
    async def _get_optional_user(
        credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
        db: AsyncSession = Depends(get_db),
    ) -> Optional[User]:
        if credentials is None:
            return None
        
        try:
            token = credentials.credentials
            payload = JWTUtils.verify_access_token(token)
            
            user_id = payload.get("sub")
            if not user_id:
                return None
            
            user_dao = UserDAO(db)
            user = await user_dao.get_by_id(int(user_id))
            
            if user and user.is_active:
                return user
            
        except Exception as e:
            logger.debug(f"可选用户认证失败（忽略）: {e}")
        
        return None
    
    return _get_optional_user


# 导出
__all__ = [
    "AuthError",
    "PermissionDeniedError",
    "verify_token",
    "get_current_user",
    "get_current_active_user",
    "get_optional_user",
]
