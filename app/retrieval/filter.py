"""
检索结果过滤器模块

基于用户权限过滤检索结果，确保用户只能看到有权访问的文档。
"""
from typing import List, Dict, Any, Optional
from loguru import logger

from app.database.models import User, Document
from app.models.permission import DocumentPermissionLevel, DocumentAccessAction
from app.services.permission_service import PermissionService


class RetrievalFilter:
    """
    检索结果过滤器类
    
    负责基于用户权限过滤检索结果，确保用户只能看到有权访问的文档。
    """
    
    def __init__(self, permission_service: PermissionService):
        """
        初始化检索结果过滤器
        
        Args:
            permission_service: 权限服务实例
        """
        self.permission_service = permission_service
    
    async def filter_results(
        self,
        user: User,
        results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        过滤检索结果，只返回用户有权访问的文档
        
        Args:
            user: 用户对象
            results: 原始检索结果列表
            
        Returns:
            过滤后的检索结果列表
        """
        if not results:
            return []
        
        filtered_results = []
        
        for result in results:
            # 获取文档ID
            document_id = result.get("document_id") or result.get("metadata", {}).get("document_id")
            
            if not document_id:
                continue
            
            # 检查用户是否有权访问该文档
            has_access = await self._check_document_access(user, document_id)
            
            if has_access:
                filtered_results.append(result)
        
        logger.info(f"原始结果: {len(results)}，过滤后结果: {len(filtered_results)}")
        return filtered_results
    
    async def _check_document_access(
        self,
        user: User,
        document_id: str
    ) -> bool:
        """
        检查用户是否有权访问指定文档
        
        Args:
            user: 用户对象
            document_id: 文档ID
            
        Returns:
            是否有权访问
        """
        try:
            # 从数据库获取文档
            from sqlalchemy import select
            from app.database.models import Document
            
            db = self.permission_service.db
            result = await db.execute(select(Document).where(Document.id == document_id))
            document = result.scalars().first()
            
            if not document:
                return False
            
            # 检查权限
            return await self.permission_service.check_document_access(
                user,
                document,
                DocumentAccessAction.VIEW
            )
        except Exception as e:
            logger.error(f"检查文档访问权限失败: {e}")
            return False
    
    async def get_allowed_document_ids(
        self,
        user: User
    ) -> List[str]:
        """
        获取用户有权访问的所有文档ID
        
        Args:
            user: 用户对象
            
        Returns:
            有权访问的文档ID列表
        """
        try:
            documents = await self.permission_service.get_documents_by_permission(user)
            return [str(doc.id) for doc in documents]
        except Exception as e:
            logger.error(f"获取允许的文档ID失败: {e}")
            return []
    
    async def filter_documents_by_permission(
        self,
        user: User,
        documents: List[Document]
    ) -> List[Document]:
        """
        过滤文档列表，只返回用户有权访问的文档
        
        Args:
            user: 用户对象
            documents: 原始文档列表
            
        Returns:
            过滤后的文档列表
        """
        if not documents:
            return []
        
        filtered_documents = []
        
        for document in documents:
            has_access = await self.permission_service.check_document_access(
                user,
                document,
                DocumentAccessAction.VIEW
            )
            
            if has_access:
                filtered_documents.append(document)
        
        return filtered_documents
