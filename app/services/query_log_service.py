"""查询日志服务

提供查询日志的写入和查询功能。
"""
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from collections import Counter
import re
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, extract

from app.database.models import QueryLog, Document
from app.utils.log_queue import get_log_queue


class QueryLogService:
    """查询日志服务"""
    
    def __init__(self, db_session: AsyncSession):
        """
        初始化查询日志服务
        
        Args:
            db_session: 数据库会话
        """
        self.db_session = db_session
        self.log_queue = get_log_queue()
    
    async def log_query(
        self,
        query_text: str,
        user_id: Optional[int] = None,
        query_type: str = "rag",
        retrieved_docs_count: int = 0,
        reranked_docs_count: int = 0,
        final_docs_count: int = 0,
        retrieval_time_ms: Optional[int] = None,
        rerank_time_ms: Optional[int] = None,
        total_time_ms: Optional[int] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        error_message: Optional[str] = None,
        session_id: Optional[str] = None,
    ):
        """记录查询日志
        
        Args:
            user_id: 用户ID
            query_text: 查询内容
            query_type: 查询类型（rag, keyword, hybrid）
            retrieved_docs_count: 检索到的文档数量
            reranked_docs_count: 重排后的文档数量
            final_docs_count: 最终返回的文档数量
            retrieval_time_ms: 检索时间（毫秒）
            rerank_time_ms: 重排时间（毫秒）
            total_time_ms: 总响应时间（毫秒）
            ip_address: IP地址
            user_agent: 用户代理
            error_message: 错误信息
            session_id: 会话ID
        """
        log_data = {
            "user_id": user_id,
            "query_text": query_text,
            "query_type": query_type,
            "retrieved_docs_count": retrieved_docs_count,
            "reranked_docs_count": reranked_docs_count,
            "final_docs_count": final_docs_count,
            "retrieval_time_ms": retrieval_time_ms,
            "rerank_time_ms": rerank_time_ms,
            "total_time_ms": total_time_ms,
            "ip_address": ip_address,
            "user_agent": user_agent,
            "error_message": error_message,
            "session_id": session_id,
        }
        
        # 异步写入队列
        await self.log_queue.put(log_data)
    
    async def get_query_logs(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        user_id: Optional[int] = None,
        query_type: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[QueryLog]:
        """查询日志记录
        
        Args:
            start_time: 开始时间
            end_time: 结束时间
            user_id: 用户ID
            query_type: 查询类型
            limit: 限制返回数量
            offset: 偏移量
        
        Returns:
            日志记录列表
        """
        query = select(QueryLog)
        
        # 构建查询条件
        conditions = []
        if start_time:
            conditions.append(QueryLog.created_at >= start_time)
        if end_time:
            conditions.append(QueryLog.created_at <= end_time)
        if user_id:
            conditions.append(QueryLog.user_id == user_id)
        if query_type:
            conditions.append(QueryLog.query_type == query_type)
        
        if conditions:
            query = query.where(and_(*conditions))
        
        # 按创建时间倒序排列
        query = query.order_by(QueryLog.created_at.desc())
        
        # 分页
        query = query.limit(limit).offset(offset)
        
        # 执行查询
        result = await self.db_session.execute(query)
        return result.scalars().all()
    
    async def get_logs_count(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        user_id: Optional[int] = None,
        query_type: Optional[str] = None,
    ) -> int:
        """获取日志记录数量
        
        Args:
            start_time: 开始时间
            end_time: 结束时间
            user_id: 用户ID
            query_type: 查询类型
        
        Returns:
            日志记录数量
        """
        query = select(func.count(QueryLog.id))
        
        # 构建查询条件
        conditions = []
        if start_time:
            conditions.append(QueryLog.created_at >= start_time)
        if end_time:
            conditions.append(QueryLog.created_at <= end_time)
        if user_id:
            conditions.append(QueryLog.user_id == user_id)
        if query_type:
            conditions.append(QueryLog.query_type == query_type)
        
        if conditions:
            query = query.where(and_(*conditions))
        
        # 执行查询
        result = await self.db_session.execute(query)
        return result.scalar()
    
    async def cleanup_old_logs(self, days: int = 15):
        """清理过期日志
        
        Args:
            days: 保留天数，默认15天
        
        Returns:
            删除的日志数量
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        # 删除过期日志
        delete_query = QueryLog.__table__.delete().where(QueryLog.created_at < cutoff_date)
        result = await self.db_session.execute(delete_query)
        await self.db_session.commit()
        
        return result.rowcount
    
    async def get_statistics(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """获取日志统计信息
        
        Args:
            start_time: 开始时间
            end_time: 结束时间
        
        Returns:
            统计信息字典
        """
        # 构建基础查询
        base_query = select(QueryLog)
        if start_time:
            base_query = base_query.where(QueryLog.created_at >= start_time)
        if end_time:
            base_query = base_query.where(QueryLog.created_at <= end_time)
        
        # 总查询次数
        total_count_query = select(func.count(QueryLog.id)).select_from(base_query.subquery())
        total_count = await self.db_session.execute(total_count_query)
        total_count = total_count.scalar() or 0
        
        # 按查询类型分组统计
        type_count_query = select(
            QueryLog.query_type,
            func.count(QueryLog.id).label('count')
        ).select_from(base_query.subquery()).group_by(QueryLog.query_type)
        type_count_result = await self.db_session.execute(type_count_query)
        type_counts = {row.query_type: row.count for row in type_count_result}
        
        # 平均响应时间
        avg_time_query = select(func.avg(QueryLog.total_time_ms)).select_from(base_query.subquery())
        avg_time_result = await self.db_session.execute(avg_time_query)
        avg_time = avg_time_result.scalar() or 0
        
        # 错误率
        error_count_query = select(func.count(QueryLog.id)).select_from(
            base_query.where(QueryLog.error_message.isnot(None)).subquery()
        )
        error_count = await self.db_session.execute(error_count_query)
        error_count = error_count.scalar() or 0
        error_rate = (error_count / total_count * 100) if total_count > 0 else 0
        
        return {
            "total_count": total_count,
            "type_counts": type_counts,
            "average_response_time_ms": round(avg_time, 2),
            "error_count": error_count,
            "error_rate": round(error_rate, 2),
        }
    
    async def get_query_trend(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        interval: str = 'day'
    ) -> Dict[str, Any]:
        """获取查询趋势数据
        
        Args:
            start_time: 开始时间
            end_time: 结束时间
            interval: 时间间隔（hour, day, week, month）
        
        Returns:
            查询趋势数据
        """
        base_query = select(QueryLog)
        if start_time:
            base_query = base_query.where(QueryLog.created_at >= start_time)
        if end_time:
            base_query = base_query.where(QueryLog.created_at <= end_time)
        
        # 先查询所有符合条件的记录，然后在Python中进行分组
        result = await self.db_session.execute(base_query.order_by(QueryLog.created_at))
        logs = result.scalars().all()
        
        # 在Python中进行分组
        grouped_data = {}
        for log in logs:
            if interval == 'hour':
                group_key = log.created_at.replace(minute=0, second=0, microsecond=0)
            elif interval == 'week':
                # 按周分组（周一为起始）
                monday = log.created_at - timedelta(days=log.created_at.weekday())
                group_key = monday.replace(hour=0, minute=0, second=0, microsecond=0)
            elif interval == 'month':
                group_key = log.created_at.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            else:
                # day
                group_key = log.created_at.replace(hour=0, minute=0, second=0, microsecond=0)
            
            key_str = group_key.isoformat()
            if key_str not in grouped_data:
                grouped_data[key_str] = 0
            grouped_data[key_str] += 1
        
        # 转换为列表并按日期排序
        trend_data = [
            {'date': date_str, 'count': count}
            for date_str, count in sorted(grouped_data.items())
        ]
        
        return {
            'interval': interval,
            'data': trend_data
        }
    
    async def get_performance_metrics(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """获取性能指标数据
        
        Args:
            start_time: 开始时间
            end_time: 结束时间
        
        Returns:
            性能指标数据
        """
        base_query = select(QueryLog)
        if start_time:
            base_query = base_query.where(QueryLog.created_at >= start_time)
        if end_time:
            base_query = base_query.where(QueryLog.created_at <= end_time)
        
        subquery = base_query.subquery()
        
        metrics_query = select(
            func.avg(QueryLog.retrieval_time_ms).label('avg_retrieval_time'),
            func.avg(QueryLog.rerank_time_ms).label('avg_rerank_time'),
            func.avg(QueryLog.total_time_ms).label('avg_total_time'),
            func.max(QueryLog.total_time_ms).label('max_total_time'),
            func.min(QueryLog.total_time_ms).label('min_total_time'),
            func.avg(QueryLog.retrieved_docs_count).label('avg_retrieved_docs'),
            func.avg(QueryLog.reranked_docs_count).label('avg_reranked_docs'),
            func.avg(QueryLog.final_docs_count).label('avg_final_docs')
        ).select_from(subquery)
        
        result = await self.db_session.execute(metrics_query)
        row = result.first()
        
        return {
            'avg_retrieval_time_ms': round(row.avg_retrieval_time or 0, 2),
            'avg_rerank_time_ms': round(row.avg_rerank_time or 0, 2),
            'avg_total_time_ms': round(row.avg_total_time or 0, 2),
            'max_total_time_ms': round(row.max_total_time or 0, 2),
            'min_total_time_ms': round(row.min_total_time or 0, 2),
            'avg_retrieved_docs': round(row.avg_retrieved_docs or 0, 2),
            'avg_reranked_docs': round(row.avg_reranked_docs or 0, 2),
            'avg_final_docs': round(row.avg_final_docs or 0, 2)
        }
    
    async def get_document_statistics(
        self
    ) -> Dict[str, Any]:
        """获取文档统计数据
        
        Returns:
            文档统计数据
        """
        total_docs_query = select(func.count(Document.id))
        total_docs_result = await self.db_session.execute(total_docs_query)
        total_docs = total_docs_result.scalar() or 0
        
        docs_by_type_query = select(
            Document.file_type,
            func.count(Document.id).label('count')
        ).group_by(Document.file_type)
        docs_by_type_result = await self.db_session.execute(docs_by_type_query)
        docs_by_type = {row.file_type: row.count for row in docs_by_type_result}
        
        docs_by_status_query = select(
            Document.status,
            func.count(Document.id).label('count')
        ).group_by(Document.status)
        docs_by_status_result = await self.db_session.execute(docs_by_status_query)
        docs_by_status = {row.status: row.count for row in docs_by_status_result}
        
        total_size_query = select(func.sum(Document.file_size_bytes))
        total_size_result = await self.db_session.execute(total_size_query)
        total_size = total_size_result.scalar() or 0
        
        avg_size_query = select(func.avg(Document.file_size_bytes))
        avg_size_result = await self.db_session.execute(avg_size_query)
        avg_size = avg_size_result.scalar() or 0
        
        return {
            'total_documents': total_docs,
            'documents_by_type': docs_by_type,
            'documents_by_status': docs_by_status,
            'total_size_bytes': total_size,
            'avg_size_bytes': round(avg_size, 2)
        }
    
    async def get_popular_keywords(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 20
    ) -> Dict[str, Any]:
        """获取热门关键词
        
        Args:
            start_time: 开始时间
            end_time: 结束时间
            limit: 返回数量限制
        
        Returns:
            热门关键词数据
        """
        base_query = select(QueryLog.query_text)
        if start_time:
            base_query = base_query.where(QueryLog.created_at >= start_time)
        if end_time:
            base_query = base_query.where(QueryLog.created_at <= end_time)
        
        result = await self.db_session.execute(base_query)
        query_texts = [row.query_text for row in result]
        
        word_counter = Counter()
        for text in query_texts:
            words = re.findall(r'[\w\u4e00-\u9fff]+', text.lower())
            word_counter.update(words)
        
        stop_words = {'的', '了', '在', '是', '我', '有', '和', '就', '不', '人', '都', '一', '一个', '上', '也', '很', '到', '说', '要', '去', '你', '会', '着', '没有', '看', '好', '自己', '这', 'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'with', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might', 'must', 'shall', 'can'}
        
        filtered_keywords = [
            (word, count) for word, count in word_counter.most_common(limit * 2)
            if len(word) >= 2 and word not in stop_words
        ][:limit]
        
        return {
            'keywords': [
                {'word': word, 'count': count}
                for word, count in filtered_keywords
            ]
        }
