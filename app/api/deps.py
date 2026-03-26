"""
API依赖注入模块

提供FastAPI路由的公共依赖项，包括：
- 数据库会话
- 当前用户
- 嵌入模型
- LLM模型
- 向量存储
- 重排序模型
"""
from typing import Optional

from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.database.models import User
from app.services.auth_service import AuthService
from app.core.jwt import (
    JWTUtils,
    TokenExpiredError,
    TokenInvalidError,
    TokenBlacklistedError,
)


# HTTP Bearer认证方案
security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    获取当前登录用户（依赖注入）

    从Authorization头中提取Bearer Token并验证用户身份。

    Args:
        credentials: HTTP Bearer认证凭证
        db: 数据库会话

    Returns:
        当前登录的用户对象

    Raises:
        HTTPException: 未提供令牌、令牌无效或用户不存在
    """
    from fastapi import HTTPException, status

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="无法验证身份凭证",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise credentials_exception

    token = credentials.credentials

    try:
        # 验证访问令牌
        payload = JWTUtils.verify_access_token(token)
        user_id = int(payload.get("sub"))

        # 获取用户信息
        auth_service = AuthService(db)
        user = await auth_service.get_current_user(user_id)

        if user is None:
            raise credentials_exception

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="账户未激活",
            )

        return user

    except (TokenExpiredError, TokenInvalidError, TokenBlacklistedError) as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )
    except ValueError:
        raise credentials_exception


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    获取当前激活用户（依赖注入）

    确保用户账户处于激活状态。

    Args:
        current_user: 当前用户

    Returns:
        激活的用户对象

    Raises:
        HTTPException: 用户未激活
    """
    from fastapi import HTTPException, status

    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="账户未激活",
        )
    return current_user


async def get_admin_user(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """
    获取管理员用户（依赖注入）

    确保当前用户具有管理员或更高权限。

    Args:
        current_user: 当前用户

    Returns:
        管理员用户对象

    Raises:
        HTTPException: 权限不足
    """
    from fastapi import HTTPException, status

    if not current_user.is_admin():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足，需要管理员权限",
        )
    return current_user


def get_embedding_model():
    """获取嵌入模型"""
    from app.core.embedding import get_embedding_model as _get
    return _get()


def get_llm():
    """获取LLM模型"""
    from app.core.llm import get_llm as _get
    return _get()


def get_vectorstore():
    """获取向量存储"""
    from app.core.vectorstore import get_vectorstore as _get
    return _get()


def get_reranker():
    """获取重排序模型"""
    from app.core.reranker import get_reranker as _get
    return _get()


# 导出
__all__ = [
    "get_current_user",
    "get_current_active_user",
    "get_admin_user",
    "get_embedding_model",
    "get_llm",
    "get_vectorstore",
    "get_reranker",
]
