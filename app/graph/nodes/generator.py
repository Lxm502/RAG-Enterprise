"""
答案生成节点

根据检索到的文档生成答案，模型类型由配置文件(.env)中的 USE_API_MODEL 控制。
支持同步生成和流式生成。
"""
from typing import Dict, Any, List, AsyncGenerator

from loguru import logger

from app.graph.state import RAGState
from app.core.llm import get_llm, BaseLLM


TOP_K_DOCUMENTS = 5
DEFAULT_TEMPERATURE = 0.7
DEFAULT_MAX_TOKENS = 1024


def _get_top_documents(state: RAGState, top_k: int = TOP_K_DOCUMENTS) -> List[Dict[str, Any]]:
    """
    从state中获取Top K文档

    优先级: graded_documents > documents

    Args:
        state: RAG状态
        top_k: 返回的文档数量

    Returns:
        文档列表（最多top_k个）
    """
    documents = state.get("graded_documents") or state.get("documents", [])
    return documents[:top_k] if documents else []


def _build_context(documents: List[Dict[str, Any]]) -> tuple[str, List[str]]:
    """
    构建上下文文本和文档来源列表

    Args:
        documents: 文档列表

    Returns:
        (上下文文本, 文档来源列表)
    """
    context_parts = []
    doc_sources = []

    for i, doc in enumerate(documents, 1):
        content = doc.get("content", "")
        source = doc.get("source", "未知来源")
        doc_sources.append(source)
        context_parts.append(f"[文档{i}] 来源: {source}\n{content}")

    context = "\n\n".join(context_parts)
    return context, doc_sources


def _build_prompts(
    question: str,
    context: str,
    doc_sources: List[str]
) -> tuple[str, str]:
    """
    构建系统提示和用户提示

    Args:
        question: 用户问题
        context: 文档上下文
        doc_sources: 文档来源列表

    Returns:
        (系统提示, 用户提示)
    """
    system_prompt = """你是一个专业的问答助手。请基于提供的文档内容回答用户问题。

要求:
1. 使用提供的文档中的信息进行综合总结回答问题
2. 如果文档中没有相关信息，请明确说明
3. 回答要准确、简洁、有条理
4. 在回答末尾明确列出参考文献，格式如下：
   "参考文献：
   [1] 文档1名称
   [2] 文档2名称
   ..."
5. 确保引用的文档编号与文档列表中的顺序保持一致"""

    doc_list = "\n".join([f"[{i+1}] {source}" for i, source in enumerate(doc_sources)])

    user_prompt = f"""参考文档:
{context}

文档列表:
{doc_list}

用户问题: {question}

请基于以上文档综合回答问题，并在末尾列出参考文献："""

    return system_prompt, user_prompt


async def _generate_answer(
    llm: BaseLLM,
    system_prompt: str,
    user_prompt: str
) -> str:
    """
    调用LLM生成答案

    Args:
        llm: LLM实例
        system_prompt: 系统提示
        user_prompt: 用户提示

    Returns:
        生成的答案

    Raises:
        Exception: LLM调用失败时抛出
    """
    return await llm.generate(
        user_prompt,
        system_prompt=system_prompt,
        temperature=DEFAULT_TEMPERATURE,
        max_tokens=DEFAULT_MAX_TOKENS
    )


async def _generate_answer_stream(
    llm: BaseLLM,
    system_prompt: str,
    user_prompt: str
) -> AsyncGenerator[str, None]:
    """
    流式调用LLM生成答案

    Args:
        llm: LLM实例
        system_prompt: 系统提示
        user_prompt: 用户提示

    Yields:
        生成的文本片段

    Raises:
        Exception: LLM调用失败时抛出
    """
    async for chunk in llm.generate_stream(
        user_prompt,
        system_prompt=system_prompt,
        temperature=DEFAULT_TEMPERATURE,
        max_tokens=DEFAULT_MAX_TOKENS
    ):
        yield chunk


async def generator_node(state: RAGState) -> Dict[str, Any]:
    """
    答案生成节点

    根据检索到的文档生成答案。
    模型类型由配置文件(.env)中的 USE_API_MODEL 控制。

    Args:
        state: RAG工作流状态

    Returns:
        包含生成答案的字典
    """
    question = state["question"]

    documents = _get_top_documents(state, TOP_K_DOCUMENTS)

    logger.info(
        f"📝 生成器节点: 问题='{question[:50]}...', "
        f"文档数量={len(documents)}"
    )

    if not documents:
        logger.warning("📝 没有找到任何文档，返回默认消息")
        return {
            "generation": "抱歉，我没有找到相关的信息来回答您的问题。",
            "error": "no_documents"
        }

    context, doc_sources = _build_context(documents)

    system_prompt, user_prompt = _build_prompts(question, context, doc_sources)

    try:
        llm = get_llm()
    except Exception as e:
        logger.error(f"📝 LLM初始化失败: {e}")
        return {
            "generation": f"抱歉，模型初始化失败，请检查配置。错误: {str(e)}",
            "error": "llm_init_failed"
        }

    try:
        generation = await _generate_answer(llm, system_prompt, user_prompt)
        logger.info(f"📝 生成回答完成，长度: {len(generation)}")
    except Exception as e:
        logger.error(f"📝 LLM调用失败: {e}")
        return {
            "generation": f"抱歉，生成回答时出现错误: {str(e)}",
            "error": "llm_generation_failed"
        }

    return {"generation": generation}


async def generator_node_stream(
    state: RAGState
) -> AsyncGenerator[str, None]:
    """
    流式答案生成节点

    根据检索到的文档流式生成答案。
    模型类型由配置文件(.env)中的 USE_API_MODEL 控制。

    Args:
        state: RAG工作流状态

    Yields:
        生成的文本片段
    """
    question = state["question"]

    documents = _get_top_documents(state, TOP_K_DOCUMENTS)

    logger.info(
        f"📝 流式生成器节点: 问题='{question[:50]}...', "
        f"文档数量={len(documents)}"
    )

    if not documents:
        logger.warning("📝 没有找到任何文档，返回默认消息")
        yield "抱歉，我没有找到相关的信息来回答您的问题。"
        return

    context, doc_sources = _build_context(documents)

    system_prompt, user_prompt = _build_prompts(question, context, doc_sources)

    try:
        llm = get_llm()
    except Exception as e:
        logger.error(f"📝 LLM初始化失败: {e}")
        yield f"抱歉，模型初始化失败，请检查配置。错误: {str(e)}"
        return

    try:
        async for chunk in _generate_answer_stream(llm, system_prompt, user_prompt):
            yield chunk
        logger.info(f"📝 流式生成回答完成")
    except Exception as e:
        logger.error(f"📝 LLM流式调用失败: {e}")
        yield f"抱歉，生成回答时出现错误: {str(e)}"
