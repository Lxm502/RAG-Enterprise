"""
查询日志API路由

提供查询日志的查询和管理接口。
"""
from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List, Optional
from datetime import datetime

from app.database.models import User, QueryLog
from app.middleware.auth import get_current_active_user
from app.middleware.permissions import require_permission
from app.models.permission import Permission
from app.services.query_log_service import QueryLogService
from app.database import get_db
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/query-logs", tags=["查询日志"])


@router.get("/", response_model=List[dict])
async def get_query_logs(
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    user_id: Optional[int] = Query(None, description="用户ID"),
    query_type: Optional[str] = Query(None, description="查询类型"),
    limit: int = Query(100, ge=1, le=1000, description="返回数量"),
    offset: int = Query(0, ge=0, description="偏移量"),
    current_user: User = Depends(require_permission(Permission.LOG_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    """
    查询日志记录
    
    权限要求：
    - 查看日志：P2及以上
    
    Args:
        start_time: 开始时间
        end_time: 结束时间
        user_id: 用户ID
        query_type: 查询类型
        limit: 返回数量
        offset: 偏移量
        current_user: 当前用户
        db: 数据库会话
    
    Returns:
        日志记录列表
    """
    log_service = QueryLogService(db)
    logs = await log_service.get_query_logs(
        start_time=start_time,
        end_time=end_time,
        user_id=user_id,
        query_type=query_type,
        limit=limit,
        offset=offset,
    )
    
    # 转换为字典列表
    result = []
    for log in logs:
        result.append({
            "id": log.id,
            "user_id": log.user_id,
            "query_text": log.query_text,
            "query_type": log.query_type,
            "retrieved_docs_count": log.retrieved_docs_count,
            "reranked_docs_count": log.reranked_docs_count,
            "final_docs_count": log.final_docs_count,
            "retrieval_time_ms": log.retrieval_time_ms,
            "rerank_time_ms": log.rerank_time_ms,
            "total_time_ms": log.total_time_ms,
            "ip_address": log.ip_address,
            "user_agent": log.user_agent,
            "error_message": log.error_message,
            "session_id": log.session_id,
            "created_at": log.created_at,
        })
    
    return result


@router.get("/count")
async def get_logs_count(
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    user_id: Optional[int] = Query(None, description="用户ID"),
    query_type: Optional[str] = Query(None, description="查询类型"),
    current_user: User = Depends(require_permission(Permission.LOG_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    """
    获取日志记录数量
    
    权限要求：
    - 查看日志：P2及以上
    
    Args:
        start_time: 开始时间
        end_time: 结束时间
        user_id: 用户ID
        query_type: 查询类型
        current_user: 当前用户
        db: 数据库会话
    
    Returns:
        日志记录数量
    """
    log_service = QueryLogService(db)
    count = await log_service.get_logs_count(
        start_time=start_time,
        end_time=end_time,
        user_id=user_id,
        query_type=query_type,
    )
    
    return {"count": count}


@router.get("/statistics")
async def get_logs_statistics(
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    current_user: User = Depends(require_permission(Permission.LOG_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    """
    获取日志统计信息
    
    权限要求：
    - 查看日志：P2及以上
    
    Args:
        start_time: 开始时间
        end_time: 结束时间
        current_user: 当前用户
        db: 数据库会话
    
    Returns:
        统计信息
    """
    log_service = QueryLogService(db)
    statistics = await log_service.get_statistics(
        start_time=start_time,
        end_time=end_time,
    )
    
    return statistics


@router.delete("/cleanup")
async def cleanup_old_logs(
    days: int = Query(15, ge=1, le=365, description="保留天数"),
    current_user: User = Depends(require_permission(Permission.LOG_MANAGE)),
    db: AsyncSession = Depends(get_db),
):
    """
    清理过期日志
    
    权限要求：
    - 管理日志：Admin及以上
    
    Args:
        days: 保留天数
        current_user: 当前用户
        db: 数据库会话
    
    Returns:
        删除的日志数量
    """
    log_service = QueryLogService(db)
    deleted_count = await log_service.cleanup_old_logs(days=days)
    
    return {"deleted_count": deleted_count}


@router.get("/query-trend")
async def get_query_trend(
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    interval: str = Query('day', description="时间间隔：hour, day, week, month"),
    current_user: User = Depends(require_permission(Permission.LOG_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    """
    获取查询趋势数据
    
    权限要求：
    - 查看日志：P2及以上
    
    Args:
        start_time: 开始时间
        end_time: 结束时间
        interval: 时间间隔
        current_user: 当前用户
        db: 数据库会话
    
    Returns:
        查询趋势数据
    """
    log_service = QueryLogService(db)
    return await log_service.get_query_trend(
        start_time=start_time,
        end_time=end_time,
        interval=interval
    )


@router.get("/performance-metrics")
async def get_performance_metrics(
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    current_user: User = Depends(require_permission(Permission.LOG_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    """
    获取性能指标数据
    
    权限要求：
    - 查看日志：P2及以上
    
    Args:
        start_time: 开始时间
        end_time: 结束时间
        current_user: 当前用户
        db: 数据库会话
    
    Returns:
        性能指标数据
    """
    log_service = QueryLogService(db)
    return await log_service.get_performance_metrics(
        start_time=start_time,
        end_time=end_time
    )


@router.get("/document-statistics")
async def get_document_statistics(
    current_user: User = Depends(require_permission(Permission.LOG_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    """
    获取文档统计数据
    
    权限要求：
    - 查看日志：P2及以上
    
    Args:
        current_user: 当前用户
        db: 数据库会话
    
    Returns:
        文档统计数据
    """
    log_service = QueryLogService(db)
    return await log_service.get_document_statistics()


@router.get("/popular-keywords")
async def get_popular_keywords(
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    limit: int = Query(20, ge=5, le=100, description="返回数量"),
    current_user: User = Depends(require_permission(Permission.LOG_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    """
    获取热门关键词
    
    权限要求：
    - 查看日志：P2及以上
    
    Args:
        start_time: 开始时间
        end_time: 结束时间
        limit: 返回数量
        current_user: 当前用户
        db: 数据库会话
    
    Returns:
        热门关键词数据
    """
    log_service = QueryLogService(db)
    return await log_service.get_popular_keywords(
        start_time=start_time,
        end_time=end_time,
        limit=limit
    )


@router.get("/dashboard")
async def get_dashboard_data(
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    current_user: User = Depends(require_permission(Permission.LOG_VIEW)),
    db: AsyncSession = Depends(get_db),
):
    """
    获取仪表板综合数据
    
    权限要求：
    - 查看日志：P2及以上
    
    Args:
        start_time: 开始时间
        end_time: 结束时间
        current_user: 当前用户
        db: 数据库会话
    
    Returns:
        仪表板综合数据
    """
    log_service = QueryLogService(db)
    
    statistics = await log_service.get_statistics(start_time=start_time, end_time=end_time)
    query_trend = await log_service.get_query_trend(start_time=start_time, end_time=end_time, interval='day')
    performance = await log_service.get_performance_metrics(start_time=start_time, end_time=end_time)
    document_stats = await log_service.get_document_statistics()
    popular_keywords = await log_service.get_popular_keywords(start_time=start_time, end_time=end_time, limit=20)
    
    return {
        'statistics': statistics,
        'query_trend': query_trend,
        'performance': performance,
        'document_statistics': document_stats,
        'popular_keywords': popular_keywords
    }
