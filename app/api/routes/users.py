"""
用户管理API路由

提供用户管理相关的RESTful API接口，包括：
- 获取用户列表（管理员权限）
- 获取用户详情
- 更新用户信息
- 更新用户权限
- 删除用户
- 修改密码
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.database import get_db
from app.database.dao import UserDAO
from app.database.models import User
from app.models.schemas import (
    UserResponse,
    UserDetailResponse,
    UserListResponse,
    UserCreate,
    UserUpdate,
    UserPasswordUpdate,
    UserPermissionUpdate,
    MessageResponse,
)
from app.models.permission import PermissionLevel
from app.middleware.auth import get_current_active_user
from app.middleware.permissions import require_admin, require_super_admin


router = APIRouter(prefix="/users", tags=["用户管理"])


@router.get(
    "",
    response_model=UserListResponse,
    summary="获取用户列表",
    description="""
    获取系统中的用户列表（需要管理员权限）。

    **权限要求：** Admin 或 SuperAdmin

    **支持功能：**
    - 分页查询
    - 按激活状态筛选
    """,
    responses={
        200: {"description": "获取成功"},
        401: {"description": "未认证"},
        403: {"description": "权限不足"},
    },
)
async def get_users(
    skip: int = Query(default=0, ge=0, description="跳过的记录数"),
    limit: int = Query(default=20, ge=1, le=100, description="返回的记录数"),
    is_active: Optional[bool] = Query(default=None, description="按激活状态筛选"),
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    获取用户列表

    返回系统中的用户列表，支持分页和筛选。

    Args:
        skip: 跳过的记录数
        limit: 返回的记录数
        is_active: 按激活状态筛选
        current_user: 当前管理员用户
        db: 数据库会话

    Returns:
        用户列表和总数
    """
    user_dao = UserDAO(db)

    # 获取用户列表
    users = await user_dao.get_all(skip=skip, limit=limit, is_active=is_active)

    # 获取总数
    total = await user_dao.count(is_active=is_active)

    logger.info(
        f"管理员 {current_user.username} 查询用户列表: "
        f"skip={skip}, limit={limit}, is_active={is_active}"
    )

    return {
        "total": total,
        "users": [UserResponse.model_validate(user) for user in users],
    }


@router.get(
    "/{user_id}",
    response_model=UserDetailResponse,
    summary="获取用户详情",
    description="""
    获取指定用户的详细信息。

    **权限要求：**
    - 普通用户只能查看自己的信息
    - 管理员可以查看所有用户信息
    """,
    responses={
        200: {"description": "获取成功"},
        401: {"description": "未认证"},
        403: {"description": "权限不足"},
        404: {"description": "用户不存在"},
    },
)
async def get_user(
    user_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    获取用户详情

    返回指定用户的详细信息。

    Args:
        user_id: 用户ID
        current_user: 当前用户
        db: 数据库会话

    Returns:
        用户详细信息

    Raises:
        HTTPException: 权限不足或用户不存在
    """
    # 权限检查：普通用户只能查看自己的信息
    if current_user.id != user_id and not current_user.is_admin():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足，只能查看自己的信息",
        )

    user_dao = UserDAO(db)
    user = await user_dao.get_by_id(user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )

    # 获取用户权限列表
    permissions = user.get_permissions()
    permission_names = [p.value for p in permissions]

    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "department": user.department,
        "permission_level": user.permission_level,
        "is_active": user.is_active,
        "is_superuser": user.is_superuser,
        "avatar_url": user.avatar_url,
        "description": user.description,
        "created_at": user.created_at,
        "updated_at": user.updated_at,
        "last_login_at": user.last_login_at,
        "permissions": permission_names,
    }


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    summary="更新用户信息",
    description="""
    更新指定用户的信息。

    **权限要求：**
    - 普通用户只能更新自己的基本信息
    - 管理员可以更新所有用户的信息
    - 只有管理员可以修改用户的激活状态
    """,
    responses={
        200: {"description": "更新成功"},
        401: {"description": "未认证"},
        403: {"description": "权限不足"},
        404: {"description": "用户不存在"},
    },
)
async def update_user(
    user_id: int,
    user_data: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    更新用户信息

    更新指定用户的基本信息。

    Args:
        user_id: 用户ID
        user_data: 更新数据
        current_user: 当前用户
        db: 数据库会话

    Returns:
        更新后的用户对象

    Raises:
        HTTPException: 权限不足或用户不存在
    """
    # 权限检查
    if current_user.id != user_id and not current_user.is_admin():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足，只能修改自己的信息",
        )

    # 只有管理员可以修改激活状态
    if user_data.is_active is not None and not current_user.is_admin():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足，只有管理员可以修改激活状态",
        )

    user_dao = UserDAO(db)

    # 检查用户是否存在
    user = await user_dao.get_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )

    # 构建更新数据
    update_data = user_data.model_dump(exclude_unset=True)

    # 如果更新邮箱，检查是否已被使用
    if "email" in update_data:
        existing_user = await user_dao.get_by_email(update_data["email"])
        if existing_user and existing_user.id != user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="邮箱已被使用",
            )

    # 更新用户
    updated_user = await user_dao.update(user_id, **update_data)
    await db.commit()

    logger.info(f"用户 {current_user.username} 更新了用户 {user.username} 的信息")

    return updated_user


