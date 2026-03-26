from typing import Dict, Any

from loguru import logger

from app.graph.state import RAGState
from app.retrieval.scorer import get_scorer


async def scorer_node(state: RAGState) -> Dict[str, Any]:
    """评分节点：对文档进行评分并排序。

    Args:
        state: RAG 状态对象，包含待评分的文档列表。

    Returns:
        包含 graded_documents 和 is_relevant 的字典。
    """
    documents = state["documents"]

    if not documents:
        logger.warning("评分节点：无文档需要评分")
        return {
            "graded_documents": [],
            "is_relevant": False,
        }

    logger.info(f"评分节点：开始对 {len(documents)} 个文档进行评分")

    scorer = get_scorer()
    scored_docs = scorer.score_documents(documents)

    # 按分数降序排序
    graded_documents = sorted(
        scored_docs, key=lambda d: d.get("final_score", 0), reverse=True
    )

    # 判断是否存在相关文档
    threshold = 0.4
    is_relevant = any(d.get("final_score", 0) >= threshold for d in graded_documents)

    relevant_count = sum(1 for d in graded_documents if d.get("final_score", 0) >= threshold)
    logger.info(
        f"评分节点：评分完成，{relevant_count}/{len(documents)} 个文档相关，"
        f"最高分: {graded_documents[0].get('final_score', 0):.4f}"
    )

    return {
        "graded_documents": graded_documents,
        "is_relevant": is_relevant,
    }
