from typing import Literal
from loguru import logger

from app.graph.state import RAGState


def should_regenerate(state: RAGState) -> Literal["generate", "rewrite"]:
    is_relevant = state.get("is_relevant", False)
    retrieval_count = state.get("retrieval_count", 0)
    
    max_retries = 2
    
    if is_relevant:
        logger.info("检索结果相关，进入生成阶段")
        return "generate"
    
    if retrieval_count >= max_retries:
        logger.warning(f"已达到最大重试次数 ({max_retries})，强制进入生成阶段")
        return "generate"
    
    logger.info(f"检索结果不相关，准备重试 (第{retrieval_count}次)")
    return "rewrite"
