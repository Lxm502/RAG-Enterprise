"""
权限检查装饰器模块

提供权限验证功能，包括：
- 权限级别检查
- 具体权限检查
- 管理员权限检查
"""
from typing import Optional, Callable, Any
from functools import wraps
from fastapi import Depends
from loguru import logger

from app.database.models import User
from app.models.permission import PermissionLevel, Permission
from app.middleware.auth import (
    get_current_active_user,
    PermissionDeniedError,
)


def require_permission_level(required_level: PermissionLevel):
    """
    要求特定权限级别的装饰器
    
    Args:
        required_level: 需要的权限级别
        
    Returns:
        FastAPI依赖项
        
    Example:
        @router.get("/admin/users")
        async def list_users(user: User = Depends(require_permission_level(PermissionLevel.ADMIN))):
            ...
    """
    async def permission_checker(
        current_user: User = Depends(get_current_active_user),
    ) -> User:
        """
        权限检查器
        
        Args:
            current_user: 当前用户
            
        Returns:
            当前用户
            
        Raises:
            PermissionDeniedError: 权限不足
        """
        user_level = current_user.permission_level
        
        # 检查权限级别
        if not user_level.has_permission(required_level):
            logger.warning(
                f"权限不足: 用户 {current_user.username} (级别: {user_level.value}) "
                f"尝试访问需要 {required_level.value} 级别的资源"
            )
            raise PermissionDeniedError(
                detail=f"权限不足，需要 {required_level.value} 级别权限"
            )
        
        logger.debug(
            f"权限验证通过: {current_user.username} "
            f"(级别: {user_level.value} >= {required_level.value})"
        )
        
        return current_user
    
    return permission_checker


def require_permission(required_permission: Permission):
    """
    要求特定权限的装饰器
    
    Args:
        required_permission: 需要的具体权限
        
    Returns:
        FastAPI依赖项
        
    Example:
        @router.post("/documents/upload")
        async def upload(
            file: UploadFile,
            user: User = Depends(require_permission(Permission.DOCUMENT_UPLOAD))
        ):
            ...
    """
    async def permission_checker(
        current_user: User = Depends(get_current_active_user),
    ) -> User:
        """
        权限检查器
        
        Args:
            current_user: 当前用户
            
        Returns:
            当前用户
            
        Raises:
            PermissionDeniedError: 权限不足
        """
        user_permissions = current_user.get_permissions()
        
        # 检查具体权限
        if required_permission not in user_permissions:
            logger.warning(
                f"权限不足: 用户 {current_user.username} "
                f"缺少权限 {required_permission.value}"
            )
            raise PermissionDeniedError(
                detail=f"权限不足，缺少 {required_permission.value} 权限"
            )
        
        logger.debug(
            f"权限验证通过: {current_user.username} "
            f"拥有权限 {required_permission.value}"
        )
        
        return current_user
    
    return permission_checker


def require_admin():
    """
    要求管理员权限的装饰器
    
    Returns:
        FastAPI依赖项
        
    Example:
        @router.get("/admin/config")
        async def get_config(user: User = Depends(require_admin())):
            ...
    """
    async def permission_checker(
        current_user: User = Depends(get_current_active_user),
    ) -> User:
        """
        管理员权限检查器
        
        Args:
            current_user: 当前用户
            
        Returns:
            当前用户
            
        Raises:
            PermissionDeniedError: 权限不足
        """
        if not current_user.is_admin():
            logger.warning(
                f"权限不足: 用户 {current_user.username} "
                f"(级别: {current_user.permission_level.value}) 尝试访问管理员资源"
            )
            raise PermissionDeniedError(
                detail="权限不足，需要管理员权限"
            )
        
        logger.debug(
            f"管理员权限验证通过: {current_user.username} "
            f"(级别: {current_user.permission_level.value})"
        )
        
        return current_user
    
    return permission_checker


def require_super_admin():
    """
    要求超级管理员权限的装饰器
    
    Returns:
        FastAPI依赖项
        
    Example:
        @router.delete("/admin/users/{user_id}")
        async def delete_user(
            user_id: int,
            user: User = Depends(require_super_admin())
        ):
            ...
    """
    async def permission_checker(
        current_user: User = Depends(get_current_active_user),
    ) -> User:
        """
        超级管理员权限检查器
        
        Args:
            current_user: 当前用户
            
        Returns:
            当前用户
            
        Raises:
            PermissionDeniedError: 权限不足
        """
        if not current_user.is_super_admin():
            logger.warning(
                f"权限不足: 用户 {current_user.username} "
                f"(级别: {current_user.permission_level.value}) 尝试访问超级管理员资源"
            )
            raise PermissionDeniedError(
                detail="权限不足，需要超级管理员权限"
            )
        
        logger.debug(
            f"超级管理员权限验证通过: {current_user.username} "
            f"(级别: {current_user.permission_level.value})"
        )
        
        return current_user
    
    return permission_checker


def check_permission(
    user: User,
    required_permission: Permission,
) -> bool:
    """
    检查用户是否具有指定权限（非装饰器版本）
    
    用于在业务逻辑中进行权限检查。
    
    Args:
        user: 用户对象
        required_permission: 需要的权限
        
    Returns:
        是否具有权限
        
    Example:
        if check_permission(current_user, Permission.DOCUMENT_DELETE):
            # 执行删除操作
            pass
        else:
            raise PermissionDeniedError("无权删除文档")
    """
    has_perm = user.has_permission(required_permission)
    
    if has_perm:
        logger.debug(
            f"权限检查通过: 用户 {user.username} "
            f"拥有权限 {required_permission.value}"
        )
    else:
        logger.warning(
            f"权限检查失败: 用户 {user.username} "
            f"缺少权限 {required_permission.value}"
        )
    
    return has_perm


def check_permission_level(
    user: User,
    required_level: PermissionLevel,
) -> bool:
    """
    检查用户是否具有指定权限级别（非装饰器版本）
    
    用于在业务逻辑中进行权限级别检查。
    
    Args:
        user: 用户对象
        required_level: 需要的权限级别
        
    Returns:
        是否具有权限级别
        
    Example:
        if check_permission_level(current_user, PermissionLevel.P3):
            # 执行高级操作
            pass
        else:
            raise PermissionDeniedError("权限级别不足")
    """
    has_level = user.has_permission_level(required_level)
    
    if has_level:
        logger.debug(
            f"权限级别检查通过: 用户 {user.username} "
            f"(级别: {user.permission_level.value} >= {required_level.value})"
        )
    else:
        logger.warning(
            f"权限级别检查失败: 用户 {user.username} "
            f"(级别: {user.permission_level.value} < {required_level.value})"
        )
    
    return has_level


# 导出
__all__ = [
    "require_permission_level",
    "require_permission",
    "require_admin",
    "require_super_admin",
    "check_permission",
    "check_permission_level",
]
