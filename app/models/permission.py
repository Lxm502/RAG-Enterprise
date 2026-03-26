"""
权限模型模块

定义系统权限级别和权限枚举类型。
权限级别从低到高：P1 < P2 < P3 < P4 < Admin < SuperAdmin
"""
from enum import Enum
from typing import List


class PermissionLevel(str, Enum):
    """
    权限级别枚举
    
    权限层级说明：
    - P1: 基础用户，仅可查看公开内容
    - P2: 普通用户，可使用基础检索功能
    - P3: 高级用户，可使用高级检索和文档上传
    - P4: 专业用户，可管理自己的文档和对话历史
    - Admin: 管理员，可管理用户和系统配置
    - SuperAdmin: 超级管理员，拥有所有权限
    """
    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"
    ADMIN = "Admin"
    SUPER_ADMIN = "SuperAdmin"
    
    @classmethod
    def get_hierarchy(cls) -> List["PermissionLevel"]:
        """获取权限层级列表（从低到高）"""
        return [
            cls.P1,
            cls.P2,
            cls.P3,
            cls.P4,
            cls.ADMIN,
            cls.SUPER_ADMIN
        ]
    
    def get_level_value(self) -> int:
        """获取权限级别数值（数值越大权限越高）"""
        hierarchy = self.get_hierarchy()
        return hierarchy.index(self)
    
    def has_permission(self, required_level: "PermissionLevel") -> bool:
        """
        检查是否具有指定权限
        
        Args:
            required_level: 需要的权限级别
            
        Returns:
            是否具有该权限
        """
        return self.get_level_value() >= required_level.get_level_value()
    
    def is_admin(self) -> bool:
        """检查是否为管理员或更高权限"""
        return self in [PermissionLevel.ADMIN, PermissionLevel.SUPER_ADMIN]
    
    def is_super_admin(self) -> bool:
        """检查是否为超级管理员"""
        return self == PermissionLevel.SUPER_ADMIN


class DocumentPermissionLevel(str, Enum):
    """
    文档安全等级枚举
    
    安全等级从低到高：
    - public: 公开文档，所有用户可访问
    - internal: 内部文档，登录用户可访问
    - confidential: 机密文档，同部门用户和管理员可访问
    - secret: 核心机密文档，仅管理员和文档所有者可访问
    """
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    SECRET = "secret"
    
    @classmethod
    def get_hierarchy(cls) -> List["DocumentPermissionLevel"]:
        """获取文档安全等级列表（从开放到限制）"""
        return [
            cls.PUBLIC,
            cls.INTERNAL,
            cls.CONFIDENTIAL,
            cls.SECRET
        ]
    
    def get_level_value(self) -> int:
        """获取文档安全等级数值（数值越大限制越高）"""
        hierarchy = self.get_hierarchy()
        return hierarchy.index(self)
    
    def is_more_restrictive_than(self, other: "DocumentPermissionLevel") -> bool:
        """
        检查当前权限是否比另一权限更严格
        
        Args:
            other: 另一权限级别
            
        Returns:
            当前权限是否更严格
        """
        return self.get_level_value() > other.get_level_value()
    
    def is_less_restrictive_than(self, other: "DocumentPermissionLevel") -> bool:
        """
        检查当前权限是否比另一权限更宽松
        
        Args:
            other: 另一权限级别
            
        Returns:
            当前权限是否更宽松
        """
        return self.get_level_value() < other.get_level_value()


class DocumentAccessAction(str, Enum):
    """
    文档访问操作枚举
    """
    VIEW = "view"
    DOWNLOAD = "download"
    EDIT = "edit"
    DELETE = "delete"
    SHARE = "share"


