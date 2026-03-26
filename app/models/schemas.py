from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator

from app.models.permission import PermissionLevel


class DocumentBase(BaseModel):
    filename: str
    content_type: Optional[str] = None


class DocumentCreate(DocumentBase):
    pass


class DocumentResponse(BaseModel):
    id: str
    filename: str
    content_type: Optional[str] = None
    file_size: int = 0
    chunk_count: int = 0
    created_at: Optional[str] = None
    status: str = "processed"
    tags: Optional[List[str]] = None
    permission_level: Optional[str] = Field(None, description="文档安全等级")
    departments: Optional[List[str]] = Field(None, description="所属部门列表（多选）")
    access_roles: Optional[List[str]] = Field(None, description="访问角色列表")
    owner_id: Optional[int] = Field(None, description="文档所有者ID")

    class Config:
        from_attributes = True


class DocumentListResponse(BaseModel):
    total: int
    documents: List[DocumentResponse]


class ChatMessage(BaseModel):
    role: str = Field(..., description="消息角色: user/assistant")
    content: str = Field(..., description="消息内容")


class ChatRequest(BaseModel):
    question: str = Field(..., description="用户问题", min_length=1)
    conversation_id: Optional[str] = Field(None, description="会话ID，用于多轮对话")
    chat_history: Optional[List[ChatMessage]] = Field(default=[], description="对话历史")
    top_k: Optional[int] = Field(default=5, description="返回文档数量")
    score_threshold: Optional[float] = Field(default=0.5, description="分数阈值")
    stream: Optional[bool] = Field(default=True, description="是否流式输出")


class SourceDocument(BaseModel):
    content: str = Field(..., description="文档内容")
    source: str = Field(..., description="来源文件名")
    score: float = Field(..., description="相关性分数")
    page: Optional[int] = Field(None, description="页码")


class ChatResponse(BaseModel):
    answer: str = Field(..., description="生成的回答")
    sources: List[SourceDocument] = Field(default=[], description="引用来源")
    conversation_id: str = Field(..., description="会话ID")
    retrieval_time_ms: float = Field(..., description="检索耗时(毫秒)")
    total_time_ms: float = Field(..., description="总耗时(毫秒)")


class ChatStreamChunk(BaseModel):
    type: str = Field(..., description="chunk类型: token/sources/done")
    content: Optional[str] = Field(None, description="token内容")
    sources: Optional[List[SourceDocument]] = Field(None, description="引用来源")
    conversation_id: Optional[str] = Field(None, description="会话ID")


class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str
    components: dict


class RetrievalRequest(BaseModel):
    query: str = Field(..., description="检索查询", min_length=1)
    top_k: Optional[int] = Field(default=10, description="返回文档数量")
    use_rerank: Optional[bool] = Field(default=True, description="是否使用重排序")
    score_threshold: Optional[float] = Field(default=0.3, description="分数阈值")
    mode: Optional[List[str]] = Field(default=["hybrid"], description="检索模式: vector/bm25/hybrid")


class RetrievalResult(BaseModel):
    content: str
    source: str
    score: float
    vector_score: Optional[float] = None
    bm25_score: Optional[float] = None
    rerank_score: Optional[float] = None
    final_score: Optional[float] = None
    parent_content: Optional[str] = None
    metadata: Optional[dict] = None


class RetrievalResponse(BaseModel):
    results: List[RetrievalResult]
    total: int
    retrieval_time_ms: float


# ==================== 用户相关 Schemas ====================


class UserBase(BaseModel):
    """用户基础Schema"""
    username: str = Field(..., min_length=2, max_length=50, description="用户名")
    email: str = Field(..., description="邮箱地址")
    full_name: Optional[str] = Field(None, max_length=100, description="用户全名")
    department: Optional[str] = Field(None, max_length=100, description="所属部门")


class UserCreate(UserBase):
    """创建用户Schema"""
    password: str = Field(..., min_length=6, max_length=100, description="密码")
    permission_level: PermissionLevel = Field(
        default=PermissionLevel.P1, 
        description="权限级别"
    )
    
    @field_validator('password')
    @classmethod
    def validate_password(cls, v: str) -> str:
        """验证密码强度"""
        if len(v) < 6:
            raise ValueError('密码长度至少为6位')
        if not any(c.isupper() for c in v):
            raise ValueError('密码必须包含至少一个大写字母')
        if not any(c.islower() for c in v):
            raise ValueError('密码必须包含至少一个小写字母')
        if not any(c.isdigit() for c in v):
            raise ValueError('密码必须包含至少一个数字')
        return v


class UserUpdate(BaseModel):
    """更新用户Schema"""
    email: Optional[str] = Field(None, description="邮箱地址")
    full_name: Optional[str] = Field(None, max_length=100, description="用户全名")
    department: Optional[str] = Field(None, max_length=100, description="所属部门")
    avatar_url: Optional[str] = Field(None, max_length=255, description="头像URL")
    description: Optional[str] = Field(None, description="用户描述")
    is_active: Optional[bool] = Field(None, description="是否激活")


class UserPasswordUpdate(BaseModel):
    """更新密码Schema"""
    old_password: str = Field(..., description="旧密码")
    new_password: str = Field(..., min_length=6, max_length=100, description="新密码")
    
    @field_validator('new_password')
    @classmethod
    def validate_password(cls, v: str) -> str:
        """验证密码强度"""
        if len(v) < 6:
            raise ValueError('密码长度至少为6位')
        if not any(c.isupper() for c in v):
            raise ValueError('密码必须包含至少一个大写字母')
        if not any(c.islower() for c in v):
            raise ValueError('密码必须包含至少一个小写字母')
        if not any(c.isdigit() for c in v):
            raise ValueError('密码必须包含至少一个数字')
        return v