@router.put(
    "/{user_id}/password",
    response_model=MessageResponse,
    summary="修改密码",
    description="""
    修改用户密码。

    **权限要求：**
    - 普通用户只能修改自己的密码（需要提供旧密码）
    - 管理员可以重置任何用户的密码（不需要旧密码）
    """,
    responses={
        200: {"description": "修改成功"},
        400: {"description": "旧密码错误 / 新密码强度不足"},
        401: {"description": "未认证"},
        403: {"description": "权限不足"},
        404: {"description": "用户不存在"},
    },
)
async def change_password(
    user_id: int,
    password_data: UserPasswordUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    修改密码

    修改指定用户的密码。

    Args:
        user_id: 用户ID
        password_data: 密码更新数据
        current_user: 当前用户
        db: 数据库会话

    Returns:
        成功消息

    Raises:
        HTTPException: 权限不足、旧密码错误或用户不存在
    """
    from app.services.auth_service import AuthService, InvalidCredentialsError
    from app.core.security import PasswordStrengthError

    # 权限检查
    is_admin = current_user.is_admin()
    is_self = current_user.id == user_id

    if not is_self and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足，只能修改自己的密码",
        )

    # 非管理员修改自己密码时，需要验证旧密码
    if not is_admin:
        if not password_data.old_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="需要提供旧密码",
            )

    user_dao = UserDAO(db)
    user = await user_dao.get_by_id(user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )

    try:
        auth_service = AuthService(db)

        if is_admin and not is_self:
            # 管理员重置密码，不需要旧密码
            from app.core.security import SecurityUtils

            # 验证新密码强度
            SecurityUtils.check_password_strength(password_data.new_password)

            # 检查是否为常见弱密码
            if SecurityUtils.is_password_common(password_data.new_password):
                raise PasswordStrengthError(
                    "密码过于简单",
                    ["请使用更复杂的密码，避免使用常见密码"],
                )

            # 更新密码
            user.password_hash = SecurityUtils.hash_password(password_data.new_password)
            await db.commit()

            logger.info(f"管理员 {current_user.username} 重置了用户 {user.username} 的密码")

        else:
            # 用户修改自己的密码
            success = await auth_service.change_password(
                user_id=user_id,
                old_password=password_data.old_password,
                new_password=password_data.new_password,
            )
            await db.commit()

            if not success:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="密码修改失败",
                )

            logger.info(f"用户 {current_user.username} 修改了密码")

        return {
            "message": "密码修改成功",
            "success": True,
        }

    except InvalidCredentialsError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except PasswordStrengthError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.put(
    "/{user_id}/permission",
    response_model=UserResponse,
    summary="更新用户权限",
    description="""
    更新指定用户的权限级别。

    **权限要求：** Admin 或 SuperAdmin

    **权限级别：**
    - P1: 基础用户
    - P2: 普通用户
    - P3: 高级用户
    - P4: 专业用户
    - Admin: 管理员
    - SuperAdmin: 超级管理员

    **注意：**
    - 只有SuperAdmin可以创建或修改Admin权限
    - 不能修改自己的权限级别
    """,
    responses={
        200: {"description": "更新成功"},
        400: {"description": "不能修改自己的权限"},
        401: {"description": "未认证"},
        403: {"description": "权限不足"},
        404: {"description": "用户不存在"},
    },
)
async def update_permission(
    user_id: int,
    permission_data: UserPermissionUpdate,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    更新用户权限

    更新指定用户的权限级别。

    Args:
        user_id: 用户ID
        permission_data: 权限更新数据
        current_user: 当前管理员用户
        db: 数据库会话

    Returns:
        更新后的用户对象

    Raises:
        HTTPException: 权限不足、用户不存在或非法操作
    """
    # 不能修改自己的权限
    if current_user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能修改自己的权限级别",
        )

    user_dao = UserDAO(db)
    user = await user_dao.get_by_id(user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )

    # 只有SuperAdmin可以创建或修改Admin权限
    new_level = permission_data.permission_level
    if new_level in [PermissionLevel.ADMIN, PermissionLevel.SUPER_ADMIN]:
        if not current_user.is_super_admin():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="权限不足，只有超级管理员可以设置管理员权限",
            )

    # 不能将用户提升为SuperAdmin（除非自己是SuperAdmin）
    if new_level == PermissionLevel.SUPER_ADMIN and not current_user.is_super_admin():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足，只有超级管理员可以设置超级管理员权限",
        )

    # 更新权限
    updated_user = await user_dao.update(user_id, permission_level=new_level)
    await db.commit()

    logger.info(
        f"管理员 {current_user.username} 将用户 {user.username} 的权限从 "
        f"{user.permission_level.value} 更改为 {new_level.value}"
    )

    return updated_user


