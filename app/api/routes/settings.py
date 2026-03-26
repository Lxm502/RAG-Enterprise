"""
系统设置和用户偏好API路由

提供系统设置和用户偏好相关的RESTful API接口，包括：
- 用户设置：获取、更新用户偏好
- 系统配置：获取、创建、更新、删除系统配置（仅管理员）
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from loguru import logger

from app.database import get_db
from app.database.dao import UserSettingsDAO, SystemConfigDAO
from app.database.models import User
from app.models.schemas import (
    UserSettingsResponse,
    UserSettingsUpdate,
    SystemConfigResponse,
    SystemConfigCreate,
    SystemConfigUpdate,
    SystemConfigListResponse,
    MessageResponse,
)
from app.middleware.auth import get_current_active_user
from app.middleware.permissions import require_admin

router = APIRouter(prefix="/settings", tags=["系统设置"])


# ==================== 用户设置相关 API ====================


@router.get(
    "/user",
    response_model=UserSettingsResponse,
    summary="获取用户设置",
    description="获取当前登录用户的设置信息",
    responses={
        200: {"description": "获取成功"},
        401: {"description": "未认证"},
    },
)
async def get_user_settings(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    获取当前用户的设置
    
    Args:
        current_user: 当前登录用户
        db: 数据库会话
        
    Returns:
        用户设置信息
    """
    settings_dao = UserSettingsDAO(db)
    settings = await settings_dao.get_or_create(current_user.id)
    
    logger.info(f"用户 {current_user.username} 获取了自己的设置")
    
    return {
        "id": settings.id,
        "user_id": settings.user_id,
        "theme": settings.theme,
        "language": settings.language,
        "font_size": settings.font_size,
        "enable_email_notifications": settings.enable_email_notifications,
        "enable_push_notifications": settings.enable_push_notifications,
        "enable_sound_notifications": settings.enable_sound_notifications,
        "default_model": settings.default_model,
        "default_temperature": settings.default_temperature,
        "auto_save_conversations": settings.auto_save_conversations,
        "default_top_k": settings.default_top_k,
        "default_score_threshold": settings.default_score_threshold,
        "created_at": settings.created_at,
        "updated_at": settings.updated_at,
    }


