from typing import Dict, Any
from loguru import logger
import asyncio

from app.graph.state import RAGState


async def sufficiency_checker_node(state: RAGState) -> Dict[str, Any]:
    question = state["question"]
    documents = state.get("documents", [])
    
    logger.info(f"📊 开始分析检索结果充分性: {question[:50]}...")
    logger.info(f"📊 检索到 {len(documents)} 个文档")
    
    if not documents:
        logger.warning("📊 没有检索到任何文档，判断为不充分")
        return {
            "sufficient": False,
            "improvement_suggestion": "扩大检索范围"
        }
    
    avg_score = sum(doc.get("final_score", doc.get("vector_score", 0)) for doc in documents) / len(documents)
    high_score_docs = [d for d in documents if d.get("final_score", d.get("vector_score", 0)) >= 0.3]
    
    logger.info(f"📊 平均分数: {avg_score:.4f}, 高分文档数: {len(high_score_docs)}/{len(documents)}")
    
    if len(high_score_docs) >= 1:
        logger.info("📊 判断结果: 充分 (有高分文档)")
        return {
            "sufficient": True,
            "improvement_suggestion": ""
        }
    elif len(documents) >= 3 and avg_score >= 0.2:
        logger.info("📊 判断结果: 充分 (文档数量足够且平均分数合格)")
        return {
            "sufficient": True,
            "improvement_suggestion": ""
        }
    else:
        suggestion = "扩大检索范围"
        if avg_score < 0.2:
            suggestion = "降低分数阈值或改写查询"
        logger.info(f"📊 判断结果: 不充分, 建议: {suggestion}")
        return {
            "sufficient": False,
            "improvement_suggestion": suggestion
        }
