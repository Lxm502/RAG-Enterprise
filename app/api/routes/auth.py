"""
认证相关API路由

提供用户认证相关的RESTful API接口，包括：
- 用户注册
- 用户登录
- 获取当前用户信息
- 用户登出
- 获取用户权限
- 刷新令牌
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.database import get_db
from app.services.auth_service import (
    AuthService,
    UserAlreadyExistsError,
    InvalidCredentialsError,
    AccountLockedError,
    AccountInactiveError,
)
from app.core.security import PasswordStrengthError
from app.core.jwt import (
    JWTUtils,
    TokenExpiredError,
    TokenInvalidError,
    TokenBlacklistedError,
)
from app.models.schemas import (
    UserCreate,
    UserResponse,
    UserLogin,
    UserLoginResponse,
    TokenRefreshRequest,
    TokenRefreshResponse,
    LogoutRequest,
    MessageResponse,
    UserDetailResponse,
)
from app.models.permission import Permission
from app.database.models import User
from app.config import settings
from app.middleware.auth import get_current_user, get_current_active_user


router = APIRouter(prefix="/auth", tags=["认证"])

# HTTP Bearer认证方案
security = HTTPBearer(auto_error=False)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="用户注册",
    description="""
    注册新用户账号。

    **密码要求：**
    - 至少6个字符
    - 包含至少一个大写字母
    - 包含至少一个小写字母
    - 包含至少一个数字

    **权限级别：**
    - P1: 基础用户
    - P2: 普通用户
    - P3: 高级用户
    - P4: 专业用户
    - Admin: 管理员
    - SuperAdmin: 超级管理员
    """,
    responses={
        201: {"description": "注册成功"},
        400: {"description": "用户名或邮箱已存在 / 密码强度不足"},
    },
)
async def register(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    用户注册

    创建新用户账号，需要提供用户名、邮箱和密码。

    Args:
        user_data: 用户注册数据
        db: 数据库会话

    Returns:
        创建的用户对象

    Raises:
        HTTPException: 用户名或邮箱已存在，或密码强度不足
    """
    try:
        auth_service = AuthService(db)
        user = await auth_service.register(user_data)
        await db.commit()
        logger.info(f"用户注册成功: {user.username}")
        return user

    except UserAlreadyExistsError as e:
        logger.warning(f"注册失败 - 用户已存在: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except (ValueError, PasswordStrengthError) as e:
        logger.warning(f"注册失败 - 密码强度不足: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.post(
    "/login",
    response_model=UserLoginResponse,
    summary="用户登录",
    description="""
    用户登录获取访问令牌。

    登录成功后返回：
    - access_token: 访问令牌（30分钟有效）
    - refresh_token: 刷新令牌（7天有效）
    - 用户基本信息

    **安全机制：**
    - 连续5次登录失败将锁定账户15分钟
    - 登录成功后重置失败计数
    """,
    responses={
        200: {"description": "登录成功"},
        401: {"description": "用户名或密码错误"},
        403: {"description": "账户被锁定 / 账户未激活"},
    },
)
async def login(
    login_data: UserLogin,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    用户登录

    验证用户凭证并返回访问令牌。

    Args:
        login_data: 登录数据（用户名和密码）
        db: 数据库会话

    Returns:
        包含访问令牌和用户信息的字典

    Raises:
        HTTPException: 凭证无效、账户被锁定或未激活
    """
    try:
        auth_service = AuthService(db)
        user, access_token, refresh_token = await auth_service.login(login_data)

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user": UserResponse.model_validate(user),
        }

    except InvalidCredentialsError as e:
        logger.warning(f"登录失败 - 凭证无效: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )
    except AccountLockedError as e:
        logger.warning(f"登录失败 - 账户锁定: {e}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )
    except AccountInactiveError as e:
        logger.warning(f"登录失败 - 账户未激活: {e}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )


@router.get(
    "/me",
    response_model=UserDetailResponse,
    summary="获取当前用户信息",
    description="获取当前登录用户的详细信息，包括基本信息和权限列表。",
    responses={
        200: {"description": "获取成功"},
        401: {"description": "未认证"},
    },
)
async def get_me(
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    获取当前用户信息

    返回当前登录用户的详细信息和权限列表。

    Args:
        current_user: 当前登录用户

    Returns:
        用户详细信息
    """
    # 获取用户权限列表
    permissions = current_user.get_permissions()
    permission_names = [p.value for p in permissions]

    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "department": current_user.department,
        "permission_level": current_user.permission_level,
        "is_active": current_user.is_active,
        "is_superuser": current_user.is_superuser,
        "avatar_url": current_user.avatar_url,
        "description": current_user.description,
        "created_at": current_user.created_at,
        "updated_at": current_user.updated_at,
        "last_login_at": current_user.last_login_at,
        "permissions": permission_names,
    }


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="用户登出",
    description="""
    用户登出，撤销当前访问令牌。

    **注意：**
    - 需要在Authorization头中提供有效的Bearer Token
    - 可选提供refresh_token以同时撤销刷新令牌
    - 登出后令牌将加入黑名单，无法再次使用
    """,
    responses={
        200: {"description": "登出成功"},
        401: {"description": "未认证"},
    },
)
async def logout(
    request: LogoutRequest = None,
    current_user: User = Depends(get_current_active_user),
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    用户登出

    撤销当前访问令牌，使其失效。

    Args:
        request: 登出请求（可选包含refresh_token）
        current_user: 当前用户
        credentials: HTTP Bearer认证凭证
        db: 数据库会话

    Returns:
        成功消息
    """
    access_token = credentials.credentials
    refresh_token = request.refresh_token if request else None

    try:
        auth_service = AuthService(db)
        success = await auth_service.logout(access_token, refresh_token)

        if success:
            logger.info(f"用户登出成功: {current_user.username}")
            return {
                "message": "登出成功",
                "success": True,
            }
        else:
            return {
                "message": "登出成功（令牌已失效）",
                "success": True,
            }

    except Exception as e:
        logger.error(f"登出失败: {e}")
        # 即使出错也返回成功，避免泄露错误信息
        return {
            "message": "登出成功",
            "success": True,
        }


@router.get(
    "/permissions",
    response_model=dict,
    summary="获取用户权限",
    description="""
    获取当前用户拥有的所有权限列表。

    权限根据用户的权限级别自动分配：
    - P1: 基础查看权限
    - P2: 高级检索权限
    - P3: 文档上传和导出权限
    - P4: 文档管理和分析导出权限
    - Admin: 用户管理和系统配置权限
    - SuperAdmin: 所有权限
    """,
    responses={
        200: {"description": "获取成功"},
        401: {"description": "未认证"},
    },
)
async def get_permissions(
    current_user: User = Depends(get_current_active_user),
) -> dict:
    """
    获取用户权限

    返回当前用户拥有的所有权限列表。

    Args:
        current_user: 当前登录用户

    Returns:
        权限信息字典
    """
    permissions = current_user.get_permissions()

    return {
        "user_id": current_user.id,
        "username": current_user.username,
        "permission_level": current_user.permission_level.value,
        "permissions": [p.value for p in permissions],
        "is_admin": current_user.is_admin(),
        "is_super_admin": current_user.is_super_admin(),
    }


@router.post(
    "/refresh",
    response_model=TokenRefreshResponse,
    summary="刷新令牌",
    description="""
    使用刷新令牌获取新的访问令牌。

    **工作流程：**
    1. 客户端提供有效的refresh_token
    2. 服务器验证refresh_token
    3. 返回新的access_token和refresh_token
    4. 旧的refresh_token自动失效

    **注意：**
    - refresh_token只能使用一次
    - 每次刷新都会生成新的令牌对
    """,
    responses={
        200: {"description": "刷新成功"},
        401: {"description": "刷新令牌无效或已过期"},
    },
)
async def refresh_token(
    request: TokenRefreshRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    刷新令牌

    使用刷新令牌获取新的访问令牌。

    Args:
        request: 令牌刷新请求
        db: 数据库会话

    Returns:
        新的令牌对

    Raises:
        HTTPException: 刷新令牌无效或已过期
    """
    try:
        auth_service = AuthService(db)
        new_access_token, new_refresh_token = await auth_service.refresh_tokens(
            request.refresh_token
        )

        return {
            "access_token": new_access_token,
            "refresh_token": new_refresh_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        }

    except (TokenExpiredError, TokenInvalidError, TokenBlacklistedError) as e:
        logger.warning(f"令牌刷新失败: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )
    except AccountInactiveError as e:
        logger.warning(f"令牌刷新失败 - 账户未激活: {e}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )


# 导出
__all__ = [
    "router",
    "get_current_user",
    "get_current_active_user",
]
