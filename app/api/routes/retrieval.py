"""
检索API路由

提供检索相关的API接口，包括：
- 文档检索
- 服务健康检查
"""
from fastapi import APIRouter, HTTPException, Depends, Request
from typing import List, Dict
from loguru import logger

from app.config import settings
from app.models.schemas import RetrievalRequest, RetrievalResponse, RetrievalResult
from app.database.models import User
from app.middleware.auth import get_current_active_user
from app.middleware.permissions import require_permission, check_permission
from app.models.permission import Permission
from app.decorators.query_log import query_log

router = APIRouter(prefix="/retrieval", tags=["检索"])


@router.post("/search", response_model=RetrievalResponse)
@query_log(
    query_type="rag",
    get_query_text=lambda *args, **kwargs: kwargs.get("request").query,
    get_user_id=lambda *args, **kwargs: kwargs.get("current_user").id if kwargs.get("current_user") else None,
)
async def search_documents(
    request: RetrievalRequest,
    current_user: User = Depends(require_permission(Permission.RETRIEVAL_BASIC)),
    fastapi_request: Request = None,
):
    """
    文档检索接口
    
    权限要求：
    - 基础检索：P1及以上（使用基础检索权限）
    - 高级检索：P2及以上（使用高级检索权限）
    
    权限过滤：
    - 根据用户权限自动过滤文档
    - 管理员可访问所有文档
    - 普通用户只能访问有权限的文档
    
    Args:
        request: 检索请求
        current_user: 当前用户
        
    Returns:
        检索结果
    """
    logger.info(
        f"用户 {current_user.username} 发起检索请求: "
        f"query='{request.query[:50]}...', top_k={request.top_k}, "
        f"use_rerank={request.use_rerank}"
    )
    
    if request.use_rerank:
        if not check_permission(current_user, Permission.RETRIEVAL_ADVANCED):
            logger.warning(
                f"用户 {current_user.username} 尝试使用高级检索但权限不足"
            )
            raise HTTPException(
                status_code=403,
                detail="高级检索需要P2及以上权限"
            )
    
    try:
        from app.retrieval.pipeline import get_pipeline
        from app.models.permission import DocumentPermissionLevel
        
        pipeline = get_pipeline()
        
        permission_filter = None
        if not current_user.is_admin():
            permission_filter = _build_permission_filter(current_user)
            logger.info(f"用户 {current_user.username} 权限过滤条件: {permission_filter}")
        
        result = await pipeline.retrieve(
            query=request.query,
            top_k=request.top_k,
            use_rerank=request.use_rerank,
            score_threshold=request.score_threshold,
            mode=request.mode,
            filter_conditions=permission_filter
        )
        
        results = []
        for doc in result.get("results", []):
            results.append(RetrievalResult(
                content=doc.get("content", ""),
                source=doc.get("source", ""),
                score=doc.get("final_score", 0),
                vector_score=doc.get("vector_score"),
                bm25_score=doc.get("bm25_score"),
                rerank_score=doc.get("rerank_score"),
                final_score=doc.get("final_score"),
                parent_content=doc.get("parent_content"),
                metadata=doc.get("metadata")
            ))
        
        logger.info(
            f"用户 {current_user.username} 检索完成: "
            f"返回 {len(results)} 条结果, "
            f"耗时 {result.get('timings', {}).get('total_ms', 0)}ms"
        )
        
        return RetrievalResponse(
            results=results,
            total=len(results),
            retrieval_time_ms=result.get("timings", {}).get("total_ms", 0)
        )
        
    except ValueError as e:
        logger.error(f"检索参数错误: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"检索失败: {e}")
        raise HTTPException(status_code=500, detail=f"检索服务内部错误: {str(e)}")


def _build_permission_filter(user: User) -> Dict:
    """
    构建权限过滤条件
    
    根据用户权限和安全等级构建过滤条件：
    - public: 所有用户可访问
    - internal: 所有登录用户可访问
    - confidential: 同部门用户可访问
    - secret: 仅管理员和所有者可访问（普通用户不可见）
    
    Args:
        user: 用户对象
        
    Returns:
        权限过滤条件字典
    """
    from app.models.permission import DocumentPermissionLevel
    
    conditions = []
    
    conditions.append({
        "key": "permission_level",
        "match": {
            "value": DocumentPermissionLevel.PUBLIC.value
        }
    })
    
    conditions.append({
        "key": "permission_level",
        "match": {
            "value": DocumentPermissionLevel.INTERNAL.value
        }
    })
    
    if user.department:
        conditions.append({
            "must": [
                {
                    "key": "permission_level",
                    "match": {
                        "value": DocumentPermissionLevel.CONFIDENTIAL.value
                    }
                },
                {
                    "key": "department",
                    "match": {
                        "value": user.department
                    }
                }
            ]
        })
    
    return {
        "should": conditions
    }


@router.get("/health")
async def retrieval_health():
    """
    检索服务健康检查
    
    检查各个组件的初始化状态：
    - Embedding模型
    - Reranker模型
    - 向量数据库
    - 关键词索引
    
    此接口无需认证
    """
    health_status = {
        "status": "ok",
        "message": "检索服务正常运行",
        "components": {}
    }
    
    errors = []
    
    # 检查Embedding模型
    try:
        from app.core.embedding import get_embedding_model
        embedding_model = get_embedding_model()
        health_status["components"]["embedding"] = {
            "status": "ok",
            "provider": settings.EMBEDDING_PROVIDER,
            "model": settings.EMBEDDING_MODEL,
            "device": settings.EMBEDDING_DEVICE,
            "dimension": embedding_model.dimension
        }
    except Exception as e:
        error_msg = f"Embedding模型加载失败: {str(e)}"
        logger.error(error_msg)
        health_status["components"]["embedding"] = {
            "status": "error",
            "error": str(e),
            "provider": settings.EMBEDDING_PROVIDER,
            "model": settings.EMBEDDING_MODEL,
            "device": settings.EMBEDDING_DEVICE
        }
        errors.append(error_msg)
    
    # 检查Reranker模型
    try:
        from app.core.reranker import get_reranker
        reranker = get_reranker()
        health_status["components"]["reranker"] = {
            "status": "ok",
            "provider": settings.RERANKER_PROVIDER,
            "model": settings.RERANKER_MODEL,
            "device": settings.RERANKER_DEVICE
        }
    except Exception as e:
        error_msg = f"Reranker模型加载失败: {str(e)}"
        logger.error(error_msg)
        health_status["components"]["reranker"] = {
            "status": "error",
            "error": str(e),
            "provider": settings.RERANKER_PROVIDER,
            "model": settings.RERANKER_MODEL,
            "device": settings.RERANKER_DEVICE
        }
        errors.append(error_msg)
    
    # 检查向量数据库
    try:
        from app.core.vectorstore import get_vectorstore
        vectorstore = get_vectorstore()
        collection_info = vectorstore.get_collection_info()
        health_status["components"]["vectorstore"] = {
            "status": "ok",
            "host": settings.QDRANT_HOST,
            "collection": settings.QDRANT_COLLECTION,
            "points_count": collection_info.get("points_count", 0)
        }
    except Exception as e:
        error_msg = f"向量数据库连接失败: {str(e)}"
        logger.error(error_msg)
        health_status["components"]["vectorstore"] = {
            "status": "error",
            "error": str(e),
            "host": settings.QDRANT_HOST,
            "collection": settings.QDRANT_COLLECTION
        }
        errors.append(error_msg)
    
    # 检查关键词索引
    try:
        from app.core.keyword_search import get_keyword_searcher
        keyword_searcher = get_keyword_searcher()
        health_status["components"]["keyword_search"] = {
            "status": "ok",
            "indexed_docs": len(keyword_searcher.index)
        }
    except Exception as e:
        error_msg = f"关键词索引初始化失败: {str(e)}"
        logger.error(error_msg)
        health_status["components"]["keyword_search"] = {
            "status": "error",
            "error": str(e)
        }
        errors.append(error_msg)
    
    # 设置整体状态
    if errors:
        health_status["status"] = "error"
        health_status["message"] = "部分组件初始化失败: " + "; ".join(errors)
    
    return health_status