@router.patch(
    "/user",
    response_model=UserSettingsResponse,
    summary="更新用户设置",
    description="更新当前登录用户的设置信息",
    responses={
        200: {"description": "更新成功"},
        401: {"description": "未认证"},
    },
)
async def update_user_settings(
    settings_data: UserSettingsUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    更新当前用户的设置
    
    Args:
        settings_data: 更新的设置数据
        current_user: 当前登录用户
        db: 数据库会话
        
    Returns:
        更新后的用户设置信息
    """
    settings_dao = UserSettingsDAO(db)
    
    # 构建更新数据
    update_data = settings_data.model_dump(exclude_unset=True)
    
    # 更新设置
    updated_settings = await settings_dao.update(current_user.id, **update_data)
    await db.commit()
    
    if not updated_settings:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="更新设置失败",
        )
    
    logger.info(f"用户 {current_user.username} 更新了自己的设置")
    
    return {
        "id": updated_settings.id,
        "user_id": updated_settings.user_id,
        "theme": updated_settings.theme,
        "language": updated_settings.language,
        "font_size": updated_settings.font_size,
        "enable_email_notifications": updated_settings.enable_email_notifications,
        "enable_push_notifications": updated_settings.enable_push_notifications,
        "enable_sound_notifications": updated_settings.enable_sound_notifications,
        "default_model": updated_settings.default_model,
        "default_temperature": updated_settings.default_temperature,
        "auto_save_conversations": updated_settings.auto_save_conversations,
        "default_top_k": updated_settings.default_top_k,
        "default_score_threshold": updated_settings.default_score_threshold,
        "created_at": updated_settings.created_at,
        "updated_at": updated_settings.updated_at,
    }


# ==================== 系统配置相关 API ====================


@router.get(
    "/system",
    response_model=SystemConfigListResponse,
    summary="获取系统配置列表",
    description="""
    获取系统配置列表（仅管理员）。
    
    **权限要求：** Admin 或 SuperAdmin
    """,
    responses={
        200: {"description": "获取成功"},
        401: {"description": "未认证"},
        403: {"description": "权限不足"},
    },
)
async def get_system_configs(
    skip: int = Query(default=0, ge=0, description="跳过的记录数"),
    limit: int = Query(default=100, ge=1, le=100, description="返回的记录数"),
    category: Optional[str] = Query(default=None, description="按分类筛选"),
    is_public: Optional[bool] = Query(default=None, description="按公开状态筛选"),
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    获取系统配置列表
    
    Args:
        skip: 跳过的记录数
        limit: 返回的记录数
        category: 按分类筛选
        is_public: 按公开状态筛选
        current_user: 当前管理员用户
        db: 数据库会话
        
    Returns:
        系统配置列表和总数
    """
    config_dao = SystemConfigDAO(db)
    
    # 获取配置列表
    configs = await config_dao.get_all(
        skip=skip,
        limit=limit,
        category=category,
        is_public=is_public,
    )
    
    # 获取总数
    total = await config_dao.count(category=category)
    
    logger.info(
        f"管理员 {current_user.username} 获取系统配置列表: "
        f"skip={skip}, limit={limit}, category={category}, is_public={is_public}"
    )
    
    return {
        "total": total,
        "configs": [
            SystemConfigResponse.model_validate(config)
            for config in configs
        ],
    }


@router.get(
    "/system/public",
    response_model=SystemConfigListResponse,
    summary="获取公开的系统配置",
    description="获取所有公开可见的系统配置（所有用户均可访问）",
    responses={
        200: {"description": "获取成功"},
    },
)
async def get_public_system_configs(
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    获取公开的系统配置
    
    Args:
        db: 数据库会话
        
    Returns:
        公开的系统配置列表
    """
    config_dao = SystemConfigDAO(db)
    configs = await config_dao.get_all(is_public=True)
    total = await config_dao.count(is_public=True)
    
    return {
        "total": total,
        "configs": [
            SystemConfigResponse.model_validate(config)
            for config in configs
        ],
    }


@router.get(
    "/system/{config_key}",
    response_model=SystemConfigResponse,
    summary="获取单个系统配置",
    description="""
    获取指定键的系统配置（仅管理员）。
    
    **权限要求：** Admin 或 SuperAdmin
    """,
    responses={
        200: {"description": "获取成功"},
        401: {"description": "未认证"},
        403: {"description": "权限不足"},
        404: {"description": "配置不存在"},
    },
)
async def get_system_config(
    config_key: str,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
) -> SystemConfigResponse:
    """
    获取单个系统配置
    
    Args:
        config_key: 配置键
        current_user: 当前管理员用户
        db: 数据库会话
        
    Returns:
        系统配置信息
        
    Raises:
        HTTPException: 配置不存在
    """
    config_dao = SystemConfigDAO(db)
    config = await config_dao.get_by_key(config_key)
    
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="配置不存在",
        )
    
    logger.info(f"管理员 {current_user.username} 获取系统配置: {config_key}")
    
    return SystemConfigResponse.model_validate(config)


@router.post(
    "/system",
    response_model=SystemConfigResponse,
    status_code=status.HTTP_201_CREATED,
    summary="创建系统配置",
    description="""
    创建新的系统配置（仅管理员）。
    
    **权限要求：** Admin 或 SuperAdmin
    """,
    responses={
        201: {"description": "创建成功"},
        400: {"description": "配置键已存在"},
        401: {"description": "未认证"},
        403: {"description": "权限不足"},
    },
)
async def create_system_config(
    config_data: SystemConfigCreate,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
) -> SystemConfigResponse:
    """
    创建系统配置
    
    Args:
        config_data: 配置数据
        current_user: 当前管理员用户
        db: 数据库会话
        
    Returns:
        创建的配置信息
        
    Raises:
        HTTPException: 配置键已存在
    """
    config_dao = SystemConfigDAO(db)
    
    # 检查配置键是否已存在
    existing_config = await config_dao.get_by_key(config_data.config_key)
    if existing_config:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="配置键已存在",
        )
    
    # 创建配置
    config = await config_dao.create(
        config_key=config_data.config_key,
        config_value=config_data.config_value,
        config_type=config_data.config_type,
        description=config_data.description,
        is_public=config_data.is_public,
        category=config_data.category,
    )
    await db.commit()
    
    logger.info(f"管理员 {current_user.username} 创建系统配置: {config_data.config_key}")
    
    return SystemConfigResponse.model_validate(config)


@router.patch(
    "/system/{config_key}",
    response_model=SystemConfigResponse,
    summary="更新系统配置",
    description="""
    更新系统配置（仅管理员）。
    
    **权限要求：** Admin 或 SuperAdmin
    """,
    responses={
        200: {"description": "更新成功"},
        401: {"description": "未认证"},
        403: {"description": "权限不足"},
        404: {"description": "配置不存在"},
    },
)
async def update_system_config(
    config_key: str,
    config_data: SystemConfigUpdate,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
) -> SystemConfigResponse:
    """
    更新系统配置
    
    Args:
        config_key: 配置键
        config_data: 更新的配置数据
        current_user: 当前管理员用户
        db: 数据库会话
        
    Returns:
        更新后的配置信息
        
    Raises:
        HTTPException: 配置不存在
    """
    config_dao = SystemConfigDAO(db)
    
    # 构建更新数据
    update_data = config_data.model_dump(exclude_unset=True)
    
    # 更新配置
    updated_config = await config_dao.update(config_key, **update_data)
    await db.commit()
    
    if not updated_config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="配置不存在",
        )
    
    logger.info(f"管理员 {current_user.username} 更新系统配置: {config_key}")
    
    return SystemConfigResponse.model_validate(updated_config)


@router.delete(
    "/system/{config_key}",
    response_model=MessageResponse,
    summary="删除系统配置",
    description="""
    删除系统配置（仅管理员）。
    
    **权限要求：** Admin 或 SuperAdmin
    """,
    responses={
        200: {"description": "删除成功"},
        401: {"description": "未认证"},
        403: {"description": "权限不足"},
        404: {"description": "配置不存在"},
    },
)
async def delete_system_config(
    config_key: str,
    current_user: User = Depends(require_admin()),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    删除系统配置
    
    Args:
        config_key: 配置键
        current_user: 当前管理员用户
        db: 数据库会话
        
    Returns:
        成功消息
        
    Raises:
        HTTPException: 配置不存在
    """
    config_dao = SystemConfigDAO(db)
    
    # 删除配置
    success = await config_dao.delete(config_key)
    await db.commit()
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="配置不存在",
        )
    
    logger.info(f"管理员 {current_user.username} 删除系统配置: {config_key}")
    
    return {
        "message": f"配置 {config_key} 已删除",
        "success": True,
    }


# 导出
__all__ = [
    "router",
]
