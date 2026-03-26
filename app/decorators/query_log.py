"""查询日志装饰器

用于为检索API添加日志记录功能的装饰器。
"""
import asyncio
import time
from functools import wraps
from typing import Optional, Dict, Any, Callable, TypeVar, ParamSpec
from fastapi import Request

from app.utils.log_queue import get_log_queue

P = ParamSpec('P')
R = TypeVar('R')


def query_log(
    query_type: str = "rag",
    get_query_text: Optional[Callable[..., str]] = None,
    get_user_id: Optional[Callable[..., Optional[int]]] = None,
    get_session_id: Optional[Callable[..., Optional[str]]] = None,
):
    """查询日志装饰器
    
    Args:
        query_type: 查询类型
        get_query_text: 获取查询文本的函数
        get_user_id: 获取用户ID的函数
        get_session_id: 获取会话ID的函数
    
    Returns:
        装饰器函数
    """
    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        @wraps(func)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            start_time = time.time()
            error_message = None
            result = None
            
            try:
                result = await func(*args, **kwargs)
            except Exception as e:
                error_message = str(e)
                raise
            finally:
                end_time = time.time()
                total_time_ms = int((end_time - start_time) * 1000)
                
                request: Optional[Request] = None
                
                for arg in args:
                    if isinstance(arg, Request):
                        request = arg
                
                for key, value in kwargs.items():
                    if isinstance(value, Request):
                        request = value
                
                log_queue = get_log_queue()
                
                query_text = ""
                if get_query_text:
                    try:
                        query_text = get_query_text(*args, **kwargs)
                    except Exception:
                        pass
                
                user_id = None
                if get_user_id:
                    try:
                        user_id = get_user_id(*args, **kwargs)
                    except Exception:
                        pass
                elif request:
                    try:
                        user = request.state.user
                        if user:
                            user_id = user.id
                    except Exception:
                        pass
                
                session_id = None
                if get_session_id:
                    try:
                        session_id = get_session_id(*args, **kwargs)
                    except Exception:
                        pass
                elif request:
                    try:
                        session_id = request.cookies.get("session_id")
                    except Exception:
                        pass
                
                ip_address = None
                user_agent = None
                if request:
                    try:
                        ip_address = request.client.host if request.client else None
                        user_agent = request.headers.get("user-agent")
                    except Exception:
                        pass
                
                retrieved_docs_count = 0
                reranked_docs_count = 0
                final_docs_count = 0
                retrieval_time_ms = 0
                rerank_time_ms = 0
                
                if result:
                    if isinstance(result, dict):
                        retrieved_docs_count = len(result.get("retrieved_documents", []))
                        reranked_docs_count = len(result.get("reranked_documents", []))
                        final_docs_count = len(result.get("results", result.get("documents", [])))
                        retrieval_time_ms = result.get("retrieval_time_ms", 0)
                    elif hasattr(result, "documents"):
                        final_docs_count = len(result.documents)
                
                try:
                    await log_queue.put({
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
                    })
                except Exception as e:
                    pass
            
            return result
        
        return wrapper
    
    return decorator