class Permission(str, Enum):
    """
    具体权限枚举
    
    定义系统中各项具体操作的权限
    """
    # 文档相关权限
    DOCUMENT_VIEW = "document:view"
    DOCUMENT_UPLOAD = "document:upload"
    DOCUMENT_DELETE = "document:delete"
    DOCUMENT_MANAGE_ALL = "document:manage_all"
    DOCUMENT_MANAGE = "document:manage"
    
    # 检索相关权限
    RETRIEVAL_BASIC = "retrieval:basic"
    RETRIEVAL_ADVANCED = "retrieval:advanced"
    RETRIEVAL_EXPORT = "retrieval:export"
    
    # 用户管理权限
    USER_VIEW = "user:view"
    USER_CREATE = "user:create"
    USER_UPDATE = "user:update"
    USER_DELETE = "user:delete"
    USER_MANAGE_PERMISSIONS = "user:manage_permissions"
    
    # 系统管理权限
    SYSTEM_CONFIG = "system:config"
    SYSTEM_MONITOR = "system:monitor"
    SYSTEM_LOGS = "system:logs"
    
    # 日志管理权限
    LOG_VIEW = "log:view"
    LOG_MANAGE = "log:manage"
    
    # 分析统计权限
    ANALYTICS_VIEW = "analytics:view"
    ANALYTICS_EXPORT = "analytics:export"


# 权限级别与具体权限的映射关系
PERMISSION_MAPPING = {
    PermissionLevel.P1: [
        Permission.DOCUMENT_VIEW,
        Permission.RETRIEVAL_BASIC,
    ],
    PermissionLevel.P2: [
        Permission.DOCUMENT_VIEW,
        Permission.RETRIEVAL_BASIC,
        Permission.RETRIEVAL_ADVANCED,
        Permission.LOG_VIEW,
    ],
    PermissionLevel.P3: [
        Permission.DOCUMENT_VIEW,
        Permission.DOCUMENT_UPLOAD,
        Permission.RETRIEVAL_BASIC,
        Permission.RETRIEVAL_ADVANCED,
        Permission.RETRIEVAL_EXPORT,
        Permission.ANALYTICS_VIEW,
        Permission.LOG_VIEW,
    ],
    PermissionLevel.P4: [
        Permission.DOCUMENT_VIEW,
        Permission.DOCUMENT_UPLOAD,
        Permission.DOCUMENT_DELETE,
        Permission.RETRIEVAL_BASIC,
        Permission.RETRIEVAL_ADVANCED,
        Permission.RETRIEVAL_EXPORT,
        Permission.ANALYTICS_VIEW,
        Permission.ANALYTICS_EXPORT,
        Permission.LOG_VIEW,
    ],
    PermissionLevel.ADMIN: [
        Permission.DOCUMENT_VIEW,
        Permission.DOCUMENT_UPLOAD,
        Permission.DOCUMENT_DELETE,
        Permission.DOCUMENT_MANAGE_ALL,
        Permission.DOCUMENT_MANAGE,
        Permission.RETRIEVAL_BASIC,
        Permission.RETRIEVAL_ADVANCED,
        Permission.RETRIEVAL_EXPORT,
        Permission.USER_VIEW,
        Permission.USER_CREATE,
        Permission.USER_UPDATE,
        Permission.USER_DELETE,
        Permission.USER_MANAGE_PERMISSIONS,
        Permission.SYSTEM_CONFIG,
        Permission.SYSTEM_MONITOR,
        Permission.SYSTEM_LOGS,
        Permission.ANALYTICS_VIEW,
        Permission.ANALYTICS_EXPORT,
        Permission.LOG_VIEW,
        Permission.LOG_MANAGE,
    ],
    PermissionLevel.SUPER_ADMIN: [
        Permission.DOCUMENT_VIEW,
        Permission.DOCUMENT_UPLOAD,
        Permission.DOCUMENT_DELETE,
        Permission.DOCUMENT_MANAGE_ALL,
        Permission.DOCUMENT_MANAGE,
        Permission.RETRIEVAL_BASIC,
        Permission.RETRIEVAL_ADVANCED,
        Permission.RETRIEVAL_EXPORT,
        Permission.USER_VIEW,
        Permission.USER_CREATE,
        Permission.USER_UPDATE,
        Permission.USER_DELETE,
        Permission.USER_MANAGE_PERMISSIONS,
        Permission.SYSTEM_CONFIG,
        Permission.SYSTEM_MONITOR,
        Permission.SYSTEM_LOGS,
        Permission.ANALYTICS_VIEW,
        Permission.ANALYTICS_EXPORT,
        Permission.LOG_VIEW,
        Permission.LOG_MANAGE,
    ],
}


def get_permissions_by_level(level: PermissionLevel) -> List[Permission]:
    """
    根据权限级别获取具体权限列表
    
    Args:
        level: 权限级别
        
    Returns:
        该级别拥有的权限列表
    """
    return PERMISSION_MAPPING.get(level, [])
