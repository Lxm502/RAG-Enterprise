"""
Models模块

包含Pydantic schemas和权限枚举定义
"""
from app.models.permission import (
    PermissionLevel,
    Permission,
    PERMISSION_MAPPING,
    get_permissions_by_level,
)
from app.models.schemas import (
    # 文档相关
    DocumentBase,
    DocumentCreate,
    DocumentResponse,
    DocumentListResponse,
    # 聊天相关
    ChatMessage,
    ChatRequest,
    SourceDocument,
    ChatResponse,
    ChatStreamChunk,
    # 检索相关
    RetrievalRequest,
    RetrievalResult,
    RetrievalResponse,
    # 健康检查
    HealthResponse,
    # 用户相关
    UserBase,
    UserCreate,
    UserUpdate,
    UserPasswordUpdate,
    UserPermissionUpdate,
    UserResponse,
    UserDetailResponse,
    UserListResponse,
    UserLogin,
    UserLoginResponse,
)

__all__ = [
    # 权限相关
    "PermissionLevel",
    "Permission",
    "PERMISSION_MAPPING",
    "get_permissions_by_level",
    # 文档相关
    "DocumentBase",
    "DocumentCreate",
    "DocumentResponse",
    "DocumentListResponse",
    # 聊天相关
    "ChatMessage",
    "ChatRequest",
    "SourceDocument",
    "ChatResponse",
    "ChatStreamChunk",
    # 检索相关
    "RetrievalRequest",
    "RetrievalResult",
    "RetrievalResponse",
    # 健康检查
    "HealthResponse",
    # 用户相关
    "UserBase",
    "UserCreate",
    "UserUpdate",
    "UserPasswordUpdate",
    "UserPermissionUpdate",
    "UserResponse",
    "UserDetailResponse",
    "UserListResponse",
    "UserLogin",
    "UserLoginResponse",
]