class UserPermissionUpdate(BaseModel):
    """更新用户权限Schema"""
    permission_level: PermissionLevel = Field(..., description="新的权限级别")


class UserResponse(UserBase):
    """用户响应Schema"""
    id: int
    permission_level: PermissionLevel
    is_active: bool
    is_superuser: bool
    avatar_url: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    last_login_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class UserDetailResponse(UserResponse):
    """用户详细信息响应Schema"""
    description: Optional[str] = None
    permissions: List[str] = Field(default_factory=list, description="用户拥有的权限列表")
    
    class Config:
        from_attributes = True


class UserListResponse(BaseModel):
    """用户列表响应Schema"""
    total: int = Field(..., description="总数")
    users: List[UserResponse] = Field(..., description="用户列表")


class UserLogin(BaseModel):
    """用户登录Schema"""
    username: str = Field(..., description="用户名")
    password: str = Field(..., description="密码")


class UserLoginResponse(BaseModel):
    """用户登录响应Schema"""
    access_token: str = Field(..., description="访问令牌")
    refresh_token: str = Field(..., description="刷新令牌")
    token_type: str = Field(default="bearer", description="令牌类型")
    expires_in: int = Field(..., description="访问令牌过期时间（秒）")
    user: UserResponse = Field(..., description="用户信息")


class TokenRefreshRequest(BaseModel):
    """令牌刷新请求Schema"""
    refresh_token: str = Field(..., description="刷新令牌")


class TokenRefreshResponse(BaseModel):
    """令牌刷新响应Schema"""
    access_token: str = Field(..., description="新的访问令牌")
    refresh_token: str = Field(..., description="新的刷新令牌")
    token_type: str = Field(default="bearer", description="令牌类型")
    expires_in: int = Field(..., description="访问令牌过期时间（秒）")


class LogoutRequest(BaseModel):
    """登出请求Schema"""
    refresh_token: Optional[str] = Field(None, description="刷新令牌（可选）")


class MessageResponse(BaseModel):
    """通用消息响应Schema"""
    message: str = Field(..., description="消息内容")
    success: bool = Field(default=True, description="是否成功")


# ==================== 用户设置相关 Schemas ====================


class UserSettingsBase(BaseModel):
    """用户设置基础Schema"""
    theme: str = Field(default="light", description="主题: light/dark")
    language: str = Field(default="zh-CN", description="语言: zh-CN/en-US")
    font_size: str = Field(default="medium", description="字体大小: small/medium/large")
    enable_email_notifications: bool = Field(default=True, description="启用邮件通知")
    enable_push_notifications: bool = Field(default=True, description="启用推送通知")
    enable_sound_notifications: bool = Field(default=False, description="启用声音通知")
    default_model: Optional[str] = Field(None, description="默认使用的模型")
    default_temperature: float = Field(default=0.7, description="默认温度")
    auto_save_conversations: bool = Field(default=True, description="自动保存对话")
    default_top_k: int = Field(default=5, description="默认返回文档数量")
    default_score_threshold: float = Field(default=0.5, description="默认分数阈值")


class UserSettingsUpdate(UserSettingsBase):
    """更新用户设置Schema - 所有字段可选"""
    theme: Optional[str] = Field(None, description="主题: light/dark")
    language: Optional[str] = Field(None, description="语言: zh-CN/en-US")
    font_size: Optional[str] = Field(None, description="字体大小: small/medium/large")
    enable_email_notifications: Optional[bool] = Field(None, description="启用邮件通知")
    enable_push_notifications: Optional[bool] = Field(None, description="启用推送通知")
    enable_sound_notifications: Optional[bool] = Field(None, description="启用声音通知")
    default_model: Optional[str] = Field(None, description="默认使用的模型")
    default_temperature: Optional[float] = Field(None, description="默认温度")
    auto_save_conversations: Optional[bool] = Field(None, description="自动保存对话")
    default_top_k: Optional[int] = Field(None, description="默认返回文档数量")
    default_score_threshold: Optional[float] = Field(None, description="默认分数阈值")


class UserSettingsResponse(UserSettingsBase):
    """用户设置响应Schema"""
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


# ==================== 系统配置相关 Schemas ====================


class SystemConfigBase(BaseModel):
    """系统配置基础Schema"""
    config_key: str = Field(..., description="配置键")
    config_value: Optional[str] = Field(None, description="配置值")
    config_type: str = Field(default="string", description="配置类型: string/int/float/bool/json")
    description: Optional[str] = Field(None, description="配置描述")
    is_public: bool = Field(default=False, description="是否公开可见")
    category: str = Field(default="general", description="配置分类")


class SystemConfigCreate(SystemConfigBase):
    """创建系统配置Schema"""
    pass


class SystemConfigUpdate(BaseModel):
    """更新系统配置Schema"""
    config_value: Optional[str] = Field(None, description="配置值")
    description: Optional[str] = Field(None, description="配置描述")
    is_public: Optional[bool] = Field(None, description="是否公开可见")
    category: Optional[str] = Field(None, description="配置分类")


class SystemConfigResponse(SystemConfigBase):
    """系统配置响应Schema"""
    id: int
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class SystemConfigListResponse(BaseModel):
    """系统配置列表响应Schema"""
    total: int = Field(..., description="总数")
    configs: List[SystemConfigResponse] = Field(..., description="配置列表")
