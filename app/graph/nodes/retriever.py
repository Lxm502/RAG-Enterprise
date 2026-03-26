from typing import Dict, Any, List, Optional
from loguru import logger

from app.graph.state import RAGState
from app.retrieval.pipeline import get_pipeline
from app.models.permission import DocumentPermissionLevel


def _build_permission_filter(
    user_department: Optional[str] = None,
    is_admin: bool = False
) -> Optional[Dict[str, Any]]:
    """
    构建权限过滤条件
    
    根据用户权限和安全等级构建过滤条件：
    - public: 所有用户可访问
    - internal: 所有登录用户可访问
    - confidential: 同部门用户可访问
    - secret: 仅管理员和所有者可访问（普通用户不可见）
    
    权限逻辑：
    - 用户可以访问: public OR internal OR (confidential AND 同部门)
    - 使用 should(must_not: secret) 来排除 secret 级别文档
    - 使用嵌套条件确保 confidential 文档需要同时满足权限级别和部门
    
    Args:
        user_department: 用户所属部门
        is_admin: 是否为管理员
        
    Returns:
        权限过滤条件字典，管理员返回 None 表示无过滤
    """
    if is_admin:
        return None
    
    should_conditions = []
    
    should_conditions.append({
        "key": "permission_level",
        "match": {
            "value": DocumentPermissionLevel.PUBLIC.value
        }
    })
    
    should_conditions.append({
        "key": "permission_level",
        "match": {
            "value": DocumentPermissionLevel.INTERNAL.value
        }
    })
    
    if user_department:
        should_conditions.append({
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
                        "value": user_department
                    }
                }
            ]
        })
    
    return {
        "should": should_conditions
    }


async def retriever_node(state: RAGState) -> Dict[str, Any]:
    """检索节点 - 执行标准 Hybrid Search 检索，支持权限过滤"""
    query = state.get("rewritten_question") or state["question"]
    user_department = state.get("user_department")
    is_admin = state.get("is_admin", False)
    
    logger.info(f"检索节点 - 开始检索: {query}")
    logger.info(f"用户权限过滤: department={user_department}, is_admin={is_admin}")
    
    pipeline = get_pipeline()
    
    permission_filter = _build_permission_filter(
        user_department=user_department,
        is_admin=is_admin
    )
    
    if permission_filter:
        logger.info(f"应用权限过滤条件: {permission_filter}")
    
    result = await pipeline.retrieve(
        query=query,
        top_k=20,
        mode=["hybrid"],
        filter_conditions=permission_filter
    )
    
    documents = result["results"]
    logger.info(f"检索完成 - 返回 {len(documents)} 个文档")
    
    return {
        "documents": documents
    }
