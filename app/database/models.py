"""
数据库模型定义

定义所有数据库表结构，包括：
- users: 用户表（包含六级权限：P1-P4, Admin, SuperAdmin）
- conversations: 对话历史表
- query_logs: 查询日志表
- documents: 文档元数据表
- permissions: 权限表
- analytics: 统计数据表
"""
from datetime import datetime
from typing import Optional, List
from sqlalchemy import (
    String, Text, Integer, Float, Boolean, DateTime, ForeignKey, Index, UniqueConstraint, Enum as SQLEnum, JSON
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.ext.asyncio import AsyncAttrs
import bcrypt

from app.models.permission import PermissionLevel, Permission, DocumentPermissionLevel, DocumentAccessAction, get_permissions_by_level


class Base(AsyncAttrs, DeclarativeBase):
    """SQLAlchemy 基类"""
    pass


class User(Base):
    """
    用户表
    
    包含六级权限：P1 < P2 < P3 < P4 < Admin < SuperAdmin
    """
    __tablename__ = "users"

    # 主键
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    
    # 基本信息
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True, comment="用户名")
    email: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True, comment="邮箱地址")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False, comment="加密后的密码")
    
    # 权限和状态
    permission_level: Mapped[PermissionLevel] = mapped_column(
        SQLEnum(PermissionLevel),
        nullable=False,
        default=PermissionLevel.P1,
        index=True,
        comment="权限级别"
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, comment="用户是否激活")
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, comment="是否为超级用户")
    
    # 个人信息
    full_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, comment="用户全名")
    department: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, comment="所属部门")
    avatar_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, comment="头像URL")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True, comment="用户描述")
    
    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, nullable=False, comment="创建时间")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, onupdate=datetime.now, nullable=False, comment="更新时间"
    )
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, comment="最后登录时间")
    password_changed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, comment="最后密码修改时间")

    # 关系
    conversations: Mapped[List["Conversation"]] = relationship(
        "Conversation", back_populates="user", cascade="all, delete-orphan"
    )
    query_logs: Mapped[List["QueryLog"]] = relationship(
        "QueryLog", back_populates="user", cascade="all, delete-orphan"
    )
    documents: Mapped[List["Document"]] = relationship(
        "Document", back_populates="owner", cascade="all, delete-orphan"
    )
    permissions: Mapped[List["Permission"]] = relationship(
        "Permission", back_populates="user", cascade="all, delete-orphan", foreign_keys="[Permission.user_id]"
    )
    password_history: Mapped[List["PasswordHistory"]] = relationship(
        "PasswordHistory", back_populates="user", cascade="all, delete-orphan"
    )
    settings: Mapped["UserSettings"] = relationship(
        "UserSettings", back_populates="user", cascade="all, delete-orphan", uselist=False
    )
    
    def set_password(self, password: str) -> None:
        """
        设置用户密码（使用bcrypt加密）
        
        Args:
            password: 明文密码
        """
        salt = bcrypt.gensalt()
        self.password_hash = bcrypt.hashpw(
            password.encode('utf-8'), 
            salt
        ).decode('utf-8')
    
    def verify_password(self, password: str) -> bool:
        """
        验证密码是否正确
        
        Args:
            password: 明文密码
            
        Returns:
            密码是否正确
        """
        return bcrypt.checkpw(
            password.encode('utf-8'),
            self.password_hash.encode('utf-8')
        )
    
    def get_permissions(self) -> List[Permission]:
        """
        获取用户拥有的权限列表
        
        Returns:
            权限列表
        """
        return get_permissions_by_level(self.permission_level)
    
    def has_permission(self, permission: Permission) -> bool:
        """
        检查用户是否具有指定权限
        
        Args:
            permission: 需要检查的权限
            
        Returns:
            是否具有该权限
        """
        return permission in self.get_permissions()
    
    def has_permission_level(self, required_level: PermissionLevel) -> bool:
        """
        检查用户是否具有指定权限级别
        
        Args:
            required_level: 需要的权限级别
            
        Returns:
            是否具有该权限级别
        """
        return self.permission_level.has_permission(required_level)
    
    def is_admin(self) -> bool:
        """检查是否为管理员"""
        return self.permission_level.is_admin()
    
    def is_super_admin(self) -> bool:
        """检查是否为超级管理员"""
        return self.permission_level.is_super_admin()

    def __repr__(self) -> str:
        return f"<User(id={self.id}, username='{self.username}', level={self.permission_level.value})>"


