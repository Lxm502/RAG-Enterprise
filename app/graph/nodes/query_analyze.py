"""
查询重写节点 - Query Rewrite Node

功能：
1. 分析用户问题是否需要结合对话历史进行重写
2. 模型类型由配置文件(.env)中的 USE_API_MODEL 控制
3. 失败时降级使用原始问题
4. 智能跳过简单问题（无代词、无上下文依赖）
5. 查询重写结果缓存
"""
from typing import Dict, Any, Set
import hashlib
from loguru import logger

from app.graph.state import RAGState
from app.core.llm import get_llm
from app.core.cache import get_cache_manager


CHINESE_PRONOUNS: Set[str] = {
    "它", "他", "她", "这个", "那个", "这些", "那些",
    "这", "那", "其", "此", "彼", "本身", "自己",
    "什么", "哪个", "哪些", "多少", "几", "怎", "怎�么",
    "如何", "为何", "为什么", "干嘛", "怎样"
}

CONTEXT_DEPENDENT_PATTERNS: Set[str] = {
    "刚才", "之前", "上面", "前面", "刚才说的",
    "继续", "接着", "还有呢", "然后呢", "接下来",
    "那个问题", "这个话题", "上面提到的", "刚才的"
}

QUERY_REWRITE_CACHE_PREFIX = "rag:query_rewrite"
QUERY_REWRITE_CACHE_TTL = 3600


def _needs_rewrite(question: str, chat_history: list) -> bool:
    """
    判断问题是否需要重写
    
    Args:
        question: 用户问题
        chat_history: 对话历史
        
    Returns:
        是否需要重写
    """
    if not chat_history:
        return False
    
    question_lower = question.lower()
    
    for pronoun in CHINESE_PRONOUNS:
        if pronoun in question:
            logger.debug(f"检测到代词 '{pronoun}'，需要重写")
            return True
    
    for pattern in CONTEXT_DEPENDENT_PATTERNS:
        if pattern in question:
            logger.debug(f"检测到上下文依赖模式 '{pattern}'，需要重写")
            return True
    
    if len(question) < 5:
        logger.debug("问题过短，可能依赖上下文，需要重写")
        return True
    
    return False


def _generate_rewrite_cache_key(question: str, chat_history: list) -> str:
    """
    生成查询重写缓存键
    
    Args:
        question: 用户问题
        chat_history: 对话历史
        
    Returns:
        缓存键
    """
    history_str = ""
    if chat_history:
        recent = chat_history[-3:]
        for msg in recent:
            role = msg.get("role", "")
            content = msg.get("content", "")[:100]
            history_str += f"{role}:{content}|"
    
    combined = f"{question}||{history_str}"
    hash_key = hashlib.sha256(combined.encode()).hexdigest()[:16]
    
    return f"{QUERY_REWRITE_CACHE_PREFIX}:{hash_key}"


async def query_analyze_node(state: RAGState) -> Dict[str, Any]:
    """
    查询重写节点
    
    根据对话历史重写用户问题，使其成为独立、完整的检索查询。
    模型类型由配置文件(.env)中的 USE_API_MODEL 控制。
    
    优化特性：
    1. 智能跳过不需要重写的简单问题
    2. 缓存重写结果，避免重复调用LLM
    
    Args:
        state: RAG工作流状态，包含：
            - question: 用户原始问题
            - chat_history: 对话历史
            
    Returns:
        包含 rewritten_question 的状态字典
    """
    question = state["question"]
    chat_history = state.get("chat_history", [])
    
    if not chat_history:
        logger.debug(f"无会话历史，跳过查询重写: '{question}'")
        return {"rewritten_question": question}
    
    if not _needs_rewrite(question, chat_history):
        logger.info(f"问题足够明确，跳过重写: '{question}'")
        return {"rewritten_question": question}
    
    cache_manager = get_cache_manager()
    cache_key = _generate_rewrite_cache_key(question, chat_history)
    
    try:
        cached_result = await cache_manager.get(cache_key)
        if cached_result is not None:
            logger.info(f"命中查询重写缓存: '{question}' -> '{cached_result}'")
            return {"rewritten_question": cached_result}
    except Exception as e:
        logger.warning(f"读取重写缓存失败: {e}")
    
    try:
        llm = get_llm()
        logger.debug("使用配置的模型进行查询重写")
    except Exception as e:
        logger.error(f"获取LLM实例失败: {e}，使用原始问题")
        return {"rewritten_question": question}
    
    history_parts = []
    recent_history = chat_history[-3:]
    
    for msg in recent_history:
        role = msg.get("role", "user")
        content = msg.get("content", "")
        role_name = "用户" if role == "user" else "助手"
        history_parts.append(f"{role_name}: {content}")
    
    history_context = "\n".join(history_parts)
    
    prompt = f"""你是一个专业的查询重写助手。请根据对话历史，将用户的当前问题重写为一个完整、明确、独立的检索查询。

对话历史:
{history_context}

当前问题: {question}

重写规则:
1. 如果问题包含代词（如"它"、"这个"、"那个"），替换为具体的实体
2. 如果问题依赖上下文，补充必要的背景信息
3. 如果问题已经很明确，直接返回原问题
4. 重写后的问题应该是独立可理解的，无需参考对话历史
5. 保持问题简洁，避免冗余

重写后的查询:"""

    try:
        rewritten = await llm.generate(
            prompt,
            temperature=0.3,
            max_tokens=300
        )
        rewritten = rewritten.strip()
        
        if not rewritten or len(rewritten) < 2:
            logger.warning("重写结果为空或过短，使用原始问题")
            return {"rewritten_question": question}
        
        if rewritten == question:
            logger.debug(f"问题已足够明确，无需重写: '{question}'")
        else:
            logger.info(f"查询重写成功: '{question}' -> '{rewritten}'")
        
        try:
            await cache_manager.set(cache_key, rewritten, ttl=QUERY_REWRITE_CACHE_TTL)
            logger.debug(f"查询重写结果已缓存: {cache_key}")
        except Exception as e:
            logger.warning(f"缓存重写结果失败: {e}")
        
        return {"rewritten_question": rewritten}
        
    except Exception as e:
        logger.error(f"查询重写失败: {e}，降级使用原始问题")
        return {"rewritten_question": question}