@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="管理员创建用户",
    description="""
    管理员创建新用户账号。

    **权限要求：** Admin 或 SuperAdmin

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
    - Admin: 管理员（只有SuperAdmin可以创建）
    - SuperAdmin: 超级管理员（只有SuperAdmin可以创建）
    """,
    responses={
        201: {"description": "创建成功"},
        400: {"description": "用户名或邮箱已存在 / 密码强度不足"},
        401: {"description": "未认证"},
        403: {"description": "权限不足"},
    },
)
async def create_user(
    user_data: UserCreate,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    管理员创建用户

    管理员创建新用户账号，需要提供用户名、邮箱和密码。

    Args:
        user_data: 用户创建数据
        current_user: 当前管理员用户
        db: 数据库会话

    Returns:
        创建的用户对象

    Raises:
        HTTPException: 权限不足、用户名或邮箱已存在，或密码强度不足
    """
    from app.services.auth_service import AuthService, UserAlreadyExistsError

    try:
        # 只有SuperAdmin可以创建Admin或SuperAdmin用户
        new_level = user_data.permission_level
        if new_level in [PermissionLevel.ADMIN, PermissionLevel.SUPER_ADMIN]:
            if not current_user.is_super_admin():
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="权限不足，只有超级管理员可以创建管理员账户",
                )

        auth_service = AuthService(db)
        user = await auth_service.register(user_data)
        await db.commit()
        logger.info(f"管理员 {current_user.username} 创建了用户: {user.username}")
        return user

    except UserAlreadyExistsError as e:
        logger.warning(f"创建用户失败 - 用户已存在: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
    except ValueError as e:
        logger.warning(f"创建用户失败 - 密码强度不足: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


@router.delete(
    "/{user_id}",
    response_model=MessageResponse,
    summary="删除用户",
    description="""
    删除指定用户。

    **权限要求：** Admin 或 SuperAdmin

    **注意：**
    - 不能删除自己
    - 只有SuperAdmin可以删除Admin用户
    - 删除用户将同时删除其所有相关数据
    """,
    responses={
        200: {"description": "删除成功"},
        400: {"description": "不能删除自己"},
        401: {"description": "未认证"},
        403: {"description": "权限不足"},
        404: {"description": "用户不存在"},
    },
)
async def delete_user(
    user_id: int,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    删除用户

    删除指定用户及其相关数据。

    Args:
        user_id: 用户ID
        current_user: 当前管理员用户
        db: 数据库会话

    Returns:
        成功消息

    Raises:
        HTTPException: 权限不足、用户不存在或非法操作
    """
    # 不能删除自己
    if current_user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能删除自己的账户",
        )

    user_dao = UserDAO(db)
    user = await user_dao.get_by_id(user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )

    # 只有SuperAdmin可以删除Admin用户
    if user.is_admin() and not current_user.is_super_admin():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足，只有超级管理员可以删除管理员账户",
        )

    # 删除用户
    success = await user_dao.delete(user_id)
    await db.commit()

    if success:
        logger.info(f"管理员 {current_user.username} 删除了用户 {user.username}")
        return {
            "message": f"用户 {user.username} 已删除",
            "success": True,
        }
    else:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="删除用户失败",
        )


# 导出
__all__ = [
    "router",
]