class Conversation(Base):
    """对话历史表"""
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    session_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    title: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    response: Mapped[str] = mapped_column(Text, nullable=False)
    model_name: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    retrieval_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    response_time_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    feedback_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 1-5评分
    feedback_comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # 关系
    user: Mapped["User"] = relationship("User", back_populates="conversations")

    # 索引
    __table_args__ = (
        Index("ix_conversations_user_created", "user_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<Conversation(id={self.id}, session_id='{self.session_id}')>"


class QueryLog(Base):
    """查询日志表"""
    __tablename__ = "query_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    query_type: Mapped[str] = mapped_column(String(20), default="rag", nullable=False)  # rag, keyword, hybrid
    retrieved_docs_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reranked_docs_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    final_docs_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    retrieval_time_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rerank_time_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_time_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)  # IPv6最长45字符
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # 关系
    user: Mapped[Optional["User"]] = relationship("User", back_populates="query_logs")

    # 索引
    __table_args__ = (
        Index("ix_query_logs_created_type", "created_at", "query_type"),
    )

    def __repr__(self) -> str:
        return f"<QueryLog(id={self.id}, query_type='{self.query_type}')>"


class Document(Base):
    """文档元数据表"""
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    vector_ids: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False, index=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    permission_level: Mapped[DocumentPermissionLevel] = mapped_column(
        SQLEnum(DocumentPermissionLevel),
        nullable=False,
        default=DocumentPermissionLevel.INTERNAL,
        index=True,
        comment="文档安全等级"
    )
    departments: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True, comment="所属部门列表（多选）")
    access_roles: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True, comment="访问角色列表")
    project_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True, comment="所属项目ID")
    tags: Mapped[Optional[List[str]]] = mapped_column(JSON, nullable=True, comment="文档标签列表")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    owner: Mapped["User"] = relationship("User", back_populates="documents")

    __table_args__ = (
        Index("ix_documents_owner_status", "owner_id", "status"),
        Index("ix_documents_created_status", "created_at", "status"),
        UniqueConstraint("content_hash", "owner_id", name="uq_document_content_owner"),
    )

    def __repr__(self) -> str:
        return f"<Document(id={self.id}, filename='{self.filename}', status='{self.status}')>"


class Permission(Base):
    """权限表"""
    __tablename__ = "permissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)  # document, conversation, system
    resource_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # NULL表示全局权限
    permission_level: Mapped[str] = mapped_column(String(20), nullable=False)  # read, write, admin
    granted_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    # 关系
    user: Mapped["User"] = relationship("User", back_populates="permissions", foreign_keys=[user_id])

    # 索引
    __table_args__ = (
        Index("ix_permissions_user_resource", "user_id", "resource_type", "resource_id"),
        UniqueConstraint("user_id", "resource_type", "resource_id", "permission_level", name="uq_permission"),
    )

    def __repr__(self) -> str:
        return f"<Permission(id={self.id}, user_id={self.user_id}, resource_type='{self.resource_type}')>"


class Analytics(Base):
    """统计数据表"""
    __tablename__ = "analytics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    metric_unit: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # count, ms, mb, percent
    dimension_user_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    dimension_doc_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    dimension_session_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    dimension_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # query_type, file_type, etc.
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # 索引
    __table_args__ = (
        Index("ix_analytics_metric_recorded", "metric_name", "recorded_at"),
    )

    def __repr__(self) -> str:
        return f"<Analytics(id={self.id}, metric_name='{self.metric_name}', value={self.metric_value})>"


