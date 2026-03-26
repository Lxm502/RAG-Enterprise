"""
权限服务模块

实现文档权限分配、检查和访问控制逻辑。
支持多部门文档、分级删除权限和搜索权限过滤。
"""
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_

from app.database.models import User, Document, DocumentAccessLog, DocumentDeleteConfirmation
from app.models.permission import (
    DocumentPermissionLevel, 
    DocumentAccessAction,
    PermissionLevel
)


class PermissionService:
    """
    权限服务类
    
    负责处理文档权限相关的业务逻辑，包括权限检查、分配和访问控制。
    """
    
    DEPARTMENTS = [
        "管理层",
        "人力资源部",
        "人力资源部经理",
        "财务部",
        "财务部经理",
        "研发部",
        "研发部经理",
        "数据部",
        "数据部经理",
        "产品部",
        "产品部经理",
        "市场部",
        "市场部经理",
        "销售部",
        "销售部经理",
        "客服部",
        "客服部经理",
        "供应链部",
        "供应链部经理",
        "法务部",
        "法务部经理",
        "信息技术部",
        "信息技术部经理",
        "行政部",
        "行政部经理",
        "运营部",
        "运营部经理"
    ]
    
    ACCESS_ROLES = [
        "P1",
        "P2",
        "P3",
        "P4",
        "管理员",
        "销售经理",
        "行政经理",
        "财务经理",
        "人力资源经理",
        "研发经理",
        "数据经理",
        "产品经理",
        "市场经理",
        "客服经理",
        "供应链经理",
        "法务经理",
        "信息技术经理",
        "运营经理"
    ]
    
    def __init__(self, db: AsyncSession):
        """
        初始化权限服务
        
        Args:
            db: 数据库会话
        """
        self.db = db
    
    async def check_document_access(
        self,
        user: User,
        document: Document,
        action: DocumentAccessAction
    ) -> bool:
        """
        检查用户是否有访问文档的权限

        安全等级访问规则：
        - public: 所有人都能访问
        - internal: 所属部门所有人 + access_roles中指定角色
        - confidential: 所属部门P4 + access_roles中指定角色（其他部门P4/经理不能访问）
        - secret: 超级管理员/文档所有者 + access_roles中指定角色
        - 管理员(Admin): 可以访问机密及以下所有文档，绝密文档需要access_roles中有"管理员"

        Args:
            user: 用户对象
            document: 文档对象
            action: 访问操作类型

        Returns:
            是否有权限访问
        """
        if user.is_super_admin() or document.owner_id == user.id:
            return True

        if user.is_admin():
            if document.permission_level == DocumentPermissionLevel.SECRET:
                if self._check_access_roles(user, document):
                    return True
                return False
            return True

        if document.permission_level == DocumentPermissionLevel.PUBLIC:
            return True

        if document.permission_level == DocumentPermissionLevel.INTERNAL:
            if self._check_department_access(user, document):
                return True
            if self._check_access_roles(user, document):
                return True
            return False

        if document.permission_level == DocumentPermissionLevel.CONFIDENTIAL:
            if user.permission_level.get_level_value() < PermissionLevel.P4.get_level_value():
                return False
            if self._check_department_access(user, document):
                return True
            if self._check_access_roles(user, document):
                return True
            return False

        if document.permission_level == DocumentPermissionLevel.SECRET:
            if self._check_access_roles(user, document):
                return True
            return False

        return False
    
    def _check_department_access(self, user: User, document: Document) -> bool:
        """
        检查用户部门是否在文档所属部门列表中

        Args:
            user: 用户对象
            document: 文档对象

        Returns:
            是否有部门访问权限
        """
        if not document.departments:
            return True

        if not user.department:
            return False

        return user.department in document.departments

    def _check_access_roles(self, user: User, document: Document) -> bool:
        """
        检查用户是否通过访问角色获得文档访问权限

        用户可以通过以下方式获得访问权限：
        1. 文档的access_roles中包含"P4"（任何P4级别用户）
        2. 文档的access_roles中包含用户的具体角色（如"销售经理"、"管理员"）
        3. 文档的access_roles中包含用户部门对应的经理角色（如"财务经理"匹配"财务部经理"）
        4. Admin用户可以匹配"管理员"或"Admin"角色

        Args:
            user: 用户对象
            document: 文档对象

        Returns:
            是否通过访问角色获得访问权限
        """
        if not document.access_roles:
            return False

        for role in document.access_roles:
            if role == "P4":
                return True
            if role == user.permission_level.value:
                return True
            if user.permission_level.value == "Admin" and (role == "管理员" or role == "Admin"):
                return True
            user_role_lower = user.permission_level.value.lower()
            role_lower = role.lower()
            if user_role_lower in role_lower or role_lower in user_role_lower:
                return True
            if user.department and role.endswith("经理"):
                dept_without_manager = role[:-2]
                if dept_without_manager and dept_without_manager in user.department:
                    return True

        return False
    
    async def check_delete_permission(
        self,
        user: User,
        document: Document
    ) -> Tuple[bool, str]:
        """
        检查删除权限（分级权限）
        
        权限规则：
        - SuperAdmin/Admin: 可以删除所有文档
        - P4: 可以删除本部门文档
        - P3: 只能删除自己上传的文档
        - P1/P2: 无删除权限
        
        Args:
            user: 用户对象
            document: 文档对象
            
        Returns:
            (是否有权限, 原因说明)
        """
        if user.is_super_admin() or user.is_admin():
            return True, "allowed"
        
        if user.permission_level == PermissionLevel.P4:
            if self._check_department_access(user, document):
                return True, "allowed"
            return False, "not_in_department"
        
        if user.permission_level == PermissionLevel.P3:
            if document.owner_id == user.id:
                return True, "allowed"
            return False, "not_owner"
        
        return False, "no_permission"
    
    async def check_search_access(
        self,
        user: User,
        document: Document
    ) -> bool:
        """
        检查搜索访问权限

        搜索权限规则：
        - public: 所有人都能访问
        - internal: 所属部门所有人 + access_roles中指定角色
        - confidential: 所属部门P4 + access_roles中指定角色
        - secret: 超级管理员/文档所有者 + access_roles中指定角色
        - 管理员(Admin): 可以访问机密及以下所有文档，绝密文档需要access_roles中有"管理员"

        Args:
            user: 用户对象
            document: 文档对象

        Returns:
            是否有搜索访问权限
        """
        if user.is_super_admin() or document.owner_id == user.id:
            return True

        if user.is_admin():
            if document.permission_level == DocumentPermissionLevel.SECRET:
                if self._check_access_roles(user, document):
                    return True
                return False
            return True

        if document.permission_level == DocumentPermissionLevel.PUBLIC:
            return True

        if not document.departments:
            return document.permission_level in [
                DocumentPermissionLevel.PUBLIC,
                DocumentPermissionLevel.INTERNAL
            ]

        user_dept = user.department
        if user_dept and user_dept in document.departments:
            if document.permission_level == DocumentPermissionLevel.INTERNAL:
                return True

            if document.permission_level == DocumentPermissionLevel.CONFIDENTIAL:
                return user.permission_level.get_level_value() >= PermissionLevel.P4.get_level_value()

            if document.permission_level == DocumentPermissionLevel.SECRET:
                return False

            return True

        if self._check_access_roles(user, document):
            return True

        return False
    
    async def assign_document_permission(
        self,
        document: Document,
        permission_level: DocumentPermissionLevel,
        departments: Optional[List[str]] = None,
        access_roles: Optional[List[str]] = None
    ) -> Document:
        """
        分配文档安全等级和部门
        
        Args:
            document: 文档对象
            permission_level: 安全等级
            departments: 部门列表（多选）
            access_roles: 访问角色列表
            
        Returns:
            更新后的文档对象
        """
        document.permission_level = permission_level
        document.departments = departments
        document.access_roles = access_roles
        
        self.db.add(document)
        await self.db.commit()
        await self.db.refresh(document)
        return document
    
    async def log_document_access(
        self,
        user: User,
        document: Document,
        action: DocumentAccessAction,
        access_result: bool,
        access_message: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> DocumentAccessLog:
        """
        记录文档访问日志
        
        Args:
            user: 用户对象
            document: 文档对象
            action: 访问操作类型
            access_result: 访问结果
            access_message: 访问消息
            ip_address: IP地址
            user_agent: 用户代理
            
        Returns:
            创建的访问日志对象
        """
        log = DocumentAccessLog(
            user_id=user.id,
            document_id=document.id,
            action=action,
            access_result=access_result,
            access_message=access_message,
            ip_address=ip_address,
            user_agent=user_agent,
            created_at=datetime.utcnow()
        )
        
        self.db.add(log)
        await self.db.commit()
        await self.db.refresh(log)
        return log
    
    async def get_documents_by_permission(
        self,
        user: User,
        limit: int = 100,
        offset: int = 0
    ) -> List[Document]:
        """
        根据用户权限获取可访问的文档列表
        
        Args:
            user: 用户对象
            limit: 限制数量
            offset: 偏移量
            
        Returns:
            可访问的文档列表
        """
        conditions = []
        
        conditions.append(Document.permission_level == DocumentPermissionLevel.PUBLIC)
        conditions.append(Document.permission_level == DocumentPermissionLevel.INTERNAL)
        conditions.append(Document.owner_id == user.id)
        
        if user.department:
            conditions.append(
                and_(
                    Document.permission_level == DocumentPermissionLevel.CONFIDENTIAL,
                    or_(
                        Document.departments.is_(None),
                        Document.departments.contains([user.department])
                    )
                )
            )
        
        if user.is_admin():
            conditions.append(Document.permission_level == DocumentPermissionLevel.SECRET)
        
        query = select(Document)
        query = query.where(or_(*conditions))
        query = query.order_by(Document.created_at.desc()).limit(limit).offset(offset)
        
        result = await self.db.execute(query)
        return result.scalars().all()
    
    async def search_documents(
        self,
        user: User,
        query_text: Optional[str] = None,
        tags: Optional[List[str]] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Document]:
        """
        搜索文档（基于用户权限自动过滤）
        
        后端自动根据用户信息控制检索范围：
        - 获取用户的权限级别和所在部门
        - 根据用户权限自动过滤可见文档
        
        Args:
            user: 用户对象（自动获取权限级别和部门）
            query_text: 搜索关键词
            tags: 标签筛选
            limit: 限制数量
            offset: 偏移量
            
        Returns:
            搜索结果文档列表
        """
        query = select(Document)
        
        conditions = []
        
        if tags:
            tag_conditions = []
            for tag in tags:
                tag_conditions.append(Document.tags.contains([tag]))
            conditions.append(or_(*tag_conditions))
        
        if query_text:
            conditions.append(Document.filename.ilike(f"%{query_text}%"))
        
        if conditions:
            query = query.where(and_(*conditions))
        
        query = query.order_by(Document.created_at.desc()).limit(limit).offset(offset)
        
        result = await self.db.execute(query)
        documents = result.scalars().all()
        
        filtered_docs = []
        for doc in documents:
            if await self.check_search_access(user, doc):
                filtered_docs.append(doc)
        
        return filtered_docs
    
    async def create_delete_confirmation(
        self,
        document: Document,
        user: User
    ) -> DocumentDeleteConfirmation:
        """
        创建删除确认请求（用于绝密文档）
        
        Args:
            document: 文档对象
            user: 请求删除的用户
            
        Returns:
            删除确认对象
        """
        confirmation = DocumentDeleteConfirmation(
            document_id=document.id,
            requested_by=user.id,
            status="pending",
            created_at=datetime.utcnow()
        )
        
        self.db.add(confirmation)
        await self.db.commit()
        await self.db.refresh(confirmation)
        return confirmation
    
    async def confirm_delete(
        self,
        confirmation_id: int,
        user: User
    ) -> Tuple[bool, str]:
        """
        确认删除绝密文档
        
        Args:
            confirmation_id: 确认ID
            user: 确认删除的用户（必须是另一个管理员）
            
        Returns:
            (是否成功, 消息)
        """
        result = await self.db.execute(
            select(DocumentDeleteConfirmation).where(
                DocumentDeleteConfirmation.id == confirmation_id
            )
        )
        confirmation = result.scalar_one_or_none()
        
        if not confirmation:
            return False, "确认请求不存在"
        
        if confirmation.status != "pending":
            return False, f"确认请求已处理: {confirmation.status}"
        
        if confirmation.requested_by == user.id:
            return False, "不能确认自己发起的删除请求"
        
        confirmation.confirmed_by = user.id
        confirmation.confirmed_at = datetime.utcnow()
        confirmation.status = "confirmed"
        
        await self.db.commit()
        
        return True, "删除已确认"
    
    async def get_pending_delete_confirmations(
        self,
        limit: int = 50,
        offset: int = 0
    ) -> List[DocumentDeleteConfirmation]:
        """
        获取待处理的删除确认请求
        
        Args:
            limit: 限制数量
            offset: 偏移量
            
        Returns:
            待处理的确认请求列表
        """
        result = await self.db.execute(
            select(DocumentDeleteConfirmation)
            .where(DocumentDeleteConfirmation.status == "pending")
            .order_by(DocumentDeleteConfirmation.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return result.scalars().all()
    
    async def get_document_access_logs(
        self,
        document_id: Optional[int] = None,
        user_id: Optional[int] = None,
        action: Optional[DocumentAccessAction] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[DocumentAccessLog]:
        """
        获取文档访问日志
        
        Args:
            document_id: 文档ID
            user_id: 用户ID
            action: 操作类型
            limit: 限制数量
            offset: 偏移量
            
        Returns:
            访问日志列表
        """
        query = select(DocumentAccessLog)
        
        if document_id:
            query = query.where(DocumentAccessLog.document_id == document_id)
        if user_id:
            query = query.where(DocumentAccessLog.user_id == user_id)
        if action:
            query = query.where(DocumentAccessLog.action == action)
        
        query = query.order_by(DocumentAccessLog.created_at.desc()).limit(limit).offset(offset)
        
        result = await self.db.execute(query)
        return result.scalars().all()
    
    @classmethod
    def get_departments(cls) -> List[str]:
        """获取部门列表"""
        return cls.DEPARTMENTS.copy()
    
    @classmethod
    def get_access_roles(cls) -> List[str]:
        """获取访问角色列表"""
        return cls.ACCESS_ROLES.copy()
