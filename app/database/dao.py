"""
数据访问层（DAO）

提供对数据库表的CRUD操作，包括：
- UserDAO: 用户数据访问
- ConversationDAO: 对话历史数据访问
- QueryLogDAO: 查询日志数据访问
- DocumentDAO: 文档元数据数据访问
- PermissionDAO: 权限数据访问
- AnalyticsDAO: 统计数据访问
"""
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from sqlalchemy import select, update, delete, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from loguru import logger

from app.database.models import (
    User,
    Conversation,
    QueryLog,
    Document,
    Permission,
    Analytics,
    UserSettings,
    SystemConfig,
)


class BaseDAO:
    """数据访问层基类"""
    
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
    
    async def commit(self) -> None:
        """提交事务"""
        await self.session.commit()
    
    async def rollback(self) -> None:
        """回滚事务"""
        await self.session.rollback()


class UserDAO(BaseDAO):
    """用户数据访问对象"""
    
    async def create(
        self,
        username: str,
        email: str,
        password_hash: str,
        full_name: Optional[str] = None,
        role: str = "user",
        is_superuser: bool = False,
    ) -> User:
        """创建用户"""
        user = User(
            username=username,
            email=email,
            password_hash=password_hash,
            full_name=full_name,
            role=role,
            is_superuser=is_superuser,
        )
        self.session.add(user)
        await self.session.flush()
        logger.info(f"创建用户: {username}")
        return user
    
    async def get_by_id(self, user_id: int) -> Optional[User]:
        """根据ID获取用户"""
        result = await self.session.execute(
            select(User).where(User.id == user_id)
        )
        return result.scalar_one_or_none()
    
    async def get_by_username(self, username: str) -> Optional[User]:
        """根据用户名获取用户"""
        result = await self.session.execute(
            select(User).where(User.username == username)
        )
        return result.scalar_one_or_none()
    
    async def get_by_email(self, email: str) -> Optional[User]:
        """根据邮箱获取用户"""
        result = await self.session.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()
    
    async def get_all(
        self,
        skip: int = 0,
        limit: int = 100,
        is_active: Optional[bool] = None,
    ) -> List[User]:
        """获取所有用户（分页）"""
        query = select(User)
        if is_active is not None:
            query = query.where(User.is_active == is_active)
        query = query.offset(skip).limit(limit).order_by(User.created_at.desc())
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def update(
        self,
        user_id: int,
        **kwargs: Any,
    ) -> Optional[User]:
        """更新用户信息"""
        user = await self.get_by_id(user_id)
        if not user:
            return None
        
        for key, value in kwargs.items():
            if hasattr(user, key):
                setattr(user, key, value)
        
        user.updated_at = datetime.utcnow()
        await self.session.flush()
        logger.info(f"更新用户: {user.username}")
        return user
    
    async def update_last_login(self, user_id: int) -> None:
        """更新最后登录时间"""
        await self.session.execute(
            update(User)
            .where(User.id == user_id)
            .values(last_login_at=datetime.utcnow())
        )
    
    async def delete(self, user_id: int) -> bool:
        """删除用户"""
        result = await self.session.execute(
            delete(User).where(User.id == user_id)
        )
        if result.rowcount > 0:
            logger.info(f"删除用户: {user_id}")
            return True
        return False
    
    async def count(self, is_active: Optional[bool] = None) -> int:
        """统计用户数量"""
        query = select(func.count(User.id))
        if is_active is not None:
            query = query.where(User.is_active == is_active)
        result = await self.session.execute(query)
        return result.scalar() or 0