class PasswordHistory(Base):
    """
    密码历史记录表
    
    用于防止用户重复使用旧密码，增强安全性。
    存储用户最近使用的密码哈希值。
    """
    __tablename__ = "password_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False, comment="历史密码哈希")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, nullable=False, comment="密码创建时间"
    )

    # 关系
    user: Mapped["User"] = relationship("User", back_populates="password_history")

    # 索引
    __table_args__ = (
        Index("ix_password_history_user_created", "user_id", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<PasswordHistory(id={self.id}, user_id={self.user_id})>"


class DocumentAccessLog(Base):
    """
    文档访问日志表
    
    记录用户对文档的访问行为，包括查看、下载、编辑等操作。
    """
    __tablename__ = "document_access_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    document_id: Mapped[int] = mapped_column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    action: Mapped[DocumentAccessAction] = mapped_column(
        SQLEnum(DocumentAccessAction),
        nullable=False,
        comment="访问操作类型"
    )
    access_result: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, comment="访问结果")
    access_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True, comment="访问消息")
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True, comment="IP地址")
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True, comment="用户代理")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # 关系
    user: Mapped["User"] = relationship("User")
    document: Mapped["Document"] = relationship("Document")

    # 索引
    __table_args__ = (
        Index("ix_document_access_logs_user_doc", "user_id", "document_id"),
        Index("ix_document_access_logs_action_created", "action", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<DocumentAccessLog(id={self.id}, user_id={self.user_id}, document_id={self.document_id}, action='{self.action.value}')>"


class UserSettings(Base):
    """
    用户设置表
    存储用户的个性化偏好设置，包括主题、语言、通知等。
    """
    __tablename__ = "user_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, unique=True, index=True)
    
    # 外观设置
    theme: Mapped[str] = mapped_column(String(20), default="light", nullable=False, comment="主题: light/dark")
    language: Mapped[str] = mapped_column(String(10), default="zh-CN", nullable=False, comment="语言: zh-CN/en-US")
    font_size: Mapped[str] = mapped_column(String(10), default="medium", nullable=False, comment="字体大小: small/medium/large")
    
    # 通知设置
    enable_email_notifications: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, comment="启用邮件通知")
    enable_push_notifications: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, comment="启用推送通知")
    enable_sound_notifications: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, comment="启用声音通知")
    
    # 聊天设置
    default_model: Mapped[str] = mapped_column(String(50), nullable=True, comment="默认使用的模型")
    default_temperature: Mapped[float] = mapped_column(Float, default=0.7, nullable=False, comment="默认温度")
    auto_save_conversations: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, comment="自动保存对话")
    
    # 检索设置
    default_top_k: Mapped[int] = mapped_column(Integer, default=5, nullable=False, comment="默认返回文档数量")
    default_score_threshold: Mapped[float] = mapped_column(Float, default=0.5, nullable=False, comment="默认分数阈值")
    
    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
    
    # 关系
    user: Mapped["User"] = relationship("User", back_populates="settings")
    
    def __repr__(self) -> str:
        return f"<UserSettings(id={self.id}, user_id={self.user_id}, theme='{self.theme}')>"


class SystemConfig(Base):
    """
    系统配置表
    存储系统级别的配置，只有管理员可以修改。
    """
    __tablename__ = "system_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    config_key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True, comment="配置键")
    config_value: Mapped[str] = mapped_column(Text, nullable=True, comment="配置值")
    config_type: Mapped[str] = mapped_column(String(20), default="string", nullable=False, comment="配置类型: string/int/float/bool/json")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True, comment="配置描述")
    is_public: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, comment="是否公开可见")
    category: Mapped[str] = mapped_column(String(50), default="general", nullable=False, comment="配置分类")
    
    # 时间戳
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
    
    def __repr__(self) -> str:
        return f"<SystemConfig(id={self.id}, key='{self.config_key}', value='{self.config_value}')>"


class DocumentDeleteConfirmation(Base):
    """
    文档删除确认表
    
    用于绝密文档的删除确认流程，需要另一个管理员确认才能删除。
    """
    __tablename__ = "document_delete_confirmations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(Integer, ForeignKey("documents.id"), nullable=False, index=True, comment="文档ID")
    requested_by: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False, index=True, comment="请求删除的用户ID")
    confirmed_by: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True, comment="确认删除的用户ID")
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False, index=True, comment="状态: pending/confirmed/rejected")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False, comment="创建时间")
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, comment="确认时间")

    # 关系
    document: Mapped["Document"] = relationship("Document")
    requester: Mapped["User"] = relationship("User", foreign_keys=[requested_by])
    confirmer: Mapped[Optional["User"]] = relationship("User", foreign_keys=[confirmed_by])

    # 索引
    __table_args__ = (
        Index("ix_delete_confirm_document_status", "document_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<DocumentDeleteConfirmation(id={self.id}, document_id={self.document_id}, status='{self.status}')>"
