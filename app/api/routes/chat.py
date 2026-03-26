"""
对话API路由

提供对话相关的API接口，包括：
- 对话补全
- 流式对话
- 会话管理
"""
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from typing import AsyncGenerator
import json
from loguru import logger

from app.models.schemas import ChatRequest, ChatResponse, ChatStreamChunk, SourceDocument
from app.services.chat_service import get_chat_service
from app.database.models import User
from app.middleware.auth import get_current_active_user
from app.middleware.permissions import require_permission
from app.models.permission import Permission

router = APIRouter(prefix="/chat", tags=["对话"])


@router.post("/completions", response_model=ChatResponse)
async def chat_completions(
    request: ChatRequest,
    current_user: User = Depends(require_permission(Permission.RETRIEVAL_BASIC)),
):
    """
    对话补全接口
    
    需要基础检索权限（P1及以上）
    
    Args:
        request: 对话请求
        current_user: 当前用户
        
    Returns:
        对话响应
    """
    logger.info(
        f"用户 {current_user.username} 发起对话请求: "
        f"conversation_id={request.conversation_id}"
    )
    
    chat_service = get_chat_service()
    
    result = await chat_service.chat(
        question=request.question,
        conversation_id=request.conversation_id,
        chat_history=[{"role": m.role, "content": m.content} for m in request.chat_history] if request.chat_history else None,
        top_k=request.top_k or 5,
        score_threshold=request.score_threshold or 0.5,
        user_id=current_user.id,
        user_department=current_user.department,
        user_permission_level=current_user.permission_level.value if current_user.permission_level else None,
        is_admin=current_user.is_admin()
    )
    
    sources = [
        SourceDocument(
            content=s["content"],
            source=s["source"],
            score=s["score"],
            page=s.get("page")
        )
        for s in result["sources"]
    ]
    
    return ChatResponse(
        answer=result["answer"],
        sources=sources,
        conversation_id=result["conversation_id"],
        retrieval_time_ms=result["retrieval_time_ms"],
        total_time_ms=result["total_time_ms"]
    )


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    current_user: User = Depends(require_permission(Permission.RETRIEVAL_BASIC)),
):
    """
    流式对话接口
    
    需要基础检索权限（P1及以上）
    
    Args:
        request: 对话请求
        current_user: 当前用户
        
    Returns:
        流式响应
    """
    logger.info(
        f"用户 {current_user.username} 发起流式对话请求: "
        f"conversation_id={request.conversation_id}"
    )
    
    chat_service = get_chat_service()
    user_id = current_user.id
    
    async def generate() -> AsyncGenerator[str, None]:
        async for chunk in chat_service.chat_stream(
            question=request.question,
            conversation_id=request.conversation_id,
            chat_history=[{"role": m.role, "content": m.content} for m in request.chat_history] if request.chat_history else None,
            top_k=request.top_k or 5,
            user_id=user_id,
            user_department=current_user.department,
            user_permission_level=current_user.permission_level.value if current_user.permission_level else None,
            is_admin=current_user.is_admin()
        ):
            yield json.dumps(chunk, ensure_ascii=False) + "\n"
    
    return StreamingResponse(
        generate(),
        media_type="application/x-ndjson"
    )


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_active_user),
):
    """
    获取会话历史
    
    需要登录认证
    
    Args:
        conversation_id: 会话ID
        current_user: 当前用户
        
    Returns:
        会话消息列表
    """
    logger.info(f"用户 {current_user.username} 查询会话: {conversation_id}")
    
    chat_service = get_chat_service()
    messages = chat_service.get_conversation(conversation_id)
    
    return {
        "conversation_id": conversation_id,
        "messages": messages
    }


@router.delete("/conversations/{conversation_id}")
async def clear_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_active_user),
):
    """
    清除会话
    
    需要登录认证
    
    Args:
        conversation_id: 会话ID
        current_user: 当前用户
        
    Returns:
        成功消息
    """
    logger.info(f"用户 {current_user.username} 清除会话: {conversation_id}")
    
    chat_service = get_chat_service()
    chat_service.clear_conversation(conversation_id)
    
    return {"message": "会话已清除"}