class ConversationDAO(BaseDAO):
    """对话历史数据访问对象"""
    
    async def create(
        self,
        user_id: int,
        session_id: str,
        query: str,
        response: str,
        title: Optional[str] = None,
        model_name: Optional[str] = None,
        retrieval_count: int = 0,
        response_time_ms: Optional[int] = None,
    ) -> Conversation:
        """创建对话记录"""
        conversation = Conversation(
            user_id=user_id,
            session_id=session_id,
            query=query,
            response=response,
            title=title or query[:50],
            model_name=model_name,
            retrieval_count=retrieval_count,
            response_time_ms=response_time_ms,
        )
        self.session.add(conversation)
        await self.session.flush()
        return conversation
    
    async def get_by_id(self, conversation_id: int) -> Optional[Conversation]:
        """根据ID获取对话"""
        result = await self.session.execute(
            select(Conversation)
            .options(selectinload(Conversation.user))
            .where(Conversation.id == conversation_id)
        )
        return result.scalar_one_or_none()
    
    async def get_by_session(
        self,
        session_id: str,
        limit: int = 50,
    ) -> List[Conversation]:
        """获取会话的所有对话"""
        result = await self.session.execute(
            select(Conversation)
            .where(Conversation.session_id == session_id)
            .order_by(Conversation.created_at.asc())
            .limit(limit)
        )
        return list(result.scalars().all())
    
    async def get_user_conversations(
        self,
        user_id: int,
        skip: int = 0,
        limit: int = 20,
    ) -> List[Conversation]:
        """获取用户的对话历史"""
        result = await self.session.execute(
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())
    
    async def update_feedback(
        self,
        conversation_id: int,
        score: int,
        comment: Optional[str] = None,
    ) -> bool:
        """更新对话反馈"""
        result = await self.session.execute(
            update(Conversation)
            .where(Conversation.id == conversation_id)
            .values(feedback_score=score, feedback_comment=comment)
        )
        return result.rowcount > 0
    
    async def delete_by_session(self, session_id: str) -> int:
        """删除会话的所有对话"""
        result = await self.session.execute(
            delete(Conversation).where(Conversation.session_id == session_id)
        )
        return result.rowcount
    
    async def count_by_user(self, user_id: int) -> int:
        """统计用户的对话数量"""
        result = await self.session.execute(
            select(func.count(Conversation.id)).where(Conversation.user_id == user_id)
        )
        return result.scalar() or 0
    
    async def get_recent_sessions(
        self,
        user_id: int,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """获取用户最近的会话列表"""
        result = await self.session.execute(
            select(
                Conversation.session_id,
                Conversation.title,
                func.max(Conversation.created_at).label("last_message_at"),
                func.count(Conversation.id).label("message_count"),
            )
            .where(Conversation.user_id == user_id)
            .group_by(Conversation.session_id, Conversation.title)
            .order_by(func.max(Conversation.created_at).desc())
            .limit(limit)
        )
        return [
            {
                "session_id": row.session_id,
                "title": row.title,
                "last_message_at": row.last_message_at,
                "message_count": row.message_count,
            }
            for row in result.all()
        ]


class QueryLogDAO(BaseDAO):
    """查询日志数据访问对象"""
    
    async def create(
        self,
        query_text: str,
        query_type: str = "rag",
        user_id: Optional[int] = None,
        session_id: Optional[str] = None,
        retrieved_docs_count: int = 0,
        reranked_docs_count: int = 0,
        final_docs_count: int = 0,
        retrieval_time_ms: Optional[int] = None,
        rerank_time_ms: Optional[int] = None,
        total_time_ms: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> QueryLog:
        """创建查询日志"""
        log = QueryLog(
            user_id=user_id,
            session_id=session_id,
            query_text=query_text,
            query_type=query_type,
            retrieved_docs_count=retrieved_docs_count,
            reranked_docs_count=reranked_docs_count,
            final_docs_count=final_docs_count,
            retrieval_time_ms=retrieval_time_ms,
            rerank_time_ms=rerank_time_ms,
            total_time_ms=total_time_ms,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        self.session.add(log)
        await self.session.flush()
        return log
    
    async def get_user_logs(
        self,
        user_id: int,
        skip: int = 0,
        limit: int = 50,
    ) -> List[QueryLog]:
        """获取用户的查询日志"""
        result = await self.session.execute(
            select(QueryLog)
            .where(QueryLog.user_id == user_id)
            .order_by(QueryLog.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())
    
    async def get_recent_logs(
        self,
        hours: int = 24,
        limit: int = 100,
    ) -> List[QueryLog]:
        """获取最近的查询日志"""
        since = datetime.utcnow() - timedelta(hours=hours)
        result = await self.session.execute(
            select(QueryLog)
            .where(QueryLog.created_at >= since)
            .order_by(QueryLog.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())
    
    async def count_by_period(
        self,
        start_time: datetime,
        end_time: datetime,
        query_type: Optional[str] = None,
    ) -> int:
        """统计时间段内的查询数量"""
        query = select(func.count(QueryLog.id)).where(
            and_(
                QueryLog.created_at >= start_time,
                QueryLog.created_at <= end_time,
            )
        )
        if query_type:
            query = query.where(QueryLog.query_type == query_type)
        result = await self.session.execute(query)
        return result.scalar() or 0
    
    async def get_avg_response_time(
        self,
        hours: int = 24,
    ) -> Optional[float]:
        """获取平均响应时间"""
        since = datetime.utcnow() - timedelta(hours=hours)
        result = await self.session.execute(
            select(func.avg(QueryLog.total_time_ms))
            .where(and_(QueryLog.created_at >= since, QueryLog.total_time_ms.isnot(None)))
        )
        return result.scalar()
    
    async def delete_old_logs(self, days: int = 30) -> int:
        """删除旧日志"""
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await self.session.execute(
            delete(QueryLog).where(QueryLog.created_at < cutoff)
        )
        logger.info(f"删除 {result.rowcount} 条旧查询日志")
        return result.rowcount


class DocumentDAO(BaseDAO):
    """文档元数据数据访问对象"""
    
    async def create(
        self,
        owner_id: int,
        filename: str,
        file_path: str,
        file_type: str,
        content_hash: str,
        file_size_bytes: int = 0,
        chunk_count: int = 0,
        is_public: bool = False,
    ) -> Document:
        """创建文档记录"""
        doc = Document(
            owner_id=owner_id,
            filename=filename,
            file_path=file_path,
            file_type=file_type,
            file_size_bytes=file_size_bytes,
            content_hash=content_hash,
            chunk_count=chunk_count,
            is_public=is_public,
        )
        self.session.add(doc)
        await self.session.flush()
        logger.info(f"创建文档记录: {filename}")
        return doc
    
    async def get_by_id(self, doc_id: int) -> Optional[Document]:
        """根据ID获取文档"""
        result = await self.session.execute(
            select(Document)
            .options(selectinload(Document.owner))
            .where(Document.id == doc_id)
        )
        return result.scalar_one_or_none()
    
    async def get_by_hash(
        self,
        content_hash: str,
        owner_id: int,
    ) -> Optional[Document]:
        """根据内容哈希获取文档"""
        result = await self.session.execute(
            select(Document).where(
                and_(
                    Document.content_hash == content_hash,
                    Document.owner_id == owner_id,
                )
            )
        )
        return result.scalar_one_or_none()
    
    async def get_user_documents(
        self,
        owner_id: int,
        skip: int = 0,
        limit: int = 50,
        status: Optional[str] = None,
    ) -> List[Document]:
        """获取用户的文档列表"""
        query = select(Document).where(Document.owner_id == owner_id)
        if status:
            query = query.where(Document.status == status)
        query = query.order_by(Document.created_at.desc()).offset(skip).limit(limit)
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def get_public_documents(
        self,
        skip: int = 0,
        limit: int = 50,
    ) -> List[Document]:
        """获取公开文档列表"""
        result = await self.session.execute(
            select(Document)
            .where(and_(Document.is_public == True, Document.status == "completed"))
            .order_by(Document.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return list(result.scalars().all())
    
    async def update_status(
        self,
        doc_id: int,
        status: str,
        error_message: Optional[str] = None,
    ) -> bool:
        """更新文档状态"""
        values: Dict[str, Any] = {"status": status}
        if error_message:
            values["error_message"] = error_message
        result = await self.session.execute(
            update(Document).where(Document.id == doc_id).values(**values)
        )
        return result.rowcount > 0
    
    async def update_chunk_info(
        self,
        doc_id: int,
        chunk_count: int,
        vector_ids: str,
    ) -> bool:
        """更新文档块信息"""
        result = await self.session.execute(
            update(Document)
            .where(Document.id == doc_id)
            .values(chunk_count=chunk_count, vector_ids=vector_ids, status="completed")
        )
        return result.rowcount > 0
    
    async def delete(self, doc_id: int) -> bool:
        """删除文档"""
        result = await self.session.execute(
            delete(Document).where(Document.id == doc_id)
        )
        if result.rowcount > 0:
            logger.info(f"删除文档: {doc_id}")
            return True
        return False
    
    async def count_by_user(self, owner_id: int) -> int:
        """统计用户的文档数量"""
        result = await self.session.execute(
            select(func.count(Document.id)).where(Document.owner_id == owner_id)
        )
        return result.scalar() or 0
    
    async def get_storage_stats(self, owner_id: int) -> Dict[str, Any]:
        """获取用户的存储统计"""
        result = await self.session.execute(
            select(
                func.count(Document.id).label("total_docs"),
                func.sum(Document.file_size_bytes).label("total_size"),
                func.sum(Document.chunk_count).label("total_chunks"),
            ).where(Document.owner_id == owner_id)
        )
        row = result.one()
        return {
            "total_docs": row.total_docs or 0,
            "total_size_bytes": row.total_size or 0,
            "total_chunks": row.total_chunks or 0,
        }


class PermissionDAO(BaseDAO):
    """权限数据访问对象"""
    
    async def create(
        self,
        user_id: int,
        resource_type: str,
        permission_level: str,
        resource_id: Optional[int] = None,
        granted_by: Optional[int] = None,
        expires_at: Optional[datetime] = None,
    ) -> Permission:
        """创建权限"""
        perm = Permission(
            user_id=user_id,
            resource_type=resource_type,
            resource_id=resource_id,
            permission_level=permission_level,
            granted_by=granted_by,
            expires_at=expires_at,
        )
        self.session.add(perm)
        await self.session.flush()
        return perm
    
    async def get_user_permissions(
        self,
        user_id: int,
        resource_type: Optional[str] = None,
    ) -> List[Permission]:
        """获取用户的权限列表"""
        query = select(Permission).where(
            or_(
                Permission.expires_at.is_(None),
                Permission.expires_at > datetime.utcnow(),
            )
        ).where(Permission.user_id == user_id)
        
        if resource_type:
            query = query.where(Permission.resource_type == resource_type)
        
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def check_permission(
        self,
        user_id: int,
        resource_type: str,
        resource_id: Optional[int],
        permission_level: str,
    ) -> bool:
        """检查用户是否有指定权限"""
        result = await self.session.execute(
            select(Permission).where(
                and_(
                    Permission.user_id == user_id,
                    Permission.resource_type == resource_type,
                    or_(
                        Permission.resource_id == resource_id,
                        Permission.resource_id.is_(None),  # 全局权限
                    ),
                    Permission.permission_level == permission_level,
                    or_(
                        Permission.expires_at.is_(None),
                        Permission.expires_at > datetime.utcnow(),
                    ),
                )
            )
        )
        return result.scalar_one_or_none() is not None
    
    async def delete_permission(self, permission_id: int) -> bool:
        """删除权限"""
        result = await self.session.execute(
            delete(Permission).where(Permission.id == permission_id)
        )
        return result.rowcount > 0
    
    async def delete_expired(self) -> int:
        """删除过期权限"""
        result = await self.session.execute(
            delete(Permission).where(
                and_(
                    Permission.expires_at.isnot(None),
                    Permission.expires_at <= datetime.utcnow(),
                )
            )
        )
        return result.rowcount


class AnalyticsDAO(BaseDAO):
    """统计数据数据访问对象"""
    
    async def record(
        self,
        metric_name: str,
        metric_value: float,
        metric_unit: Optional[str] = None,
        user_id: Optional[int] = None,
        doc_id: Optional[int] = None,
        session_id: Optional[str] = None,
        dimension_type: Optional[str] = None,
    ) -> Analytics:
        """记录统计数据"""
        analytics = Analytics(
            metric_name=metric_name,
            metric_value=metric_value,
            metric_unit=metric_unit,
            dimension_user_id=user_id,
            dimension_doc_id=doc_id,
            dimension_session_id=session_id,
            dimension_type=dimension_type,
        )
        self.session.add(analytics)
        await self.session.flush()
        return analytics
    
    async def get_metric_by_name(
        self,
        metric_name: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 100,
    ) -> List[Analytics]:
        """获取指定指标的数据"""
        query = select(Analytics).where(Analytics.metric_name == metric_name)
        
        if start_time:
            query = query.where(Analytics.recorded_at >= start_time)
        if end_time:
            query = query.where(Analytics.recorded_at <= end_time)
        
        query = query.order_by(Analytics.recorded_at.desc()).limit(limit)
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def get_aggregated_metric(
        self,
        metric_name: str,
        aggregation: str = "avg",  # avg, sum, count, min, max
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        group_by_user: bool = False,
    ) -> List[Dict[str, Any]]:
        """获取聚合统计数据"""
        agg_func = {
            "avg": func.avg,
            "sum": func.sum,
            "count": func.count,
            "min": func.min,
            "max": func.max,
        }.get(aggregation, func.avg)
        
        if group_by_user:
            query = select(
                Analytics.dimension_user_id,
                agg_func(Analytics.metric_value).label("value"),
            ).where(Analytics.metric_name == metric_name)
            
            if start_time:
                query = query.where(Analytics.recorded_at >= start_time)
            if end_time:
                query = query.where(Analytics.recorded_at <= end_time)
            
            query = query.group_by(Analytics.dimension_user_id)
            result = await self.session.execute(query)
            return [
                {"user_id": row.dimension_user_id, "value": row.value}
                for row in result.all()
            ]
        else:
            query = select(agg_func(Analytics.metric_value).label("value")).where(
                Analytics.metric_name == metric_name
            )
            
            if start_time:
                query = query.where(Analytics.recorded_at >= start_time)
            if end_time:
                query = query.where(Analytics.recorded_at <= end_time)
            
            result = await self.session.execute(query)
            value = result.scalar()
            return [{"value": value}] if value is not None else []
    
    async def get_daily_stats(
        self,
        metric_name: str,
        days: int = 7,
    ) -> List[Dict[str, Any]]:
        """获取每日统计"""
        since = datetime.utcnow() - timedelta(days=days)
        result = await self.session.execute(
            select(
                func.date(Analytics.recorded_at).label("date"),
                func.avg(Analytics.metric_value).label("avg_value"),
                func.sum(Analytics.metric_value).label("sum_value"),
                func.count(Analytics.metric_value).label("count"),
            )
            .where(
                and_(
                    Analytics.metric_name == metric_name,
                    Analytics.recorded_at >= since,
                )
            )
            .group_by(func.date(Analytics.recorded_at))
            .order_by(func.date(Analytics.recorded_at))
        )
        return [
            {
                "date": str(row.date),
                "avg_value": row.avg_value,
                "sum_value": row.sum_value,
                "count": row.count,
            }
            for row in result.all()
        ]
    
    async def delete_old_records(self, days: int = 90) -> int:
        """删除旧统计数据"""
        cutoff = datetime.utcnow() - timedelta(days=days)
        result = await self.session.execute(
            delete(Analytics).where(Analytics.recorded_at < cutoff)
        )
        logger.info(f"删除 {result.rowcount} 条旧统计数据")
        return result.rowcount


class UserSettingsDAO(BaseDAO):
    """用户设置数据访问对象"""
    
    async def get_by_user_id(self, user_id: int) -> Optional[UserSettings]:
        """根据用户ID获取用户设置"""
        result = await self.session.execute(
            select(UserSettings).where(UserSettings.user_id == user_id)
        )
        return result.scalar_one_or_none()
    
    async def create(self, user_id: int, **kwargs) -> UserSettings:
        """创建用户设置，使用配置中的默认值"""
        from app.config import settings as app_settings
        
        defaults = {
            "default_top_k": app_settings.FINAL_TOP_K,
            "default_score_threshold": app_settings.SCORE_THRESHOLD,
        }
        defaults.update(kwargs)
        
        settings = UserSettings(user_id=user_id, **defaults)
        self.session.add(settings)
        await self.session.flush()
        logger.info(f"创建用户设置: user_id={user_id}, defaults={defaults}")
        return settings
    
    async def get_or_create(self, user_id: int) -> UserSettings:
        """获取或创建用户设置"""
        settings = await self.get_by_user_id(user_id)
        if not settings:
            settings = await self.create(user_id)
        return settings
    
    async def update(self, user_id: int, **kwargs) -> Optional[UserSettings]:
        """更新用户设置"""
        settings = await self.get_by_user_id(user_id)
        if not settings:
            return None
        
        for key, value in kwargs.items():
            if hasattr(settings, key):
                setattr(settings, key, value)
        
        settings.updated_at = datetime.utcnow()
        await self.session.flush()
        logger.info(f"更新用户设置: user_id={user_id}")
        return settings


class SystemConfigDAO(BaseDAO):
    """系统配置数据访问对象"""
    
    async def get_by_key(self, config_key: str) -> Optional[SystemConfig]:
        """根据配置键获取系统配置"""
        result = await self.session.execute(
            select(SystemConfig).where(SystemConfig.config_key == config_key)
        )
        return result.scalar_one_or_none()
    
    async def get_all(
        self,
        skip: int = 0,
        limit: int = 100,
        category: Optional[str] = None,
        is_public: Optional[bool] = None,
    ) -> List[SystemConfig]:
        """获取所有系统配置"""
        query = select(SystemConfig)
        if category:
            query = query.where(SystemConfig.category == category)
        if is_public is not None:
            query = query.where(SystemConfig.is_public == is_public)
        query = query.offset(skip).limit(limit).order_by(SystemConfig.category, SystemConfig.config_key)
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def create(
        self,
        config_key: str,
        config_value: Optional[str] = None,
        config_type: str = "string",
        description: Optional[str] = None,
        is_public: bool = False,
        category: str = "general",
    ) -> SystemConfig:
        """创建系统配置"""
        config = SystemConfig(
            config_key=config_key,
            config_value=config_value,
            config_type=config_type,
            description=description,
            is_public=is_public,
            category=category,
        )
        self.session.add(config)
        await self.session.flush()
        logger.info(f"创建系统配置: {config_key}")
        return config
    
    async def update(self, config_key: str, **kwargs) -> Optional[SystemConfig]:
        """更新系统配置"""
        config = await self.get_by_key(config_key)
        if not config:
            return None
        
        for key, value in kwargs.items():
            if hasattr(config, key):
                setattr(config, key, value)
        
        config.updated_at = datetime.utcnow()
        await self.session.flush()
        logger.info(f"更新系统配置: {config_key}")
        return config
    
    async def delete(self, config_key: str) -> bool:
        """删除系统配置"""
        result = await self.session.execute(
            delete(SystemConfig).where(SystemConfig.config_key == config_key)
        )
        if result.rowcount > 0:
            logger.info(f"删除系统配置: {config_key}")
            return True
        return False
    
    async def count(self, category: Optional[str] = None) -> int:
        """统计系统配置数量"""
        query = select(func.count(SystemConfig.id))
        if category:
            query = query.where(SystemConfig.category == category)
        result = await self.session.execute(query)
        return result.scalar() or 0


# 导出所有DAO类
__all__ = [
    "BaseDAO",
    "UserDAO",
    "ConversationDAO",
    "QueryLogDAO",
    "DocumentDAO",
    "PermissionDAO",
    "AnalyticsDAO",
    "UserSettingsDAO",
    "SystemConfigDAO",
]
